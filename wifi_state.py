# -*- coding: utf-8 -*-

from kivy.uix.image import Image
from kivy.uix.behaviors import ButtonBehavior
from kivy.properties import StringProperty
from kivy.clock import Clock, mainthread

from utils import get_network_info

import threading


class WifiState(ButtonBehavior, Image):
    #source = 'gfx/wifi4.png'
    img = StringProperty()
    img = 'gfx/wifi0.png'

    def __init__(self,**kwargs):  # my_widget is now the object where popup was called from.
        super(WifiState,self).__init__(**kwargs)
        self._fetching = False
        self.update()


    def on_release(self):
        print('WifiState.on_release()')
        pass

    def update(self, *args):
        try:
            Clock.schedule_once(self.update, 4)
            if self._fetching:
                return
            self._fetching = True
            threading.Thread(target=self._fetch_network_info, daemon=True).start()
        except Exception as e:
            self.source = 'gfx/wifi0.png'
            print('WifiState.update(): ', e)

    def _fetch_network_info(self):
        try:
            bitrate, quality = get_network_info('wlan0')
            self._apply_network_info(quality)
        except Exception as e:
            print('WifiState._fetch_network_info(): ', e)
            self._apply_network_info(None)
        finally:
            self._fetching = False

    @mainthread
    def _apply_network_info(self, quality):
        if quality is None:
            self.source = 'gfx/wifi0.png'
            return
        if quality < 20:
            self.source = 'gfx/wifi1.png'
        elif quality < 40:
            self.source = 'gfx/wifi2.png'
        elif quality < 80:
            self.source = 'gfx/wifi3.png'
        else:
            self.source = 'gfx/wifi4.png'
