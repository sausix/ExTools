# -*- coding: utf-8 -*-

from extools.sequences import TimedIteratedCallback


def poll_func(poll_cmd: str):
    print("polling:", poll_cmd)


# Similar to IteratedCallback but comes with an integrated timer.
# start() and stop() should be tied to connection events. Using autostart for demo.
polling_executor = TimedIteratedCallback(poll_func, ("PWR?", "INPT?", "LAMP?"), loop=True, interval=1, autostart=True)
# polling: PWR?
# polling: INPT?
# polling: LAMP?
# polling: PWR?
# polling: INPT?
# polling: LAMP?
# polling: PWR?
# ...
