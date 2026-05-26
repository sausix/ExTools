# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
DeviceIO for managing connections to devices and basic packet processing for sending and receiving commands.
"""

from typing import Optional, Callable, Any, TypeVar, Generic
from logging import getLogger
from time import monotonic

from extronlib.interface import EthernetClientInterface
from extronlib.system import Timer

from extools.fields import FieldsBase
from extools.fields.basic import BoolField
from extools.packetizer import BasePacketizer
from extools import safe_call

__all__ = ("DeviceConnection", "DeviceIO")

DEBUG = False

P = TypeVar("P", bound=BasePacketizer)  # Any BasePacketizer subtype
DC = TypeVar("DC", bound="DeviceConnection")  # Any DeviceConnection subtype

logger = getLogger(__name__)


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
    __slots__ = "_encoding", "_on_receive", "_last_rx", "_last_tx"

    # Status of being connected or not (or undefined: None)
    connected = BoolField(default=None, access=BoolField.Access.ReadOnly)

    def __init__(self, encoding="utf-8"):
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

        if type(self) is DeviceConnection:
            raise NotImplementedError("This base class is not meant for direct instantiation.")
        FieldsBase.__init__(self)

    @property
    def last_rx(self) -> Optional[float]:
        return self._last_rx

    @property
    def last_tx(self) -> Optional[float]:
        return self._last_tx

    @property
    def encoding(self) -> str:
        """Returns the chosen encoding during init."""
        return self._encoding

    @property
    def Receive(self) -> Callable[[bytes], None]:
        """
        Represents the callback method
        """
        return self._on_receive

    @Receive.setter
    def Receive(self, new_handler: Callable[[bytes], None]):
        self._on_receive = new_handler

    def on_receive(self, new_data: bytes):
        pass

    def send(self, data: bytes):
        pass

    def send_text(self, data: str):
        """Helper function to send strings directly. They get encoded to bytes."""
        self.send(data.encode(self._encoding))

    def __repr__(self):
        return f"{type(self).__name__}()"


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
        self._connection.Error = self.__ethernet_connection_error

    def __ethernet_connection_received(self, _connection: EthernetClientInterface, new_data: bytes):
        if DEBUG:
            print(repr(self), "received:", new_data)
        self._last_rx = monotonic()
        self.connected.received_value(True)
        safe_call(self._on_receive, new_data)

    def __ethernet_connection_error(self, *args):
        if DEBUG:
            print(repr(self), "errored:", args)
        logger.error(repr(args))

    def send(self, data: bytes):
        if DEBUG:
            print(repr(self), "sending:", data)
        self._connection.Send(data)
        self._last_tx = monotonic()

    def __repr__(self):
        return f"{type(self).__name__}({self._protocol}://{self._host}:{self._port})"


class _StreamConnection(_IPConnection):
    DEFAULT_AUTO_RECONNECT = 5

    __slots__ = ("_handler_connected", "_handler_disconnected", "__reconnect_timer", "_auto_reconnect",
                 "_connect_timeout", "_connect_wanted")

    def __init__(self,
                 host: str, port: int, protocol: str,
                 credentials: Optional[tuple[str, str]] = None,
                 auto_connect=True,
                 connect_timeout: Optional[int | float] = None,
                 auto_reconnect: Optional[int | float | bool] = True,
                 encoding="utf-8"):
        _IPConnection.__init__(self, host, port, protocol, credentials, encoding=encoding)
        self._connection.Connected = self.__ethernet_connection_connected
        self._connection.Disconnected = self.__ethernet_connection_disconnected

        self._handler_connected: Callable[[], None] = self.on_connected
        self._handler_disconnected: Callable[[], None] = self.on_disconnected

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
        self._last_rx = None
        self._last_tx = None
        self.connected.received_value(True)
        safe_call(self._handler_connected)

    def __ethernet_connection_disconnected(self, _connection: EthernetClientInterface, _state: str):
        if DEBUG:
            print(repr(self), "Backend has disconnected.")
        self.connected.received_value(False)
        safe_call(self._handler_disconnected)
        self._last_rx = None
        self._last_tx = None
        if isinstance(self.__reconnect_timer, Timer):
            # We want automatic reconnect. Restart the timer to a full cycle.
            self.__reconnect_timer.Restart()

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
        return self._connection.Connect(timeout)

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
        self._last_rx = None
        self._last_tx = None

    @property
    def is_connected(self) -> bool:
        return self._connection._connected  # noqa

    @property
    def Connected(self) -> Callable[[], None]:
        return self._handler_connected

    @Connected.setter
    def Connected(self, new_handler: Callable[[], None]):
        self._handler_connected = new_handler

    @property
    def Disconnected(self) -> Callable[[], None]:
        return self._handler_disconnected

    @Disconnected.setter
    def Disconnected(self, new_handler: Callable[[], None]):
        self._handler_disconnected = new_handler

    def on_connected(self):
        """Default callback function for overloading, called when connection has been opened."""

    def on_disconnected(self):
        """Default callback function for overloading, called when connection has been closed."""


class DeviceIO(Generic[DC, P]):
    """
    DeviceIO enables following features for derived device subclasses:

    - Takes care of an "established" DeviceConnection instance.
    - Wires the connection to a packetizer instance.
    - The packetizer calls a handler on each packetized bytes as payload.
    - A connection property allowing control of the connection.
    """
    __slots__ = "__connection", "__packetizer"

    def __init__(self,
                 connection: DC,
                 packetizer: P,
                 packetized_chunk_handler: Callable[[Any], None]
                 ):
        self.__connection: DC = connection
        self.__packetizer: P = packetizer
        self.__packetizer.packet_callback = packetized_chunk_handler
        self.__connection.Receive = packetizer.feed_data

    @property
    def packetizer(self) -> P:
        return self.__packetizer

    @property
    def connection(self) -> DC:
        return self.__connection

    def __repr__(self):
        return f"{type(self).__name__}(@{self.__connection})"
