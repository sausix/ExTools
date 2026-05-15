# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Generic Panasonic driver
(Untested)
"""

import re
from typing import Any

from extools.deviceio import DeviceIO
from extools.deviceio.connections import TCPConnection
from extools.packetizer.basic import STXETX
from extools.events import TimedIteratedCallback

from extools.interfaces.projector import Projector, KeyPressCommands


__VERSION__ = "0.0.1"


# Mapping generic key commands to Panasonic key commands
KEY_COMMANDS = {
    KeyPressCommands.Key_0: b"ONK:0",
    KeyPressCommands.Key_1: b"ONK:1",
    KeyPressCommands.Key_2: b"ONK:2",
    KeyPressCommands.Key_3: b"ONK:3",
    KeyPressCommands.Key_4: b"ONK:4",
    KeyPressCommands.Key_5: b"ONK:5",
    KeyPressCommands.Key_6: b"ONK:6",
    KeyPressCommands.Key_7: b"ONK:7",
    KeyPressCommands.Key_8: b"ONK:8",
    KeyPressCommands.Key_9: b"ONK:9",

    KeyPressCommands.Menu: b"OMN",
    KeyPressCommands.Back: b"OBK",
    KeyPressCommands.Ok: b"OEN",
    KeyPressCommands.Up: b"OCU",
    KeyPressCommands.Down: b"OCD",
    KeyPressCommands.Left: b"OCL",
    KeyPressCommands.Right: b"OCR",

    KeyPressCommands.DefaultKey: b"OST",
    KeyPressCommands.ShutterKey: b"OSH",
    KeyPressCommands.FunctionKey: b"FC1",
    KeyPressCommands.AspectKey: b"VS1",
    KeyPressCommands.EcoKey: b"OEC",

    KeyPressCommands.LensFocusKey: b"OLF",
    KeyPressCommands.LensShiftKey: b"OLH",
    KeyPressCommands.LensZoomKey: b"OLZ",
}


class PanasonicProjector(Projector, DeviceIO):
    QUERY_COMMANDS = [b"QPW", b"QIN", b"QFZ", b"QSH"]

    @classmethod
    def via_tcp(cls, name: str, host: str, port=1024, p_id=0) -> "PanasonicProjector":
        connection = TCPConnection(host, port, auto_reconnect=5, auto_connect=False, encoding="utf-8")
        instance = cls(name, connection, p_id)
        connection.Connected = instance.on_connected  # TODO: Fields
        connection.Disconnected = instance.on_disconnected
        connection.connect()
        return instance

    def __init__(self, name: str, connection: TCPConnection, p_id=0):
        self._connection: TCPConnection = connection
        self._p_id: bytes = b"ADZZ" if p_id == 0 else f"AD{p_id:02}".encode()

        Projector.__init__(self, name)
        DeviceIO.__init__(self, connection, STXETX(), self.received_packet_for_fields)

        self._polltimer = TimedIteratedCallback(self.QUERY_COMMANDS, True, 10, False, self._poll_request)
        self._poll_func = ""

    def _poll_request(self, cmd: bytes):
        self._poll_func = cmd
        self.send(cmd)

    def on_connected(self):
        print("Prj connected:", self)
        self._polltimer.start()

    def on_disconnected(self):
        print("Prj disconnected:", self)
        self._polltimer.stop()

    @Projector.receive(re.compile(b"(.*)"), continue_matching=True)
    def print_cmd(self, m: re.Match[bytes]) -> str:
        return m.group(1).decode()

    # Power
    @Projector.power.receive(re.compile(b"^(POF|PON)"))
    def power_from_device(self, m: re.Match[bytes]) -> bool:
        return m.group(1) == b"PON"

    @Projector.power.send
    def power_to_device(self, data: bool) -> bytes:
        return b"PON" if data else b"POF"

    # Input
    @Projector.input.receive(re.compile(b"^(RG?|VID|SVD|DVI|HD?|SD?|DL?)"))
    def input_from_device(self, m: re.Match[bytes]) -> str:
        return m.group(1).decode()

    @Projector.input.send
    def input_to_device(self, data: str) -> bytes:
        return b"IIS:" + data.encode()

    # Shutter
    @Projector.videomute.send
    def shutter_to_device(self, data: bool) -> bytes:
        return b"OSH:1" if data else b"OSH:0"

    # Freeze
    @Projector.freeze.send
    def freeze_to_device(self, data: bool) -> bytes:
        return b"OFZ:1" if data else b"OFZ:0"

    # Commands
    @Projector.key_press_emulation.send
    def key_press_send(self, key_code: KeyPressCommands) -> bytes:
        key_cmd = KEY_COMMANDS.get(key_code)
        if isinstance(key_cmd, bytes):
            return key_cmd
        return b""

    # Various responses
    @Projector.receive(re.compile(b"(000|001|0|1)"))
    def query_responses_from_device(self, m: re.Match[bytes]):
        # Some responses are naked without a hint.
        state = None

        if self._poll_func == b"QPW":
            state = m.group(1) == b"001"
            self.power.received_value(True, state)

        if self._poll_func == b"QFZ":
            state = m.group(1) == b"1"
            self.freeze.received_value(True, state)

        if self._poll_func == b"QSH":
            state = m.group(1) == b"1"
            self.videomute.received_value(True, state)

        print("Queried", self._poll_func, state)
        self._poll_func = ""

    def processed_by_fields(self, data: Any):
        # Package into a command
        print("#TX CMD:", data)
        data = b"\x02" + self._p_id + b";" + data + b"\x03"
        self.send(data)  # or directly self.connection.send(data)

    def send(self, data: bytes):
        print("#TX", self, data)
        self.connection.send(data)


def test_device():
    p = PanasonicProjector.via_tcp("Main Projector", "hostname")
    p.power.value = True
    print(p.lamp_hours.value)
