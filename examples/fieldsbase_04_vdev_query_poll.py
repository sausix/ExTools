#!/usr/bin/env python3
# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Standalone and locally runnable examples for Fields:
Demo of a driver interacting with a virtual projector.
Demo of manually polling a field value
"""

import re

from extools.fields import Field
from extools.fields.basic import StrField, IntField
from extools.interfaces import FieldsDevice
from extools.deviceio import DeviceIO
from extools.connections import DeviceConnection
from extools.packetizer.basic import CRLF

# A virtual device based on VirtualDeviceConnection/DeviceConnection
from vdev_projector import VirtualProjector


class Projector(FieldsDevice, DeviceIO):
    input = StrField()
    lamp_hours = IntField(default=0, access=Field.Access.ReadOnly)

    def __init__(self, name: str, connection: DeviceConnection):
        FieldsDevice.__init__(self, name, self.send_cmd)
        DeviceIO.__init__(self, connection, CRLF(), self.packet_to_fields)

    # Receivers
    @FieldsDevice.power.receive(b"POWER=(ON|OFF)", b"POWER?")
    def power_received(self, m: re.Match[bytes]) -> bool:
        new_state = m.group(1) == b"ON"
        print("field power received:", new_state)
        return new_state

    @input.receive(b"INPUT=([A-Z0-9]+)", b"INPUT?")
    def input_received(self, m: re.Match[bytes]) -> str:
        print("input_received")
        return m.group(1).decode()

    @lamp_hours.receive(b"LAMPHOURS=(\\d+)", b"LAMPHOURS?")
    def lamp_hours_received(self, m: re.Match[bytes]) -> int:
        lamphours = int(m.group(1))
        print("lamp_hours_received", lamphours)
        return lamphours

    # Senders
    @FieldsDevice.power.send
    def power_send(self, new_state: bool):
        return b"POWER:" + (b"ON" if new_state else b"OFF")

    @input.send
    def input_send(self, new_input: str):
        return b"INPUT:" + new_input.encode()

    def processed_by_fields(self, data):
        # Entry function for commands (pre)composed by fields.
        print("processed_by_fields:", data)
        self.send_cmd(data)

    def send_cmd(self, data: bytes):
        # Finally package the command.
        # Called by processed_by_fields on field changes and
        # on automatic query requests when passed to FieldsDevice.__init__()
        self.send(data + b"\r\n")


# Create a virtual projector behind a virtual connection for testing.
# Access by vproj1 is for simulating device side originating events only.
vproj1 = VirtualProjector("VProj1")


# Create the main driver instance for the virtual connection/projector.
# Access by "p" is the usual access to a projector using a driver.
p = Projector("My projector", vproj1)


# Simulate someone is switching the projector's power by its remote control:
vproj1.remote_set_power(False)
#  > field power received: False

print(p.power.value)  # False

vproj1.remote_set_power(True)
#  > field power received: True

print(p.power.value)  # True


# Now controlling the projector via driver:
p.power.value = False
#  > processed_by_fields: b'POWER:OFF'
#  > VirtualProjector(VProj1) received packet: b'POWER:OFF'
#  > field power received: False

p.power.value = True
#  > processed_by_fields: b'POWER:ON'
#  > VirtualProjector(VProj1) received packet: b'POWER:ON'
#  > field power received: True

# Simulating lamp hours
vproj1.remote_next_lamphour()
#  > lamp_hours_received 11
print(p.lamp_hours.value)  # 11

vproj1.remote_next_lamphour()
#  > lamp_hours_received 12
print(p.lamp_hours.value)  # 12


# Now let's simulate time passing by and the projector not emitting changes on the lamp hours
vproj1.remote_next_lamphour(True)
vproj1.remote_next_lamphour(True)
vproj1.remote_next_lamphour(True)


# The value known to the driver is outdated. It hasn't been polled yet.
print(p.lamp_hours.value)  # 12

# Will trigger the query command
p.lamp_hours.poll()
#  > processed_by_fields: b'LAMPHOURS?'
#  > VirtualProjector(VProj1) received packet: b'LAMPHOURS?'

# After some time on a real device...
# Value is now updated
print(p.lamp_hours.value)  # 15
