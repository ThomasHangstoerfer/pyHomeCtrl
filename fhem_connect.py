# -*- coding: utf-8 -*-

from kivy.clock import Clock
import threading

import fhem # https://github.com/domschl/python-fhem
try:
    import queue # Python 3.x
except:
    import Queue as queue # Python 2.x

from callback_list import CallbackList 
from utils import singleton

@singleton
class FhemConnect(object):
    __instance = None

    def __init__(self, **kwargs):

        self.callbacks_update = CallbackList()
        server = '192.168.1.2'
        self.fhem_server = server
        self.fh = fhem.Fhem(self.fhem_server, loglevel=0)
        self._queue_started = False
        self._connect_lock = threading.Lock()
        global fh
        fh = self.fh
        threading.Thread(target=self.connect, daemon=True, name='fhem-connect').start()


    def connect(self, *args):
        with self._connect_lock:
            if self.fh.connected():
                self._start_queue()
                return
            self.fh.connect()
            connected = self.fh.connected()

        if not connected:
            Clock.schedule_once(self._retry_connect, 2)
        else:
            self._start_queue()

    def _retry_connect(self, *args):
        threading.Thread(target=self.connect, daemon=True, name='fhem-connect-retry').start()

    def _start_queue(self):
        if self._queue_started:
            return
        self._queue_started = True
        threading.Thread(target=self.queue_thread, args=(0,), daemon=True, name='fhem-queue').start()

    def addListener(self, listener):
        self.callbacks_update.append(listener)

    def queue_thread(self, a):
        self.que = queue.Queue()
        self.fhemev = fhem.FhemEventQueue(self.fhem_server, self.que)

        while True:
            ev = self.que.get()
            self.callbacks_update.fire(ev)

            try:
                self.que.task_done()
            except Exception as e:
                print( '\n\nfhem_connect.queue_thread(): %s' % e)
