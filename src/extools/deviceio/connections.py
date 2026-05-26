# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
The available connection implementations including:
- TCPConnection
- SSHConnection
- UDPConnection
- SerialConnection
"""

from typing import Optional
from enum import StrEnum
from time import monotonic

from extronlib.interface import SerialInterface
from extronlib.device import ProcessorDevice, SPDevice, AdapterDevice

from extools import safe_call
from extools.deviceio import DeviceConnection, _StreamConnection, _IPConnection  # noqa


__all__ = ("TCPConnection", "SSHConnection", "UDPConnection", "SerialConnection", "SerialPortDevice")


DEBUG = False

SerialPortDevice = ProcessorDevice | SPDevice | AdapterDevice


class TCPConnection(_StreamConnection):
    def __init__(self,
                 host: str, port: int,
                 auto_connect=True,
                 connect_timeout: Optional[int | float] = None,
                 auto_reconnect: Optional[int | float | bool] = True,
                 encoding="utf-8"):
        _StreamConnection.__init__(self, host, port, "TCP", None, auto_connect, connect_timeout,
                                   auto_reconnect, encoding=encoding)


class SSHConnection(_StreamConnection):
    def __init__(self,
                 host: str, port: int,
                 credentials: tuple[str, str],
                 auto_connect=True,
                 connect_timeout: Optional[int | float] = None,
                 auto_reconnect: Optional[int | float | bool] = True,
                 encoding="utf-8"):
        _StreamConnection.__init__(self, host, port, "SSH", credentials, auto_connect, connect_timeout,
                                   auto_reconnect, encoding=encoding)


class UDPConnection(_IPConnection):
    def __init__(self, host: str, port: int, buffersize=4096, encoding="utf-8"):
        _IPConnection.__init__(self, host, port, "UDP", buffersize=buffersize, encoding=encoding)

    def localport(self) -> int:
        return self._connection.ServicePort


class SerialConnection(DeviceConnection):
    class PARITY(StrEnum):
        NONE = "None"
        ODD = "Odd"
        EVEN = "Even"

    class FLOWCONTROL(StrEnum):
        OFF = "Off"
        HW = "HW"
        SW = "SW"

    class MODE(StrEnum):
        RS232 = "RS232"
        RS422 = "RS422"
        RS485 = "RS485"

    __slots__ = "_repr_data", "_connection"

    def __init__(self, host: SerialPortDevice,
                 port: str,
                 baud=9600, data=8, parity=PARITY.NONE, stop=1, flowcontrol=FLOWCONTROL.OFF,
                 chardelay: float | int = 0, mode=MODE.RS232,
                 encoding="utf-8"):
        DeviceConnection.__init__(self, encoding)

        self._repr_data = f"{port},{baud},{data},{parity},{stop},{mode}"

        self._connection = SerialInterface(
            host, port, baud, data, parity.value, stop, flowcontrol.value, chardelay, mode.value
        )
        self._connection.ReceiveData = self.__serial_connection_rx

    def __serial_connection_rx(self, _connection: SerialInterface, data: bytes):
        if DEBUG:
            print(repr(self), "received:", data)
        self._last_rx = monotonic()
        self.connected.received_value(True)
        safe_call(self._on_receive, data)

    def send(self, data: bytes):
        if DEBUG:
            print(repr(self), "sending:", data)
        self._last_tx = monotonic()
        self._connection.Send(data)

    def __repr__(self):
        return f"{type(self).__name__}({self._repr_data})"
