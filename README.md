# ExTools
Tools and application framework for Extrons ControlScript® projects.    
While most of the tools are specialized for the `ControlScript®` or `Global Scripter®` platform on `IP Link Pro` and `IP Link Pro xi` devices used by `Extron Authorized Programmers (EAP)`, some other tools are kept generic and work with standard `Python 3.11+` projects.

## Disclaimer
No software Warranty. THERE IS NO WARRANTY FOR THE SOFTWARE, TO THE EXTENT PERMITTED BY APPLICABLE LAW.  

`ExTools` are not officially supported by [Extron](https://www.extron.com). If you are new to `ControlScript®` then don't use `ExTools` and stick to the standards you learned during `EAP` certification.  
Do not contact Extron support on any issues using ExTools!

## Why?
While `ExTools` encourages you to make more use of object orientated programming the benefit is to simplify common practices and tasks for you.  
Some concepts introduced during EAP are a bit painful especially for advanced Python programmers:
- Variable handling
- Drivers
- Connecting events
- Reusing common control logic

## Features (so far)
- Fields
- Device interfaces
- Packetizers
- Connections

See [examples](examples) folder to learn about some concepts and their benefits. 

## Roadmap
- Fields everywhere
- Project variables with fields
- Add UI tools with field support
- Many more ideas


## How to use in `ControlScript®`
Put the `src/extools` directory into the `src/` directory of your application directory structure.  
Don't put it within `src/modules/` so this project allows a neutral import path like `from extools.fields import Field` even for non Extron projects.
