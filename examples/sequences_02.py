# -*- coding: utf-8 -*-

from extools.sequences import IteratedCallback

from extronlib.system import Timer


def poll_func(poll_cmd: str):
    print("polling:", poll_cmd)


polling_executor = IteratedCallback(poll_func, ("PWR?", "INPT?", "LAMP?"))

polling_executor.next()
# After a wait:
polling_executor.next()
# After a wait:
polling_executor.next()


# Endless looping executor
executor = IteratedCallback(poll_func, ("PWR?", "INPT?", "LAMP?"), loop=True)


def poll_next(_timer, count):
    executor.next()

    if count == 10:
        # Enough for demo
        t.Stop()


t = Timer(1, poll_next)
