"""
gerblint.gerber — Pure-Python RS-274X Gerber Parser & Copper DRC
===================================================================
Parses RS-274X extended codes (``%MO*``, ``%FS*``, ``%ADD*``), track draws
(``D01``), moves (``D02``), pad flashes (``D03``), and checks trace width &
pad-to-pad clearance in millimeters.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass
class Aperture:
    code: int
    shape: str  # C | R | O | P
    width_mm: float
    height_mm: float


@dataclass
class TraceSeg:
    x1: float
    y1: float
    x2: float
    y2: float
    width_mm: float


@dataclass
class PadFlash:
    x: float
    y: float
    width_mm: float
    height_mm: float
    shape: str


@dataclass
class GerberBoard:
    unit_mm: float = 1.0
    traces: List[TraceSeg] = field(default_factory=list)
    pads: List[PadFlash] = field(default_factory=list)

    @property
    def bounds(self) -> Tuple[float, float, float, float]:
        xs: List[float] = []
        ys: List[float] = []
        for t in self.traces:
            r = t.width_mm / 2
            xs.extend((t.x1 - r, t.x1 + r, t.x2 - r, t.x2 + r))
            ys.extend((t.y1 - r, t.y1 + r, t.y2 - r, t.y2 + r))
        for p in self.pads:
            rx, ry = p.width_mm / 2, p.height_mm / 2
            xs.extend((p.x - rx, p.x + rx))
            ys.extend((p.y - ry, p.y + ry))
        if not xs:
            return (0.0, 0.0, 0.0, 0.0)
        return (min(xs), min(ys), max(xs), max(ys))


def _decode_coord(raw: str, int_d: int, dec_d: int, trailing_zero: bool, scale_mm: float) -> float:
    sign = -1 if raw.startswith("-") else 1
    digits = raw.lstrip("+-")
    if "." in digits:
        return sign * float(digits) * scale_mm
    total_d = int_d + dec_d
    if trailing_zero:
        digits = digits.ljust(total_d, "0")
    else:
        digits = digits.rjust(total_d, "0")
    val = int(digits) / (10 ** dec_d)
    return sign * val * scale_mm


def parse_gerber(text: str) -> GerberBoard:
    unit_scale = 1.0  # 1.0 = mm, 25.4 = inch
    int_d, dec_d = 4, 6
    trailing_zero = False
    apertures: Dict[int, Aperture] = {}
    cur_ap: Optional[Aperture] = None
    cur_x = cur_y = 0.0
    board = GerberBoard()

    # Normalize commands split by '*' while preserving extended '%' blocks cleanly
    cleaned = re.sub(r"[\r\n]", "", text)
    pos = 0
    cmds: List[str] = []
    while pos < len(cleaned):
        if cleaned[pos] == "%":
            end = cleaned.find("%", pos + 1)
            if end == -1:
                break
            cmds.append(cleaned[pos: end + 1])
            pos = end + 1
        else:
            end = cleaned.find("*", pos)
            if end == -1:
                break
            cmds.append(cleaned[pos: end])
            pos = end + 1

    for cmd in cmds:
        if cmd.startswith("%") and cmd.endswith("%"):
            inner = cmd[1:-1].rstrip("*")
            if inner == "MOMM":
                unit_scale = 1.0
            elif inner == "MOIN":
                unit_scale = 25.4
            elif inner.startswith("FS"):
                trailing_zero = "T" in inner[2:4]
                m = re.search(r"X(\d)(\d)Y(\d)(\d)", inner)
                if m:
                    int_d, dec_d = int(m.group(1)), int(m.group(2))
            elif inner.startswith("ADD"):
                m = re.match(r"ADD(\d+)([A-Za-z]),([0-9.]+)(?:X([0-9.]+))?", inner)
                if m:
                    code = int(m.group(1))
                    shape = m.group(2).upper()
                    w = float(m.group(3)) * unit_scale
                    h = float(m.group(4)) * unit_scale if m.group(4) else w
                    apertures[code] = Aperture(code, shape, w, h)
            continue

        if cmd == "M02":
            break
        m_ap = re.match(r"(?:G54)?D(\d+)$", cmd)
        if m_ap and int(m_ap.group(1)) >= 10:
            cur_ap = apertures.get(int(m_ap.group(1)))
            continue

        mx = re.search(r"X([+-]?\d+(?:\.\d+)?)", cmd)
        my = re.search(r"Y([+-]?\d+(?:\.\d+)?)", cmd)
        md = re.search(r"D0?([123])", cmd)
        nx = _decode_coord(mx.group(1), int_d, dec_d, trailing_zero, unit_scale) if mx else cur_x
        ny = _decode_coord(my.group(1), int_d, dec_d, trailing_zero, unit_scale) if my else cur_y
        dcode = int(md.group(1)) if md else 2

        if dcode == 1 and cur_ap is not None:
            board.traces.append(TraceSeg(cur_x, cur_y, nx, ny, cur_ap.width_mm))
        elif dcode == 3 and cur_ap is not None:
            board.pads.append(PadFlash(nx, ny, cur_ap.width_mm, cur_ap.height_mm, cur_ap.shape))
        cur_x, cur_y = nx, ny

    board.unit_mm = unit_scale
    return board


def check_gerber_drc(
    board: GerberBoard,
    *,
    min_trace_mm: float = 0.127,
    min_clearance_mm: float = 0.127,
) -> List[str]:
    issues: List[str] = []
    for idx, t in enumerate(board.traces):
        if t.width_mm < min_trace_mm - 1e-6:
            issues.append(f"Trace #{idx} width {t.width_mm:.3f}mm < fab minimum {min_trace_mm:.3f}mm")
    # Pairwise pad-to-pad clearance check (exact Euclidean distance minus radii)
    for i in range(len(board.pads)):
        p1 = board.pads[i]
        r1 = max(p1.width_mm, p1.height_mm) / 2.0
        for j in range(i + 1, len(board.pads)):
            p2 = board.pads[j]
            r2 = max(p2.width_mm, p2.height_mm) / 2.0
            gap = math.hypot(p2.x - p1.x, p2.y - p1.y) - (r1 + r2)
            if gap < min_clearance_mm - 1e-6:
                issues.append(
                    f"Pad ({p1.x:.2f},{p1.y:.2f}) and ({p2.x:.2f},{p2.y:.2f}) clearance {gap:.3f}mm < {min_clearance_mm:.3f}mm"
                )
    return issues
