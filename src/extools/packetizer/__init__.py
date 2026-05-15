# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Packetizer for preprocessing incoming communication streams from devices
"""

import re
from logging import getLogger
from threading import RLock
from typing import Generator, Callable, TypeVar, Optional, Generic

from extools import safe_call, re_pattern_repr


__all__ = ("BasePacketizer", "RawBytesPacketizer", "LineEndPacketizer", "RegExPacketizer",
           "RegExFirstGroupAsBytesPacketizer")

logger = getLogger(__name__)

T = TypeVar("T")
CBT = TypeVar("CBT")


class BasePacketizer(Generic[T, CBT]):
    """
    Base class for packetizers
    """
    def __init__(self, packet_callback: Optional[Callable[[CBT], None]] = None):
        self._packet_callback = packet_callback

    @property
    def packet_callback(self) -> Optional[Callable[[CBT], None]]:
        """Gets the current callback functions for processed packets."""
        return self._packet_callback

    @packet_callback.setter
    def packet_callback(self, new_callback: Callable[[CBT], None]):
        """Sets a new current callback functions for processed packets."""
        self._packet_callback = new_callback

    def feed_data(self, new_data: bytes):
        """
        has to be called for new raw data which has been received by a connection.
        If packet_callback is set this function will parse the packets and then run the callback function directly.
        """

    def get_packets(self) -> Generator[CBT, None, None]:
        """
        Yields and removes all packets from the buffer.
        Has to be used especially when no packet_callback has been defined.
        New data is being buffered.
        """

    def packet_post_transform(self, pre_packet: T) -> CBT:
        """
        Helper function for transforming data types in subclasses.
        """
        return pre_packet

    def __repr__(self):
        return f"{type(self).__name__}()"


class RawBytesPacketizer(BasePacketizer):
    """
    Simply collects the packets as received into a buffer or directly calls
    the packet_callback function if set.
    FIFO.
    """
    def __init__(self, packet_callback: Optional[Callable[[bytes], None]] = None):
        BasePacketizer.__init__(self, packet_callback)
        self._buffer: list[bytes] = []

    def feed_data(self, new_data: bytes):
        new_data = self.packet_post_transform(new_data)

        if self._packet_callback is None:
            self._buffer.append(new_data)
        else:
            safe_call(self._packet_callback, new_data)

    def get_packets(self) -> Generator[bytes, None, None]:
        while self._buffer:
            yield self._buffer.pop(0)


class LineEndPacketizer(BasePacketizer):
    """
    Collects all incoming data in a bytes buffer, splits and returns packets by a specific seperator.
    Should be used for line based parsing.
    """
    def __init__(self, line_ending: bytes, buffer_max_size=10240, include_line_ending=False,
                 packet_callback: Optional[Callable[[bytes], None]] = None):
        BasePacketizer.__init__(self, packet_callback)

        if not line_ending:
            raise ValueError("line_ending must be set to at least one char.")

        if buffer_max_size < 16:
            raise ValueError("buffer_max_size should be set to at least 16 or even more.")

        self._buffer_max_size = buffer_max_size
        self._line_ending = line_ending
        self._include_line_ending = include_line_ending
        self._buffer = bytearray()
        self._overflows = 0
        self._ignore_current_packet = False
        self._lock = RLock()

    def feed_data(self, new_data: bytes):
        with self._lock:
            b = self._buffer  # Reduce attribute access
            b.extend(new_data)
            if len(b) > self._buffer_max_size:
                del b[:-self._buffer_max_size]
                self._ignore_current_packet = True
                self._overflows += 1

            if self._packet_callback is None:
                return

            for p in self.get_packets():
                safe_call(self._packet_callback, p)

    def get_packets(self) -> Generator[bytes, None, None]:
        b = self._buffer
        le = self._line_ending
        le_size = len(le)
        le_include = self._include_line_ending
        read_extra = le_size if le_include else 0

        with self._lock:
            while True:
                pos = b.find(le)
                if pos == -1:
                    break  # Incomplete buffer

                if self._ignore_current_packet:
                    self._ignore_current_packet = False
                    del b[:pos + le_size]
                    continue

                # Extract line optionally with line ending
                line = b[:pos + read_extra]

                # Remove line including line ending
                del b[:pos + le_size]

                # Return line
                yield self.packet_post_transform(bytes(line))

    def __repr__(self):
        return f"{type(self).__name__}({self._line_ending!r})"


class RegExPacketizer(BasePacketizer[re.Match[bytes], CBT], Generic[CBT]):
    """
    Collects all incoming data in a buffer and returns matches by a specific regular expression.
    """
    def __init__(self, regex: bytes, flags=0, buffer_max_size=10240,
                 packet_callback: Optional[Callable[[CBT], None]] = None):
        BasePacketizer.__init__(self, packet_callback)

        if not regex:
            raise ValueError("regex must be set to at least one char.")

        self._re = re.compile(regex, flags)

        if buffer_max_size < 16:
            raise ValueError("buffer_max_size should be set to at least 16.")

        self._buffer_max_size = buffer_max_size
        self._buffer = bytearray()
        self._overflows = 0
        self._lock = RLock()

    def feed_data(self, new_data: bytes):
        with self._lock:
            b = self._buffer  # Reduce attribute access
            b.extend(new_data)

            if len(b) > self._buffer_max_size:
                logger.warning(f"Buffer overflow {len(b)} > {self._buffer_max_size} in {self!r}")
                del b[:-self._buffer_max_size]
                self._overflows += 1

            if self._packet_callback is None:
                return

            for bytes_match in self.get_packets():
                safe_call(self._packet_callback, bytes_match)

    def get_packets(self) -> Generator[CBT, None, None]:
        b = self._buffer

        # print("RegExPacketizer.get_packets[Match] by", self._re, "from", b)

        with self._lock:
            _m = None
            for _m in self._re.finditer(b):
                # print("get_packets:finditer", _m, _m.groups())
                # Return line
                yield self.packet_post_transform(_m)
            if _m:
                del b[:_m.end()]

    def __repr__(self):
        return f"{type(self).__name__}({re_pattern_repr(self._re)})"


class RegExFirstGroupAsBytesPacketizer(RegExPacketizer[bytes]):
    """Same as RegExPacketizer but instead returns the first group of the match (bytes) instead of the whole match."""
    def packet_post_transform(self, pre_packet: re.Match[bytes]) -> bytes:
        return pre_packet.group(1)

    def __repr__(self):
        return f"{type(self).__name__}({re_pattern_repr(self._re)})"


def test_raw_bytes_packettizer():
    def cb(packet: bytes):
        print(packet)

    bp = RawBytesPacketizer(cb)
    bp.feed_data(b"abc")
    bp.feed_data(b"def")

    bp = RawBytesPacketizer()
    bp.feed_data(b"123")
    bp.feed_data(b"456")
    for p in bp.get_packets():
        print(p)


def test_line_end_packettizer():
    def cb(packet: bytes):
        print(packet)

    bp = LineEndPacketizer(b"\r\n", include_line_ending=True, packet_callback=cb)
    bp.feed_data(b"abc\r\n123\r\n")
    bp.feed_data(b"def")
    bp.feed_data(b"\r\nghi")

    bp = LineEndPacketizer(b"\r\n", include_line_ending=True)
    bp.feed_data(b"abc\r\n123\r\n")
    bp.feed_data(b"def")
    bp.feed_data(b"\r\nghi")
    for p in bp.get_packets():
        print(p)


def test_regex_packettizer():
    def cbm(m: re.Match[bytes]):
        print(m.groups())

    bp = RegExPacketizer(b"\x02(.*?)\x03", packet_callback=cbm)
    bp.feed_data(b"abc\x02ABC\x03")
    bp.feed_data(b"\x02def\x03")
    bp.feed_data(b"\x02ghi\x03\x02jkl\x03")
    bp.feed_data(b"garbage")
    bp.feed_data(b"more garbage")

    bp = RegExPacketizer(b"\x02(.*?)\x03")
    bp.feed_data(b"abc\x02ABC\x03")
    bp.feed_data(b"\x02def\x03")
    bp.feed_data(b"\x02ghi\x03\x02jkl\x03")
    for p in bp.get_packets():
        print(p.groups())


def test_regex_first_group_packettizer():
    def cb(m: bytes):
        print(m)

    bp = RegExFirstGroupAsBytesPacketizer(b"\x02(.*?)\x03", packet_callback=cb)
    bp.feed_data(b"abc\x02ABC\x03")
    bp.feed_data(b"\x02def\x03")
    bp.feed_data(b"\x02ghi\x03\x02jkl\x03")
    bp.feed_data(b"garbage")
    bp.feed_data(b"more garbage")

    bp = RegExFirstGroupAsBytesPacketizer(b"\x02(.*?)\x03")
    bp.feed_data(b"abc\x02ABC\x03")
    bp.feed_data(b"\x02def\x03")
    bp.feed_data(b"\x02ghi\x03\x02jkl\x03")
    for p in bp.get_packets():
        print(p)
