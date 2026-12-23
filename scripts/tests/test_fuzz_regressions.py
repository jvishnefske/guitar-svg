"""Regression tests for inputs found by the fuzz targets in fuzz/."""

import math
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from svg_path_clustering.parsing import (
    extract_endpoints,
    parse_path_d,
    rgb_percent_to_hex,
)
import svg_template_processor as stp


class TestParsePathDMalformedNumbers(unittest.TestCase):
    def test_lone_dot_is_ignored_not_valueerror(self):
        """REGRESSION: '.' matched the old number regex and float('.') raised."""
        self.assertEqual(parse_path_d("M . 1 2"), [("M", [1.0, 2.0])])

    def test_multiple_dots_split_like_svg(self):
        """REGRESSION: '1.2.3' raised ValueError; SVG reads it as 1.2 .3."""
        self.assertEqual(parse_path_d("L1.2.3"), [("L", [1.2, 0.3])])

    def test_exponent_sign_and_adjacent_numbers(self):
        self.assertEqual(
            parse_path_d("m+1e2-5.5e-1-.5,3e"),
            [("m", [100.0, -0.55, -0.5, 3.0])],
        )

    def test_out_of_range_number_is_infinite(self):
        (cmd, args), = parse_path_d("M 1e999 0")
        self.assertEqual(cmd, "M")
        self.assertTrue(math.isinf(args[0]))

    def test_endpoints_survive_garbage(self):
        self.assertEqual(
            extract_endpoints("M 1 2 . L - 3 4"),
            extract_endpoints("M 1 2 L 3 4"),
        )


class TestRgbPercentToHex(unittest.TestCase):
    def test_lone_dot_channel_is_not_a_color(self):
        """REGRESSION: rgb(.%, ...) matched and float('.') raised."""
        self.assertEqual(rgb_percent_to_hex("rgb(.%, 0%, 0%)"), "rgb(.%, 0%, 0%)")

    def test_channel_above_100_percent_is_clamped(self):
        """REGRESSION: 200% produced 3 hex digits ('#1FE...')."""
        self.assertEqual(rgb_percent_to_hex("rgb(200%, 0%, 100%)"), "#FF00FF")

    def test_huge_channel_does_not_overflow(self):
        """REGRESSION: float('9'*400) is inf and int(inf) raised OverflowError."""
        self.assertEqual(rgb_percent_to_hex(f"rgb({'9' * 400}%, 0%, 0%)"), "#FF0000")


class TestTemplateProcessor(unittest.TestCase):
    def test_shares_the_clustering_parser(self):
        self.assertIs(stp.parse_path_d, parse_path_d)

    def test_bounding_box(self):
        box = stp.compute_bounding_box("M 0 0 L 10 5 h -20 v 7 c 1 1 2 2 3 3")
        self.assertEqual((box.min_x, box.min_y, box.max_x, box.max_y), (-10, 0, 10, 15))
        self.assertIsNone(stp.compute_bounding_box("Z"))

    def test_degenerate_body_is_not_a_division_by_zero(self):
        """REGRESSION: a zero-width body outline made classification divide by 0."""
        root = ET.fromstring(
            '<svg><path d="M 5 0 V 10" stroke="rgb(0%, 0%, 0%)"/>'
            '<path d="M 5 2 V 3" stroke="rgb(0%, 0%, 0%)"/></svg>'
        )
        paths = stp.extract_paths(root)
        body = stp.find_body_outline(paths)
        self.assertEqual(
            stp.classify_path_by_position(paths[1], body.bounding_box, body.bounding_box),
            "reference",
        )

    def test_classification_regions(self):
        body = stp.BoundingBox(0, 0, 100, 100)
        def info(d):
            return stp.PathInfo(ET.Element("path"), d, "", stp.compute_bounding_box(d), False)
        classify = stp.classify_path_by_position
        self.assertEqual(classify(info("M 500 500 L 501 501"), body, body), "reference")
        self.assertEqual(classify(info("M 10 10 L 90 90"), body, body), "body")
        self.assertEqual(classify(info("M 50 50 L 51 51"), body, body), "screw_hole")
        self.assertEqual(classify(info("M 12 40 L 22 45"), body, body), "neck_pocket")
        self.assertEqual(classify(info("M 40 30 L 44 50"), body, body), "pickup")
        self.assertEqual(classify(info("M 66 40 L 76 46"), body, body), "bridge")
        self.assertEqual(classify(info("M 20 70 L 21 80"), body, body), "control_cavity")
        self.assertIsNone(stp.find_body_outline([]))

    def test_create_template_svg_confines_output_path(self):
        root = ET.fromstring('<svg width="100" height="100" viewBox="0 0 100 100"/>')
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "templates"
            base.mkdir()

            safe_out = base / "strat-front.svg"
            stp.create_template_svg(root, [], [], safe_out, base_dir=base)
            self.assertTrue(safe_out.is_file())

            with self.assertRaises(ValueError):
                stp.create_template_svg(root, [], [], base / "../escape.svg", base_dir=base)

            with self.assertRaises(ValueError):
                stp.create_template_svg(root, [], [], base, base_dir=base)

    def test_validate_output_prefix_rejects_traversal(self):
        self.assertEqual(stp.validate_output_prefix("strat-62"), "strat-62")
        for bad in ["", ".", "..", "../evil", "a/b", "a\\b", "/abs", "bad\x00name"]:
            with self.assertRaises(ValueError):
                stp.validate_output_prefix(bad)


if __name__ == "__main__":
    unittest.main()
