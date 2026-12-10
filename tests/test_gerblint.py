"""Offline tests for gerblint (RS-274X Gerber, Excellon drill, BOM/CPL, SVG)."""

from __future__ import annotations

import unittest

from gerblint.cplbom import lint_bom_and_cpl, parse_bom_csv, parse_cpl_csv, render_svg_overlay
from gerblint.excellon import check_drills_and_annular_rings, parse_excellon
from gerblint.gerber import check_gerber_drc, parse_gerber

GOOD_GERBER = """%MOMM*%
%FSLAX46Y46*%
%ADD10C,0.25*%
%ADD11C,1.60*%
D10*
X1000000Y1000000D02*
X15000000Y10000000D01*
D11*
X5000000Y5000000D03*
X10000000Y5000000D03*
M02*
"""

GOOD_DRILL = """M48
METRIC
T01C0.80
%
T01
X5.000Y5.000
X10.000Y5.000
M30
"""


class TestGerbLint(unittest.TestCase):
    def test_gerber_excellon_drc_and_svg(self):
        board = parse_gerber(GOOD_GERBER)
        self.assertEqual(len(board.traces), 1)
        self.assertEqual(len(board.pads), 2)
        self.assertEqual(check_gerber_drc(board), [])

        drills = parse_excellon(GOOD_DRILL)
        self.assertEqual(len(drills.hits), 2)
        self.assertEqual(check_drills_and_annular_rings(drills, board), [])

        svg = render_svg_overlay(board, drills=drills)
        self.assertIn("<svg", svg)
        self.assertIn("#22c55e", svg)

    def test_catches_clearance_annular_and_bom_cpl_bugs(self):
        bad_gbr = GOOD_GERBER.replace("X10000000Y5000000D03*", "X5500000Y5000000D03*")
        self.assertTrue(check_gerber_drc(parse_gerber(bad_gbr)))

        bad_drl = GOOD_DRILL.replace("T01C0.80", "T01C1.45")
        self.assertTrue(check_drills_and_annular_rings(parse_excellon(bad_drl), parse_gerber(GOOD_GERBER)))

        bom = parse_bom_csv("Designator,Comment,Footprint,LCSC\nR1,10k,0603,C25804\nR2,1k,0603,\n")
        cpl = parse_cpl_csv("Designator,Mid X,Mid Y,Rotation,Layer\nR1,5.0,5.0,90,top\nU9,50.0,50.0,0,top\n")
        issues = lint_bom_and_cpl(bom, cpl, board=parse_gerber(GOOD_GERBER))
        self.assertGreaterEqual(len(issues), 3)


if __name__ == "__main__":
    unittest.main()
