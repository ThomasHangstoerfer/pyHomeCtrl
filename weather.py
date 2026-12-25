# -*- coding: utf-8 -*-

import json
import socket
import time
import datetime
import random
import subprocess
import sys
import os
import threading

from kivy.app import App
from kivy.clock import Clock
from kivy.graphics import Line
from kivy.lang import Builder
from kivy.clock import Clock, mainthread
from kivy.network.urlrequest import UrlRequest
from kivy.properties import NumericProperty, ObjectProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.tabbedpanel import TabbedPanel, TabbedPanelItem
from kivy.uix.widget import Widget

from mpd import MPDClient

from display_ctrl import DisplayControl
from hdc1008 import HDC1008
from settings import Settings
from utils import set_backlight_brightness, get_backlight_brightness
from popup_energydetails import EnergyDetailsPopup
from popup_vehicle import VehiclePopup

weather_theme = "w"

mpdclient = MPDClient()
mpdclient.timeout = 2
mpdclient.idletimeout = None
mpd_lock = threading.Lock()

energydetailspopup = EnergyDetailsPopup(auto_dismiss=False, title='Energy', size_hint=(0.99, 0.99))
vehiclepopup = VehiclePopup(auto_dismiss=False, title='Vehicle', size_hint=(0.99, 0.99))

class WeatherWidget(FloatLayout):
    fake_data = 0
    pet_last_day = time.strftime("%d", time.localtime())
    garage_door_status = ''
    garage_door_links_status = ''
    radiostatus = {}
    currentsong = {}
    last_playnext_timestamp = 0

    #ww_city = ObjectProperty()
    muell_icon = ObjectProperty()
    ww_cur_cond_icon = ObjectProperty()
    ww_temp = ObjectProperty()
    #ww_temp_min_max = ObjectProperty()
    #ww_wind_speed = ObjectProperty()
    #forecast = ObjectProperty()
    clock_time = ObjectProperty()
    clock_date = ObjectProperty()
    input_power_pv = ObjectProperty()
    input_power_pv_total = ObjectProperty()
    input_power_pvbalkon = ObjectProperty()
    current_power_consumption = ObjectProperty()
    vehicle_soc = ObjectProperty()
    vehicle_soc_icon = ObjectProperty()
    vehicle_charge_power = ObjectProperty()
    vehicle_charge_power_direction = ObjectProperty()
    pv_battery_soc = ObjectProperty()
    pv_battery_soc_icon = ObjectProperty()
    house_to_grid_direction = ObjectProperty()
    battery_charge_power = ObjectProperty()
    battery_charge_power_direction = ObjectProperty()
    pet_icon = ObjectProperty()
    current_station = ObjectProperty()
    current_title = ObjectProperty()

    def __init__(self, **kwargs):  # my_widget is now the object where popup was called from.
        super(WeatherWidget, self).__init__(**kwargs)
        Settings().addListener(self.update)
        self.HDC1008 = HDC1008()
        self.clock_event = None
        self.climate_event = None
        self.radio_event = None
        self.icon_event = None
        self.has_focus = False
        self._radio_busy = False
        self._radio_busy_lock = threading.Lock()
        self.timestamp_last_update_weather = 0
        self.timestamp_last_update_forecast = 0
        print('WeatherWidget.__init__()')

    def update(self, arg):
        #print('WeatherWidget.update()')
        pass

    def showPVPopup(self, arg):
        energydetailspopup.open()
    
    def showVehiclePopup(self, arg):
        vehiclepopup.open()

    def radioConnect(self):
        try:
            mpdclient.ping()
            return
        except Exception:
            pass
        try:
            try:
                mpdclient.disconnect()
            except Exception:
                pass
            mpdclient.connect("localhost", 6600)
            mpdclient.repeat(1) # skip 'next' at the end of the playlist jumps to the first entry
            mpdclient.consume(0) # do not remove songs (stations) from the playlist
        except Exception as ex:
            #print(f"WebRadio: radioConnect() Exception {ex=}")
            pass

    def _run_mpd_command(self, command, *args):
        def worker():
            try:
                with mpd_lock:
                    self.radioConnect()
                    command(*args)
            except Exception as ex:
                print(f"WebRadio: MPD command Exception {ex=}")
            self.schedule_radio_update()
        threading.Thread(target=worker, daemon=True).start()

    def _run_mpc_async(self, args):
        def worker():
            try:
                subprocess.run(
                    ['/usr/bin/mpc'] + list(args),
                    stdout=subprocess.PIPE,
                    timeout=3,
                )
            except Exception as err:
                print(f'Exception: {err=}')
            self.schedule_radio_update()
        threading.Thread(target=worker, daemon=True).start()

    def schedule_radio_update(self, *args):
        with self._radio_busy_lock:
            if self._radio_busy:
                return
            self._radio_busy = True
        threading.Thread(target=self._radio_status_worker, daemon=True).start()

    def _radio_status_worker(self):
        status = None
        song = None
        try:
            with mpd_lock:
                self.radioConnect()
                status = mpdclient.status()
                song = mpdclient.currentsong()
        except Exception:
            status = None
            song = None
        finally:
            Clock.schedule_once(lambda dt: self._apply_radio_status(status, song), 0)

    @mainthread
    def _apply_radio_status(self, status, song):
        with self._radio_busy_lock:
            self._radio_busy = False
        if not status or not song:
            return
        self.radiostatus = status
        self.currentsong = song
        try:
            if self.radiostatus['state'] == 'play':
                self.current_station.text = self.currentsong.get('name', '')
                self.current_title.text = self.currentsong.get('title', '')
            else:
                self.current_station.text = ''
                self.current_title.text = ''
        except Exception:
            pass

    def radioUpdateStatus(self):
        self.schedule_radio_update()

    def radioPlayPause(self):
        print('radioPlayPause()')
        def command():
            status = self.radiostatus or {}
            if status.get('state') == 'play':
                mpdclient.pause(1)
            else:
                mpdclient.pause(0)
        self._run_mpd_command(command)

    def radioSetVolume(self, vol):
        print('radioSetVolume()')
        self._run_mpd_command(mpdclient.setvol, vol)

    def radioVolumeUp(self):
        print('radioVolumeUp()')
        self._run_mpd_command(mpdclient.volume, 10)

    def radioVolumeDown(self):
        print('radioVolumeDown()')
        self._run_mpd_command(mpdclient.volume, -10)

    def radioPlayPrev(self):
        print('radioPlayPrev()')
        self._run_mpd_command(mpdclient.previous)

    def radioPlayNext(self):
        print(f'radioPlayNext() last_playnext_timestamp = {self.last_playnext_timestamp}')
        if time.time() - self.last_playnext_timestamp < 4:
            print('ignore double playnext')
            return
        self.last_playnext_timestamp = time.time()
        self._run_mpd_command(mpdclient.next)

    def get_pet(self):
        pets = ["gfx/pets/h_bear.png", "gfx/pets/h_cow3.png", "gfx/pets/h_elephant.png", "gfx/pets/h_kangaroo.png", "gfx/pets/doggy.png", "gfx/pets/doggy.png", "gfx/pets/empty.png", "gfx/pets/empty.png"]
        pet = random.choice(pets)
        #print(f'get_pet() = {pet}')
        pet = "gfx/pets/empty.png" # never show pet
        return pet

    def update_pet(self, pet):
        self.pet_icon.source = ''
        pass
        if pet == '':
            self.pet_icon.source = self.get_pet()
        else:
            self.pet_icon.source = pet
        print(f"\n\nupdate_pet() = {self.pet_icon.source}")

    def _set_source_if_changed(self, widget, source):
        if widget.source != source:
            widget.source = source

    def update_clock(self, arg=None):
        self.clock_time.text = time.strftime("%H:%M:%S", time.localtime())
        self.clock_date.text = time.strftime("%d.%m.%y", time.localtime())

        current_day = time.strftime("%d", time.localtime())
        if current_day != self.pet_last_day:
            print(f'new pet: {self.pet_icon.source}')
            self.update_pet('') # select random pet
        self.pet_last_day = current_day

    def update_inside_climate(self, arg=None):
        temp, humid = self.HDC1008.get_cached_values()
        self.ww_inside_temp.text = str(int(temp)) + '°C'
        self.ww_inside_hum.text = str(int(humid)) + '%'

    def update_garage_icons(self, arg=None):
        icon_garage_right = 'gfx/evehicle.png'
        icon_garage_left = 'gfx/evehicle.png'

        if self.garage_door_status != 'closed':
            icon_garage_right = 'gfx/evehicle_red.png'
        if self.garage_door_links_status != 'closed':
            icon_garage_left = 'gfx/evehicle_blue.png'

        if (time.localtime().tm_sec % 2) == 1:
            self._set_source_if_changed(self.vehicle_soc_icon, icon_garage_right)
        else:
            self._set_source_if_changed(self.vehicle_soc_icon, icon_garage_left)

    def _cancel_event(self, event):
        if event is not None:
            event.cancel()
        return None

    def _stop_timers(self):
        self.clock_event = self._cancel_event(self.clock_event)
        self.climate_event = self._cancel_event(self.climate_event)
        self.radio_event = self._cancel_event(self.radio_event)
        self.icon_event = self._cancel_event(self.icon_event)

    def on_get_focus(self):
        print('WeatherWidget.on_get_focus()')
        self._stop_timers()
        self.has_focus = True
        self.update("")
        self.update_clock()
        self.update_inside_climate()
        self.update_garage_icons()
        self.schedule_radio_update()

        self.clock_event = Clock.schedule_interval(self.update_clock, 1.0)
        self.climate_event = Clock.schedule_interval(self.update_inside_climate, 2.0)
        self.radio_event = Clock.schedule_interval(self.schedule_radio_update, 4.0)
        self.icon_event = Clock.schedule_interval(self.update_garage_icons, 1.0)

    def on_release_focus(self):
        print('WeatherWidget.on_release_focus()')
        self.has_focus = False
        self._stop_timers()

    def on_mqtt_message(self, topic, payload):
        try:
            #print('WeatherWidget.on_mqtt_message()', topic)
            if topic == 'energy/battery_soc':
                self.pv_battery_soc.text = payload + ' %'
                self.pv_battery_soc_icon.source = self.get_icon_for_soc(int(payload)) #'gfx/SoC/SoC_30.png'

            if topic == 'energy/input_power_pv':
                #print('energy/input_power_pv: ', payload)
                self.input_power_pv.text = str(round( int(payload) / 1000, 2)) + ' kW'
            if topic == 'energy/input_power_pvbalkon':
                #print('energy/input_power_pvbalkon: ', payload)
                #self.input_power_pv.text = str(round( int(payload) / 1000, 2)) + ' kW'
                self.input_power_pvbalkon.text = payload + ' W'
                pass
            if topic == 'energy/input_power_pvbalkon_total':
                #print('energy/input_power_pvbalkon_total: ', payload)
                #self.input_power_pvbalkon_total.text = str(round( int(payload) / 1000, 2)) + ' kW'
                pass
            if topic == 'energy/input_power_pv_total':
                #print('energy/input_power_pv_total: ', payload)
                self.input_power_pv_total.text = str(round( int(payload) / 1000, 2)) + ' kW'
                pass

            if topic == 'energy/battery_charge_discharge_power':
                #print('energy/battery_charge_discharge_power: ', payload)
                self.battery_charge_power.text = str(round( abs(int(payload)) / 1000, 2) ) + ' kW'
                if int(payload) > 0:
                    self.battery_charge_power_direction.source = 'gfx/arrow_left.png'
                else:
                    self.battery_charge_power_direction.source = 'gfx/arrow_right.png'
            if topic == 'energy/current_power_consumption':
                #print('energy/current_power_consumption: ', payload)
                self.current_power_consumption.text = str(round( int(payload) / 1000, 2) ) + ' kW'
            if topic == 'energy/energy_yield_total':
                #print('energy/energy_yield_total: ', payload)
                energydetailspopup.handleMQTTMessage(topic, payload)
            #if topic == 'energy/active_power_grid':
            if topic == 'energy/From_To_Grid':
                #print('energy/From_To_Grid: ', payload)
                self.house_to_grid.text = str(round( abs(int(payload)) / 1000, 2) ) + ' kW'
                if int(payload) > 0:
                    self.house_to_grid_direction.source = 'gfx/arrow_up.png'
                else:
                    self.house_to_grid_direction.source = 'gfx/arrow_down.png'

            if topic == 'vehicle/soc':
                #print('vehicle/soc: ', payload)
                #self.vehicle_soc_icon.source = 'gfx/evehicle_red.png'
                self.vehicle_soc.text = str(payload) + ' %'
            if 'vehicle/' in topic :
                #print(topic, ': ', payload)
                vehiclepopup.on_mqtt_message(topic, payload)
            if 'fuel/' in topic :
                #print(topic, ': ', payload)
                vehiclepopup.on_mqtt_message(topic, payload)
            if topic == 'vehicle/charge_power':
                #print('vehicle/charge_power: ', payload)
                self.vehicle_charge_power.text = str(round( float(payload) / 1000, 2) ) + ' kW'

            if topic == 'muell/next_event':
                print('muell/next_event: ', payload)
                next_event = json.loads(payload)
                print('datum', next_event["datum"], 'abfallart', next_event["abfallart"])

                now_unix_timestamp = datetime.datetime.timestamp(datetime.datetime.now())
                diff = next_event["datum"] - now_unix_timestamp

                print('now_unix_timestamp: ', now_unix_timestamp)
                print('diff: ', diff)
                if diff < (60*60*24):
                    print('MUELL ICON')
                    self.muell_icon.source = 'gfx/muell/' + next_event["abfallart"] + '.png'
                else:
                    print('NO MUELL ICON')
                    self.muell_icon.source = 'gfx/muell/empty.png'

            #if topic == 'weather/current/temp':
                #print(topic, ': ', payload)
                #self.ww_temp.text = '{}°C'.format(int(float(payload)))
            if topic == 'weather/current/icon':
                #print(topic, ': ', payload)
                self.ww_cur_cond_icon.source = 'gfx/weather/' + weather_theme + '/' + payload + '.png'
            if topic == 'weather/forecast/tomorrow/temp':
                #print(topic, ': ', payload)
                #self.ww_temp.text = '{}°C'.format(int(float(payload)))
                #self.forecast.forecast_1.wf_day.text = day
                #self.forecast.forecast_1.wf_temp.text = '{}°C'.format(int(float(payload)))
                pass
            if topic == 'weather/forecast/tomorrow/icon':
                #print(topic, ': ', payload)
                #self.ww_cur_cond_icon.source = 'gfx/weather/' + weather_theme + '/' + payload + '.png'
                #self.forecast.forecast_1.wf_icon.source = 'gfx/weather/' + weather_theme + '/' + payload + '.png'
                pass
            if topic == 'weather/forecast/d_a_tomorrow/temp':
                #print(topic, ': ', payload)
                #self.ww_temp.text = '{}°C'.format(int(float(payload)))
                #self.forecast.forecast_2.wf_temp.text = '{}°C'.format(int(float(payload)))
                pass
            if topic == 'weather/forecast/d_a_tomorrow/icon':
                #print(topic, ': ', payload)
                #self.ww_cur_cond_icon.source = 'gfx/weather/' + weather_theme + '/' + payload + '.png'
                #self.forecast.forecast_2.wf_icon.source = 'gfx/weather/' + weather_theme + '/' + payload + '.png'
                pass
            if topic == 'homectrl/pet':
                #print(topic, ': ', payload)
                self.update_pet(payload)
            if topic == 'garage/door_status':
                print(topic, ': ', payload)
                self.garage_door_status = payload
            if topic == 'garagelinks/door_status':
                print(topic, ': ', payload)
                self.garage_door_links_status = payload

            if topic == 'webradio/play':
                print(topic, ': ', payload)
                self.radioPlayPause()
                #try:
                #    output = subprocess.run(['/usr/bin/mpc', 'toggle'], stdout=subprocess.PIPE).stdout.decode('utf-8')
                #except Exception as err:
                #    print(f'Exception: {err=}')

            if topic == 'webradio/pause':
                print(topic, ': ', payload)
                self._run_mpc_async(['toggle'])

            if topic == 'webradio/next':
                print(topic, ': ', payload)
                self._run_mpc_async(['next'])

            if topic == 'webradio/volup':
                print(topic, ': ', payload)
                self.radioVolumeUp()
                #try:
                #    output = subprocess.run(['/usr/bin/mpc', 'volume', '70'], stdout=subprocess.PIPE).stdout.decode('utf-8')
                #except Exception as err:
                #    print(f'Exception: {err=}')
            if topic == 'webradio/voldown':
                print(topic, ': ', payload)
                self.radioVolumeDown()
                #try:
                #    output = subprocess.run(['/usr/bin/mpc', 'volume', '50'], stdout=subprocess.PIPE).stdout.decode('utf-8')
                #except Exception as err:
                #    print(f'Exception: {err=}')

            if topic == 'webradio/setvolume':
                print(topic, ': ', payload)
                self.radioSetVolume(payload)

            if topic == 'webradio/setstation':
                print(topic, ': ', payload)
                self._run_mpc_async(['load', payload])
            if topic == 'heizung/boiler_data':
                #print(topic, ': ', payload)
                boiler_data = json.loads(payload)
                outdoortemp = boiler_data["outdoortemp"]
                #print('outdoortemp', outdoortemp)
                self.ww_temp.text = '{}°C'.format(int(float(outdoortemp)))

        except Exception as err:
            print(f"\n\nException in weather.on_mqtt_message({topic}) {err=}, {type(err)=}\n\n")

    def get_icon_for_soc(self, soc):
        if soc < 10:
            return 'gfx/SoC/SoC_0.png'
        elif soc < 20:
            return 'gfx/SoC/SoC_10.png'
        elif soc < 30:
            return 'gfx/SoC/SoC_20.png'
        elif soc < 40:
            return 'gfx/SoC/SoC_30.png'
        elif soc < 50:
            return 'gfx/SoC/SoC_40.png'
        elif soc < 60:
            return 'gfx/SoC/SoC_50.png'
        elif soc < 70:
            return 'gfx/SoC/SoC_60.png'
        elif soc < 80:
            return 'gfx/SoC/SoC_70.png'
        elif soc < 90:
            return 'gfx/SoC/SoC_80.png'
        elif soc < 100:
            return 'gfx/SoC/SoC_90.png'
        else:
            return 'gfx/SoC/SoC_100.png'

    def setOfflineMode(self, offlineMode):
        print('WeatherWidget.setOfflineMode(%i)' % offlineMode)
        if offlineMode:
            self.fake_data = 1
        else:
            self.fake_data = 0
        self.update("")

    def clear_widget(self):
        #self.ww_city.text = 'Updating weather...'
        self.ww_cur_cond_icon.source = ''
        #self.muell_icon.source = 'gfx/muell/empty.png'
        #self.vehicle_soc_icon.source = 'gfx/evehicle.png'
        #self.vehicle_soc.text = ''
        #self.battery_charge_power.text = ''
        #self.current_power_consumption.text = ''
        self.ww_temp.text = '--°C'
        #self.input_power_pv.text = ''
        #self.ww_temp_min_max.text = '--°C / --°C'
        #self.ww_wind_speed.text = 'Wind: --- km/h'
        #self.forecast.clear_widget()

class WeatherForecastItemWidget(BoxLayout):
    wf_icon = ObjectProperty()
    wf_temp = ObjectProperty()
    wf_day = ObjectProperty()

    def clear_widget(self):
        self.wf_icon.source = ''
        self.wf_temp.text = ''
        self.wf_day.text = ''

    pass


class WeatherForecastWidget(BoxLayout):
    forecast_1 = ObjectProperty()
    forecast_2 = ObjectProperty()
    #forecast_3 = ObjectProperty()
    #forecast_4 = ObjectProperty()

    def clear_widget(self):
        self.forecast_1.clear_widget()
        self.forecast_2.clear_widget()
        #self.forecast_3.clear_widget()
        #self.forecast_4.clear_widget()

    pass
