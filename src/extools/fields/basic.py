# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Standard Field implementations for holding a specific type of data in a field.
"""

from typing import Any, Optional, Generic, TypeVar

from extools import _Sentinel
from extools.fields import Field, BoundField, FieldsBase


__all__ = ("IntField", "BoolField", "StrField", "BytesField", "FloatField", "ChoiceField", "EnumField")


T = TypeVar("T")


class IntField(Field[int]):
    """
    Field which manages an integer number
    """
    __slots__ = ()
    DEFAULT_VALIDATOR = int


class BoolField(Field[bool]):
    """
    Field which manages a boolean
    The special value BoolField.TOGGLE_VALUE can be assigned for an implicit toggle.
    Some other well known values can be recognized and converted to the bool meaning. See: BOOL_FALSE, BOOL_TRUE.
    """
    __slots__ = ()
    TOGGLE_VALUE = _Sentinel("BoolField.TOGGLE_VALUE")

    # Some well known aliases for bools
    BOOL_FALSE = {"0", "false", "no", "n"}
    BOOL_TRUE = {"1", "true", "yes", "y"}

    @classmethod
    def _bool_validator(cls, _instance: "FieldsBase", field: "BoundField[bool]", set_value: Any) -> bool:
        if set_value is BoolField.TOGGLE_VALUE:
            set_value = not field.value
        elif isinstance(set_value, str):
            lower = set_value.lower()
            if lower in cls.BOOL_FALSE:
                return False
            elif lower in cls.BOOL_TRUE:
                return True

        # Just bool them. Regular logic.
        return bool(set_value)

    DEFAULT_VALIDATOR = _bool_validator


class StrField(Field[str]):
    """
    Field which manages a string
    """
    __slots__ = ()
    DEFAULT_VALIDATOR = str


class BytesField(Field[bytes]):
    """
    Field which manages bytes
    """
    __slots__ = ()
    DEFAULT_VALIDATOR = bytes


class FloatField(Field[float]):
    """
    Field which manages a floating point number
    """
    __slots__ = ()
    DEFAULT_VALIDATOR = float


class ChoiceField(Field[T], Generic[T]):
    """
    Field which allows a defined set of values only.
    All values in CHOICES need to have the same data type.
    """
    __slots__ = ()
    CHOICES: tuple[T, ...] = ()

    def _is_known_choice(self, value):
        if value not in self.CHOICES:
            raise ValueError(f"Invalid value for {type(self).__name__}: " + repr(value))
        return value

    DEFAULT_VALIDATOR = _is_known_choice


class EnumField(Field[T], Generic[T]):
    """
    Field which manages values from an Enum class.
    Pass the related enum class as argument on definition.
    """
    __slots__ = "enum_type",

    def __init__(
        self,
        enum_type: type[T],
        *,
        default: Optional[T] = None,
        emulated=True,
        access=Field.Access.RW,
        value_set_validator=None,
    ):
        self.enum_type = enum_type

        Field.__init__(
            self,
            default=default,
            emulated=emulated,
            access=access,
            value_set_validator=value_set_validator or self._only_enum_members,
        )

    def _only_enum_members(self, value: Any) -> T:
        if isinstance(value, self.enum_type):
            return value

        try:
            return self.enum_type(value)
        except ValueError:
            raise ValueError(
                f"Invalid value for {self.enum_type.__name__}: {value!r}"
            ) from None
