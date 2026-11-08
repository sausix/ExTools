# -*- coding: utf-8 -*-

from extools.ui import Button, UIDevice


# Define a better panel structure
class MyUI(UIDevice):
    def __init__(self, device_alias: str, part_number: str | None = None):
        # Alwys initialize the backend.
        UIDevice.__init__(self, device_alias, part_number)

        # A button is usually located right on a panel. So let's also keep it's reference in the panel environment.
        # Attributes of a class instance should always be created in the __init__.
        self.btn_admin = self.Button("btn_admin")

        # We can assign a callable without any argument. A lambda for example as shortcut.
        # Event handler signatures required a fixed count of arguements before.
        self.btn_admin.Pressed = lambda: print("Entering admin settings...")

        # So panels can be identical but also different. Let's onnly allow panel1 having admin functions.
        self.btn_admin.SetVisible(device_alias == "panel1")

    # Button also features some decorators related to their events directly.
    # No more strings for event addressing!
    # We can simply chain event decorators.
    @Button.pressed("btn1")
    @Button.released("btn1")
    def do_something(self, btn, state):
        print("btn1, self:", self, "btn:", btn, "state:", state)
        print(btn.Events)

    # We can also omit arguments if not needed.
    # We don't care about state because we only expect a push.
    @Button.pressed("btn2")
    def btn2_pressed(self, btn):
        print("btn2, self:", self, "btn:", btn)

    # We can also omit all arguments if not needed.
    # "self" is always required to access the UI class.
    @Button.pressed("btn3")
    def btn3_pressed(self):
        print("btn3, self:", self)


# Now we can instantiate a single panel or even more.
# Each panel has its own namespace and independent logic.
panel1 = MyUI("panel1")
# panel2 = MyUI("panel2")


# You can access the elements through the instance.
# But you should put logic in the UI class if possible.
panel1.btn_admin.SetText("btn_admin of Panel1")
# panel2.btn_admin.SetVisible(False)

# Each extools.ui.UIDevice instance has some shortcuts to UI elements.
# You can call the `Button` function on it:
some_button = panel1.Button("some_button")
# Equivalent to:
# some_button = Button(panel1, "some_button")


# Unneeded arguments can also be omitted on regular event assignments.
# def push_action(btn, state):
# def push_action(btn):
def push_action():
    print("some_button.Pressed")


some_button.Pressed = push_action
