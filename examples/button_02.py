# -*- coding: utf-8 -*-

from extools.ui import Button, UIDevice


# Define a panel
ui = UIDevice("Panel")


# Now we introduce specializing a Button with subclassing.
# Specializing and overloading event handler methods with subclassing is a common pattern in OOP.
class CustomButton(Button):
    """
    A specialized subclass of Button.
    Not really that special yet.
    """

    # Just overload methods which are needed.
    # We don't really need the arguments `button` and `state` anymore.
    def on_pressed(self):
        print("CustomButton.on_pressed")

    def on_released(self):
        print("CustomButton.on_released")


# Now Instantiate the button like it was a regular one.
my_custom_button = CustomButton(ui, "my_custom_button")


# Now a more practical example of custom Button subclass
class SoundButton(Button):
    """
    Plays a specific sound on press
    """
    def __init__(self, panel: UIDevice, ID: int | str, soundfile: str):
        # We now also redefine the __init__ method for a custom arguments and further initialization.

        # Always also initialize the super classes so they can do their regular work.
        Button.__init__(self, panel, ID)

        # Remember some things right in the instance.
        self.panel = panel
        self.soundfile = soundfile

    def on_pressed(self):
        # Highlight the button
        self.SetState(1)

        print("Playing", self.soundfile)

        # Play the assigned soundfile on the panel.
        self.panel.PlaySound(self.soundfile)

    def on_released(self):
        # Un highlight the button
        self.SetState(0)


# Create a little sound board.
sound_btn1 = SoundButton(ui, "sound_btn1", "sound1.wav")
sound_btn2 = SoundButton(ui, "sound_btn2", "sound2.wav")
sound_btn3 = SoundButton(ui, "sound_btn3", "sound3.wav")
