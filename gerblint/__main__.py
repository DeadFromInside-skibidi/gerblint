"""
gerblint.__main__ — Command-Line Interface
==========================================
    gerblint lint board-F_Cu.gbr [--drill board.drl] [--bom bom.csv] [--cpl cpl.csv]
    gerblint render-svg board-F_Cu.gbr [-o preview.svg] [--drill board.drl] [--cpl cpl.csv]
"""

from __future__ import annotations

import argparse
import sys
from typing import List

from . import __version__
from .cplbom import lint_bom_and_cpl, parse_bom_csv, parse_cpl_csv, render_svg_overlay
from .excellon import check_drills_and_annular_rings, parse_excellon
from .gerber import check_gerber_drc, parse_gerber


def main(argv: List[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="gerblint", description="Static Gerber, Excellon, BOM/CPL PCB pre-fab linter")
    p.add_argument("--version", action="version", version=f"gerblint {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    pl = sub.add_parser("lint", help="run geometric DRC, annular ring & BOM/CPL consistency checks")
    pl.add_argument("gerber")
    pl.add_argument("--drill")
    pl.add_argument("--bom")
    pl.add_argument("--cpl")
    pl.add_argument("--min-trace", type=float, default=0.127)
    pl.add_argument("--min-clearance", type=float, default=0.127)

    pr = sub.add_parser("render-svg", help="render Gerber + drill + CPL overlay as SVG")
    pr.add_argument("gerber")
    pr.add_argument("--drill")
    pr.add_argument("--cpl")
    pr.add_argument("-o", "--output", required=True)

    args = p.parse_args(argv)
    try:
        with open(args.gerber, "r", encoding="utf-8") as fh:
            board = parse_gerber(fh.read())
        drills = None
        if args.drill:
            with open(args.drill, "r", encoding="utf-8") as fh:
                drills = parse_excellon(fh.read())
        cpl = None
        if args.cpl:
            with open(args.cpl, "r", encoding="utf-8") as fh:
                cpl = parse_cpl_csv(fh.read())

        if args.cmd == "render-svg":
            svg = render_svg_overlay(board, drills=drills, cpl=cpl)
            with open(args.output, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(svg)
            print(f"Rendered PCB SVG -> {args.output}")
        elif args.cmd == "lint":
            issues = check_gerber_drc(board, min_trace_mm=args.min_trace, min_clearance_mm=args.min_clearance)
            if drills is not None:
                issues.extend(check_drills_and_annular_rings(drills, board))
            if args.bom and cpl is not None:
                with open(args.bom, "r", encoding="utf-8") as fh:
                    bom = parse_bom_csv(fh.read())
                issues.extend(lint_bom_and_cpl(bom, cpl, board=board))
            if issues:
                for iss in issues:
                    print(f"ERROR: {iss}", file=sys.stderr)
                sys.exit(1)
            print(f"Pre-fab check passed: {len(board.traces)} traces, {len(board.pads)} pads")
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
