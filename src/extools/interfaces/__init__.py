# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
FieldsDevice as generic super class representing every device having these features at least:
- Having a name
- Having a power state field.
- Having some polling support by aging field values.
"""

from typing import Optional, Callable
from itertools import chain
from time import monotonic

from extools.fields import FieldsBase, BoundMatchReceiveHandlerForField
from extools.fields.basic import BoolField

__all__ = "FieldsDevice",

DEBUG = False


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
