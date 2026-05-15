# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Common functions for the ExTools framework.
"""

import inspect
import re
from logging import getLogger
from typing import Iterable, Optional, Callable, Any, Generator, Type
from functools import partial

# from extronlib.system import File

__VERSION__ = "0.0.1"

logger = getLogger(__name__)


class _Sentinel:
    __sentinels: dict[str, "_Sentinel"] = {}

    def __init__(self, name: str):
        name = name.strip()

        if name in self.__sentinels:
            raise TypeError("Sentinel with this name already exists.")

        self._name = name
        self.__sentinels[name] = self

    def __repr__(self):
        return f"Sentinel({self._name})"

    def __str__(self):
        return f"{self._name}"


MISSING = _Sentinel("MISSING")


_exc_count = 0


def callable_args_count(fn: Callable) -> int:
    fn_sig = inspect.signature(fn)
    return len(fn_sig.parameters)


def short_dict_repr(d: dict) -> str:
    return ",".join(f"{k!r}={v!r}" for k, v in d.items())


def short_iter_repr(d: Iterable[Any]) -> str:
    return ",".join(repr(v) for v in d)


class FuncCaller:
    def __init__(self, name: str, func, /, *args, **keywords):
        self._name = name
        self._func = func
        self._args = args
        self._keywords = keywords
        self._partial = partial(func, *args, **keywords)

        self._repr_text = (f"{type(self).__name__}('{self._name}': "
                           f"{self._func.__module__}.{self._func}"
                           f"({short_iter_repr(self._args)},{short_dict_repr(self._keywords)}))")

    def __call__(self, *args, **kwargs):
        try:
            return self._partial(*args, **kwargs)
        except Exception as e:
            eidx = _get_exc_index()
            msg = f"[EXC {eidx}]: Failed to execute {self._repr_text}: {e}"
            print("# " + msg)
            logger.exception(msg)

    def __repr__(self):
        return self._repr_text


def _get_exc_index() -> int:
    """Unique exception enumeration numbers"""
    global _exc_count
    _exc_count = _exc_count + 1
    return _exc_count


def safe_call(function: Callable, *args, **kwargs) -> bool:
    """
    Calls a function if not missing.
    Returns True on success or else False.

    Exceptions will be logged and printed.
    """

    try:
        function(*args, **kwargs)
        return True
    except Exception as e:
        eidx = _get_exc_index()
        msg = f"[EXC {eidx}]: Failed to execute function {function!r}: {e}"
        print("# " + msg)
        logger.exception(msg)
    return False


def safe_call_return(function: Callable, *args, **kwargs) -> Any:
    """
    Calls a function if not missing.
    Returns its return value on success or else the catched exception.

    Exceptions will be logged and printed.
    """

    try:
        result = function(*args, **kwargs)
        return result

    except Exception as e:
        eidx = _get_exc_index()
        msg = f"[EXC {eidx}]: Failed to execute function {function!r}: {e}"
        print("# " + msg)
        logger.exception(msg)
        return e


def iter_mros(cls: Type, only_base_class: Optional[Type] = None) -> Generator[Type, None, None]:
    """Yields all super classes of a class.
    Optionally filters only subclasses of a specific type.
    By filtering you avoid classes like 'object'.
    """
    for mro_class in tuple(cls.__mro__):
        if only_base_class and not issubclass(mro_class, only_base_class):
            continue
        yield mro_class


def iter_all_class_members(classes: Iterable[Type], skip_hidden=True) -> Generator[tuple[str, Any], None, None]:
    for base in classes:
        for k, v in base.__dict__.items():
            if skip_hidden and k.startswith("_"):
                continue
            yield k, v


def iter_merged_class_members(classes: Iterable[Type], skip_hidden=True) -> Generator[tuple[str, Any], None, None]:
    d = {}
    for base in reversed(tuple(classes)):
        for k, v in base.__dict__.items():
            if skip_hidden and k.startswith("_"):
                continue
            d[k] = v

    yield from d.items()


def safe_dir(obj, excludes: Optional[Iterable[str]] = None):
    if excludes is None:
        exclude = set()
    else:
        exclude = set(excludes)

    for attr in dir(obj):
        if attr in exclude:
            continue
        yield attr


def safe_dir_pairs(obj, excludes: Optional[Iterable[str]] = None):
    if excludes is None:
        exclude = set()
    else:
        exclude = set(excludes)

    for attr in safe_dir(obj, excludes):
        if attr in exclude:
            continue

        value = safe_getattr(obj, attr)
        yield attr, value


def safe_getattr(obj, name: str) -> Any:
    try:
        value = getattr(obj, name)
        return value
    except (ValueError, AttributeError, TypeError) as e:
        # logger.exception("Failed")
        print(e)
        return None


# def dump_attrs(obj, filename: str):
#     res = {}
#     for attr, value in safe_dir_pairs(obj):
#         try:
#             res[attr] = repr(value)
#         except Exception as e:
#             res[attr] = "repr failed for attribute " + attr + " " + str(e)
#
#     file = File(filename, "w", encoding="utf-8")
#     for k, v in res.items():
#         file.write(f"{k}={v}\n")
#     file.close()


def re_pattern_repr(p: re.Pattern[str] | re.Pattern[bytes]) -> str:
    """Creates a human readable representation from a RegEx pattern."""
    pattern = p.pattern

    if isinstance(pattern, str):
        return str(pattern)
    if isinstance(pattern, bytes):
        return str(pattern)[1:]

    # Fallback
    return str(p)  # noqa: Pattern may not define __str__ or __repr__
