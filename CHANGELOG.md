# Changelog of ExTools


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
