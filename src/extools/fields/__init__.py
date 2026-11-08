# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Fields allow objects to carry named attributes including some portability.
- Update/change events
- Exportable value setters
- Default values
- Validators
- Optional ReadOnly or WriteOnly restrictions.


Fields are being used in:
- Device drivers
- Project variables
- UI elements for setting vales or displaying states and values
"""

import re
from logging import getLogger
from enum import IntFlag, auto
from typing import Callable, Any, Generator, ParamSpec, Optional, Generic, TypeVar, overload, NoReturn
from time import monotonic
from functools import partial

from extools import (safe_call, safe_call_return, re_pattern_repr, iter_merged_class_members,
                     iter_mros, FuncCaller, callable_args_info)
from extools.registry import notify, track

__all__ = ("MatchReceiveHandler", "MatchReceiveHandlerForField", "BoundMatchReceiveHandler", "int_range",
           "BoundMatchReceiveHandlerForField", "DataSendHandler", "Field", "BoundField", "FieldsBase", "fields")

logger = getLogger(__name__)


DEBUG = False

P = ParamSpec("P")
FieldValueType = TypeVar("FieldValueType")


class MatchReceiveHandler:
    """
    Early instance for FieldsBase classes.
    Used to store information during decorator execution time.
    Basically represents a RegEx pattern and a given class method handling a matching result.
    """

    __slots__ = "pattern", "pattern_repr", "cls_receive_func", "continue_matching"

    def __init__(self, pattern: re.Pattern[bytes],
                 cls_receive_func: Callable[["FieldsBase", re.Match[bytes]], None],
                 continue_matching: bool):
        self.pattern = pattern
        self.pattern_repr = re_pattern_repr(pattern)
        self.cls_receive_func = cls_receive_func
        self.continue_matching = continue_matching

    def __repr__(self):
        return f"{type(self).__name__}({self.pattern_repr} -> {self.cls_receive_func})"


class MatchReceiveHandlerForField(MatchReceiveHandler, Generic[FieldValueType]):
    """
    Early instance for FieldsBase classes.
    Used to store information during decorator execution time.
    Basically represents a RegEx pattern and a given class method handling a matching result and a Field which will
    receive new values.
    """

    __slots__ = "field", "query"

    def __init__(self, field: "Field[FieldValueType]", pattern: re.Pattern[bytes], query: Optional[bytes],
                 cls_receive_func: Callable[["FieldsBase", re.Match[bytes]], FieldValueType],
                 continue_matching: bool):

        MatchReceiveHandler.__init__(self, pattern, cls_receive_func, continue_matching)
        self.field = field
        self.query = query

    def __repr__(self):
        return f"{type(self).__name__}({self.pattern_repr} -> {self.cls_receive_func} -> {self.field!r})"


class BoundMatchReceiveHandler:
    """
    Method handler for FieldsBase instance objects. Bound to a RegEx pattern.
    The instance can be called with a bytes argument.
    On a match the assigned function is being called with the result.
    """

    __slots__ = "_instance", "_pattern", "_pattern_repr", "_cls_match_func", "_continue_matching"

    def __init__(self,
                 instance: "FieldsBase",
                 pattern: re.Pattern[bytes],
                 cls_match_func: Callable[["FieldsBase", re.Match[bytes]], None],
                 continue_matching: bool):
        self._instance = instance
        self._pattern = pattern
        self._pattern_repr = re_pattern_repr(pattern)
        self._cls_match_func = cls_match_func
        self._continue_matching = continue_matching

    def _check_match(self, data: bytes):
        if DEBUG:
            print(f"{type(self).__name__}.__call__(data: bytes = '{data}')")
        m = self._pattern.search(data)

        # Field's assigned pattern did not match the string. Data is not our business.
        if DEBUG and not m:
            print("No match for:", self._pattern_repr, "exiting __call__.")

        return m

    def __call__(self, data: bytes) -> bool:
        m = self._check_match(data)

        if not m:
            return True  # No match. Continue anyway.

        safe_call(self._cls_match_func, self._instance, m)
        return self._continue_matching  # Continue depending on this handler's preference.

    def __repr__(self):
        return f"{type(self).__name__}({self._instance} '{self._pattern_repr}'? -> {self._cls_match_func})"


class BoundMatchReceiveHandlerForField(BoundMatchReceiveHandler, Generic[FieldValueType]):
    """
    Method handler for FieldsBase instance objects. Bound to a RegEx pattern and a BoundField.
    The instance can be called with a bytes argument. On a match the BoundField's value is being updated.
    """

    __slots__ = "_bound_field", "_query"

    def __init__(self,
                 instance: "FieldsBase",
                 pattern: re.Pattern[bytes],
                 cls_match_parser_func: Callable[["FieldsBase", re.Match[bytes]], FieldValueType],
                 bound_field: "BoundField[FieldValueType]",
                 query: Optional[bytes],
                 continue_matching: bool):
        self._bound_field = bound_field
        self._query = query
        BoundMatchReceiveHandler.__init__(self, instance, pattern, cls_match_parser_func, continue_matching)
        bound_field._linked_receive_handlers.append(self)  # noqa: Access to a protected member of a class

    @property
    def bound_field(self) -> "BoundField[FieldValueType]":
        return self._bound_field

    @property
    def query(self) -> Optional[bytes]:
        return self._query

    def __call__(self, data: bytes) -> bool:
        m = self._check_match(data)

        if not m:
            return True  # No match. Continue anyway.

        parsed_data = self._cls_match_func(self._instance, m)
        if DEBUG:
            print("Final value for BoundField:", parsed_data)

        # Update the value in the field
        self._bound_field.received_value(parsed_data)
        return self._continue_matching  # Continue depending on this handler's preference.

    def __repr__(self):
        query = ""
        if self.query:
            query = f"/[query:{self.query!r}]"

        return (f"{type(self).__name__}({self._instance}"
                f" {self._pattern_repr}{query} -> {self._cls_match_func}.{self._bound_field})")


class DataSendHandler(Generic[FieldValueType]):
    """
    Early instance for FieldsBase classes.
    Used to store information during decorator execution time.
    Basically represents a Field and a given class method handling the field's value.
    """

    __slots__ = "field", "cls_send_func",

    def __init__(self,
                 field: "Field[FieldValueType]",
                 cls_send_func: Optional[Callable[["FieldsBase", FieldValueType], Any]]
                 ):
        self.field = field
        self.cls_send_func = cls_send_func

    def __call__(self, func):
        print(func)
        self.cls_send_func = func

    def __repr__(self):
        return f"{type(self).__name__}({self.field!r} -> {self.cls_send_func})"


def just_pass_through_value(set_value: Any) -> FieldValueType:
    """Basic implementation of a validator. Validates everything and returns the same value."""
    return set_value


def int_range(min_value: int | None, max_value: int | None) -> Callable[[Any], int]:
    """Creates and returns an integer range validator. Upper and lower bounds can be defined."""
    def in_int_range(min_value_: int | None, max_value_: int | None, value: int):
        if min_value_ is not None and value < min_value_:
            return min_value_
        if max_value_ is not None and value > max_value_:
            return max_value_
        return int(value)
    return partial(in_int_range, min_value, max_value)


def float_range(min_value: float | None, max_value: float | None) -> Callable[[Any], float]:
    """Creates and returns an float range validator. Upper and lower bounds can be defined."""
    def in_float_range(min_value_: float | None, max_value_: float | None, value: int):
        if min_value_ is not None and value < min_value_:
            return min_value_
        if max_value_ is not None and value > max_value_:
            return max_value_
        return float(value)
    return partial(in_float_range, min_value, max_value)


class Field(Generic[FieldValueType]):
    """
    Base class for Fields on classes.
    The class has to inherit from FieldsBase
    """

    __slots__ = "default", "emulated", "value_set_validator", "access"

    DEFAULT_VALIDATOR = just_pass_through_value

    class Access(IntFlag):
        ReadOnly = auto()
        WriteOnly = auto()
        RW = ReadOnly | WriteOnly

    def __init__(self, *,
                 default: Optional[FieldValueType] = None,
                 emulated=True,
                 access=Access.RW,
                 value_set_validator:
                 Optional[
                     Callable[
                         ["FieldsBase", "BoundField[FieldValueType]", Any],
                         FieldValueType
                     ]
                     |
                     Callable[
                         [Any],
                         FieldValueType
                     ]
                 ] = None
                 ):
        self.default = default  # Default value
        self.emulated = emulated  # Emulated feedback from local changes or else "live"
        self.access = access

        if value_set_validator is None:
            # If no specific vlidator is being defined then the classes default validator is being used.
            value_set_validator = self.DEFAULT_VALIDATOR

        # Detect signature or validator.
        # Simple but a bit of sloppy logic:
        # If it has 3 arguments then assume it's expecting (FieldsBase, BoundField, Value) as arguments.
        # If not then just pass a value as the first argument.
        try:
            args_count, _ = callable_args_info(value_set_validator)
        except ValueError:
            # Triggers on some builtins like 'str'
            args_count = 1  # We don't know. Treat it like a custom function

        self.value_set_validator = value_set_validator, args_count == 3

    @overload
    def __get__(self, instance: None, owner: type) -> "Field[FieldValueType]": ...

    @overload
    def __get__(self, instance: "FieldsBase", owner: type | None = None) -> "BoundField[FieldValueType]": ...

    def __get__(self,
                instance: "FieldsBase | None",
                owner: type | None = None
                ) -> "Field[FieldValueType] | BoundField[FieldValueType]":
        if instance is None:
            return self
        return instance._get_bound_field(self)  # noqa: Access to a protected member _get_bound_field of a class

    def __set__(self, instance: "FieldsBase", value: FieldValueType) -> NoReturn:
        # A common oopsie
        raise AttributeError(
            f"Cannot assign directly to field. "
            f"Use device.fieldname.value = ... instead."
        )

    def receive(self,
                pattern: re.Pattern[bytes] | bytes | str,
                query: Optional[bytes] = None,
                continue_matching=False
                ) -> Callable[[Callable[["FieldsBase", re.Match[bytes]], FieldValueType]], MatchReceiveHandlerForField]:
        """
        Decorator which assigns a RegEx pattern to a function
        which translates the Match into pure field data.
        On continue_matching=True the subsequent Fields will also get the data even on a successful match.
        By default if a Field has matched the data then the processing chain is complete.
        """

        if self.access is self.Access.WriteOnly:
            raise TypeError("'receive' does not apply to WriteOnly fields.")

        if isinstance(pattern, bytes):
            p = re.compile(pattern)
        elif isinstance(pattern, str):
            p = re.compile(pattern.encode())
        else:
            if not isinstance(pattern, re.Pattern):
                raise TypeError("pattern argument has to be a compiled bytes-pattern, bytes or str.")
            if re.UNICODE & pattern.flags:
                raise TypeError("Please support a bytes based pattern as precompiled object: re.compile(b'my pattern')")

            p = pattern

        def receive_wrapper(cls_receive_func: Callable[["FieldsBase", re.Match[bytes]], FieldValueType]):
            return MatchReceiveHandlerForField(self, p, query, cls_receive_func, continue_matching)
        return receive_wrapper

    def send(self, cls_send_func: Optional[Callable[["FieldsBase", FieldValueType], bytes]] = None):
        """
        Decorator to assign a function which translates the field value into bytes.
        """
        if self.access is self.Access.ReadOnly:
            raise TypeError("'send' does not apply to ReadOnly fields.")

        return DataSendHandler(self, cls_send_func)

    def __repr__(self):
        if self.access is Field.Access.WriteOnly:
            access = ", WO"
        elif self.access is Field.Access.ReadOnly:
            access = ", RO"
        else:
            access = ""
        return f"{type(self).__name__}(default={self.default!r}, {'EMULATED' if self.emulated else 'LIVE'}{access})"


class BoundField(Generic[FieldValueType]):
    """
    The live Field representation on a FieldsBase instance object.
    Stores a value, its default and other meta data.
    Allows easy subscription to updates and actual changes of the internal value.
    Also allows to export a setter function to this field value.
    The age of a value is also being tracked.
    """

    __slots__ = (
        "_instance",
        "_field_def",
        "_emulated",
        "_name",
        "_default",
        "_value",
        "_on_changed_handler",
        "_on_updated_handler",
        "_send_cls_func",
        "_value_set_validator",
        "_value_timestamp",
        "_linked_receive_handlers"
    )

    def __init__(self,
                 name: str,
                 instance: "FieldsBase",
                 field_def: Field[FieldValueType],
                 send_cls_func: Optional[Callable[["FieldsBase", FieldValueType], bytes]]
                 ):
        self._instance = instance
        self._field_def = field_def
        self._emulated = field_def.emulated
        self._default = field_def.default
        self._name = name
        self._value = self._default
        self._on_changed_handler: list[Callable[[FieldValueType], None]] = []
        self._on_updated_handler: list[Callable[[FieldValueType], None]] = []
        self._send_cls_func = send_cls_func
        self._value_set_validator = field_def.value_set_validator
        self._value_timestamp: Optional[float] = None
        self._linked_receive_handlers: list[BoundMatchReceiveHandlerForField[FieldValueType]] = []

    def on_changed(self, callback: Callable[[FieldValueType], None]) -> Callable[[FieldValueType], None]:
        self._on_changed_handler.append(callback)
        return callback

    def on_updated(self, callback: Callable[[FieldValueType], None]) -> Callable[[FieldValueType], None]:
        self._on_updated_handler.append(callback)
        return callback

    @overload
    def create_setter_func(self, /, *, name: str = "Setter funcname for debugging") -> Callable[[FieldValueType], None]:
        """
        Returns a setter function to this Field which accepts one argument carrying the new value.
        power_cmd = device.power.create_setter_func()

        power_cmd(True)
        """

    @overload
    def create_setter_func(self,
                           value: FieldValueType, /, *,
                           name: str = "Setter funcname for debugging"
                           ) -> Callable[[], None]:
        """
        Returns a setter function to this Field with a fixed argument.
        power_on = device.power.create_setter_func(True)

        power_on()
        """

    def create_setter_func(self,
                           *arg: FieldValueType,
                           name: str = "anonymous_setter_func"
                           ) -> Callable[[FieldValueType], None] | Callable[[], None]:
        if self._field_def.access is Field.Access.ReadOnly:
            raise TypeError("'create_setter_func' does not apply to ReadOnly fields.")

        value_property = type(self).value
        if value_property.fset is None:
            raise TypeError("Internal issue: Value is read only. create_setter_func not available.")
        return FuncCaller(name, value_property.fset, self, *arg)

    @property
    def value(self) -> FieldValueType:
        """
        Official getter interface to the value behind the Field.
        """
        if self._field_def.access is Field.Access.WriteOnly:
            raise TypeError("Reading 'value' not allowed for WriteOnly fields.")

        return self._value

    @value.setter
    def value(self, new_value: FieldValueType):
        """
        Official setter interface to assign a new value and trigger handlers.
        """
        if self._field_def.access is Field.Access.ReadOnly:
            raise TypeError("Setting 'value' not allowed for ReadOnly fields.")

        # Validation may fail.
        validator, extended = self._value_set_validator
        if extended:
            # Pass FieldsBase instance, Field and the value to the validator
            new_value = validator(self._instance, self, new_value)
        else:
            # Expecting the validator function to accept one argument as input value.
            new_value = validator(new_value)

        # Process further logic after validation
        self.received_value(new_value, is_live_change=False)

        # Process send chain
        self.send_value()

    def received_value(self, new_value: FieldValueType, is_live_change=True):
        """
        New value set or received by received_packet_for_fields()
        """

        # Did the value actually change?
        changed = new_value != self._value

        # Store new value
        self._value = new_value

        # Remember time of the current value's arrival
        self._value_timestamp = monotonic()
        notify()

        # It has been changed and emulated values are ok.
        if changed and (is_live_change or self._emulated):
            self._call_on_changed_handler(new_value)

        # It has been updated and emulated values are ok.
        if is_live_change or self._emulated:
            self._call_on_updated_handler(new_value)

    def send_value(self):
        """
        (Re)send the local state to processed_by_fields() if a sender function has been set by a decorator.
        """
        # Post process value
        if self._send_cls_func is None:
            # No send function. Local state field or receive only.
            return

        # Translate value for further processing. For example compose a command for a device.
        send_cmd = safe_call_return(self._send_cls_func, self._instance, self._value)

        if isinstance(send_cmd, BaseException):
            logger.error("Failed to execute send function: " + repr(send_cmd))
            return

        if send_cmd is None:
            # Function did not return anything. (None is the explicit ignore value)
            # So no further processing wanted.
            return

        # Pass a transformed value to the send function.
        self._instance.processed_by_fields(send_cmd)

    def poll(self):
        if not self._linked_receive_handlers:
            raise RuntimeError("No receive handlers available for field.")

        for rh in self._linked_receive_handlers:
            # Should be one query per field, but could be multiple.
            if rh.query:
                self._instance.processed_by_fields(rh.query)
                return

        raise RuntimeError("No poll sequence available.")

    @property
    def default(self) -> FieldValueType:
        return self._default

    @property
    def age(self) -> Optional[float]:
        """
        Returns the age of a value in seconds or None if unknown.
        Basically a measurement for the urgency to send a query command to get an up to date value.
        """
        if self._value_timestamp is None:
            return None
        return monotonic() - self._value_timestamp

    @property
    def name(self) -> str:
        return self._name

    @property
    def access(self) -> Field.Access:
        return self._field_def.access

    def _call_on_changed_handler(self, new_value: FieldValueType):
        for h in self._on_changed_handler:
            safe_call(h, new_value)

    def _call_on_updated_handler(self, new_value: FieldValueType):
        for h in self._on_updated_handler:
            safe_call(h, new_value)

    def __repr__(self):
        return f"{type(self).__name__}('{self._name}' {self._field_def!r} of {self._instance})"


class FieldsBase:
    """
    Base class for objects for Fields support.

    Fields can be defined as class attributes and then wired by decorators.
    """
    __slots__ = "__fields_to_boundfields", "__bytes_receive_handler"

    def __init__(self):
        self.__fields_to_boundfields: dict[Field[Any], BoundField[Any]] = {}
        self.__bytes_receive_handler: list[BoundMatchReceiveHandler] = []

        field_send_handler_mapping: dict[Field[Any], DataSendHandler] = {}
        match_receive_handler_mapping: dict[str, MatchReceiveHandler] = {}
        other_members_mapping: dict[str, Any] = {}

        # Round 1
        # Iterate over all attributes only once!
        # Focus on class members of this class and derived ones.
        mros = iter_mros(type(self), FieldsBase)

        for attr, member in iter_merged_class_members(mros):
            # Collect all DataSendHandler and  first.
            if isinstance(member, DataSendHandler):
                field_send_handler_mapping[member.field] = member

            elif isinstance(member, MatchReceiveHandler):
                # Collect MatchReceiveHandler for when all Fields are known.
                match_receive_handler_mapping[attr] = member

            else:
                # Collect all other pairs
                other_members_mapping[attr] = member

        for attr, field_def in other_members_mapping.items():
            if isinstance(field_def, Field):
                # Find send_handler if available
                field_send_handler = field_send_handler_mapping.get(field_def)
                cls_send_func = field_send_handler.cls_send_func if field_send_handler else None

                # Create a BoundField from Field
                bound_field = BoundField(attr, self, field_def, cls_send_func)

                # Remember mapping between Field and corresponding BoundField instance.
                self.__fields_to_boundfields[field_def] = bound_field

        for attr, data_receive_handler_def in match_receive_handler_mapping.items():
            if isinstance(data_receive_handler_def, MatchReceiveHandlerForField):
                field = data_receive_handler_def.field
                bound_field = self.__fields_to_boundfields.get(field)
                if bound_field is None:
                    # Safety check.
                    raise AttributeError(f"{field!r} is not a field suitable for device class: {self!r}. "
                                         f"Check correct decorator assignments.")

                bound_data_receive_handler = BoundMatchReceiveHandlerForField(
                    self,
                    data_receive_handler_def.pattern,
                    data_receive_handler_def.cls_receive_func,
                    bound_field,
                    data_receive_handler_def.query,
                    data_receive_handler_def.continue_matching
                )

            elif isinstance(data_receive_handler_def, MatchReceiveHandler):
                bound_data_receive_handler = BoundMatchReceiveHandler(
                    self,
                    data_receive_handler_def.pattern,
                    data_receive_handler_def.cls_receive_func,
                    data_receive_handler_def.continue_matching
                )
            else:
                # Not a DataReceiveHandler
                continue

            setattr(self, attr, bound_data_receive_handler)
            self.__bytes_receive_handler.append(bound_data_receive_handler)

        track(self)

    def _get_bound_field(self, field: Field) -> BoundField:
        return self.__fields_to_boundfields[field]

    @staticmethod
    def receive(pattern: re.Pattern[bytes], continue_matching=False):
        """
        General FieldsBase decorator which assigns a RegEx pattern to a function.
        Similar to Field.receive but not related to a single specific field.
        Usually used when a pattern affects multiple fields.
        """

        def receive_wrapper(cls_receive_func: Callable[["FieldsBase", re.Match[bytes]], None]):
            return MatchReceiveHandler(pattern, cls_receive_func, continue_matching)
        return receive_wrapper

    def fields(self) -> Generator[BoundField[Any], None, None]:
        """
        Yields all bound fields (BoundField) from an instance.
        """
        yield from self.__fields_to_boundfields.values()

    def iter_receive_handlers(self) -> Generator[BoundMatchReceiveHandler, None, None]:
        yield from self.__bytes_receive_handler

    def iter_receive_handlers_for_field(self) -> Generator[BoundMatchReceiveHandlerForField, None, None]:
        for drh in self.iter_receive_handlers():
            if isinstance(drh, BoundMatchReceiveHandlerForField):
                yield drh

    def iter_receive_handlers_for_field_with_query(self) -> Generator[BoundMatchReceiveHandlerForField, None, None]:
        for drh in self.iter_receive_handlers_for_field():
            if drh.query is not None:
                yield drh

    def packet_to_fields(self, data: bytes):
        """
        Data entry method for bytes being processed by fields of the object.
        Pass it over to a packetizer or a connection data receive output.
        """
        if DEBUG:
            print(self, "packet_to_fields:", data)

        for bytes_receive_handler in self.__bytes_receive_handler:
            if not bytes_receive_handler(data):
                # Do not continue. Successfully handled.
                break

    def processed_by_fields(self, data: Any):
        """Default function for overloading to handle processed data from fields."""
        if DEBUG:
            print("processed_by_fields:", data)

    def __repr__(self):
        # Default implementation. Should be overridden.
        return f"FieldsBase:{type(self).__name__}()"


def fields(cls: type[FieldsBase]) -> Generator[Field[Any], None, None]:
    members: dict[str, Any] = {}

    for base in reversed(type.mro(cls)):
        members.update(base.__dict__)

    for member in members.values():
        if isinstance(member, Field):
            yield member
