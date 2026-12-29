# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""What the tests of a failed call's error text run in their helpers: errors that have no text.

A spawned helper imports this module by name, so everything a test installs lives here.
"""


class Mute:
    """A value without a ``repr``: an error made of it, such as ``KeyError(Mute())``, cannot be
    printed."""

    def __repr__(self):
        raise RuntimeError("this value has no repr")


class Stop(BaseException):
    """Not an ``Exception``: what ends a call from outside, as an interrupt does."""


def echo():
    """A helper function that returns its argument, and raises an error without text for 13."""

    def call(value):
        if value == 13:
            raise KeyError(Mute())
        return value

    return call


def refused():
    """A set-up that fails with an error without text."""
    raise KeyError(Mute())


def _refuse_to_load():
    raise KeyError(Mute())


class _Unloadable:
    def __reduce__(self):
        return (_refuse_to_load, ())


def unloadable():
    """A helper function whose result leaves the helper and fails, without text, when its owner
    loads it."""
    return lambda _value: _Unloadable()
