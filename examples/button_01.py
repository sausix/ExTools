#!/usr/bin/env python3
# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
We're using advanced classes which are derived from the classes in extronlib.ui.
Nothing special yet. You can use it just like you're used to.
- Using ExTools' subclasses of Button and UIDevice
- Creating multiple instances to the same Button
- Independently assigning event handlers
- Skipping event handler arguments if not needed.
- Checking Events property for all active event handler functions
"""

from extools.ui import Button, UIDevice


# Define a panel
ui = UIDevice("Panel")  # extools.ui.UIDevice

# Define a button
my_button = Button(ui, "my_button")  # extools.ui.Button


# Classic a callback function
def btn_pressed_classic(btn: Button, state: str):
    print("classic my_button", btn, state)


# Classic assignment
my_button.Pressed = btn_pressed_classic


# Now we create a second link to the SAME logical button "my_button".
my_button2 = Button(ui, "my_button")


# Another callback function
def btn_pressed_special():
    # Did you notice there are no arguments?
    # If we don't care about them then don't define them.
    # You can skip arguments from the right side.
    # Allows simple assignments to external functions without needing to wrap them.
    print("btn_pressed_special")


# We can just assign a different event handler to the new Button instance
my_button2.Pressed = btn_pressed_special
# Creating a second link to objects was possible without errors and warnings before but events
# of previous Button instances got lost.
# Now you can create multiple independend links to buttons without messing up event handlers.


# Each instance holds his own event handler.
# Implementation detail:
#   The event handler got wrapped by the Handler class to allow variable arguments.
print(my_button.Pressed)
# Handler(<function btn_pressed_classic at 0x0000022FE0FEDE80>[2])

print(my_button2.Pressed)
# Handler(<function btn_pressed_special at 0x0000022FDEB771C0>[2])


# Let's have a look at the assigned events.
# Both Button instances can be used independently and they only share the Events object.
# It can be used as read only overview:
print("\nEvents of my_button:")
for eventname, events in my_button.Events.items():
    if not len(events):
        continue
    print(f"  - {eventname} ({len(events)}):")
    for obj, event in events.items():
        print("    -", obj, "->", event)


# Events of my_button:
# - Pressed (2):
#   - Button(Panel:my_button/1 at 1935309616) -> Handler(<function btn_pressed_classic at 0x73594cf8>[2])
#   - Button(Panel:my_button/1 at 1935310032) -> Handler(<function btn_pressed_special at 0x73594ca8>[2])


# The other instance is pointing to the same logical Button. Same events.
print("\nEvents of my_button2:")
for eventname, events in my_button2.Events.items():
    if not len(events):
        continue
    print(f"  - {eventname} ({len(events)}):")
    for obj, event in events.items():
        print("    -", obj, "->", event)

# Events of my_button2:
#   - Pressed (2):
#     - Button(Panel:my_button/1 at 1935309616) -> Handler(<function btn_pressed_classic at 0x73594cf8>)
#     - Button(Panel:my_button/1 at 1935310032) -> Handler(<function btn_pressed_special at 0x73594ca8>)


# When pushing a button on the UI:
#
# classic menu_page1 Button(Panel:menu_page1/1 at 1935309616) Pressed
# btn_pressed_special Button(Panel:menu_page1/1 at 1935310032) Pressed
