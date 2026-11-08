# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Interfaces for subclasses.

FieldsDevice as generic super class representing every device having these features at least:
- Having a name
- Having a power state field.
- Having some polling support by aging field values.

DeviceIO for managing connections to devices and basic packet processing for sending and receiving commands.
"""

from typing import Optional, Any, TypeVar, Generic, Callable
from itertools import chain
from time import monotonic
from logging import getLogger

from extools.fields import FieldsBase, BoundMatchReceiveHandlerForField
from extools.fields.basic import BoolField
from extools.packetizer import BasePacketizer
from extools.connections import DeviceConnection
from extools.registry import track

__all__ = "FieldsDevice", "DeviceIO"

DEBUG = False

P = TypeVar("P", bound=BasePacketizer)  # Any BasePacketizer subtype
DC = TypeVar("DC", bound="DeviceConnection")  # Any DeviceConnection subtype


logger = getLogger(__name__)


class FieldsDevice(FieldsBase):
    """
    Standard base class for devices or device drivers.
    Adds some functions on top of a plain FieldsBase.

    FieldsDevice (or a subclass of it) enables the ability of managing 'fields' for derived device subclasses.
    It introduces a name for debugging purposes, some very common basic fields and managed query operations.

    If query_send_func has been passed then the query mechanics is able to send query commands directly.
    """

    FIELD_VALUE_INVALID_AFTER = 60  # Max age of a field's value. If outdated it should be queried again.
    FIELD_QUERY_RESPONSE_TIMEOUT = 3  # Discard query after no response has been received after this period.

    power = BoolField()  # Most basic field for all devices

    __slots__ = "__name", "__queries", "__queries_startindex", "__query_task", "__query_send_func"

    def __init__(self, name: str, query_send_func: Optional[Callable[[bytes], None]] = None):
        FieldsBase.__init__(self)
        self.__name = name
        self.__query_send_func = query_send_func
        self.__queries = list(self.iter_receive_handlers_for_field_with_query())
        self.__queries_startindex = -1
        self.__query_task: Optional[tuple[BoundMatchReceiveHandlerForField, float]] = None

    @property
    def name(self) -> str:
        return self.__name

    def packet_to_fields(self, data: bytes):
        """
        Intercept FieldsBase.packet_to_fields to quickly satisfy an active query.
        """
        if not self.__query_task:
            # No current query. Call regular method.
            FieldsBase.packet_to_fields(self, data)
            return

        # There's an active query
        func, begin = self.__query_task
        if monotonic() > begin + self.FIELD_QUERY_RESPONSE_TIMEOUT:
            # Query timeout
            if DEBUG:
                print("FieldsDevice.packet_to_fields: Query response timeout.")
            self.__query_task = None
            # Proceed with regular method.
            FieldsBase.packet_to_fields(self, data)
            return

        if not func(data):
            # Successfully matched the query response. Do not continue.
            if DEBUG:
                print("FieldsDevice.packet_to_fields: Got query response.")
            self.__query_task = None
            return

        for bytes_receive_handler in self.__bytes_receive_handler:
            if bytes_receive_handler is func:
                # Do not ask the active query object again
                continue

            if not bytes_receive_handler(data):
                # Do not continue. Successfully handled.
                break

    def get_next_query_field(self, only_outdated=True) -> Optional[BoundMatchReceiveHandlerForField]:
        """
        Get next most outdated field that should be queried ASAP.

        Field.age = None (field value unknown) is considered as most outdated.
        only_outdated=True: Never returns still valid fields
        only_outdated=False: Returns most outdated field even if it's still valid.
        """
        if not self.__queries:
            return None

        # Rotate elements so the first one is not being preferred every round.
        self.__queries_startindex = (self.__queries_startindex + 1) % len(self.__queries)
        ordered = chain(
            self.__queries[self.__queries_startindex:],
            self.__queries[:self.__queries_startindex]
        )

        if only_outdated:
            # Skip valid items: Keep only None and age > FIELD_VALUE_INVALID_AFTER
            ordered = filter(
                lambda x: x.bound_field.age is None or x.bound_field.age > self.FIELD_VALUE_INVALID_AFTER,
                ordered
            )

        return max(
            ordered,
            default=None,
            key=lambda x: (
                x.bound_field.age is None,
                x.bound_field.age or -1
            )
        )

    def query_next(self):
        receiver = self.get_next_query_field(False)
        if receiver:
            receiver.bound_field.poll()

    def __repr__(self):
        return f"{type(self).__name__}({self.__name!r})"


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
        track(self)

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
