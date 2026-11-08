## HTTP reference implementation

This tool was AI generated in a rush while finally implementing ExTools at my first customer. More testing and improvements will follow.


`extools.http.FieldServer` serves a single self-contained HTML resource and a JSON API using only standard-library sockets and an Extron Timer. No threads, third-party packages or external browser resources are required. Keep `http/index.html` in the deployed sources alongside `__init__.py`.

`main.py` enables automatic instance discovery and starts port 8080. Open `http://PROCESSOR-IP:8080/`. Startup failures are printed without aborting the rest of the application. Register additional FieldsBase instances with `http_server.register("Unique label", instance)` before starting. Automatic registration covers FieldsBase and DeviceIO; arbitrary object attributes are never remotely accessible.

The UI filters instances/fields, refreshes every two seconds, preserves active edits and sends values using BoundField.value. Read-only values cannot be written; write-only values are never read. String values use plain text; other inputs use JSON, including true/false and null. Unsupported value types are displayed as representations and are not editable. Values shown after sending are local Field state, not confirmation of physical device feedback. Field validators and existing command handlers remain authoritative; existing send-handler logging may report failures independently of the HTTP response.

API: GET `/api/instances`; POST `/api/set` with application/json containing `instance`, `field`, `value`. Errors return JSON. No CORS support is enabled. This initial diagnostic server has no authentication or TLS: expose it only on a trusted control network. Remote writes execute real device commands. Stop it with `http_server.stop()`.

Socket processing is nonblocking, limited to eight clients, 32 KiB requests and five-second client lifetimes. Each timer tick accepts at most one client and processes one chunk per client. Field setters run synchronously in the timer callback, so slow driver handlers can still delay controller work. No subscriptions are installed and no automatic device polling is performed. Enum/bytes/custom value editing is deferred.

For a desktop harness use `start(use_timer=False)` and call `tick()` repeatedly from your own loop. Hardware deployment is still required to validate socket availability, Timer scheduling, resource paths and firewall settings in the isolated Extron runtime. Useful feedback: startup output, processor/runtime version, browser API errors and full tracebacks.

## Automatic inventory

FieldsBase and DeviceIO register themselves after their base initialization. The inspector discovers existing and subsequently created instances on each request. DeviceIO objects without their own Fields expose their connection Fields. Instances appear once by identity; optional explicit registration assigns a friendly label. Automatic labels contain the class and process-local identity and change after a restart. Constructors must call their base initializers. Plain objects such as ShellyDimDevice currently implement neither base and are excluded.

The registry deliberately retains instances, including slotted objects, without relying on weakref support in the controller runtime. For dynamically discarded objects call `extools.registry.untrack(instance)`; normal fixed installation objects remain registered for the program lifetime.

The initial explicit registration of a ShellyDimDevice caused GET /api/instances to fail because it has no fields() method. main.py now uses automatic discovery; explicit registration rejects unsupported objects immediately.

## Device cards and controls

The API now separates stable request IDs from readable instance names. FieldsDevice.name is used as the card title. DeviceIO cards embed their connection type, parameters (connection repr) and status in a contrasting panel; owned connections are omitted from the standalone list. Independent connections remain visible without a Field table. BoolField controls have True/False buttons, ChoiceField and EnumField controls have selectors, and numeric/string Fields have typed inputs. Enum selectors submit enum values through the existing validator.

A direct read of the deployed API returned HTTP 200 during investigation of “Failed to fetch”; the browser-specific failure was not reproduced. The UI now reports the exact endpoint and connection guidance. Socket and request exceptions are logged with tracebacks. Polling uses an explicit callback rather than passing setInterval arguments into the force-refresh flag. Reload the page after deployment to load the updated interface.

## Push updates

The browser uses EventSource at /api/events (Server-Sent Events), with automatic reconnect and an initial snapshot. Field updates and instance inventory changes increment a shared revision; the socket service coalesces updates into snapshots, without browser polling or per-field subscriptions. Streams send heartbeats every 15 seconds, cap pending data to one snapshot per client, and reserve half the eight socket slots for ordinary requests. A slow reader can still delay its own updates. Closing the server closes streams. The one-second browser timer updates relative time labels locally and sends no requests.

Read/write Fields on DeviceIO instances show an information tooltip for absent Send/Receive handlers. ReadOnly and WriteOnly Fields do not show this notice. Connection cards expose structured parameters, a connection status dot, activity timestamps and active timeout warnings only. Activity timestamps are estimated wall-clock times from monotonic activity records and the controller clock. Yellow indicates execution of Connect; a synchronous blocking Extron Connect call can prevent the HTTP timer from displaying the transient yellow state until it returns.


Connection rows show auto reconnect (including its configured delay) and socket keepalive flags for stream connections. The status dot is drawn with CSS to avoid font/encoding substitution. Field information uses Unicode escapes for the information emoji. Missing direct handler notices follow access rights: ReadOnly checks Receive, WriteOnly checks Send, RW checks both. Notices describe direct links only; indirect updates are not inferred.


## Read-only server

`StatusServer(port=8080, readonly=True)` hides the Control column and disables all remote Field writes. POST /api/set returns HTTP 403 before resolving or changing any Field, including for manually constructed requests. GET and SSE remain available. The default `readonly=False` preserves existing editing behavior. This option applies to this server only; local application code can still change Fields normally.
