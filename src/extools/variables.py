# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Variables based on fields for the project scope.
Persistent storage is possible.
"""

import json
from typing import Optional, Any, Type
from pathlib import Path
from logging import getLogger

from extools.fields import FieldsBase, Field

from extronlib.system import File, Timer


DEBUG = False


logger = getLogger(__name__)


class VariableStore(FieldsBase):
    _instances: dict[Type["VariableStore"], set[int | str | None]] = {}

    __slots__ = ("_instance_name", "_autosave_interval", "_storage_data", "_unsaved_and_modified", "_timer",
                 "_persistent", "_storage_path")

    @classmethod
    def _register_instance(cls, instance: "VariableStore", instance_name: Optional[int | str]):
        vtype = type(instance)

        registered_instances = cls._instances.get(vtype)
        if registered_instances is None:
            cls._instances[vtype] = {instance_name}
        else:
            if instance_name in registered_instances:
                raise RuntimeError(f"Instance names of VariableStore classes have to be unique per type. Another "
                                   f"instance does already exist: "
                                   f"{vtype.__name__}({instance_name and repr(instance_name) or ''})")

            # Remember instance name in the set of a specific subclass
            registered_instances.add(instance_name)

    def __init__(self,
                 instance_name: Optional[int | str] = None,
                 persistent=False,
                 autosave_interval: Optional[int] = 60
                 ):
        self._instance_name: Optional[int | str] = instance_name
        self._autosave_interval: Optional[int] = autosave_interval
        self._storage_data: dict[str, Any] = {}
        self._unsaved_and_modified = False
        self._storage_path = self._get_storage_path()

        self._timer: Optional[Timer] = None
        if autosave_interval and persistent:
            t = Timer(autosave_interval, self._on_timer)
            t.Stop()
            self._timer = t

        self._persistent = persistent
        self._register_instance(self, instance_name)
        FieldsBase.__init__(self)
        if persistent:
            self.load_persistent()

        # Monitor changes
        for f in self.fields():
            f.on_changed(self._set_unsaved_and_modified)

    def _set_unsaved_and_modified(self, _value):
        self._unsaved_and_modified = True
        if isinstance(self._timer, Timer):
            self._timer.Restart()

    def _get_storage_path(self) -> Path:
        name = type(self).__name__
        if self._instance_name:
            name += f"_{self._instance_name}"
        return File.Path() / f"{name}.json"

    def _on_timer(self, _timer: Timer, _count: int):
        self.save_persistent()
        if isinstance(self._timer, Timer):
            self._unsaved_and_modified = False
            self._timer.Stop()

    def load_persistent(self):
        """Load and apply persistent values from disk if available."""
        file = self._storage_path

        if file.exists():
            with file.open("rt", encoding="utf-8") as fp:
                self._storage_data = json.load(fp)
        else:
            self._storage_data = {}

        for f in self.fields():
            if f.name in self._storage_data:
                if not (f.access & Field.Access.WriteOnly):
                    logger.warning(f"Field is not writable but persistent data is available: {f!r}")
                    continue
                f.value = self._storage_data[f.name]

    def save_persistent(self):
        new_data = {}

        for f in self.fields():
            if not (f.access & Field.Access.ReadOnly):
                logger.warning(f"Field is not readable for persistent storage: {f!r}")
                continue
            new_data[f.name] = f.value

        if new_data == self._storage_data:
            # No changes. Avoid write cycles.
            return
        if DEBUG:
            print("Saving changed persistent variables: ", new_data)
        self._storage_data = new_data

        file = self._storage_path
        with file.open("wt", encoding="utf-8") as fp:
            json.dump(new_data, fp)

    def __repr__(self):
        return (f"{type(self).__name__}({self._instance_name!r}"
                f"{', persistent@' + str(self._storage_path) if self._persistent else ''})")
