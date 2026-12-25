# -*- coding: utf-8 -*-

from kivy.uix.popup import Popup
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.widget import Widget
from kivy.uix.boxlayout import BoxLayout
from kivy.clock import Clock, mainthread

from utils import get_ip_address, get_network_info

import threading


class NetworkInfoPopup(Popup):

    def __init__(self,**kwargs):  # my_widget is now the object where popup was called from.
        super(NetworkInfoPopup,self).__init__(**kwargs)
        #self.my_widget = my_widget
        self.content = BoxLayout(orientation="vertical")
        self.content.add_widget(Label(text=get_ip_address()))
        self.content.add_widget(Label(text='ProximaCentauri'))
        self.button = Button(text='Ok', size_hint=(1.0, 0.5))
        self.button.bind(on_press=self.dismiss)
        self.content.add_widget(self.button)

        self.is_visible = False
        self._fetching = False
        self._update_event = None

    def update(self, *args):
        if self._fetching:
            return
        self._fetching = True
        threading.Thread(target=self._fetch_network_info, daemon=True).start()

    def _fetch_network_info(self):
        wlan_device = 'wlan0'
        try:
            bitrate, quality = get_network_info(wlan_device)
            self._apply_network_info(wlan_device, bitrate, quality)
        except Exception as e:
            print('NetworkInfoPopup._fetch_network_info(): ', e)
        finally:
            self._fetching = False

    @mainthread
    def _apply_network_info(self, wlan_device, bitrate, quality):
        self.title = "Device '" + wlan_device + "' - Rate: %sMb/s - Quality: %d%%" % (bitrate, quality)
        if self.is_visible:
            if self._update_event is not None:
                self._update_event.cancel()
            self._update_event = Clock.schedule_once(self.update, 2)

    def on_open(self):
        #print('NetworkInfoPopup.on_open()')
        self.is_visible = True
        self.update()
        pass

    def on_dismiss(self):
        #print('NetworkInfoPopup.on_dismiss()')
        self.is_visible = False
        if self._update_event is not None:
            self._update_event.cancel()
            self._update_event = None
        pass
