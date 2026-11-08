# -*- coding: utf-8 -*-

from typing import TypeVar, ParamSpec, Any, Callable, Iterable, Type, Generic
from logging import getLogger
from collections import OrderedDict

from extools import safe_call, iter_mros, iter_merged_class_members, callable_args_info, short_dict_repr


logger = getLogger(__name__)

P = ParamSpec("P")
R = TypeVar("R")
T = TypeVar("T")

DEBUG = False


class EventHandlerMap(Generic[T]):
    """
    Represents a specific event handler of a UI object.
    """
    __slots__ = "_callback_fns", "_event_name", "_arg_count"

    def __init__(self, event_name: str, expecting_arg_count: int):
        self._callback_fns: OrderedDict[T, Callable[[Type[T], Any], None] | Callable[[T], None] | Callable[[], None]] = OrderedDict()
        self._event_name = event_name
        self._arg_count = expecting_arg_count

    def __setitem__(self, instance: T, new_handler: Callable):
        # A bit tricky to support multiple types of event handlers.
        # We have to check the argument counts and if it is a class method.
        args_count, is_class_method = callable_args_info(new_handler)

        if isinstance(new_handler, ClassMethodHandler):
            # Handler is a class method wrapper and has stored extra information already.
            self._callback_fns[instance] = new_handler
        elif is_class_method:
            raise TypeError("Class methods as event handler must be wrapped as ClassMethodHandler.")
        else:
            self._callback_fns[instance] = Handler(new_handler)

    def __getitem__(self, instance: T) -> Callable:
        return self._callback_fns[instance]

    def __iter__(self):
        return iter(self._callback_fns)

    def __contains__(self, item):
        return item in self._callback_fns

    def keys(self):
        return self._callback_fns.keys()

    def values(self):
        return self._callback_fns.values()

    def items(self):
        return self._callback_fns.items()

    def __call__(self, *args, **kwds):
        if DEBUG:
            print(f"EventHandlerMap.__call__({args},{kwds})")

        if not self._callback_fns:
            return

        for instance, fn in self._callback_fns.items():
            if DEBUG:
                print(f"...calling({instance}:{fn})")
            # Replacing the first argument with the instance of the original class.
            # The backend always calls its event handler with the most recent created instance as first argument.
            # If not corrected then event handlers who care about the instance in the first argument
            # could get an instance of a different subclass. Identity checks would fail and custom attributes
            # would be unavailable.
            safe_call(fn, instance, *args[1:], **kwds)

    def __len__(self):
        return len(self._callback_fns)

    def __repr__(self):
        if not self._callback_fns:
            return f"<{type(self).__name__} '{self._event_name}' EMPTY>"
        return f"<{type(self).__name__} '{self._event_name}': {short_dict_repr(self._callback_fns)}>"


class MultiEventProperties:
    """
    Base class for UI elements.

    Manages and finds event handlers.
    Connects on_* event handler functions.
    """

    # Overload with actual base class of the items who carry the event handler properties.
    _me_backend_class: Type = object

    _event_names: Iterable[str] = []  # Names of available events.
    _event_args_count: int = 0  # Regular arguments count of event handler.
    _grouped_items: dict[Any, list["MultiEventProperties"]] = {}
    _grouped_event_handler: dict[Any, dict[str, EventHandlerMap]] = {}

    def __init__(self, base_class_with_default_event_funcs: Type["MultiEventProperties"]):
        self._get_grouped_items_list().append(self)

        # Latest created item takes care of event handlers. Assign all of them to it.
        for event_name in self._event_names:
            dispatcher = self._get_event_handler(event_name)
            backend_prop: property = getattr(self._me_backend_class, event_name)
            backend_prop.fset(self, dispatcher)
            func_name = f"on_{event_name.lower()}"
            instance_event_handler = getattr(self, func_name)
            cls_event_handler = getattr(base_class_with_default_event_funcs, func_name)
            if instance_event_handler.__func__ is not cls_event_handler:
                # Method has actually been overloaded.
                prop: property = getattr(base_class_with_default_event_funcs, event_name)
                prop.fset(self, instance_event_handler)

    @property
    def Events(self) -> dict[str, EventHandlerMap]:  # noqa: Function name should be lowercase
        """
        Returns events of all instances linked to the unique element.
        """
        root_key = self._internal_id()
        result = self._grouped_event_handler.get(root_key)

        if result is None:
            return {}

        return result

    def _internal_id(self) -> Any:
        raise NotImplementedError("_internal_id has to be definded in a subclass.")

    def _get_grouped_items_list(self) -> list["MultiEventProperties"]:
        root_key = self._internal_id()
        instances_grouped = self._grouped_items.get(root_key)
        if instances_grouped is None:
            instances_grouped = self._grouped_items[root_key] = []
        return instances_grouped

    def _get_event_handler(self, event_name: str) -> EventHandlerMap:
        """
        Returns the generic event handler by the effective internal id of the element.
        """
        root_key = self._internal_id()

        events_dict = self._grouped_event_handler.get(root_key)
        if events_dict is None:
            events_dict = self._grouped_event_handler[root_key] = {
                event_name: EventHandlerMap(event_name, self._event_args_count)
            }

        event_handler = events_dict.get(event_name)
        if event_handler is None:
            event_handler = events_dict[event_name] = EventHandlerMap(event_name, self._event_args_count)

        return event_handler


class EventSupportBase:
    """
    Base class for classes which support event decorators tied to UI elements.
    """
    _UIELEMENT_EVENTLIST_ATTRNAME = "__extools_events"

    def __init__(self):
        self.__trigger_controls = []  # For keeping a reference only.

        mros = iter_mros(type(self), EventSupportBase)
        for attr_name, event_handler_func in iter_merged_class_members(mros):
            # Check all attributes of the object

            if not callable(event_handler_func):
                continue

            if not hasattr(event_handler_func, self._UIELEMENT_EVENTLIST_ATTRNAME):
                continue

            event_list: tuple[Any, ...] = getattr(event_handler_func, self._UIELEMENT_EVENTLIST_ATTRNAME)

            for binding in event_list:
                # Unpack data
                cls, event_str, params, handler_arg_count = binding

                # Create the instance of the UI element class
                instance = cls(self, *params)

                # Getting property from class
                event_prop = getattr(cls, event_str)

                # Manually trigger setter for instance and set to event handler function.
                event_prop.fset(instance, ClassMethodHandler(event_handler_func, self, instance))

                # Keep a reference to avoid destruction.
                self.__trigger_controls.append(instance)

    @classmethod
    def create_event_decorator(cls,
                               widget_cls: Type,
                               event_name: str,
                               args: tuple[Any, ...],
                               handler_arg_count) -> Callable[[Callable[P, R]], Callable[P, R]]:
        def decorator(func: Callable[P, R]) -> Callable[P, R]:
            # Event list is being bound to the function attributes during decorator time.
            events = getattr(func, cls._UIELEMENT_EVENTLIST_ATTRNAME, None)

            if events is None:
                events = []
                setattr(func, cls._UIELEMENT_EVENTLIST_ATTRNAME, events)

            events.append((widget_cls, event_name, args, handler_arg_count))
            return func

        return decorator


class Handler:
    """
    Wrapper for functions or bound methods without flexible argument count.
    Only arguments are passed which are supported by the handler signature.
    """
    def __init__(self, event_handler_func: Callable[[], None]):
        self.handler_func = event_handler_func
        self.handler_num_args, is_class_method = callable_args_info(event_handler_func)
        if is_class_method:
            raise TypeError("Don't pass unbound class methods as event handler.")

    def __call__(self, *args):
        call_num_args = len(args)

        if call_num_args < self.handler_num_args:
            raise RuntimeError(f"Event handler got called with to few arguments."
                               f" Got only {call_num_args} but {self.handler_func} expects {self.handler_num_args}.")

        safe_call(self.handler_func, *args[:self.handler_num_args])

    def __repr__(self):
        return f"{type(self).__name__}({self.handler_func!r}[{self.handler_num_args}])"


class ClassMethodHandler:
    """
    Wrapper for class methods without arguments. Only argument passed is the instance itself.
    Extra arguments are dropped.
    """
    def __init__(self, class_method: Callable, event_support_base: EventSupportBase, ui_element):
        self.class_method = class_method
        self.self_base = event_support_base
        self.ui_element = ui_element

        num, is_cm = callable_args_info(class_method)
        if not is_cm:
            raise TypeError("No class method detected: " + repr(class_method))

        self.num_args = num - 1  # Num args after self parameter

    def __call__(self, instance, *args):
        safe_call(self.class_method, self.self_base, *[self.ui_element, args][:self.num_args])

    def __repr__(self):
        return f"{type(self).__name__}({self.class_method!r})"
