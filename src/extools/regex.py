# -*- coding: utf-8 -*-

import re
from functools import update_wrapper
from typing import Callable, TypeVar, Generic, Any


T = TypeVar("T")
R = TypeVar("R")


class NoMatchHandler(Generic[T]):
    def __init__(self, func):
        self.func = func
        update_wrapper(self, func)

    def __call__(self, *args, **kwargs):
        return self.func(*args, **kwargs)


class BaseRegExNode(Generic[T]):
    def __init__(self):
        self.children: list[OnRegExMatch[T, Any]] = []
        self.nomatch_handlers: list[NoMatchHandler[T]] = []

    def __get__(self, instance: T | None, owner):
        if instance is None:
            return self

        def inbound_func_interface(packet: bytes) -> bool:
            return self._dispatch_call(instance, packet)

        return inbound_func_interface

    def OnRegExMatch(self, pattern: bytes, flags: int = 0):
        child = OnRegExMatch[T, Any](pattern, flags)
        self.children.append(child)
        return child

    def OnNoMatch(self, func: Callable[[T, bytes], Any]):
        handler = NoMatchHandler(func)
        self.nomatch_handlers.append(handler)
        return handler

    def _dispatch_children(self, instance: T, data: bytes) -> bool:
        handled = False

        for child in self.children:
            handled = child._dispatch_call(instance, data) or handled  # noqa

        if not handled and self.nomatch_handlers:
            handled = True
            for handler in self.nomatch_handlers:
                handler(instance, data)

        return handled

    def _unbound_dispatch_children(self, data: bytes) -> bool:
        handled = False

        for child in self.children:
            handled = child._unbound_dispatch_call(data) or handled  # noqa

        if not handled and self.nomatch_handlers:
            handled = True
            for handler in self.nomatch_handlers:
                handler(data)

        return handled

    def _dispatch_call(self, instance: T, packet: bytes) -> bool:
        raise NotImplementedError


class RegExRootEntry(BaseRegExNode[T]):
    def _dispatch_call(self, instance: T, packet: bytes) -> bool:
        return self._dispatch_children(instance, packet)

    def __call__(self, data: bytes):
        # Called when used unbound (without classes)
        return self._unbound_dispatch_children(data)


class RegExUnboundEntry(BaseRegExNode[T]):
    def _dispatch_call(self, instance: T, packet: bytes) -> bool:
        return self._dispatch_children(instance, packet)

    def __call__(self, data: bytes):
        # Called when used unbound (without classes)
        return self._unbound_dispatch_children(data)


class OnRegExMatch(BaseRegExNode[T], Generic[T, R]):
    def __init__(self, pattern: bytes, flags: int = 0):
        BaseRegExNode.__init__(self)
        self.pattern = re.compile(pattern, flags)
        self.user_function: Callable[[T, re.Match[bytes]], R] | None = None

    def __call__(self, class_method: Callable[[T, re.Match[bytes]], R]):
        self.user_function = class_method
        update_wrapper(self, class_method)
        return self

    def _dispatch_call(self, instance: T, packet: bytes) -> bool:
        assert self.user_function is not None

        handled = False

        for match in self.pattern.finditer(packet):
            result = self.user_function(instance, match)

            if isinstance(result, bytes):
                child_handled = self._dispatch_children(instance, result)
                handled = child_handled or handled

                if not child_handled:
                    handled = True
            else:
                handled = True

        return handled

    def _unbound_dispatch_call(self, packet: bytes) -> bool:
        assert self.user_function is not None

        handled = False

        for match in self.pattern.finditer(packet):
            result = self.user_function(match)  # TODO

            if isinstance(result, bytes):
                child_handled = self._unbound_dispatch_children(result)
                handled = child_handled or handled

                if not child_handled:
                    handled = True
            else:
                handled = True

        return handled


# class Test:
#     rx_packet = RegExRootEntry()
#
#     @rx_packet.OnRegExMatch(b"\x02(.*?)\x03")
#     def got_valid_protocol(self, m: re.Match[bytes]):
#         return m.group(1)
#
#     @rx_packet.OnNoMatch
#     def nomatch_handler(self, data: bytes):
#         print("Received malformed packet:", data.decode())
#
#     @got_valid_protocol.OnRegExMatch(b"(PON|POF)")
#     def got_powerstate(self, m: re.Match[bytes]):
#         power = m.group(1) == b"PON"
#         print("New power:", power)
#
#     @got_valid_protocol.OnRegExMatch(b"PWR=(.*)")
#     def got_powerstate_eq(self, m: re.Match[bytes]):
#         print("New power=", m)
#         return m.group(1)
#
#     @got_powerstate_eq.OnRegExMatch(b"ON")
#     def got_powerstate_eq_on(self, m: re.Match[bytes]):
#         print("New power = ON")
#
#     @got_powerstate_eq.OnRegExMatch(b"OFF")
#     def got_powerstate_eq_off(self, m: re.Match[bytes]):
#         print("New power = OFF")
#
#     @got_valid_protocol.OnRegExMatch(b"ERR (.*)")
#     def got_error(self, m: re.Match[bytes]):
#         print("Error message received:", m.group(1).decode())
#
#     @got_valid_protocol.OnNoMatch
#     def got_unsupported_command(self, data: bytes):
#         print("Received unsupported command:", data.decode())
#
#
# t = Test()
# t.rx_packet(b"BLA data")
# t.rx_packet(b"\x02POF\x03")
# t.rx_packet(b"\x02PON\x03\x02POF\x03")
# t.rx_packet(b"\x02ERR exploded\x03")
# t.rx_packet(b"\x02Unknown data\x03")
# t.rx_packet(b"\x02PWR=ON\x03")
# t.rx_packet(b"\x02PWR=OFF\x03")
# t.rx_packet(b"\x02PWR=WARMING\x03")
# t.rx_packet(b"\x02ERR exploded\x03\x02ERR exploded again\x03")
#
# print(t, str(t.rx_packet), repr(t.rx_packet))
# print(t, str(t.nomatch_handler), repr(t.nomatch_handler))
# print(t, str(t.got_powerstate_eq_on), repr(t.got_powerstate_eq_on))
#


# class Test:
#     rx_packet = RegExRootEntry()
#
#     @rx_packet.OnRegExMatch(b"\x02(.*?)\x03")
#     def got_valid_protocol(self, m: re.Match[bytes]):
#         print("got_valid_protocol:", m.group(1))
#         return m.group(1)
#
#     @got_valid_protocol.OnRegExMatch(b"(PON|POF)")
#     def got_power_status(self, m: re.Match[bytes]):
#         print("power=", m.group(1))
#
#
# t = Test()
# t.rx_packet(b"BLA data")
# t.rx_packet(b"\x02POF\x03")


# receive_func: BaseRegExNode = RegExRootEntry()
#
# receive_func: BaseRegExNode = RegExUnboundEntry()
#
#
# @receive_func.OnRegExMatch(b"\x02(.*?)\x03")
# def got_valid_protocol(m: re.Match[bytes]):
#     print("got_valid_protocol:", m.group(1))
#     return m.group(1)
#
#
# @got_valid_protocol.OnRegExMatch(b"(PON|POF)")
# def got_power_status(m: re.Match[bytes]):
#     print("power=", m.group(1))
#
#
# @got_valid_protocol.OnNoMatch
# def got_unknown_cmd(data: bytes):
#     print("unknown:", data)
#
#
# receive_func(b"BLA data")
# receive_func(b"\x02POF\x03")
# receive_func(b"\x02BURN\x03")
