# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
DeviceIO for managing connections to devices and basic packet processing for sending and receiving commands.
"""

from typing import Callable, Any, TypeVar, Generic
from logging import getLogger

from extools import safe_call
from extools.packetizer import BasePacketizer
from extools.connections import DeviceConnection


__all__ = "DeviceIO",

DEBUG = False

P = TypeVar("P", bound=BasePacketizer)  # Any BasePacketizer subtype
DC = TypeVar("DC", bound="DeviceConnection")  # Any DeviceConnection subtype

logger = getLogger(__name__)


class DeviceIO(Generic[DC, P]):
    """
    DeviceIO enables following features for derived device subclasses:

    - Takes care of an "established" DeviceConnection instance.
    - Wires the connection to a packetizer instance.
    - The packetizer calls a handler on each packetized bytes as payload.
    - A connection property allowing control of the connection.
    """

    # Unfortunately doesn't work on Python. Classes can't inherit from two superclasses
    # having their own __slots__ defined.
    # So we ignore slots in this class.
    # Member access is less frequent here anyway.
    # When slots enabled here we get a:
    #    TypeError: multiple bases have instance lay-out conflict
    #
    # __slots__ = "__connection", "__packetizer"

    def __init__(self,
                 connection: DC,
                 packetizer: P,
                 packetized_chunk_handler: Callable[[Any], None]
                 ):
        self.__connection: DC = connection
        self.__connection.Receive = packetizer.feed_data
        self.__connection.OnRXTimeout = self.on_rx_timeout
        self.__connection.OnTXTimeout = self.on_tx_timeout
        self.__packetizer: P = packetizer
        self.__packetizer.packet_callback = packetized_chunk_handler
        self.rx_timeout = self.__connection.rx_timeout
        self.tx_timeout = self.__connection.tx_timeout
        self.connected = self.__connection.connected

    @property
    def packetizer(self) -> P:
        return self.__packetizer

    @property
    def connection(self) -> DC:
        return self.__connection

    def send(self, data: bytes):
        self.__connection.send(data)

    def send_text(self, text: str):
        self.__connection.send_text(text)

    def on_rx_timeout(self):
        pass

    def on_tx_timeout(self):
        pass

    def __repr__(self):
        return f"{type(self).__name__}(@{self.__connection})"
