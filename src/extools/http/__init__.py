"""Small, timer-driven HTTP inspector for explicitly registered FieldsBase objects."""
import json
import socket
from enum import Enum
from logging import getLogger
from time import monotonic, time
from pathlib import Path
from typing import Dict, List

from extronlib.system import Timer

from extools.fields import Field, FieldsBase
from extools.registry import instances, revision
from extools.connections import DeviceConnection
from extools.fields.basic import BoolField, IntField, FloatField, StrField, ChoiceField, EnumField

logger = getLogger(__name__)

DEBUG = True


class StatusServer:
    MAX_REQUEST = 32768
    MAX_CLIENTS = 8

    def __init__(self, host="0.0.0.0", port=8080, readonly=False):
        self.host, self.port = host, port
        self.readonly = bool(readonly)
        self.objects = {}
        self._socket = None
        self._clients: Dict[socket.socket, List[float | bytes | None]] = {}
        self._timer = None
        self._streams = {}
        self._page = Path(__file__).with_name("index.html").read_bytes()

    def register(self, name, instance):
        self._fields(instance)
        if name in self.objects:
            raise ValueError("Duplicate instance name: " + name)
        self.objects[name] = instance
        return instance

    @staticmethod
    def _fields(instance):
        if isinstance(instance, FieldsBase):
            return list(instance.fields())
        connection = getattr(instance, "connection", None)
        if isinstance(connection, FieldsBase):
            return list(connection.fields())
        raise TypeError("Only FieldsBase or DeviceIO instances can be inspected")

    def _inventory(self):
        objects = dict(self.objects)
        registered = {id(obj) for obj in objects.values()}
        for instance in instances():
            if id(instance) not in registered:
                key = "{} @ {:x}".format(type(instance).__name__, id(instance))
                objects[key] = instance
        return objects

    @staticmethod
    def _json_value(value):
        if isinstance(value, Enum):
            return StatusServer._json_value(value.value)
        return value

    def _connection_info(self, connection):
        status = {}
        for field in connection.fields():
            if field.access & Field.Access.ReadOnly:
                status[field.name] = self._json_value(field.value)
        parameters = {}
        for label, attr in (("host", "_host"), ("port", "_port"), ("protocol", "_protocol"),
                            ("serial", "_repr_data"), ("name", "_name"), ("encoding", "_encoding")):
            value = getattr(connection, attr, None)
            if value is not None:
                parameters[label] = value
        timestamps = {}
        for name in ("last_rx", "last_tx"):
            stamp = getattr(connection, name, None)
            timestamps[name] = None if stamp is None else time() - (monotonic() - stamp)
        return dict(type=type(connection).__name__, parameters=parameters, status=status,
                    connecting=getattr(connection, "_connecting", False),
                    flags=({"auto_reconnect": connection._auto_reconnect,  # noqa
                            "socket_keepalive": connection._keepalive}  # noqa
                           if hasattr(connection, "_auto_reconnect") else {}), **timestamps)

    def snapshot(self):
        inventory = self._inventory()
        embedded = {id(obj.connection) for obj in inventory.values()
                    if not isinstance(obj, DeviceConnection) and hasattr(obj, "connection")}
        result = []
        for key, instance in inventory.items():
            if isinstance(instance, DeviceConnection) and id(instance) in embedded:
                continue
            connection = instance if isinstance(instance, DeviceConnection) else getattr(instance, "connection", None)
            fields = []
            if isinstance(instance, FieldsBase) and not isinstance(instance, DeviceConnection):
                for field in instance.fields():
                    definition = field._field_def  # noqa
                    readable = bool(field.access & Field.Access.ReadOnly)
                    value = field.value if readable else None
                    choices = None
                    kind = "json"
                    if isinstance(definition, EnumField):
                        choices = [dict(label=member.name, value=self._json_value(member))
                                   for member in definition.enum_type]
                    elif isinstance(definition, ChoiceField):
                        choices = [dict(label=str(member), value=self._json_value(member))
                                   for member in definition.CHOICES]
                    elif isinstance(definition, BoolField):
                        kind = "bool"
                    elif isinstance(definition, (IntField, FloatField)):
                        kind = "number"
                    elif isinstance(definition, StrField):
                        kind = "string"
                    editable = choices is not None or value is None or type(value) in (str, int, float, bool, list, dict)
                    fields.append(dict(name=field.name, value=self._json_value(value), age=field.age,
                                       readable=readable, kind=kind, choices=choices,
                                       missing=([label for label, absent in
                                                 (("Send", bool(field.access & Field.Access.WriteOnly) and field._send_cls_func is None),
                                                  ("Receive", bool(field.access & Field.Access.ReadOnly) and not field._linked_receive_handlers)) if absent]
                                                if connection is not None else []),
                                       writable=not self.readonly and bool(field.access & Field.Access.WriteOnly) and editable))
            result.append(dict(readonly=self.readonly, id=key, name=getattr(instance, "name", key), type=type(instance).__name__,
                               connection=self._connection_info(connection) if connection is not None else None,
                               standalone=isinstance(instance, DeviceConnection), fields=fields))
        return result

    def start(self, use_timer=True):
        if self._socket is not None:
            return self
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind((self.host, self.port))
            listener.listen(self.MAX_CLIENTS)
            listener.setblocking(False)
            self._socket = listener
            if use_timer:
                self._timer = Timer(0.05, lambda *_: self.tick())
        except Exception:
            self.stop()
            listener.close()
            raise
        if DEBUG:
            print("ExTools HTTP listening on {}:{}".format(self.host, listener.getsockname()[1]))
        return self

    def stop(self):
        if self._timer is not None:
            self._timer.Stop()
            self._timer = None
        for client in list(self._clients):
            self._close(client)
        if self._socket is not None:
            self._socket.close()
            self._socket = None

    def _close(self, client):
        self._streams.pop(client, None)
        self._clients.pop(client, None)
        client.close()

    @staticmethod
    def _response(status, body, content_type="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, default=repr, allow_nan=False).encode("utf-8")
        return (
            "HTTP/1.1 {}\r\nContent-Type: {}; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n"
            "Cache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n\r\n").format(
                status, content_type, len(body)
        ).encode("ascii") + body

    def _route(self, method: str, path: str, headers, body):
        if method == "GET":
            if path == "/":
                return self._response("200 OK", self._page, "text/html")
            if path == "/api/instances":
                return self._response("200 OK", self.snapshot())
        if method == "POST":
            if path == "/api/set":
                if self.readonly:
                    return self._response("403 Forbidden", {"error": "Server is read-only"})
                # JSON-only requests prevent cross-origin HTML form submissions.
                if headers.get("content-type", "").split(";")[0].strip() != "application/json":
                    return self._response("415 Unsupported Media Type", {"error": "JSON required"})
                data = json.loads(body.decode("utf-8"))
                instance = self._inventory()[data["instance"]]
                field = next(f for f in self._fields(instance) if f.name == data["field"])
                field.value = data["value"]
                return self._response("200 OK", {"ok": True})
        return self._response("404 Not Found", {"error": "Unknown endpoint"})

    def tick(self):
        if self._socket is None:
            return
        if len(self._clients) < self.MAX_CLIENTS:
            try:
                client, _ = self._socket.accept()
                client.setblocking(False)
                self._clients[client] = [monotonic(), b"", None]
            except (BlockingIOError, socket.timeout):
                pass
        for client, state in list(self._clients.items()):
            try:
                if client in self._streams:
                    seen, heartbeat = self._streams[client]
                    if not state[2]:
                        if seen != revision():
                            state[2] = b"data: " + json.dumps(self.snapshot(), default=repr).encode("utf-8") + b"\n\n"
                            self._streams[client] = (revision(), monotonic())
                        elif monotonic() - heartbeat > 15:
                            state[2] = b": heartbeat\n\n"
                            self._streams[client] = (seen, monotonic())
                    if state[2]:
                        sent = client.send(state[2][:8192])
                        state[2] = state[2][sent:]
                    continue
                if monotonic() - state[0] > 5:
                    self._close(client)
                    continue
                if state[2] is not None:
                    sent = client.send(state[2][:8192])
                    state[2] = state[2][sent:]
                    if not state[2]:
                        self._close(client)
                    continue
                chunk = client.recv(4096)
                if not chunk:
                    self._close(client)
                    continue
                state[1] += chunk
                if len(state[1]) > self.MAX_REQUEST:
                    state[2] = self._response("413 Content Too Large", {"error": "Request too large"})
                    continue
                if b"\r\n\r\n" not in state[1]:
                    continue
                head, body = state[1].split(b"\r\n\r\n", 1)
                lines = head.decode("ascii").split("\r\n")
                method, path, version = lines[0].split()
                headers = {}
                for line in lines[1:]:
                    key, value = line.split(":", 1)
                    key = key.lower().strip()
                    if key in headers:
                        raise ValueError("Duplicate header")
                    headers[key] = value.strip()
                length = int(headers.get("content-length", "0"))
                if length < 0 or length > self.MAX_REQUEST - len(head) - 4 or "transfer-encoding" in headers:
                    raise ValueError("Unsupported request framing")
                if len(body) < length:
                    continue
                if method == "GET" and path == "/api/events":
                    # Reserve half the client slots for ordinary requests and commands.
                    if len(self._streams) >= self.MAX_CLIENTS // 2:
                        state[2] = self._response("503 Service Unavailable", {"error": "Too many event streams"})
                    else:
                        self._streams[client] = (-1, monotonic())
                        state[2] = (b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-cache\r\n"
                                    b"Connection: keep-alive\r\n\r\n")
                else:
                    state[2] = self._route(method, path, headers, body[:length])
            except (BlockingIOError, socket.timeout):
                continue
            except OSError:
                logger.exception("HTTP socket failure")
                self._close(client)
            except Exception as exc:
                logger.exception("HTTP request failed")
                state[2] = self._response("400 Bad Request", {"error": str(exc)})
