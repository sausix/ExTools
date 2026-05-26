#!/usr/bin/env python3
# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Standalone and locally runnable examples for Fields:
- Field unrelated @FieldsBase.receive decorator for parsing special packets affecting multiple fields
- continue_matching for continue running the matching chain especially after positive matches.
"""

import re

from extools.fields import FieldsBase, Field
from extools.fields.basic import StrField, IntField
from extools.interfaces import FieldsDevice


# FieldsDevice is a slightly specialized FieldsBase with some default fields and field value age checks.
# It also introduces a name for debugging.

# A "generic" fields class definition as minimal interface for subclasses
class GenericProjector(FieldsDevice):
    # Common attributes for any projector
    input = StrField()
    lamp_hours = IntField(default=0, access=Field.Access.ReadOnly)

    def __init__(self, name: str):
        FieldsDevice.__init__(self, name)


# Finally a specific driver implementation based on the GenericProjector
class Projector(GenericProjector):
    # Processing values for multiple fields.
    # When continue_matching is set then subsequent matcher get a chance to parse data too.
    # If not then processing for the packet is being stopped on a local match.
    # Note: Order in the status message is critical for a match in this pattern example.
    # Note: `receive` is accessible by `FieldsBase` and any subclass of it.
    #       `@GenericProjector.receive` is possible too. But not the same class during class evaluation time.
    #       So you can't use `@Projector.receive` (yet)
    @FieldsBase.receive(re.compile(b"STATUS:PWR=(ON|OFF),INPUT=(.*),LAMPHOURS=(.*)"), continue_matching=False)
    def status_received(self, m: re.Match[bytes]):
        print("Got a status packet containing data for multiple fields!")
        # Populate values to the fields.
        # Always use received_value() instead of setting field.value to not send back commands to the device!
        # Changes here are always supposed to be live (from a device) so set `is_live_change` to True.
        # Always pass a suitable data type to the field. Match results are byte based so use decode() to get a string.
        # Wrong values or data types may throw an exception by the field's validator.
        self.power.received_value(m.group(1) == b"ON")  # Boolean expression
        self.input.received_value(m.group(2).decode())  # Bytes to string
        self.lamp_hours.received_value(int(m.group(3)))  # Bytes to integer

    # Part of the status packet is compatible an can match here too.
    # Allow continue_matching so subsequent handler can try to match the packet especially on local success.
    @GenericProjector.power.receive(re.compile(b"PWR=(ON|OFF)"), b"PWR?", continue_matching=True)
    def power_received(self, m: re.Match[bytes]) -> bool:
        print("power_received")
        return m.group(1) == b"ON"

    # Input update
    # RegEx patterns are more specific now to not match too much of a status packet.
    @GenericProjector.input.receive(re.compile(b"INPUT=([A-Z0-9]+)"), b"INP?", continue_matching=True)
    def input_received(self, m: re.Match[bytes]) -> str:
        print("input_received")
        return m.group(1).decode()

    # Lamp hours
    @GenericProjector.lamp_hours.receive(re.compile(b"LAMPHOURS=(\\d+)"), b"LAMP?", continue_matching=True)
    def lamp_hours_received(self, m: re.Match[bytes]) -> int:
        print("lamp_hours_received")
        return int(m.group(1))


# Create the instance which now requires a name.
p = Projector("My projector")

# Basic rotation ordered by most outdated values.
# All of them are outdated or unknown for now so we're cycling through them
print(p.get_next_query_field())
print(p.get_next_query_field())
print(p.get_next_query_field())
print(p.get_next_query_field())
print(p.get_next_query_field())

next_field_receiver = p.get_next_query_field()


print("# Receiving status packet")
# Simulate more complex status packet
p.received_packet_for_fields(b"STATUS:PWR=ON,INPUT=HDMI1,LAMPHOURS=200")
#  > Got a status packet containing data for multiple fields!

# All values have been updated recently and the values are still valid. Nothing has to be polled.
print(p.get_next_query_field())  # None
print(p.get_next_query_field())  # None


print("# Receiving a variant of a status packet")
# This does not match the general status packet format but still triggers the others.
p.received_packet_for_fields(b"STATUS:INPUT=HDMI2,LAMPHOURS=300,PWR=OFF")
# The same packet is being chained through multiple field receivers.
#  > power_received
#  > input_received
#  > lamp_hours_received
# So at least the other matchers got a result thanks to continue_matching chaining.
