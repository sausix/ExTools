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

from typing import Optional
from itertools import chain

from extools.fields import FieldsBase, BoundDataReceiveHandlerForField
from extools.fields.basic import BoolField


__all__ = "FieldsDevice",


DEBUG = False


class FieldsDevice(FieldsBase):
    """
    FieldsDevice (or a subclass of it) enables the ability of managing 'fields' for derived device subclasses.
    It introduces a name for debugging purposes and some common fields.
    get_next_query_field fetches the next most outdated field which has been decorated with a query.
    """
    FIELD_VALUE_INVALID_AFTER = 60  # Max age of a field's value. If outdated it should be queried again.

    power = BoolField()  # Most basic field for all devices

    def __init__(self, name: str):
        FieldsBase.__init__(self)
        self.__name = name
        self.__queries = list(self.iter_receive_handlers_for_field_with_query())
        self.__queries_startindex = -1

    @property
    def name(self) -> str:
        return self.__name

    def get_next_query_field(self, only_outdated=True) -> Optional[BoundDataReceiveHandlerForField]:
        """
        Get next most outdated field that should be queried ASAP.

        age = None (field value unknown) is considered as most outdated.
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

    def __repr__(self):
        return f"{type(self).__name__}({self.__name!r})"
