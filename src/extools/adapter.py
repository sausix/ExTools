# -*- coding: utf-8 -*-
from extronlib.interface import RelayInterface


class MultiRelay:
    """Acts as a single relay but interfaces with multiple ones in parallel."""

    def __init__(self, master_relay: RelayInterface, *other_relays: RelayInterface):
        self._master_relay = master_relay
        self._other_relays = other_relays

    def Pulse(self, duration: float | int) -> None:
        self._master_relay.Pulse(duration)
        for o in self._other_relays:
            o.Pulse(duration)

    def SetState(self, State: int | str) -> None:
        self._master_relay.SetState(State)
        for o in self._other_relays:
            o.SetState(State)

    def Toggle(self) -> None:
        self._master_relay.Toggle()
        new_state = self._master_relay.State
        for o in self._other_relays:
            o.SetState(new_state)

    @property
    def State(self) -> str:
        return self._master_relay.State
