# Contributing to GerbLint

Thanks for helping improve **GerbLint**! Contributions should keep RS-274X Gerber, Excellon, BOM/CPL linting, and SVG rendering fast and pure-Python stdlib.

## Setup

```powershell
git clone https://github.com/DeadFromInside-skibidi/gerblint
cd gerblint
pip install -e .
python -m unittest discover -s tests -v
```

## Codebase Map

| Module | Role |
|---|---|
| `gerblint/gerber.py` | RS-274X parser & copper trace/pad clearance DRC |
| `gerblint/excellon.py` | Excellon drill parser, hole-wall & annular-ring checker |
| `gerblint/cplbom.py` | BOM ↔ CPL CSV cross-linter & SVG board overlay renderer |
| `gerblint/__main__.py` | `gerblint` CLI entrypoint |
