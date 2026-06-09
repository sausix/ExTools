#!/usr/bin/env python3
# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Requires Wait and Timers. Needs Extron hardware to run.
Demo of a driver interacting with a virtual projector.
Demo of a fully automated polling system.
"""

import re

try:
    # Don't ask!
    from emulated import check_extron_or_hook_emulated
    check_extron_or_hook_emulated()
except ImportError:
    pass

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
        inp = m.group(1).decode()
        print("input_received:", inp)
        return inp

    @lamp_hours.receive(b"LAMPHOURS=(\\d+)", b"LAMPHOURS?")
    def lamp_hours_received(self, m: re.Match[bytes]) -> int:
        lamphours = int(m.group(1))
        print("lamp_hours_received", lamphours)
        return lamphours

    def processed_by_fields(self, data):
        # Entry function for commands (pre)composed by fields.
        print("processed_by_fields:", data)
        self.send_cmd(data)

    def send_cmd(self, data: bytes):
        # Finally package the command.
        # Called by processed_by_fields on field changes and
        # on automatic query requests when passed to FieldsDevice.__init__()
        self.send(data + b"\r\n")

    # If no command has been sent it's a good time to query values.
    # Also keeps connections alive.
    def on_tx_timeout(self):
        self.query_next()


# Create a virtual projector behind a virtual connection for testing.
# Access by vproj1 is for simulating device side originating events only.
#
# The device is now more silent and won't send updates automatically
# so we need polling now.
vproj1 = VirtualProjector("VProj1", autosend_updates=False, rx_timout=5, tx_timout=4)


# Create the main driver instance for the virtual connection/projector.
# Access by "p" is the usual access to a projector using a driver.
p = Projector("My projector", vproj1)


def tx_timeout(state: bool):
    print("tx_timeout:", state)


def rx_timeout(state: bool):
    print("rx_timeout:", state)


# Monitor fields from the connection
p.tx_timeout.on_changed(tx_timeout)
p.rx_timeout.on_changed(rx_timeout)

# Queries running automatically on idle:
#
# tx_timeout: True
# processed_by_fields: b'POWER?'
# tx_timeout: False
# VirtualProjector(VProj1) received packet: b'POWER?'
# field power received: False
#
# tx_timeout: True
# processed_by_fields: b'INPUT?'
# tx_timeout: False
# VirtualProjector(VProj1) received packet: b'INPUT?'
# input_received: HDMI1
#
# tx_timeout: True
# processed_by_fields: b'LAMPHOURS?'
# tx_timeout: False
# VirtualProjector(VProj1) received packet: b'LAMPHOURS?'
# lamp_hours_received 10
