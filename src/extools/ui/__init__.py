# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
UI related subclasses
"""

from typing import Optional, Callable, Any, TypeVar, Self
from logging import getLogger

from extools.events import EventSupportBase, MultiEventProperties
from extools.fields import BoundField, FieldsBase

from extronlib.device import UIDevice as _UIDevice, eBUSDevice as _eBUSDevice, ProcessorDevice
from extronlib.ui import Button as _Button, Level as _Level, Label as _Label, Knob as _Knob, Slider as _Slider
from extronlib.system import MESet


DEBUG = False

logger = getLogger(__name__)


FBC = TypeVar("FBC", bound=FieldsBase)  # FieldBase subclass
BF = TypeVar("BF", bound=BoundField)  # BoundField subclass


class eBUSDevice(_eBUSDevice, EventSupportBase):  # noqa: Class names should use CapWords convention
    def __init__(self,
                 Host: ProcessorDevice, DeviceAlias: str):  # noqa: Argument name should be lowercase
        _eBUSDevice.__init__(self, Host, DeviceAlias)
        EventSupportBase.__init__(self)

    def Button(self, ID: int | str, holdTime: Optional[float] = None, repeatTime: Optional[float] = None):  # noqa
        return Button(self, ID, holdTime, repeatTime)

    def Level(self, ID: int | str,  # noqa: Argument name should be lowercase
              min_value: int, max_value: int):
        return Level(self, ID, min_value, max_value)

    def Knob(self, ID: int):  # noqa: Argument name should be lowercase
        return Knob(self, ID)


class UIDevice(_UIDevice, EventSupportBase):
    """
    Fully implements extronlib.device.UIDevice and adds some extra features:
    - Direct functions to instantiate UI objects bound to this UIDevice instance:
      self.btn1 = self.Button("btn1")
    - Enables more object orientated and pythonic way to link event handlers.
    - NAV_MAPPING to define basic page and popup navigation.
    """

    NAV_MAPPING: dict[str, str] = {}

    def __init__(self, device_alias: str, part_number: str | None = None):
        _UIDevice.__init__(self, device_alias, part_number)
        EventSupportBase.__init__(self)

        self._navigation_buttons: list[Button] = []
        self._navigation_destinations: list[str] = []
        self._navigation_history: list[str] = []

        for btnname, destination in self.NAV_MAPPING.items():
            b: Button = self.Button(btnname)
            b.Pressed = self._nav_btn_pressed
            self._navigation_buttons.append(b)
            self._navigation_destinations.append(destination)
        self._navigation_me_set = MESet(self._navigation_buttons)

    def navigation_history_back(self):
        if len(self._navigation_history) < 2:
            return
        previous = self._navigation_history[-2]

        if DEBUG:
            print("Navigating back")
        self.navigate(previous)

    def _nav_btn_pressed(self, button: "Button", _state: str):
        press_index = self._navigation_buttons.index(button)
        destination = self._navigation_destinations[press_index]
        if DEBUG:
            print("Navigating to: " + destination)
        self.navigate(destination)

    def _to_history(self, destination: str):
        # Update history
        self._navigation_history.append(destination)
        if len(self._navigation_history) > 10:
            self._navigation_history.pop(0)

    def navigate(self, destination_spec: str):
        if not destination_spec:
            return

        if destination_spec == "<-":
            self.navigation_history_back()
            return

        try:
            # Find major nav button matching this destination
            press_index = self._navigation_destinations.index(destination_spec)
            self._navigation_me_set.SetCurrent(press_index)
        except ValueError:
            logger.info(f"Could not find destination_spec: {destination_spec}")

        for instruction in destination_spec.split(";"):
            if not instruction:
                continue

            if instruction.lower().startswith("popup:"):
                name = instruction[6:]
                self.ShowPopup(name)

            elif instruction.lower().startswith("page:"):
                name = instruction[5:]
                self.ShowPage(name)
            else:
                raise RuntimeError("PanelNavigation destinations have to match either the scope 'popup:' or 'page:'.")

            try:
                # Find major nav button matching this destination
                press_index = self._navigation_destinations.index(instruction)
                self._navigation_me_set.SetCurrent(press_index)
            except ValueError:
                logger.info("Could not find destination of instruction")

        self._to_history(destination_spec)

    def Button(self, ID: int | str, holdTime: Optional[float] = None, repeatTime: Optional[float] = None) -> "Button":  # noqa
        return Button(self, ID, holdTime, repeatTime)

    def Label(self, ID: int | str, field: Optional[BoundField] = None, transform_func=str) -> "Label":  # noqa
        return Label(self, ID, field, transform_func)

    def Level(self, ID: int | str,  # noqa: Argument name should be lowercase
              min_value: int, max_value: int) -> "Level":
        return Level(self, ID, min_value, max_value)

    def Knob(self, ID: int) -> "Knob":  # noqa
        return Knob(self, ID)

    def Slider(self, ID: int | str,  # noqa: Argument name should be lowercase
               min_value: int, max_value: int) -> "Slider":
        return Slider(self, ID, min_value, max_value)


class Button(_Button, MultiEventProperties):
    """
    ExTools Button derived from the regular one. Ready for advanced tricks!
    """
    _me_backend_class = _Button
    _event_names = "Pressed", "Released", "Tapped", "Held", "Repeated"
    _event_args_count = 2  # obj: Self, state: str

    def __init__(self,
                 UIHost: UIDevice | eBUSDevice, ID: int | str,  # noqa: Argument name should be lowercase
                 holdTime: Optional[float] = None,  # noqa: Argument name should be lowercase
                 repeatTime: Optional[float] = None  # noqa: Argument name should be lowercase
                 ):
        _Button.__init__(self, UIHost, ID, holdTime, repeatTime)
        MultiEventProperties.__init__(self, Button)

    def _internal_id(self) -> Any:
        return self.Host, self.ID, self.Name

    # Pressed
    @property
    def Pressed(self) -> Optional[Callable[[Self, str], None] | Callable[[], None]]:  # noqa: Return type of method does not match return type the base method
        return self._get_event_handler("Pressed")[self]

    @Pressed.setter
    def Pressed(self, new_handler: Callable[[Self, str], None] | Callable[[], None]):
        self._get_event_handler("Pressed")[self] = new_handler

    @classmethod
    def pressed(cls, ID: int | str):  # noqa: Argument name should be lowercase
        """Button has been pressed. Args: btn, state"""
        return EventSupportBase.create_event_decorator(cls, "Pressed", (ID,), cls._event_args_count)

    def on_pressed(self):
        # Default handler implementation. Should be overloaded by a subclass.
        if DEBUG:
            print("Button", self.ID, "Pressed")

    # Released
    @property
    def Released(self) -> Optional[Callable[[Self, str], None] | Callable[[], None]]:  # noqa: Return type of method does not match return type the base method
        return self._get_event_handler("Released")[self]

    @Released.setter
    def Released(self, new_handler: Callable[[Self, str], None] | Callable[[], None]):
        self._get_event_handler("Released")[self] = new_handler

    @classmethod
    def released(cls, ID: int | str):  # noqa: Argument name should be lowercase
        """Button press has been released. Args: btn, state"""
        return EventSupportBase.create_event_decorator(cls, "Released", (ID,), cls._event_args_count)

    def on_released(self):
        # Default handler implementation. Should be overloaded by a subclass.
        if DEBUG:
            print("Button", self.ID, "Released")

    # Held
    @property
    def Held(self) -> Optional[Callable[[Self, str], None] | Callable[[], None]]:  # noqa: Return type of method does not match return type the base method
        return self._get_event_handler("Held")[self]

    @Held.setter
    def Held(self, new_handler: Callable[[Self, str], None] | Callable[[], None]):
        self._get_event_handler("Held")[self] = new_handler

    @classmethod
    def held(cls, ID: int | str, hold_time: float):  # noqa: Argument name should be lowercase
        """Button has been held longer than hold_time. Args: btn, state"""
        return EventSupportBase.create_event_decorator(cls, "Held", (ID, hold_time), cls._event_args_count)

    def on_held(self):
        # Default handler implementation. Should be overloaded by a subclass.
        if DEBUG:
            print("Button", self.ID, "Held")

    # Tapped
    @property
    def Tapped(self) -> Optional[Callable[[Self, str], None] | Callable[[], None]]:  # noqa: Return type of method does not match return type the base method
        return self._get_event_handler("Tapped")[self]

    @Tapped.setter
    def Tapped(self, new_handler: Callable[[Self, str], None] | Callable[[], None]):
        self._get_event_handler("Tapped")[self] = new_handler

    @classmethod
    def tapped(cls, ID: int | str, hold_time: float):  # noqa: Argument name should be lowercase
        """Button has been held shorter than hold_time. Args: btn, state"""
        return EventSupportBase.create_event_decorator(cls, "Tapped", (ID, hold_time), cls._event_args_count)

    def on_tapped(self):
        # Default handler implementation. Should be overloaded by a subclass.
        if DEBUG:
            print("Button", self.ID, "Tapped")

    # Repeated
    @property
    def Repeated(self) -> Optional[Callable[[Self, str], None] | Callable[[], None]]:  # noqa: Return type of method does not match return type the base method
        return self._get_event_handler("Repeated")[self]

    @Repeated.setter
    def Repeated(self, new_handler: Callable[[Self, str], None] | Callable[[], None]):
        self._get_event_handler("Repeated")[self] = new_handler

    @classmethod
    def repeated(cls, ID: int | str, repeat_time: float):  # noqa: Argument name should be lowercase
        """Button is being held longer for another repeat. Args: btn, state"""
        return EventSupportBase.create_event_decorator(cls, "Repeated", (ID, None, repeat_time), cls._event_args_count)

    def on_repeated(self):
        # Default handler implementation. Should be overloaded by a subclass.
        if DEBUG:
            print("Button", self.ID, "Repeated")

    def __repr__(self):
        return f"{type(self).__name__}({self.Host}:{self.Name}/{self.ID} at {id(self)})"  # noqa


class Knob(_Knob, MultiEventProperties):
    _me_backend_class = _Knob
    _event_names = ("Turned",)
    _event_args_count = 2  # obj: Self, direction: int

    def __init__(self, UIHost: UIDevice | eBUSDevice, ID: int):  # noqa: Argument name should be lowercase
        _Knob.__init__(self, UIHost, ID)
        MultiEventProperties.__init__(self, Knob)

    def _internal_id(self) -> Any:
        return self.Host, self.ID

    # Turned
    @property
    def Turned(self) -> Optional[Callable[[Self, int], None] | Callable[[], None]]:  # noqa: Return type of method does not match return type the base method
        return self._get_event_handler("Turned")[self]

    @Turned.setter
    def Turned(self, new_handler: Callable[[Self, int], None] | Callable[[], None]):
        self._get_event_handler("Turned")[self] = new_handler

    @classmethod
    def turned(cls, ID: int):  # noqa: Argument name should be lowercase
        """Knob has been turned. Args: knob, direction"""
        return EventSupportBase.create_event_decorator(cls, "Turned", (ID,), cls._event_args_count)

    def on_turned(self, direction: int):
        if DEBUG:
            print("Knob", self.ID, "Turned", direction)

    def __repr__(self):
        return f"<{type(self).__name__}(ID:{self.ID} UI:{self.Host} iid:{id(self)})>"  # noqa


class Slider(_Slider, MultiEventProperties):
    _me_backend_class = _Slider
    _event_names = "Pressed", "Released", "Changed"
    _event_args_count = 3  # obj: Self, state: str, value: float

    def __init__(self, UIHost: UIDevice, ID: int | str,  # noqa: Argument name should be lowercase
                 min_value: int, max_value: int):
        _Slider.__init__(self, UIHost, ID)
        self.SetRange(min_value, max_value)
        MultiEventProperties.__init__(self, Slider)

    def _internal_id(self) -> Any:
        return self.Host, self.ID, self.Name

    # Pressed
    @property
    def Pressed(self) -> Optional[Callable[[Self, str, float], None] | Callable[[], None]]:  # noqa: Return type of method does not match return type the base method
        return self._get_event_handler("Pressed")[self]

    @Pressed.setter
    def Pressed(self, new_handler: Callable[[Self, str, float], None] | Callable[[], None]):
        self._get_event_handler("Pressed")[self] = new_handler

    @classmethod
    def pressed(cls, ID: int | str):  # noqa: Argument name should be lowercase
        """Slider has been pressed. Args: slider, state, value"""
        return EventSupportBase.create_event_decorator(cls, "Pressed", (ID,), cls._event_args_count)

    def on_pressed(self):
        if DEBUG:
            print("Slider", self.ID, "Pressed")

    # Released
    @property
    def Released(self) -> Optional[Callable[[Self, str, float], None] | Callable[[], None]]:  # noqa: Return type of method does not match return type the base method
        return self._get_event_handler("Released")[self]

    @Released.setter
    def Released(self, new_handler: Callable[[Self, str, float], None] | Callable[[], None]):
        self._get_event_handler("Released")[self] = new_handler

    @classmethod
    def released(cls, ID: int | str):  # noqa: Argument name should be lowercase
        """Slider has been released. Args: slider, state, value"""
        return EventSupportBase.create_event_decorator(cls, "Released", (ID,), cls._event_args_count)

    def on_released(self):
        if DEBUG:
            print("Slider", self.ID, "Released")

    # Changed
    @property
    def Changed(self) -> Optional[Callable[[Self, str, float], None] | Callable[[], None]]:  # noqa: Return type of method does not match return type the base method
        return self._get_event_handler("Changed")[self]

    @Changed.setter
    def Changed(self, new_handler: Callable[[Self, str, float], None] | Callable[[], None]):
        self._get_event_handler("Changed")[self] = new_handler

    @classmethod
    def changed(cls, ID: int | str):  # noqa: Argument name should be lowercase
        """Slider has been changed. Args: slider, state, value"""
        return EventSupportBase.create_event_decorator(cls, "Changed", (ID,), cls._event_args_count)

    def on_changed(self):
        if DEBUG:
            print("Slider", self.ID, "Changed")

    def __repr__(self):
        return f"<{type(self).__name__}('{self.Name}', ID:{self.ID} UI:{self.Host} iid:{id(self)})>"  # noqa


class Label(_Label):
    """An extended Label, which is still waiting for super powers."""
    def __init__(self, UIHost: UIDevice, ID: int | str,  # noqa: Argument name should be lowercase
                 field: Optional[BoundField] = None, transform_func=str):
        _Label.__init__(self, UIHost, ID)
        self._transform_func = transform_func
        if field:
            # Register for changes on a field
            field.on_changed(self._field_changed)

    def _field_changed(self, value):
        self.SetText(self._transform_func(value))

    def __repr__(self):
        return f"<{type(self).__name__}('{self.Name}', ID:{self.ID} UI:{self.Host} iid:{id(self)})>"  # noqa


class Level(_Level):
    """An extended Level, which is still waiting for super powers."""
    def __init__(self, UIHost: UIDevice | eBUSDevice, ID: int | str,  # noqa: Argument name should be lowercase
                 min_value: int, max_value: int):
        _Level.__init__(self, UIHost, ID)
        self.SetRange(min_value, max_value)

    def __repr__(self):
        return f"<{type(self).__name__}('{self.Name}', ID:{self.ID} UI:{self.Host} iid:{id(self)})>"  # noqa


# TODO: Video, StreamSource ?
# TODO: Bind controls to fields
