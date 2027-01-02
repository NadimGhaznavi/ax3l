# snake-lab/prototypes/e1/runtime.py — SelectedSimulator._setup, Replay
from collections.abc import Mapping

import numpy as np


def validate_config(config) -> list[str]: ...


class Replay:
    def append(self, transition: dict) -> None: ...
    def sample(self) -> Mapping[str, np.ndarray] | None: ...


def build_replay(config) -> Replay: ...
