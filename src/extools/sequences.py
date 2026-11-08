# -*- coding: utf-8 -*-

from typing import Any, Callable, Optional, Iterable, Iterator
from itertools import cycle

from extools import safe_call

from extronlib.system import Timer, Wait


class IteratedCallback:
    """
    Remembers a function and a sequence of data.
    Each next() calls the function with the next item.
    loop allows looping over the sequence endlessly.
    """
    def __init__(self,
                 callback_func: Callable[[Any], None],
                 items: Iterable[Any],
                 loop=False):
        self._items = list(items)  # Fixed copy of items
        if not self._items:
            raise ValueError("items argument has to yield at least one item.")

        self._iter_factory = cycle if loop else iter
        self._iter: Iterator[Any] = self._iter_factory(self._items)

        self._callback_func = callback_func

    def reset(self):
        self._iter = self._iter_factory(self._items)

    def next(self) -> bool:
        try:
            next_value = next(self._iter)
        except StopIteration:
            return False

        safe_call(self._callback_func, next_value)
        return True


class TimedIteratedCallback(IteratedCallback):
    """
    Similar to IteratedCallback.
    When started and running then this class will call a function by timed intervals.
    """
    def __init__(self,
                 callback_func: Callable[[Any], None],
                 items: Iterable[Any],
                 loop: bool,
                 interval: float | int,
                 autostart: bool
                 ):

        IteratedCallback.__init__(self, callback_func, items, loop)
        self._timer: Optional[Timer] = None
        self._interval = interval

        if autostart:
            self.start()

    def _timer_callback(self, _timer: Timer, _count: int):
        if not self.next():
            # No more items. Stop timer.
            self.stop()

    @property
    def running(self) -> bool:
        return self._timer is not None

    def start(self):
        if self.running:
            return
        self._timer = Timer(self._interval, self._timer_callback)

    def stop(self):
        if isinstance(self._timer, Timer):
            self._timer.Stop()
        self._timer = None


class EventList:
    """
    Supports calling multiple functions and pauses in a sequence.

    looping requires having at least one second of total pause time per sequence.
    """
    def __init__(self, *event_list: Callable[[], None] | float, loop=False):
        if not event_list:
            raise RuntimeError("Empty event_list")

        if loop:
            pause = 0
            for item in event_list:
                if isinstance(item, (int, float)):
                    pause = pause + item

            if pause < 1:
                raise RuntimeError("loop=True requires at least one second of total pause time in the sequence.")

        self._event_list = event_list

        self._iter_factory = cycle if loop else iter
        self._iter: Optional[Iterator[Any]] = None

        self._wait: Optional[Wait] = None

    @property
    def is_running(self) -> bool:
        return self._iter is not None

    def __call__(self):
        if self._iter is not None:
            print("EventList already running:", self)
            return
        self._iter = self._iter_factory(self._event_list)
        self._entry()

    def _entry(self):
        if self._iter is None:
            return

        while True:
            try:
                item = next(self._iter)
            except StopIteration:
                break

            if callable(item):
                safe_call(item)
            elif isinstance(item, (int, float)):
                self._wait = Wait(item, self._entry)
                return

        self._iter = None

    def stop(self):
        self._iter = None
        if isinstance(self._wait, Wait):
            self._wait.Cancel()
        self._wait = None

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self._event_list})"
