#!/usr/bin/env python3
# -*- coding: utf-8 -*---------------------------------------------------------
# SPDX-FileCopyrightText: 2026 Adrian Sausenthaler
# SPDX-License-Identifier: MIT
# Project: ExTools
# Licensed under the MIT License.
# -----------------------------------------------------------------------------

"""
Standalone and locally runnable examples for Fields:
- Using FieldsBase and subclasses for standardized schemes
- Defining various types of Fields
- Reading values
- Changing values
- Validators
- Subscribing to changes
"""

from time import sleep
from enum import IntEnum, auto

from extools.fields import FieldsBase, BoundField, fields
from extools.fields.basic import StrField, IntField, BoolField, ChoiceField, EnumField


# A basic validator. Can modify a value or just pass it back to the setter function..
# May raise an exception if a value is invalid and has to be handled on the setter.
def adults_only(age: int) -> int:
    if age < 18:
        raise ValueError("Must be 18 or older!")
    return age


# Define a simple ChoiceField of a specific subtype
# The default validator only accepts items found in CHOICES
class ProgrammerCertification(ChoiceField[str]):
    CHOICES = "AV Associate", "ECS", "ECP", "EAP"


# More professional enum approach with EnumField
class Skills(IntEnum):
    NONE = auto()
    SOME = auto()
    ALL = auto()


# Basic example to define Fields directly on a class
class Programmer(FieldsBase):
    # Fields may have a specific validator function which converts/sanitizes a value or even throws an error.
    name = StrField(value_set_validator=str.capitalize)
    age = IntField(value_set_validator=adults_only)
    cool = BoolField(default=False)
    certification = ProgrammerCertification(default=ProgrammerCertification.CHOICES[0])
    skills = EnumField(Skills, default=Skills.NONE)

    def __init__(self):
        FieldsBase.__init__(self)


# You can define fields in a class and specialize it with subclassing:
class SomethingStandardFields(FieldsBase):
    name = StrField(value_set_validator=str.capitalize)
    age = IntField(value_set_validator=adults_only)

    def __init__(self):
        FieldsBase.__init__(self)


# Now specialize a subtype:
class SomethingBasedOnStandards(SomethingStandardFields):
    # Just add extra fields or replace them.
    certified = BoolField(default=True)
    name = StrField(default="David", value_set_validator=str.capitalize)


# Create an actual instance.
p = Programmer()


def new_age_set(new_age: int):
    print("Someone set a new age of", new_age)


def new_age_func2(new_age: int):
    print("Another function listening to age changes:", new_age)


def age_updated(age: int):
    print("Age updated:", age)


# Attach one or more event handlers on value changes
p.age.on_changed(new_age_set)
p.age.on_changed(new_age_func2)

# update events get fired even when the ne wvalue
p.age.on_updated(age_updated)


def print_field(f: BoundField):
    print(f, "current value:", f.value)


# Field information
print_field(p.name)
#  > BoundField(StrField('name', def=None) of <__main__.Programmer object at 0x7ff03af1ecf0>) current value: None

print_field(p.certification)
#  > BoundField(ProgrammerCertification('certification', default='AV Associate') of <__main__.Programmer object at 0x7ff03af1ecf0>) current value: AV Associate


# Test a sanitizing validator
p.name.value = "tom"
print(p.name.value)
#  > Tom

# Trigger event handlers by assigning a value
p.age.value = 24
#  > Someone set a new age of 24
#  > Another function listening to age changes: 24
#  > Age updated: 24

p.age.value = 24  # Not a change, but an update
#  > Age updated: 24


# Create an exportable function for changing the value
new_age_setter = p.age.create_setter_func()
new_age_setter(30)
#  > Someone set a new age of 30
#  > Another function listening to age changes: 30
#  > Age updated: 30


# Bind a specific value to the exported function.
age_set_old = p.age.create_setter_func(40)

# Call the function anywhere
age_set_old()
# Someone set a new age of 40
# Another function listening to age changes: 40
# Age updated: 40


# p.age.value = 16  # ValueError: Must be 18 or older!

p.certification.value = "EAP"
print(p.certification.value)
#  > EAP

# Track age of values. A value may be required to be quite up to date and a query function can read the age attribute.
print("age before:", p.certification.age)
#  > age before: 3.600000127335079e-06
sleep(1)
print("age after:", p.certification.age)
#  > age after: 1.001129000000219

# p.certification.value = "Guru"
# ValueError: Invalid value for ProgrammerCertification: 'Guru'

print("Cool?", p.cool.value)
p.cool.value = BoolField.TOGGLE_VALUE
print("Cool now?", p.cool.value)

# Testing enums
print(p.skills.value)  # 1
p.skills.value = Skills.SOME

# Looks like an integer:
print(p.skills.value)  # 2

# But it's an enum member
print(type(p.skills.value))  # <enum 'Skills'>


print(p.skills.value == Skills.SOME)  # True

# List fields of class
for f in fields(Programmer):
    print(f)

# List bound fields of instance
for f in p.fields():
    print(f)
