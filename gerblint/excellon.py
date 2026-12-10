"""
gerblint.excellon — Excellon NC Drill Parser & Annular Ring / Drill Linter
==========================================================================
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .gerber import GerberBoard


@dataclass
class DrillHit:
    x_mm: float
    y_mm: float
    diameter_mm: float
    tool: str


@dataclass
class DrillReport:
    hits: List[DrillHit] = field(default_factory=list)
    tools: Dict[str, float] = field(default_factory=dict)


def parse_excellon(text: str) -> DrillReport:
    rep = DrillReport()
    unit_mm = 1.0  # default metric unless INCH
    cur_tool: Optional[str] = None
    in_header = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(";"):
            continue
        if line == "M48":
            in_header = True
            continue
        if line in ("%", "M95"):
            in_header = False
            continue
        if line.startswith("INCH"):
            unit_mm = 25.4
            continue
        if line.startswith("METRIC"):
            unit_mm = 1.0
            continue
        mt = re.match(r"^(T\d+)(?:C([0-9.]+))?", line)
        if mt:
            tname = mt.group(1)
            if mt.group(2):
                rep.tools[tname] = float(mt.group(2)) * unit_mm
            else:
                cur_tool = tname
            continue
        if in_header:
            continue
        mxy = re.match(r"^X([+-]?[0-9.]+)Y([+-]?[0-9.]+)", line)
        if mxy and cur_tool in rep.tools:
            def dec(s: str) -> float:
                if "." in s:
                    return float(s) * unit_mm
                # Standard Excellon 3.3 metric (div 1000) or 2.4 inch (div 10000)
                scale = 1000.0 if unit_mm == 1.0 else 10000.0
                return (float(s) / scale) * unit_mm

            rep.hits.append(DrillHit(dec(mxy.group(1)), dec(mxy.group(2)), rep.tools[cur_tool], cur_tool))
    return rep


def check_drills_and_annular_rings(
    drills: DrillReport,
    board: Optional[GerberBoard] = None,
    *,
    min_drill_mm: float = 0.20,
    min_hole_wall_mm: float = 0.25,
    min_annular_ring_mm: float = 0.125,
) -> List[str]:
    issues: List[str] = []
    for idx, h in enumerate(drills.hits):
        if h.diameter_mm < min_drill_mm - 1e-6:
            issues.append(f"Drill #{idx} ({h.x_mm:.2f},{h.y_mm:.2f}) dia {h.diameter_mm:.3f}mm < {min_drill_mm:.3f}mm")
        for j in range(idx + 1, len(drills.hits)):
            h2 = drills.hits[j]
            wall = math.hypot(h2.x_mm - h.x_mm, h2.y_mm - h.y_mm) - (h.diameter_mm + h2.diameter_mm) / 2.0
            if wall < min_hole_wall_mm - 1e-6:
                issues.append(
                    f"Holes ({h.x_mm:.2f},{h.y_mm:.2f}) & ({h2.x_mm:.2f},{h2.y_mm:.2f}) wall {wall:.3f}mm < {min_hole_wall_mm:.3f}mm"
                )
        if board is not None and board.pads:
            # Find closest pad center within 0.05mm
            best = min(board.pads, key=lambda p: math.hypot(p.x - h.x_mm, p.y - h.y_mm))
            dist = math.hypot(best.x - h.x_mm, best.y - h.y_mm)
            if dist <= max(best.width_mm, best.height_mm) / 2.0:
                ring = (min(best.width_mm, best.height_mm) - h.diameter_mm) / 2.0
                if ring < min_annular_ring_mm - 1e-6:
                    issues.append(
                        f"Pad ({best.x:.2f},{best.y:.2f}) annular ring {ring:.3f}mm < {min_annular_ring_mm:.3f}mm"
                    )
    return issues
