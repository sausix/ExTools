# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Some common packetizer implementations.
"""

from typing import Optional, Callable

from extools.packetizer import RegExFirstGroupAsBytesPacketizer, LineEndPacketizer


class STXETX(RegExFirstGroupAsBytesPacketizer):
    def __init__(self,
                 buffer_max_size=10240,
                 packet_bytes_callback: Optional[Callable[[bytes], None]] = None):
        RegExFirstGroupAsBytesPacketizer.__init__(self, b"\x02(.*?)\x03",
                                                  buffer_max_size=buffer_max_size,
                                                  packet_callback=packet_bytes_callback)

    def __repr__(self):
        return f"{type(self).__name__}()"


class CRLF(LineEndPacketizer):
    def __init__(self, buffer_max_size=10240, include_line_ending=False,
                 packet_callback: Optional[Callable[[bytes], None]] = None):
        LineEndPacketizer.__init__(self,
                                   b"\r\n",
                                   buffer_max_size=buffer_max_size,
                                   include_line_ending=include_line_ending,
                                   packet_callback=packet_callback
                                   )


def test_stx_etx_packettizer():
    def cb(m: bytes):
        print(m)

    bp = STXETX(packet_bytes_callback=cb)
    bp.feed_data(b"abc\x02ABC\x03")
    bp.feed_data(b"\x02def\x03")
    bp.feed_data(b"\x02ghi\x03\x02jkl\x03")
    bp.feed_data(b"garbage")
    bp.feed_data(b"more garbage")

    bp = STXETX()
    bp.feed_data(b"abc\x02ABC\x03")
    bp.feed_data(b"\x02def\x03")
    bp.feed_data(b"\x02ghi\x03\x02jkl\x03")
    for p in bp.get_packets():
        print(p)
