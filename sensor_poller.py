# -*- coding: utf-8 -*-

import threading
import time

from bh1750 import BH1750
from hdc1008 import HDC1008

_started = False
_start_lock = threading.Lock()


def start_sensor_poller(interval=2.0):
    global _started
    with _start_lock:
        if _started:
            return
        _started = True
    thread = threading.Thread(
        target=_poll_loop,
        args=(interval,),
        daemon=True,
        name='sensor-poller',
    )
    thread.start()


def _poll_loop(interval):
    hdc = HDC1008()
    light_sensor = BH1750()
    while True:
        try:
            hdc.read_values()
        except Exception as e:
            print('sensor_poller HDC1008:', e)
        try:
            light_sensor.readLight()
        except Exception as e:
            print('sensor_poller BH1750:', e)
        time.sleep(interval)
