# -*- coding: utf-8 -*-

from logging import getLogger
from typing import Any
import json

from extronlib.system import File


logger = getLogger(__name__)


class DevicePresetInterface:
    """Offers an interface for storing and recall states.
    key must be unique. Multiple instances may have the same key."""
    def __init__(self, key: str):
        self.__key = key

    @property
    def preset_key(self) -> str:
        return self.__key

    def preset_save(self) -> Any:
        pass

    def preset_recall(self, data: Any):
        pass


class PresetBank:
    def __init__(self, file: str):
        self._filename = file
        self._devices: list[DevicePresetInterface] = []
        self._states: dict[str | int, Any] = {}

        # Load contents
        self._load_file()

    def _load_file(self):
        if not File.Exists(self._filename):
            return

        with File(self._filename, "rt", "utf-8") as fd:
            self._states = json.load(fd)

    def _store_file(self):
        with File(self._filename, "wt", "utf-8") as fd:
            json.dump(self._states, fd)

    def add_control_interface(self, control: DevicePresetInterface):
        if not isinstance(control, DevicePresetInterface):
            raise TypeError("Control does not support 'DevicePresetInterface': %r" % (control, ))
        self._devices.append(control)

    def _gather_data(self) -> dict[str, Any]:
        data = {}
        for c in self._devices:
            data[c.preset_key] = c.preset_save()

        return data

    def _apply_data(self, data: dict[str, Any]):
        for c in self._devices:
            key = c.preset_key

            if key in data:
                c.preset_recall(data[key])

    def preset_save(self, preset_id: str | int):
        preset_id = str(preset_id)
        print("preset_save: ", preset_id)
        self._states[preset_id] = self._gather_data()
        self._store_file()

    def preset_recall(self, preset_id: str | int):
        preset_id = str(preset_id)
        print("preset_recall: ", preset_id)
        d = self._states.get(preset_id, {})
        self._apply_data(d)
