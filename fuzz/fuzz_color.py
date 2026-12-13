"""Fuzz rgb_percent_to_hex: never raises, and returns either the input
unchanged or exactly '#RRGGBB'."""
import re
import sys

import atheris

import _common

_common.setup_environment()

with atheris.instrument_imports(include=["svg_path_clustering"]):
    from svg_path_clustering.parsing import is_white_stroke, rgb_percent_to_hex

_HEX = re.compile(r"#[0-9A-F]{6}")


def TestOneInput(data: bytes) -> None:
    text = data.decode("utf-8", "replace")
    for candidate in (text, f"rgb({text})", f"rgb({text}%, 0%, 0%)"):
        out = rgb_percent_to_hex(candidate)
        if out != candidate and not _HEX.fullmatch(out):
            raise AssertionError(f"bad colour {out!r} from {candidate!r}")
        is_white_stroke(candidate)


def main() -> None:
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
