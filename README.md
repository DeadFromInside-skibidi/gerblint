<div align="center">

# 🔧 GerbLint

### Pure-Python Gerber (`RS-274X`), Excellon Drill & BOM/CPL PCB Pre-Fab Sanity Linter

*Catch trace-width & pad clearance violations, blown annular rings, mismatched BOM ↔ Pick-and-Place coordinates, and missing LCSC part IDs before ordering boards — plus render dark-mode SVG board overlays*

[![CI](https://github.com/DeadFromInside-skibidi/gerblint/actions/workflows/ci.yml/badge.svg)](https://github.com/DeadFromInside-skibidi/gerblint/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://python.org)
[![PCB / Hardware](https://img.shields.io/badge/Domain-PCB%20%2F%20Gerber%20%2F%20DRC-22c55e)](#)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Pure%20Stdlib-2ea44f)](#)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[Plain-English Guide](#-plain-english-guide) · [Why GerbLint?](#-why-gerblint) · [Architecture](#-architecture-explained) · [Core Logic](#-core-logic-explained) · [How to Use](#-how-to-use) · [CLI Reference](#-cli-reference) · [CI Recipe](#-github-actions-ci-recipe) · [FAQ](#-troubleshooting--faq)

</div>

---

## 🌍 Plain-English Guide

When electronics makers finish designing a circuit board in KiCad or EasyEDA and export manufacturing files (`Gerber` copper layers, `Excellon` drill hits, `BOM` parts list, and `CPL` pick-and-place coordinates) to JLCPCB or PCBWay, a tiny oversight happens constantly: a copper trace dips slightly below the fab house's `0.127 mm` minimum width, a drill hole eats too much of its pad ring, or `R7` shows up in the placement CSV without an LCSC part ID in the BOM. Discovering that *after* spending \$50–\$200 and waiting two weeks for shipping stings.

**GerbLint** acts like an automated pre-flight inspector right before you zip your manufacturing files. It parses your exported Gerbers, drill coordinates, and CSVs in pure Python, runs geometric spacing checks in millimeters, cross-verifies every component reference and board coordinate, and draws a crisp dark-mode SVG preview showing copper, drills, and rotated component centroids.

---

## 💡 Why GerbLint?

| Visual Click-Through in Fab Previews | GerbLint |
|---|---|
| Tiny `0.10mm` trace or `0.10mm` annular-ring mistakes vanish on 4K monitors | Checks exact Euclidean pad gaps, trace widths & hole annular rings in millimeters |
| Exporting KiCad BOM + POS separately drifts out of sync (`U3` missing part ID) | Cross-checks `BOM ↔ CPL` designators, LCSC/MFR parts, rotations & board bounding box |
| Requires heavy desktop Gerber viewers inside CI | Pure Python 3.10+ stdlib CLI emitting exit code `1` on DRC errors & dark SVG previews |

---

## 🏗️ Architecture Explained

```mermaid
flowchart LR
    GBR["Top_Cu.gbr<br/>(RS-274X)"] --> G["gerblint.gerber<br/>Units, Format Spec, Apertures,<br/>Traces, Pads &amp; Clearance DRC"]
    DRL["board.drl<br/>(Excellon)"] --> E["gerblint.excellon<br/>Tools, Drill Hits,<br/>Hole Wall &amp; Annular Ring"]
    BOM["bom.csv + cpl.csv"] --> C["gerblint.cplbom<br/>Ref Match, Part IDs,<br/>Bounds &amp; SVG Overlay"]
    G --> E
    G --> C
    E --> C
    C -->|render-svg| SVG["board_preview.svg"]
```

| Module | Responsibility |
|---|---|
| `gerblint/gerber.py` | RS-274X parser (`%MO*`, `%FS*`, `%ADD*`, `D01`/`D02`/`D03`), mm unit normalization & trace/pad clearance DRC |
| `gerblint/excellon.py` | Excellon NC drill parser (`M48`, `METRIC`/`INCH`, `TxxCdd`) checking minimum drills, hole-to-hole wall & annular rings |
| `gerblint/cplbom.py` | BOM ↔ CPL CSV cross-linter (`Designator`, `LCSC`, rotation, out-of-bounds checks) & SVG PCB overlay renderer |
| `gerblint/__main__.py` | CLI entrypoint (`lint`, `render-svg`) |

---

## ⚙️ Core Logic Explained

1. **Zero-Suppression RS-274X Coordinate Decoding (`gerblint.gerber`)**: Reads format directives (`%FSLAX46Y46*%` or trailing zero `%FSTAX...%`) and units (`MOMM` / `MOIN`), scales every aperture & coordinate accurately into millimeters, separates `D01` trace vectors from `D03` flashed pads, and checks pairwise center-to-center pad gaps minus outer radii (`hypot(dx, dy) - (r1 + r2) < min_clearance_mm`).
2. **Drill Hole Wall & Annular Ring Geometry (`gerblint.excellon`)**: Matches each Excellon drill center against its nearest copper pad on the Gerber layer and calculates exact remaining copper rim `(min(pad_w, pad_h) - hole_dia) / 2.0`, flagging breakout rings below `0.125 mm` or hole walls below `0.25 mm`.
3. **BOM ↔ CPL Cross-Check & SVG Layering (`gerblint.cplbom`)**: Splits grouped BOM designators (`R1 R2` or comma-separated), flags missing parts/LCSC SKUs, checks coordinates against Gerber `bounds` with a `2 mm` margin, and renders green copper tracks/pads, yellow-rimmed drill hits, and red component crosshairs onto `<svg>`.

---

## 🚀 How to Use

```powershell
pip install git+https://github.com/DeadFromInside-skibidi/gerblint

# 1. Run pre-fab DRC + annular ring + BOM/CPL cross-checks
gerblint lint board-F_Cu.gbr --drill board.drl --bom bom.csv --cpl cpl.csv

# 2. Customize minimum fab limits (mm)
gerblint lint board-F_Cu.gbr --min-trace 0.10 --min-clearance 0.10

# 3. Render dark-mode PCB + drill + CPL SVG overlay preview
gerblint render-svg board-F_Cu.gbr --drill board.drl --cpl cpl.csv -o preview.svg
```

<details>
<summary>📋 Sample Output (<code>gerblint lint</code> &amp; <code>render-svg</code>)</summary>

```text
Pre-fab check passed: 1 traces, 2 pads
Rendered PCB SVG -> preview.svg
```

</details>

---

## 📖 CLI Reference

| Command | Options | Purpose |
|---|---|---|
| `gerblint lint <gerber>` | `--drill <drl>`, `--bom <csv>`, `--cpl <csv>`, `--min-trace <mm>`, `--min-clearance <mm>` | Run copper DRC, drill annular ring & BOM/CPL checks (exits `1` on error) |
| `gerblint render-svg <gerber>` | `-o <out.svg>` *(req)*, `--drill <drl>`, `--cpl <csv>` | Render vector PCB traces, pads, drill hits & CPL designator overlay as SVG |

---

## 🤖 GitHub Actions CI Recipe

```yaml
- name: Run automated Gerber, Drill & BOM/CPL pre-fab gate
  run: |
    pip install git+https://github.com/DeadFromInside-skibidi/gerblint
    gerblint lint manufacturing/F_Cu.gbr --drill manufacturing/drill.drl --bom manufacturing/bom.csv --cpl manufacturing/cpl.csv
    gerblint render-svg manufacturing/F_Cu.gbr --drill manufacturing/drill.drl --cpl manufacturing/cpl.csv -o manufacturing/preview.svg
```

---

## 🧪 Development & Testing

```powershell
git clone https://github.com/DeadFromInside-skibidi/gerblint
cd gerblint
pip install -e .
python -m unittest discover -s tests -v
```

## 📄 License

[MIT](LICENSE)
