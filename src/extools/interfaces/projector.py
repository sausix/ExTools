# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Common minimal interface for video projectors
"""

from enum import IntEnum, auto

from extools.fields.basic import StrField, IntField, BoolField, EnumField
from extools.interfaces import FieldsDevice


class AspectRatio(IntEnum):
    Default = auto()
    Normal = auto()
    Wide = auto()
    Native = auto()
    Full_HV_Fit = auto()
    H_Fit = auto()
    V_Fit = auto()


class KeyPressCommands(IntEnum):
    Key_0 = auto()
    Key_1 = auto()
    Key_2 = auto()
    Key_3 = auto()
    Key_4 = auto()
    Key_5 = auto()
    Key_6 = auto()
    Key_7 = auto()
    Key_8 = auto()
    Key_9 = auto()
    Up = auto()
    Down = auto()
    Left = auto()
    Right = auto()
    Menu = auto()
    Back = auto()
    Ok = auto()
    DefaultKey = auto()
    ShutterKey = auto()
    FunctionKey = auto()
    AspectKey = auto()
    EcoKey = auto()
    LensFocusKey = auto()
    LensShiftKey = auto()
    LensZoomKey = auto()


class Projector(FieldsDevice):
    # Adds standard fields for projector like devices.
    aspect_ratio = EnumField(AspectRatio)
    freeze = BoolField(default=False)
    videomute = BoolField(default=False)
    input = StrField()
    lamp_hours = IntField(default=0, access=IntField.Access.ReadOnly)
    lamp2_hours = IntField(default=0, access=IntField.Access.ReadOnly)
    operation_hours = IntField(default=0, access=IntField.Access.ReadOnly)
    key_press_emulation = EnumField(KeyPressCommands, access=IntField.Access.WriteOnly)
