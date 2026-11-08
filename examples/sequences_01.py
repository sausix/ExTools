# -*- coding: utf-8 -*-

from extools.sequences import EventList


# Some simple functions
def func1():
    print("func1")


def func2():
    print("func2")


def tick():
    print("tick")


def last():
    print("last")


# Without pauses all events will be run in the main thread directly.
pure_sequence = EventList(tick, tick, tick)
pure_sequence()
print("3 ticks done")


# Adding numerics as pause indicators between function calls.
timed_ticker = EventList(tick, 1, tick, 1.5, tick, 2)
print("Start timed_ticker")
timed_ticker()
# All events before pauses are being called directly.
# The first pause exits the function call and further calls are being executed asynchronously later.
print("Started timed_ticker")  # Started but NOT finished.


# EventLists are executables too. Nesting is possible.
nested_list = EventList(func1, 1, func2, 1, timed_ticker, last)
nested_list()
# But timed_ticker is not finished yet and throws a warning when executed again or too early:
# EventList already running: EventList((<function tick at 0x0000028E59E2A2A0>, 1, <function tick at 0x0000028E59E2A2A0>, 1.5, <function tick at 0x0000028E59E2A2A0>, 2))
