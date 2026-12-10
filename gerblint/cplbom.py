"""
gerblint.cplbom — BOM & Pick-and-Place (CPL) Linter + SVG Overlay Renderer
==========================================================================
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .excellon import DrillReport
from .gerber import GerberBoard


@dataclass
class BomItem:
    designator: str
    value: str
    footprint: str
    part_no: str


@dataclass
class CplItem:
    designator: str
    x_mm: float
    y_mm: float
    rot_deg: float
    layer: str


def _expand_refs(spec: str) -> List[str]:
    return [r.strip() for r in re.split(r"[\s,;]+", spec.strip()) if r.strip()]


def parse_bom_csv(text: str) -> Dict[str, BomItem]:
    reader = csv.DictReader(io.StringIO(text))
    items: Dict[str, BomItem] = {}
    for row in reader:
        norm = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        refs = norm.get("designator") or norm.get("reference") or norm.get("ref") or ""
        val = norm.get("comment") or norm.get("value") or ""
        fp = norm.get("footprint") or ""
        part = norm.get("lcsc") or norm.get("lcsc part") or norm.get("lcsc part #") or norm.get("mfr part") or ""
        for ref in _expand_refs(refs):
            items[ref] = BomItem(ref, val, fp, part)
    return items


def parse_cpl_csv(text: str) -> Dict[str, CplItem]:
    reader = csv.DictReader(io.StringIO(text))
    items: Dict[str, CplItem] = {}
    for row in reader:
        norm = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
        ref = norm.get("designator") or norm.get("ref") or ""
        if not ref:
            continue
        x_s = (norm.get("mid x") or norm.get("posx") or "0").rstrip("mm").strip()
        y_s = (norm.get("mid y") or norm.get("posy") or "0").rstrip("mm").strip()
        r_s = (norm.get("rotation") or norm.get("rot") or "0").rstrip("deg").strip()
        lay = (norm.get("layer") or norm.get("side") or "top").lower()
        items[ref] = CplItem(ref, float(x_s), float(y_s), float(r_s), lay)
    return items


def lint_bom_and_cpl(
    bom: Dict[str, BomItem],
    cpl: Dict[str, CplItem],
    board: Optional[GerberBoard] = None,
) -> List[str]:
    issues: List[str] = []
    for ref in sorted(set(cpl) - set(bom)):
        issues.append(f"CPL component {ref} missing from BOM CSV")
    for ref, bi in sorted(bom.items()):
        if not bi.part_no:
            issues.append(f"BOM entry {ref} ({bi.value}) missing LCSC/MFR part number")
        if ref not in cpl:
            issues.append(f"BOM component {ref} has no Pick-and-Place CPL entry")

    bx0, by0, bx1, by1 = board.bounds if board else (0.0, 0.0, 0.0, 0.0)
    has_bounds = board is not None and (bx1 > bx0 and by1 > by0)
    for ref, ci in sorted(cpl.items()):
        if not (0.0 <= (ci.rot_deg % 360.0) < 360.0):
            issues.append(f"Invalid rotation on {ref}: {ci.rot_deg}")
        if has_bounds and not (bx0 - 2.0 <= ci.x_mm <= bx1 + 2.0 and by0 - 2.0 <= ci.y_mm <= by1 + 2.0):
            issues.append(f"Component {ref} at ({ci.x_mm:.2f},{ci.y_mm:.2f}) falls outside board bounds ({bx0:.1f}..{bx1:.1f}, {by0:.1f}..{by1:.1f})")
    return issues


def render_svg_overlay(
    board: GerberBoard,
    drills: Optional[DrillReport] = None,
    cpl: Optional[Dict[str, CplItem]] = None,
) -> str:
    minx, miny, maxx, maxy = board.bounds
    if maxx <= minx:
        minx, miny, maxx, maxy = 0.0, 0.0, 50.0, 50.0
    pad = 4.0
    vb = f"{minx - pad:.2f} {miny - pad:.2f} {(maxx - minx) + 2 * pad:.2f} {(maxy - miny) + 2 * pad:.2f}"
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" style="background:#0f172a">',
    ]
    for t in board.traces:
        lines.append(
            f'  <line x1="{t.x1:.3f}" y1="{t.y1:.3f}" x2="{t.x2:.3f}" y2="{t.y2:.3f}" '
            f'stroke="#22c55e" stroke-width="{t.width_mm:.3f}" stroke-linecap="round" />'
        )
    for p in board.pads:
        if p.shape == "R":
            lines.append(
                f'  <rect x="{p.x - p.width_mm / 2:.3f}" y="{p.y - p.height_mm / 2:.3f}" '
                f'width="{p.width_mm:.3f}" height="{p.height_mm:.3f}" fill="#4ade80" />'
            )
        else:
            lines.append(f'  <circle cx="{p.x:.3f}" cy="{p.y:.3f}" r="{p.width_mm / 2:.3f}" fill="#4ade80" />')
    if drills:
        for h in drills.hits:
            lines.append(f'  <circle cx="{h.x_mm:.3f}" cy="{h.y_mm:.3f}" r="{h.diameter_mm / 2:.3f}" fill="#020617" stroke="#eab308" stroke-width="0.08" />')
    if cpl:
        for ref, ci in sorted(cpl.items()):
            lines.append(f'  <circle cx="{ci.x_mm:.3f}" cy="{ci.y_mm:.3f}" r="0.35" fill="#ef4444" />')
            lines.append(f'  <text x="{ci.x_mm + 0.5:.3f}" y="{ci.y_mm:.3f}" fill="#f8fafc" font-size="1.2" font-family="monospace">{ref} ({int(ci.rot_deg)}deg)</text>')
    lines.append("</svg>\n")
    return "\n".join(lines)
