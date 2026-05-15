# -*- coding: utf-8 -*-

import re

from extools.deviceio import DeviceIO, TCPConnection
from extools.packetizer import RawBytesPacketizer
from extools.fields import BoundField

from extools.interfaces import FieldsDevice

from extronlib.system import Timer


class SomeSimpleProjector(FieldsDevice, DeviceIO):
    def __init__(self, name: str, connection: TCPConnection):
        FieldsDevice.__init__(self, name)
        DeviceIO.__init__(self, connection, RawBytesPacketizer(), self.received_packet_for_fields)

    # Power
    @FieldsDevice.power.receive(re.compile(b"(POF|PON)"))
    def power_from_device(self, m: re.Match[bytes]) -> bool:
        return m.group(1) == b"PON"

    @FieldsDevice.power.send
    def power_to_device(self, data: bool) -> bytes:
        return b"PON" if data else b"POF"

    def send(self, command: bytes):
        cmd = b"Please do " + command
        print("#TX", self, cmd)
        self.connection.send(cmd)


conn = TCPConnection("192.168.51.50", 5000)
proj = SomeSimpleProjector("SomeProjector", conn)


def power_func(bf: BoundField):
    print("power_func:", bf)


def toggle_power(timer, count):
    proj.power.value = not proj.power.value


t = Timer(5, toggle_power)
proj.power.on_changed(power_func)
