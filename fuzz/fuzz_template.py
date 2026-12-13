"""Fuzz the template processor's classification pipeline as process_strat_svg
runs it: extract_paths -> find_body_outline -> classify_path_by_position.

Input: one path per line, "stroke<TAB>d" (UTF-8, lossy). Oracle: nothing raises
and every path gets one of the known categories.
"""
import sys
import xml.etree.ElementTree as ET

import atheris

import _common

_common.setup_environment()

with atheris.instrument_imports(include=["svg_path_clustering", "svg_template_processor"]):
    import svg_template_processor as stp

_CATEGORIES = {
    "body", "neck_pocket", "pickup", "bridge", "control_cavity",
    "spring_cavity", "screw_hole", "reference",
}


def TestOneInput(data: bytes) -> None:
    root = ET.Element("svg")
    for line in data.decode("utf-8", "replace").splitlines()[:64]:
        stroke, _, d = line.partition("\t")
        ET.SubElement(root, "path", {"stroke": stroke, "d": d})

    paths = stp.extract_paths(root)
    black = [p for p in paths if stp.is_black_path(p)]
    body = stp.find_body_outline(black)
    if body is None:
        return
    for path in black:
        category = stp.classify_path_by_position(path, body.bounding_box, body.bounding_box)
        if category not in _CATEGORIES:
            raise AssertionError(f"unknown category {category!r}")


def main() -> None:
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
