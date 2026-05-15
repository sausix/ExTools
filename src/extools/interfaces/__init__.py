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
"""

from extools.fields import FieldsBase
from extools.fields.basic import BoolField


__all__ = ("FieldsDevice", )


DEBUG = False


class FieldsDevice(FieldsBase):
    """
    FieldsDevice (or a subclass of it) enables the ability of managing 'fields' for derived device subclasses.
    It introduces a name for debugging purposes and the common fields: connected and power.
    """

    connected = BoolField(access=BoolField.Access.ReadOnly)  # Status of being connected or not (or undefined: None)
    power = BoolField()  # Most basic field for all devices

    def __init__(self, name: str):
        self.__name = name
        FieldsBase.__init__(self)

    @property
    def name(self) -> str:
        return self.__name

    def __repr__(self):
        return f"{type(self).__name__}({self.__name!r})"
