"""Fuzz SVG path-data parsing: parse_path_d, extract_endpoints and the
template processor's compute_bounding_box.

Oracles:
* nothing raises on any string;
* one command per command letter in the input;
* printing the parsed commands and parsing again gives the same commands
  (for finite numbers);
* extract_endpoints is None exactly when no M/m carries two numbers;
* a bounding box over finite coordinates has min <= max.
"""
import math
import sys

import atheris

import _common

_common.setup_environment()

with atheris.instrument_imports(include=["svg_path_clustering", "svg_template_processor"]):
    from svg_path_clustering.parsing import extract_endpoints, parse_path_d
    from svg_template_processor import compute_bounding_box

_LETTERS = set("MmLlHhVvCcSsQqTtAaZz")


def _all_finite(commands) -> bool:
    return all(math.isfinite(v) for _, args in commands for v in args)


def TestOneInput(data: bytes) -> None:
    d = data.decode("utf-8", "replace")
    commands = parse_path_d(d)
    if len(commands) != sum(ch in _LETTERS for ch in d):
        raise AssertionError(f"command count mismatch for {d!r}: {commands}")

    finite = _all_finite(commands)
    if finite:
        printed = " ".join(f"{cmd} " + " ".join(repr(v) for v in args) for cmd, args in commands)
        if parse_path_d(printed) != commands:
            raise AssertionError(f"print/parse mismatch: {printed!r}")

    has_start = any(cmd in "Mm" and len(args) >= 2 for cmd, args in commands)
    if (extract_endpoints(d) is not None) != has_start:
        raise AssertionError(f"extract_endpoints disagrees on {d!r}")

    box = compute_bounding_box(d)
    if box is not None and finite and math.isfinite(box.area):
        if box.min_x > box.max_x or box.min_y > box.max_y:
            raise AssertionError(f"inverted bounding box {box} for {d!r}")


def main() -> None:
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
