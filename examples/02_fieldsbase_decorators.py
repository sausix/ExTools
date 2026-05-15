#!/usr/bin/env python3
# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Standalone and locally runnable examples for Fields:
- Better example as a projector driver
- Using decorator `receive` to automatically parse a received data packet into a field.
- Using decorator `send` to prepare or compose a command being sent to a device on changes in fields.
"""

import re

from extools.fields import FieldsBase, Field
from extools.fields.basic import StrField, BoolField, IntField


# A "generic" Fields class definition as minimal interface for subclasses
class GenericProjector(FieldsBase):
    # Common attributes for any projector
    input = StrField()
    power = BoolField()
    lamp_hours = IntField(default=0, access=Field.Access.ReadOnly)

    def __init__(self):
        FieldsBase.__init__(self)


# A specific implementation of a projector driver based on GenericProjector
class Projector(GenericProjector):
    # This specific device may have additional unique attributes. Just add them.
    eco_mode = BoolField()

    # The `receive` decorator mechanics checks packets against a RegEx pattern, calls the
    # function on a match and then applies the returned value to the field.
    # We can pass a compiled pattern from the `re` module to the `receive` decorator.
    # You can call other methods and modify variables and other fields too.
    @GenericProjector.power.receive(re.compile(b"PWR=(ON|OFF)"))
    def power_received(self, m: re.Match[bytes]) -> bool:
        # Power state update
        print("power_received")
        return m.group(1) == b"ON"

    # The `send` decorator mechanics calls the function after changed field values.
    # The function's return value can be used to prepare a device command or to compose the command completely.
    # processed_by_fields() is being called with the returned value.
    # You can call other methods and modify variables and other fields too.
    @GenericProjector.power.send
    def power_send(self, data: bool) -> bytes:
        return b"SET:PWR=ON" if data else b"SET:PWR=OFF"

    # Passing bytes as the pattern as a shortcut.
    # The receive decorator will create a default compiled pattern internally.
    @GenericProjector.input.receive(b"INPUT=(.*)")
    def input_received(self, m: re.Match[bytes]) -> str:
        # Input update
        print("input_received")
        return m.group(1).decode()

    @GenericProjector.input.send
    def input_send(self, data: str) -> bytes:
        return b"SET:INPUT=" + data.encode()

    # For the lazies: We can also pass a string as pattern.
    # But it will be encoded to bytes for having a bytes compatible patterns.
    @GenericProjector.lamp_hours.receive("LAMPHOURS=(.*)")
    def lamp_hours_received(self, m: re.Match[bytes]) -> int:
        # Lamp hours update
        print("lamp_hours_received")
        return int(m.group(1))

    # ReadOnly fields don't allow a send method.
    # @GenericProjector.lamp_hours.send
    # def lamp_hours_send(self, data: str) -> bytes:
    #     return b"Invalid command"
    # TypeError: 'send' does not apply to ReadOnly fields.

    # Entry function for changed field values
    def processed_by_fields(self, data: bytes):
        cmd = b"Please do " + data
        print("#TX", cmd)
        # With DeviceIO later: self.connection.send(cmd)


# Create the instance
p = Projector()


# Connect state changed notification
def power_changed_notification(new_state: bool):
    print("Power is now:", new_state)


p.power.on_changed(power_changed_notification)


# Simulate received commands from device
p.received_packet_for_fields(b"PWR=ON")
p.received_packet_for_fields(b"PWR=OFF")


# Default to actual value
print(p.lamp_hours.value)  # 0
p.received_packet_for_fields(b"LAMPHOURS=100")
print(p.lamp_hours.value)  # 100


# Changing values
print(p.input.value)  # No default set, so None
p.input.value = "HDMI1"
p.input.value = "VGA2"
#  > #TX b'Please do SET:INPUT=HDMI1'
#  > #TX b'Please do SET:INPUT=VGA2'
