"""ISO 10816-3 evaluation zones for broad-band velocity (mm/s RMS, 10-1000 Hz).

Zone A: newly commissioned machines
Zone B: unrestricted long-term operation
Zone C: restricted operation, plan maintenance
Zone D: vibration severe enough to cause damage
"""

from typing import Literal

MachineGroup = Literal["group1", "group2"]
Foundation = Literal["rigid", "flexible"]

# (A/B, B/C, C/D) boundaries in mm/s RMS
LIMITS: dict[tuple[str, str], tuple[float, float, float]] = {
    ("group1", "rigid"): (2.3, 4.5, 7.1),  # large machines 300 kW - 50 MW
    ("group1", "flexible"): (3.5, 7.1, 11.0),
    ("group2", "rigid"): (1.4, 2.8, 4.5),  # medium machines 15 - 300 kW
    ("group2", "flexible"): (2.3, 4.5, 7.1),
}


def limits(group: str, foundation: str) -> tuple[float, float, float]:
    try:
        return LIMITS[(group, foundation)]
    except KeyError as exc:
        raise ValueError(f"unknown machine class {group}/{foundation}") from exc


def zone(velocity_rms: float, group: str, foundation: str) -> str:
    ab, bc, cd = limits(group, foundation)
    if velocity_rms < ab:
        return "A"
    if velocity_rms < bc:
        return "B"
    if velocity_rms < cd:
        return "C"
    return "D"
