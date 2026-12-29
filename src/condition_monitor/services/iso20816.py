"""Evaluation zones for broad-band velocity on bearing housings (mm/s RMS), after ISO 20816-3.

Zone A: newly commissioned machines
Zone B: unrestricted long-term operation
Zone C: restricted operation, plan maintenance
Zone D: vibration severe enough to cause damage

ISO 20816-3 replaced ISO 10816-3 in 2022 and kept these boundaries. The 2026 edition adds a
group for machines of 15 kW or less, which is not included here: set the limits of such an
asset from the standard, the manufacturer or its own history.
"""

from collections.abc import Sequence
from typing import Literal

MachineGroup = Literal["group1", "group2"]
Foundation = Literal["rigid", "flexible"]
Limits = tuple[float, float, float]  # A/B, B/C and C/D boundaries

LIMITS: dict[tuple[str, str], Limits] = {
    ("group1", "rigid"): (2.3, 4.5, 7.1),  # large machines above 300 kW
    ("group1", "flexible"): (3.5, 7.1, 11.0),
    ("group2", "rigid"): (1.4, 2.8, 4.5),  # medium machines, 15 - 300 kW
    ("group2", "flexible"): (2.3, 4.5, 7.1),
}

LOW_SPEED_HZ = 10.0  # 600 r/min


def limits(group: str, foundation: str, custom: Sequence[float] | None = None) -> Limits:
    """The boundaries of a machine class, unless the machine has its own."""
    if custom:
        ab, bc, cd = custom
        return ab, bc, cd
    try:
        return LIMITS[(group, foundation)]
    except KeyError as exc:
        raise ValueError(f"unknown machine class {group}/{foundation}") from exc


def zone(velocity_rms: float, boundaries: Limits) -> str:
    ab, bc, cd = boundaries
    if velocity_rms < ab:
        return "A"
    if velocity_rms < bc:
        return "B"
    if velocity_rms < cd:
        return "C"
    return "D"


def frequency_band(shaft_hz: float) -> tuple[float, float]:
    """Slow machines vibrate below 10 Hz, so their band starts at 2 Hz."""
    return (2.0 if shaft_hz < LOW_SPEED_HZ else 10.0), 1000.0
