# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Managing connections to devices.

The available connection implementations including:
- TCPConnection
- SSHConnection
- UDPConnection
- SerialConnection
"""

import socket
from typing import Optional, Callable
from time import monotonic
from logging import getLogger
from enum import StrEnum

from extools import safe_call
from extools.fields import FieldsBase
from extools.fields.basic import BoolField
from extools.packetizer import BasePacketizer
from extools.registry import notify

from extronlib.interface import EthernetClientInterface, SerialInterface
from extronlib.system import Timer, Wait
from extronlib.device import ProcessorDevice, SPDevice, AdapterDevice


__all__ = ("DeviceConnection", "TCPConnection", "SSHConnection", "UDPConnection", "SerialConnection",
           "SerialPortDevice", "VirtualDeviceConnection")

DEBUG = False
DEBUG_DATA = False

logger = getLogger(__name__)

SerialPortDevice = ProcessorDevice | SPDevice | AdapterDevice


class DeviceConnection(FieldsBase):
    """
    Base class for all kinds of device connections.

    - Byte interfaces for sending and receiving data.
    - send_text: Helper function which encodes strings by the given encoding into bytes.
    - self._on_receive: Current entry method for the backend on received data.
    - self.Receive: Property to get or set an event handler function.
    - self.on_receive: Default event handler method which gets called if self.Receive hasn't been changed.
    - last_rx, last_tx tracking
    - Field "connected" for status
    """

    __slots__ = ("_encoding", "_on_receive", "_last_rx", "_last_tx", "_wait_rx_timeout", "_wait_tx_timeout",
                 "_rx_timeout", "_tx_timeout", "_rx_timeout_handler", "_tx_timeout_handler", "_on_error")

    # Status of being connected or not (or undefined: None)
    connected = BoolField(default=False, access=BoolField.Access.ReadOnly)
    rx_timeout = BoolField(default=False, access=BoolField.Access.ReadOnly)
    tx_timeout = BoolField(default=False, access=BoolField.Access.ReadOnly)

    def __init__(self,
                 encoding: Optional[str] = "utf-8",
                 rx_timout: Optional[float] = None,
                 tx_timout: Optional[float] = None
                 ):
        """
        Customize subclasses' __init__ and add specific arguments like "host", "port", ...

        Parameters
        ----------
        encoding: Fixed encoding used for string based connections. Defaults to utf-8.
        """
        self._encoding = encoding
        self._on_receive: Callable[[bytes], None] = self.on_receive
        self._last_rx: Optional[float] = None
        self._last_tx: Optional[float] = None

        self._rx_timeout = rx_timout
        self._tx_timeout = tx_timout

        self._wait_rx_timeout: Optional[Wait] = None
        self._wait_tx_timeout: Optional[Wait] = None

        self._rx_timeout_handler: Callable[[], None] = self.on_rx_timeout
        self._tx_timeout_handler: Callable[[], None] = self.on_tx_timeout

        if rx_timout:
            self._wait_rx_timeout = Wait(rx_timout, self.__on_rx_timeout)
        if tx_timout:
            self._wait_tx_timeout = Wait(tx_timout, self.__on_tx_timeout)

        if type(self) is DeviceConnection:
            raise NotImplementedError("This base class is not meant for direct instantiation.")
        FieldsBase.__init__(self)

    def __on_rx_timeout(self):
        self.rx_timeout.received_value(True)
        safe_call(self._rx_timeout_handler)

    def __on_tx_timeout(self):
        self.tx_timeout.received_value(True)
        safe_call(self._tx_timeout_handler)

    def on_rx_timeout(self):
        """Default handler for rx_timeout for overriding."""

    def on_tx_timeout(self):
        """Default handler for tx_timeout for overriding."""

    @property
    def OnRXTimeout(self) -> Callable[[], None]:  # noqa: Function name should be lowercase
        return self._rx_timeout_handler

    @property
    def OnTXTimeout(self) -> Callable[[], None]:  # noqa: Function name should be lowercase
        return self._tx_timeout_handler

    @OnRXTimeout.setter
    def OnRXTimeout(self, new_handler: Callable[[], None]):  # noqa: Function name should be lowercase
        self._rx_timeout_handler = new_handler

    @OnTXTimeout.setter
    def OnTXTimeout(self, new_handler: Callable[[], None]):  # noqa: Function name should be lowercase
        self._tx_timeout_handler = new_handler

    @property
    def last_rx(self) -> Optional[float]:
        return self._last_rx

    @property
    def last_tx(self) -> Optional[float]:
        return self._last_tx

    @property
    def encoding(self) -> Optional[str]:
        """Returns the chosen encoding during init."""
        return self._encoding

    @property
    def Receive(self) -> Callable[[bytes], None]:  # noqa: Function name should be lowercase
        """
        Represents the callback method
        """
        return self._on_receive

    @Receive.setter
    def Receive(self, new_handler: Callable[[bytes], None]):  # noqa: Function name should be lowercase
        self._on_receive = new_handler

    def on_receive(self, new_data: bytes):
        """Default callback function for overloading, called when connection has received data."""
        if DEBUG_DATA:
            print("Received:", self, new_data)

    def send(self, data: bytes):
        """Abstract send function which needs to be overridden by a subclass."""
        raise NotImplementedError("send has not been implemented in a subclass.")

    def send_text(self, data: str):
        """Helper function to send strings directly. They get encoded to bytes."""
        if self._encoding is None:
            raise TypeError("No encoding has been defined so only bytes based communication is available.")
        self.send(data.encode(self._encoding))

    def _got_rx(self, new_data: bytes):
        if DEBUG and DEBUG_DATA:
            print(repr(self), "received:", new_data)
        self._last_rx = monotonic()
        if self._wait_rx_timeout:
            self._wait_rx_timeout.Restart()
        self.rx_timeout.received_value(False)
        safe_call(self._on_receive, new_data)

    def _got_tx(self, data):
        if DEBUG and DEBUG_DATA:
            print(repr(self), "sending:", data)
        self._last_tx = monotonic()
        if self._wait_tx_timeout:
            self._wait_tx_timeout.Restart()
        self.tx_timeout.received_value(False)

    def __repr__(self):
        return f"{type(self).__name__}()"


class VirtualDeviceConnection(DeviceConnection):
    """
    Base class for virtual devices which can be used for demos and testing.
    """

    def __init__(self, name: str, packetizer: BasePacketizer,
                 encoding: Optional[str] = "utf-8",
                 rx_timout: Optional[float] = None,
                 tx_timout: Optional[float] = None):
        self._name = name
        self._packetizer = packetizer
        packetizer.packet_callback = self._received_packet
        DeviceConnection.__init__(self, encoding, rx_timout, tx_timout)

    def send(self, data: bytes):
        """Entry method to send bytes to a virtual device."""
        self._got_tx(data)
        self._packetizer.feed_data(data)

    def _received_packet(self, packet: bytes):
        """Packetized data to be processed by a virtual device."""
        if DEBUG and DEBUG_DATA:
            print(repr(self), "received packet:", packet)

    def _emit_bytes(self, new_data: bytes):
        self._got_rx(new_data)

    def __repr__(self):
        return f"{type(self).__name__}({self._name})"


class _IPConnection(DeviceConnection):
    """
    Intermediate helper class for subclasses basically relying on extronlib.interface.EthernetClientInterface
    """
    __slots__ = "_host", "_port", "_protocol", "_connection"

    def __init__(self, host: str, port: int, protocol: str,
                 credentials: Optional[tuple[str, str]] = None,
                 buffersize: int = 4096,
                 encoding="utf-8"):
        DeviceConnection.__init__(self, encoding)
        self._host = host
        self._port = port
        self._protocol = protocol
        self._connection = EthernetClientInterface(host, port, protocol, Credentials=credentials, bufferSize=buffersize)
        self._connection.ReceiveData = self.__ethernet_connection_received

        # Error events not fully implemented by Extron
        # self._connection.Error = self.__ethernet_connection_error  # noqa: Unresolved attribute reference Error for class EthernetClientInterface

    def __ethernet_connection_received(self, _connection: EthernetClientInterface, new_data: bytes):
        self._got_rx(new_data)

    def send(self, data: bytes):
        self._got_tx(data)
        self._connection.Send(data)

    @property
    def socket(self) -> Optional[socket.socket]:
        if hasattr(self._connection, "_client"):
            return self._connection._client  # noqa
        return None

    def __repr__(self):
        return f"{type(self).__name__}({self._protocol}://{self._host}:{self._port})"


class _StreamConnection(_IPConnection):
    DEFAULT_AUTO_RECONNECT = 3

    __slots__ = ("_handler_connected", "_handler_disconnected", "__reconnect_timer", "_auto_reconnect",
                 "_connect_timeout", "_connect_wanted", "_keepalive", "_connecting")

    def __init__(self,
                 host: str, port: int, protocol: str,
                 credentials: Optional[tuple[str, str]] = None,
                 auto_connect=True,
                 connect_timeout: Optional[int | float] = 5,
                 auto_reconnect: Optional[int | float | bool] = True,
                 socket_keepalive=True,
                 encoding="utf-8"):
        _IPConnection.__init__(self, host, port, protocol, credentials, encoding=encoding)
        self._keepalive = socket_keepalive
        self._connection.Connected = self.__ethernet_connection_connected
        self._connection.Disconnected = self.__ethernet_connection_disconnected

        self._handler_connected: Callable[[], None] = self.on_connected
        self._handler_disconnected: Callable[[], None] = self.on_disconnected
        self._connecting = False

        # Prepare timer for auto reconnect feature.
        if auto_reconnect in {None, False, 0}:
            # No auto reconnect on connection failures wanted. Why?
            self.__reconnect_timer: Optional[Timer] = None
        else:
            if auto_reconnect is True:
                auto_reconnect = self.DEFAULT_AUTO_RECONNECT

            if auto_reconnect < 1:
                raise ValueError("auto_reconnect delay should at least be 1 second.")

            t = Timer(auto_reconnect, self.__timer_handler)
            # Extron, please give us a non autostarting Timer:
            #   super().__init__(Interval, Function, auto_start=True)
            t.Stop()

            self.__reconnect_timer: Timer = t
        self._auto_reconnect = auto_reconnect

        self._connect_timeout = connect_timeout
        self._connect_wanted = False

        if auto_connect:
            self.connect()

    def __timer_handler(self, _timer: Timer, _count: int):
        if self._connect_wanted and not self.is_connected:
            if DEBUG:
                print(repr(self), "Missing connection detected. Reconnect...")
            self.connect()

    def __ethernet_connection_connected(self, _connection: EthernetClientInterface, _state: str):
        if DEBUG:
            print(repr(self), "Backend has connected.")

        if self._keepalive:
            self._socket_keepalive()

        self.connected.received_value(True)
        safe_call(self._handler_connected)

    def __ethernet_connection_disconnected(self, _connection: EthernetClientInterface, _state: str):
        if DEBUG:
            print(repr(self), "Backend has disconnected.")
        self.connected.received_value(False)
        safe_call(self._handler_disconnected)

        if isinstance(self.__reconnect_timer, Timer):
            # We want automatic reconnect. Restart the timer to a full cycle.
            self.__reconnect_timer.Restart()

    def _socket_keepalive(self):
        if DEBUG:
            print(repr(self), "# Enabling socket keepalive")
        s = self.socket
        if s is None:
            print(repr(self), "# Socket not found!")
            return
        s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 10)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 5)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 3)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_USER_TIMEOUT, 20000)
        if DEBUG:
            print(repr(self), "Socket modified for keep alive. Options:",
                  s.getsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE),
                  s.getsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE),
                  s.getsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL),
                  s.getsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT),
                  s.getsockopt(socket.IPPROTO_TCP, socket.TCP_USER_TIMEOUT))

    def connect(self, timeout: Optional[float] = None) -> str:
        if DEBUG:
            print(repr(self), "connect requested.")

        # Explicit connect requested
        self._connect_wanted = True

        if self.is_connected:
            return "ConnectedAlready"

        if isinstance(self.__reconnect_timer, Timer):
            # We want automatic reconnect in case of a disconnect. Restart the timer because it still may be stopped.
            self.__reconnect_timer.Restart()

        if timeout is None:
            timeout = self._connect_timeout
        self._connecting = True
        notify()
        try:
            status = self._connection.Connect(timeout)
        finally:
            self._connecting = False
            notify()

        return status

    def reconnect(self) -> str:
        if DEBUG:
            print(repr(self), "reconnect requested.")

        # Explicit reconnect requested
        self.disconnect()
        return self.connect()

    def disconnect(self):
        if DEBUG:
            print(repr(self), "disconnect requested.")

        # Explicit disconnect requested
        self._connect_wanted = False

        if isinstance(self.__reconnect_timer, Timer):
            # We don't need the timer on an explicit disconnect request.
            self.__reconnect_timer.Stop()

        self._connection.Disconnect()
        # self._last_rx = None
        # self._last_tx = None

    @property
    def is_connected(self) -> bool:
        return self._connection._connected  # noqa

    @property
    def Connected(self) -> Callable[[], None]:  # noqa: Function name should be lowercase
        return self._handler_connected

    @Connected.setter
    def Connected(self, new_handler: Callable[[], None]):  # noqa: Function name should be lowercase
        self._handler_connected = new_handler

    @property
    def Disconnected(self) -> Callable[[], None]:  # noqa: Function name should be lowercase
        return self._handler_disconnected

    @Disconnected.setter
    def Disconnected(self, new_handler: Callable[[], None]):  # noqa: Function name should be lowercase
        self._handler_disconnected = new_handler

    def on_connected(self):
        """Default callback function for overloading, called when connection has been opened."""
        if DEBUG:
            print("Connected:", self)

    def on_disconnected(self):
        """Default callback function for overloading, called when connection has been closed."""
        if DEBUG:
            print("Disconnected:", self)


class TCPConnection(_StreamConnection):
    def __init__(self,
                 host: str, port: int,
                 auto_connect=True,
                 connect_timeout: Optional[int | float] = 5,
                 auto_reconnect: Optional[int | float | bool] = True,
                 socket_keepalive: bool = True,
                 encoding="utf-8"):
        _StreamConnection.__init__(self, host, port, "TCP", None, auto_connect, connect_timeout,
                                   auto_reconnect, socket_keepalive, encoding=encoding)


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
        self._got_rx(data)

    def send(self, data: bytes):
        self._got_tx(data)
        self._connection.Send(data)

    def __repr__(self):
        return f"{type(self).__name__}({self._repr_data})"
