"""Tests for reversing and joining path d attributes (svg_path_clustering.merging)."""

import pytest

from svg_path_clustering.merging import (
    commands_to_d,
    get_path_end_point,
    merge_chain_paths,
    parse_path_commands,
    reverse_path_commands,
    reverse_path_d,
    strip_leading_move,
)
from svg_path_clustering.types import PathSegment, Point, VisualAttrs


@pytest.mark.parametrize(
    ("d", "reversed_d"),
    [
        ("M 0 0 L 10 0 20 5", "M 20 5 L 10 0 L 0 0"),
        ("M 0 0 10 0 10 10", "M 10 10 L 10 0 L 0 0"),
        ("M 1 1 l 2 0 0 3", "M 3 4 L 3 1 L 1 1"),
        ("m 1 1 h 4 v 2", "M 5 3 L 5 1 L 1 1"),
        ("M 0 0 H 3 V 4", "M 3 4 L 3 0 L 0 0"),
        ("M 0 0 C 1 2 3 4 5 6", "M 5 6 C 3 4 1 2 0 0"),
        ("M 1 1 c 1 0 2 1 3 3", "M 4 4 C 3 2 2 1 1 1"),
        ("M 0 0 Q 5 5 10 0", "M 10 0 Q 5 5 0 0"),
        ("M 2 2 q 3 3 6 0", "M 8 2 Q 5 5 2 2"),
        ("M 0 0 A 5 5 0 0 1 10 0", "M 10 0 A 5 5 0 0 0 0 0"),
        ("M 1 0 a 5 5 0 1 0 10 0", "M 11 0 A 5 5 0 1 1 1 0"),
        ("M 0 0 L 4 0 L 4 4 Z", "M 0 0 L 4 4 L 4 0 L 0 0"),
    ],
)
def test_reverse_path_d(d, reversed_d):
    assert reverse_path_d(d) == reversed_d


@pytest.mark.parametrize(
    "d",
    [
        "M 0 0 L 10 0 20 5",
        "m 1 1 h 4 v 2",
        "M 0 0 C 1 2 3 4 5 6 c 1 1 2 2 3 3",
        "M 2 2 q 3 3 6 0 Q 1 1 0 0",
        "M 1 0 a 5 5 0 1 0 10 0 A 1 1 0 0 1 2 2",
    ],
)
def test_reversal_swaps_the_endpoints(d):
    reversed_d = reverse_path_d(d)
    first_move = parse_path_commands(reversed_d)[0]
    assert first_move[0] == "M"
    assert tuple(first_move[1]) == get_path_end_point(d)
    start = tuple(parse_path_commands(d)[0][1][:2])
    assert get_path_end_point(reversed_d) == start


def test_reverse_edge_cases():
    assert reverse_path_commands([]) == []
    assert reverse_path_commands([("M", [1.0, 2.0]), ("m", [1.0, 1.0])]) == [("M", [2.0, 3.0])]


@pytest.mark.parametrize(
    ("d", "end"),
    [
        ("M 1 2", (1.0, 2.0)),
        ("M 0 0 5 5 7 1", (7.0, 1.0)),
        ("m 1 1 l 1 1 2 2", (4.0, 4.0)),
        ("M 0 0 H 1 2 3", (3.0, 0.0)),
        ("M 0 0 h 1 2 V 4 7 v 1", (3.0, 8.0)),
        ("M 0 0 C 1 1 2 2 3 3 c 0 0 1 1 1 1", (4.0, 4.0)),
        ("M 0 0 Q 1 1 2 2 q 1 1 1 1", (3.0, 3.0)),
        ("M 0 0 A 1 1 0 0 1 2 0 a 1 1 0 0 1 2 0", (4.0, 0.0)),
        ("M 3 3 L 9 9 z", (3.0, 3.0)),
    ],
)
def test_get_path_end_point(d, end):
    assert get_path_end_point(d) == end


def test_parse_and_format_commands():
    commands = parse_path_commands("M0,0 L1.5e1-2 Z")
    assert commands == [("M", [0.0, 0.0]), ("L", [15.0, -2.0]), ("Z", [])]
    assert commands_to_d(commands) == "M 0 0 L 15 -2 Z"


def test_strip_leading_move():
    assert strip_leading_move("M 1 1 L 2 2") == "L 2 2"
    assert strip_leading_move("m 1 1 l 2 2") == "l 2 2"
    assert strip_leading_move("L 2 2") == "L 2 2"
    assert strip_leading_move("") == ""


def segment(segment_id: int, d: str, start: tuple, end: tuple) -> PathSegment:
    return PathSegment(
        segment_id=segment_id,
        start=Point(*start),
        end=Point(*end),
        d_attribute=d,
        visual_attrs=VisualAttrs(stroke_width=1.0, stroke_color="#000000"),
        is_closed=False,
    )


def test_merge_chain_paths_reverses_and_joins():
    segments = {
        0: segment(0, "M 0 0 L 10 0", (0, 0), (10, 0)),
        1: segment(1, "M 10 10 L 10 0", (10, 10), (10, 0)),
        2: segment(2, "M 10 10 L 20 10", (10, 10), (20, 10)),
        3: segment(3, "M 20 10", (20, 10), (20, 10)),
    }
    merged = merge_chain_paths([(0, False), (1, True), (2, False), (3, False)], segments)
    assert merged == "M 0 0 L 10 0 L 10 10 L 20 10"
    assert merge_chain_paths([], segments) == ""
