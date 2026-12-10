<div align="center">

# 🔧 GerbLint

### Pure-Python Gerber (RS-274X), Excellon Drill & BOM/CPL PCB Pre-Fab Sanity Linter

*Catch trace-width/pad clearance violations, blown annular rings, mismatched BOM ↔ Pick-and-Place coordinates, and missing LCSC part IDs before ordering boards*

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://python.org)
[![Dependencies: Pure Stdlib](https://img.shields.io/badge/Dependencies-Pure%20Stdlib-2ea44f)](#)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

</div>

---

## ⚡ Quick Start

```powershell
pip install -e .
gerblint lint pcb-F_Cu.gbr --drill pcb.drl --bom bom.csv --cpl cpl.csv
gerblint render-svg pcb-F_Cu.gbr --drill pcb.drl --cpl cpl.csv -o preview.svg
```

## 🧪 Testing

```powershell
python -m unittest discover -s tests -v
```
