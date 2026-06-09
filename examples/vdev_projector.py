# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
A virtual projector for testing and demo purposes.
Identifies as DeviceConnection. So just treat it as a connection for a driver.
"""

from re import compile
from typing import Optional

import extools
from extools.connections import VirtualDeviceConnection
from extools.packetizer.basic import CRLF

__all__ = "VirtualProjector",

DEBUG = True


class VirtualProjector(VirtualDeviceConnection):
    """
    A virtual projector on a virtual connection with a small and easy command set.
    """
    RE_POWER = compile(b"POWER:(ON|OFF)")
    RE_INPUT = compile(b"INPUT:(HDMI1|HDMI2|HDBT)")
    RE_QUERY_LAMPHOURS = compile(br"LAMPHOURS\?")
    RE_QUERY_POWER = compile(br"POWER\?")
    RE_QUERY_INPUT = compile(br"INPUT\?")

    def __init__(self,
                 name: str,
                 autosend_updates=True,
                 rx_timout: Optional[float] = None,
                 tx_timout: Optional[float] = None
                 ):
        VirtualDeviceConnection.__init__(self, name, CRLF(), rx_timout=rx_timout, tx_timout=tx_timout)
        self._power = False
        self._input = "HDMI1"
        self._lamphours = 10
        self._autosend_updates = autosend_updates

    def _received_packet(self, packet: bytes):
        if DEBUG:
            print(repr(self), "received packet:", packet)

        if m := self.RE_POWER.match(packet):
            self.remote_set_power(m.group(1) == b"ON")
            return

        if m := self.RE_INPUT.match(packet):
            self.remote_set_input(m.group(1).decode())
            return

        if self.RE_QUERY_LAMPHOURS.match(packet):
            self._emit_bytes(b"LAMPHOURS=" + str(self._lamphours).encode() + b"\r\n")
            return

        if self.RE_QUERY_POWER.match(packet):
            if self._power:
                self._emit_bytes(b"POWER=ON\r\n")
            else:
                self._emit_bytes(b"POWER=OFF\r\n")
            return

        if self.RE_QUERY_INPUT.match(packet):
            self._emit_bytes(b"INPUT=" + self._input.encode() + b"\r\n")
            return

    def remote_set_power(self, new_power_state: bool):
        self._power = new_power_state
        if not self._autosend_updates:
            return

        if new_power_state:
            self._emit_bytes(b"POWER=ON\r\n")
        else:
            self._emit_bytes(b"POWER=OFF\r\n")

    def remote_set_input(self, new_input: str):
        self._input = new_input
        if not self._autosend_updates:
            return

        self._emit_bytes(b"INPUT=" + new_input.encode() + b"\r\n")

    def remote_next_lamphour(self, silent=False):
        self._lamphours += 1
        if not self._autosend_updates:
            return
        if not silent:
            self._emit_bytes(b"LAMPHOURS=" + str(self._lamphours).encode() + b"\r\n")
