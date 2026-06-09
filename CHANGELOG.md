# Changelog of ExTools


## 0.0.3 (2026-06-10)
- Seperated `extools.connections` from `DeviceIO`.
- Connections now have fields `rx_timeout` and `tx_timeout`.
- `VirtualDeviceConnection`, `VirtualProjector` for testing drivers and for demos.
- DeviceIO now has direct `send` and `send_text` methods piped directly to the connection.
- DeviceIO now supports overridable methods `on_rx_timeout` and `on_tx_timeout` from underlaying connection instance.
- DeviceIO now has direct access to the fields `rx_timeout`, `tx_timeout` and `connected` from underlaying connection instance.
- Custom `FieldsDevice.packet_to_fields` overload to intercept current query responses.
- Renamed some methods
- Updated examples


## 0.0.2 (2026-05-26)
- DeviceConnection and subclasses:
  - Are now a FieldsDevices and features a BoolField "connected".
  - New properties `last_rx` and `last_tx` returning a float can be used to determine timeout handling.
- Fields:
  - New property `age` signaling the age of the locally known Field's value for planning reqeries of values.
  - Added properties `name` and `access` to `BoundField`.
  - Renamed TypeVar `T` to `FieldValueType` for better understandable IntelliSense info. 
  - `Field.receive` decorator now accepting optional `query` argument.
  - `BoundField.received_value` argument `is_live_change` now defaulting to `True`.
  - `BoolField` assignments now support narrowing down from some well known values: `"0", "false", "no", "n"` to `bool`.
  - `FieldsDevice.get_next_query_field`
- Added `variables.VariableStore`
- Packetizer: `CRLF`
- Updated examples
- Bugfixes, improvements


## 0.0.1 (2026-05-15)
- Added fields
- Added packetizers
- Added connections
- Added device interfaces
- Added example usages
- Added Panasonic projector driver draft
