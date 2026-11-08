# -*- coding: utf-8 -*-

from typing import Any, Callable, Optional, Generic, TypeVar
from logging import getLogger
from enum import Enum, auto

from extools import MISSING
from extools.events import safe_call
from extools.ui import UIDevice, eBUSDevice, Button, Level, Label, Slider
from extools.fields import BoundField
from extools.fields.basic import BoolField


BF = TypeVar("BF", bound=BoundField)  # BoundField subclass


logger = getLogger(__name__)


class FieldButton(Button, Generic[BF]):
    """
    Extended Button offering handy features related to a field.
    """

    TOGGLE_VALUE = BoolField.TOGGLE_VALUE

    @staticmethod
    def bool_from_field_value(value: Any) -> bool:
        return bool(value)

    @staticmethod
    def bool_inverted_from_field_value(value: Any) -> bool:
        return not bool(value)

    def __init__(self,
                 ui_host: UIDevice | eBUSDevice,
                 _id: int | str,
                 field: BF,
                 holdTime: Optional[float] = None, repeatTime: Optional[float] = None,  # noqa
                 pressed_value: Any = MISSING,
                 released_value: Any = MISSING,
                 held_value: Any = MISSING,
                 tapped_value: Any = MISSING,
                 repeated_value: Any = MISSING,
                 setstate_func: Callable[[Any], int] = MISSING,
                 setenable_func: Callable[[Any], bool] = MISSING,
                 setvisible_func: Callable[[Any], bool] = MISSING,
                 settext_func: Callable[[Any], str] = MISSING
                 ):
        self._field = field
        Button.__init__(self, ui_host, _id, holdTime, repeatTime)

        setter_func = self.field_setter_func = self._field.create_setter_func()

        # Pressed
        if pressed_value is not MISSING:
            if callable(pressed_value):
                self.Pressed = lambda: setter_func(pressed_value())
            else:
                self.Pressed = self._field.create_setter_func(pressed_value)

        # Released
        if released_value is not MISSING:
            if callable(released_value):
                self.Released = lambda: setter_func(released_value())
            else:
                self.Released = self._field.create_setter_func(released_value)

        # Held
        if held_value is not MISSING:
            if callable(held_value):
                self.Held = lambda: setter_func(held_value())
            else:
                self.Held = self._field.create_setter_func(held_value)

        # Tapped
        if tapped_value is not MISSING:
            if callable(tapped_value):
                self.Tapped = lambda: setter_func(tapped_value())
            else:
                self.Tapped = self._field.create_setter_func(tapped_value)

        # Repeated
        if repeated_value is not MISSING:
            if callable(repeated_value):
                self.Repeated = lambda: setter_func(repeated_value())
            else:
                self.Repeated = self._field.create_setter_func(repeated_value)

        if setstate_func is not MISSING:
            def button_state_changer(value: Any):
                new_state = setstate_func(value)
                self.SetState(int(new_state))
            self._field.on_changed(button_state_changer)

        if setenable_func is not MISSING:
            def button_enable_changer(value: Any):
                new_state = setenable_func(value)
                self.SetEnable(bool(new_state))
            self._field.on_changed(button_enable_changer)

        if setvisible_func is not MISSING:
            def button_visible_changer(value: Any):
                new_state = setvisible_func(value)
                self.SetVisible(bool(new_state))
            self._field.on_changed(button_visible_changer)

        if settext_func is not MISSING:
            def button_text_changer(value: Any):
                new_state = settext_func(value)
                self.SetText(str(new_state))
            self._field.on_changed(button_text_changer)


class FieldLabel(Label, Generic[BF]):
    """
    Extended Label offering handy features related to a field.
    """

    def __init__(self,
                 ui_host: UIDevice, _id: int | str,
                 field: BF,
                 settext_func: Callable[[Any], str] = str,
                 setvisible_func: Callable[[Any], bool] = MISSING
                 ):
        self._field = field
        Label.__init__(self, ui_host, _id)

        if setvisible_func is not MISSING:
            def label_visible_changer(value: Any):
                new_state = setvisible_func(value)
                self.SetVisible(bool(new_state))
            self._field.on_changed(label_visible_changer)

        if settext_func is not MISSING:
            def label_text_changer(value: Any):
                new_state = settext_func(value)
                self.SetText(str(new_state))
            self._field.on_changed(label_text_changer)


class FieldSlider(Slider, Generic[BF]):
    """
    Extended Slider directly bound to a field.
    """

    def __init__(self,
                 ui_host: UIDevice, _id: int | str,
                 min_value: int, max_value: int,
                 field: BF,
                 changed_func: Any = int,
                 setfill_func: Callable[[float], int] = int
                 ):
        self._field = field
        Slider.__init__(self, ui_host, _id, min_value, max_value)

        setter_func = self.field_setter_func = self._field.create_setter_func()

        # Slide position changed
        if changed_func is not MISSING:
            self.Pressed = lambda: setter_func(changed_func())

        if setfill_func is not MISSING:
            def slider_fill_changer(value: float):
                new_state = setfill_func(value)
                self.SetFill(new_state)
            self._field.on_changed(slider_fill_changer)


class FieldLevel(Level, Generic[BF]):
    """
    Extended Level directly bound a field.
    """

    def __init__(self,
                 ui_host: UIDevice, _id: int | str,
                 min_value: int, max_value: int,
                 field: BF,
                 setlevel_func: Callable[[float], int] = int
                 ):
        self._field = field
        Level.__init__(self, ui_host, _id, min_value, max_value)

        if setlevel_func is not MISSING:
            def level_fill_changer(value: float):
                new_state = setlevel_func(value)
                self.SetLevel(new_state)
            self._field.on_changed(level_fill_changer)


class SmartButton(Button):
    """
    Simple button which can directly be assigned to a plain callback function without arguments.
    The function is being called on the push event by default but can also be mapped to another event with "when".

    auto_setstate (default True) sets the visual state according to the press state.
    """

    class OnAction(Enum):
        Pushed = auto()
        Released = auto()
        Held = auto()
        Tapped = auto()
        Repeated = auto()

    def __init__(self, uihost: UIDevice, _id: int | str,
                 callback: Optional[Callable[[], Any]] = None,
                 when=OnAction.Pushed,
                 auto_setstate=True,
                 hold_time: Optional[float] = None,
                 repeat_time: Optional[float] = None):
        Button.__init__(self, uihost, _id, holdTime=hold_time, repeatTime=repeat_time)
        self._callback = callback
        self._when = when
        self._auto_setstate = auto_setstate

    @property
    def callback(self) -> Optional[Callable[[], Any]]:
        return self._callback

    @callback.setter
    def callback(self, new_callback: Optional[Callable[[], Any]]):
        self._callback = new_callback

    def on_pressed(self):
        if self._auto_setstate:
            self.SetState(1)
        if self._when is self.OnAction.Pushed and self._callback:
            safe_call(self._callback)

    def on_released(self):
        if self._when is self.OnAction.Released and self._callback:
            safe_call(self._callback)
        if self._auto_setstate:
            self.SetState(0)

    def on_held(self):
        if self._when is self.OnAction.Held and self._callback:
            safe_call(self._callback)

    def on_tapped(self):
        if self._when is self.OnAction.Tapped and self._callback:
            safe_call(self._callback)

    def on_repeated(self):
        if self._when is self.OnAction.Repeated and self._callback:
            safe_call(self._callback)


class NavigationButton(Button):
    def __init__(self, uihost: UIDevice, _id: int | str, destination: str, callback: Optional[Callable[[], Any]] = None,
                 *, cb_on_press=True, cb_on_release=False, nav_on_release=True):
        self._panel = uihost
        self._destination = destination
        self._callback = callback
        self._nav_on_release = nav_on_release

        Button.__init__(self, uihost, _id)
        self.__cb_on_press = cb_on_press
        self.__cb_on_release = cb_on_release

    def on_pressed(self):
        self.SetState(1)
        if not self._nav_on_release:
            self._panel.navigate(self._destination)
        if self._callback and self.__cb_on_press:
            safe_call(self._callback)

    def on_released(self):
        if self._nav_on_release:
            self._panel.navigate(self._destination)
        if self._callback and self.__cb_on_release:
            safe_call(self._callback)
        self.SetState(0)


class SoundButton(Button):
    def __init__(self, panel: UIDevice, ID, soundfile: str):  # noqa: Argument name should be lowercase
        Button.__init__(self, panel, ID)
        self.panel = panel
        self.soundfile = soundfile

    def on_pressed(self):
        self.SetState(1)
        self.panel.PlaySound(self.soundfile)

    def on_released(self):
        self.SetState(0)


class SoundBoard:
    def __init__(self, panel: UIDevice, btnname_soundfile_mapping: dict[str, str]):
        self._buttons: list[SoundButton] = []
        for k, v in btnname_soundfile_mapping.items():
            self._buttons.append(SoundButton(panel, k, v))
