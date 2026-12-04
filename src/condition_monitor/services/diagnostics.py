"""Rule-based fault diagnosis from extracted features.

Rules are deliberately simple and transparent, following widely taught vibration
analysis heuristics. Each finding carries a confidence-free severity so it can be
reviewed by an analyst.
"""

from dataclasses import dataclass

from condition_monitor.services import iso10816
from condition_monitor.services.signal import Features


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str  # info | warning | critical
    message: str


def diagnose(f: Features, group: str, foundation: str) -> tuple[str, list[Finding]]:
    findings: list[Finding] = []
    zone = iso10816.zone(f.velocity_rms_mm_s, group, foundation)
    _, bc, cd = iso10816.limits(group, foundation)

    if zone == "C":
        findings.append(
            Finding(
                "ISO_ZONE_C",
                "warning",
                f"Overall velocity {f.velocity_rms_mm_s:.2f} mm/s is in zone C: plan maintenance.",
            )
        )
    elif zone == "D":
        findings.append(
            Finding(
                "ISO_ZONE_D",
                "critical",
                f"Overall velocity {f.velocity_rms_mm_s:.2f} mm/s is in zone D: damage likely.",
            )
        )

    significant = f.order_1x_mm_s > 0.5 * bc
    if significant and f.order_1x_mm_s >= 2 * max(f.order_2x_mm_s, f.order_3x_mm_s):
        findings.append(
            Finding(
                "UNBALANCE",
                "warning",
                f"Dominant 1x running speed ({f.order_1x_mm_s:.2f} mm/s) suggests unbalance.",
            )
        )
    if f.order_2x_mm_s > 0.5 * bc and f.order_2x_mm_s >= 0.5 * f.order_1x_mm_s:
        findings.append(
            Finding(
                "MISALIGNMENT",
                "warning",
                f"High 2x component ({f.order_2x_mm_s:.2f} mm/s) relative to 1x suggests "
                "misalignment.",
            )
        )
    if f.order_3x_mm_s > 0.5 * bc and f.order_3x_mm_s >= 0.5 * f.order_1x_mm_s:
        findings.append(
            Finding("LOOSENESS", "info", "Elevated 3x harmonic may indicate mechanical looseness.")
        )

    if f.envelope_noise > 0:
        if f.envelope_bpfo > 4 * f.envelope_noise:
            findings.append(
                Finding(
                    "BEARING_OUTER_RACE",
                    "critical" if f.kurtosis > 4 else "warning",
                    "Envelope spectrum peak at BPFO indicates an outer race defect.",
                )
            )
        if f.envelope_bpfi > 4 * f.envelope_noise:
            findings.append(
                Finding(
                    "BEARING_INNER_RACE",
                    "critical" if f.kurtosis > 4 else "warning",
                    "Envelope spectrum peak at BPFI indicates an inner race defect.",
                )
            )
    if f.kurtosis > 6 and not any(x.code.startswith("BEARING") for x in findings):
        findings.append(
            Finding(
                "IMPACTING",
                "warning",
                f"High kurtosis ({f.kurtosis:.1f}) indicates impacting; check bearings and gears.",
            )
        )
    return zone, findings
