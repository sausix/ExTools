# Changelog of ExTools

## 0.2.0 (2026-11-08)
- Stream connections:
  - Optional socket keepalive in constructor. Default on.
  - Fixed and tested socket keeplive on hardware.
- UI related fixes
- Integrated StatusServer (webserver) for FieldBase, DeviceConnection and DeviceIO
- Early released untested and unpolished modules in src/extools/ 
- Released some more examples which may not be up to date.


## 0.1.0 (2026-06-10)
- UI helper and enhancements
  - Bringing more object orientated programming (OOP) to Extron. May sound more complicated but simplifies many things and tasks. 
  - Extended classes `extools.ui.Button`, `extools.ui.Knob`, `extools.ui.Slider`, `extools.ui.Label`, `extools.ui.Level`:
    - UI objects now can have multiple and independent instances especially for the event handling. Each instance to a UI object handles its own set of event handlers.
    - Event handler function signatures also support having no arguments if they're not relevant anyway. You can trigger many functions directly and they don't especially need "`btn, str`" arguments.
    - No more external EventEx shenanigans for having multiple events. The multiple instance approach simplifies events.
    - `on_*` event methods as default for easy event mapping on subclasses.
  - Extended class `extools.ui.UIDevice`
    - Navigation functions and scheme for pages and popups.
    - Easy page and popup navigation by button names for subclasses by `NAV_MAPPING` dict definition.
    - Navigation history for allowing going back.
    - Shorthand functions to create UI element links directly bound to the UIDevice: `btn1 = panel1.Button("btn1")`.
  - Extended class `extools.ui.eBUSDevice`
    - Shorthand functions to create UI element links directly bound to the eBUSDevice: `btn1 = wallplate1.Button(1)`.
- Moved `DeviceIO` into `interfaces` package.
- `sequences.py` with examples.
- TCPConnection
    - Now supports socket based keepalive by default.
    - Removed inofficial, disfunctional `Error` handler.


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
