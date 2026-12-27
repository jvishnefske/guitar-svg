"""End-to-end tests for the command-line tools in scripts/."""

import runpy
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest

import cluster_svg_paths
import svg_template_processor as stp

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
SVG_NS = "{http://www.w3.org/2000/svg}"
BLACK = "rgb(0%, 0%, 0%)"
GRAY = "rgb(50%, 50%, 50%)"
WHITE = "rgb(100%, 100%, 100%)"

# A body outline with a pickup, a screw hole, a control cavity, a path well
# outside the body and one gray dimension line.
STRAT_SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200"
     viewBox="0 0 200 200">
  <path d="M 0 0 L 100 0 L 100 100 L 0 100 Z" stroke="{BLACK}" transform="scale(2)"/>
  <path d="M 40 30 L 44 50" stroke="{BLACK}"/>
  <path d="M 50 50 L 51 51" stroke="{BLACK}"/>
  <path d="M 20 70 L 21 80" stroke="{BLACK}"/>
  <path d="M 500 500 L 501 501" stroke="{BLACK}"/>
  <path d="M 0 120 H 100" stroke="{GRAY}"/>
  <path d="" stroke="{BLACK}"/>
</svg>
"""


def write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def strokes(svg_file: Path) -> list[str]:
    root = ET.parse(svg_file).getroot()
    return [p.get("stroke") for p in root.iter(f"{SVG_NS}path")]


class TestProcessStratSvg:
    def test_writes_front_combined_and_back_templates(self, tmp_path, monkeypatch):
        source = write(tmp_path / "strat.svg", STRAT_SVG)
        monkeypatch.chdir(tmp_path)

        stp.process_strat_svg(source, "strat-62")

        out = tmp_path / "templates"
        assert sorted(p.name for p in out.iterdir()) == [
            "strat-62-back.svg",
            "strat-62-combined.svg",
            "strat-62-front.svg",
        ]
        red, blue = stp.CUT_COLOR, stp.REFERENCE_COLOR
        # Front: body, pickup and screw hole cut; gray line and control cavity as reference.
        assert sorted(strokes(out / "strat-62-front.svg")) == sorted([blue, blue, red, red, red])
        # Back: body and control cavity cut; gray line and pickup as reference.
        assert sorted(strokes(out / "strat-62-back.svg")) == sorted([blue, blue, red, red])
        # Combined: every body path cut, the gray line as reference, the far path left out.
        assert sorted(strokes(out / "strat-62-combined.svg")) == sorted([blue, red, red, red, red])

        front = ET.parse(out / "strat-62-front.svg").getroot()
        assert front.get("viewBox") == "0 0 200 200"
        transforms = [p.get("transform") for p in front.iter(f"{SVG_NS}path")]
        assert "scale(2)" in transforms

    def test_without_black_paths_exits_with_error(self, tmp_path, monkeypatch, capsys):
        source = write(
            tmp_path / "blank.svg",
            f'<svg xmlns="http://www.w3.org/2000/svg"><path d="M 0 0 L 1 1" stroke="{GRAY}"/></svg>',
        )
        monkeypatch.chdir(tmp_path)
        with pytest.raises(SystemExit) as exit_info:
            stp.process_strat_svg(source, "strat")
        assert exit_info.value.code == 1
        assert "Could not identify body outline" in capsys.readouterr().out
        assert not (tmp_path / "templates").exists()

    def test_default_svg_size_and_cwd_base_dir(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        stp.create_template_svg(ET.Element("svg"), [], [], Path("plain.svg"))
        root = ET.parse(tmp_path / "plain.svg").getroot()
        assert (root.get("width"), root.get("height"), root.get("viewBox")) == (
            "2448",
            "1584",
            "0 0 2448 1584",
        )


class TestTemplateProcessorMain:
    def run(self, monkeypatch, *args: str) -> int:
        monkeypatch.setattr(sys, "argv", ["svg_template_processor.py", *args])
        return stp.main()

    def test_usage_without_arguments(self, monkeypatch, capsys):
        assert self.run(monkeypatch, "only-one") == 1
        assert "Usage:" in capsys.readouterr().out

    def test_missing_input(self, tmp_path, monkeypatch, capsys):
        assert self.run(monkeypatch, str(tmp_path / "nope.svg"), "strat") == 1
        assert "Input file not found" in capsys.readouterr().out

    def test_rejects_unsafe_prefix(self, tmp_path, monkeypatch, capsys):
        source = write(tmp_path / "strat.svg", STRAT_SVG)
        monkeypatch.chdir(tmp_path)
        assert self.run(monkeypatch, str(source), "../escape") == 1
        assert "Invalid output prefix" in capsys.readouterr().out
        assert not (tmp_path / "templates").exists()

    def test_success(self, tmp_path, monkeypatch):
        source = write(tmp_path / "strat.svg", STRAT_SVG)
        monkeypatch.chdir(tmp_path)
        assert self.run(monkeypatch, str(source), "body") == 0
        assert (tmp_path / "templates" / "body-back.svg").is_file()


# Two chains (a three-segment polyline and a two-segment one) in black, a
# separate gray segment, a white halo and a path with no drawable endpoints.
CLUSTER_SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" width="50mm" height="40mm"
     viewBox="0 0 50 40">
  <path d="M 0 0 L 10 0" stroke="{BLACK}" stroke-width="0.5"/>
  <path d="M 10 0 L 10 10" stroke="{BLACK}" stroke-width="0.5"/>
  <path d="M 20 10 L 10 10" stroke="{BLACK}" stroke-width="0.5"/>
  <path d="M 30 30 L 40 30" stroke="{BLACK}" stroke-width="0.5"/>
  <path d="M 40 30 L 40 35" stroke="{BLACK}" stroke-width="0.5"/>
  <path d="M 0 39 L 49 39" stroke="{GRAY}" stroke-width="wide"/>
  <path d="M 0 0 L 49 0" stroke="{WHITE}"/>
  <path d="Z" stroke="{BLACK}"/>
</svg>
"""


class TestClusterSvgPathsMain:
    def run(self, monkeypatch, *args: str) -> int:
        monkeypatch.setattr(sys, "argv", ["cluster_svg_paths.py", *args])
        return cluster_svg_paths.main()

    def test_clusters_into_default_output(self, tmp_path, monkeypatch, capsys):
        source = write(tmp_path / "drawing.svg", CLUSTER_SVG)
        assert self.run(monkeypatch, str(source)) == 0
        output = tmp_path / "drawing-clustered.svg"
        root = ET.parse(output).getroot()
        assert root.get("viewBox") == "0 0 50 40"
        paths = list(root.iter(f"{SVG_NS}path"))
        # Five black segments merge into two chains; the gray one stays alone.
        assert len(paths) == 3
        assert "Extracted 6 path segments" in capsys.readouterr().out

    def test_by_attrs_with_white_kept(self, tmp_path, monkeypatch, capsys):
        source = write(tmp_path / "drawing.svg", CLUSTER_SVG)
        output = tmp_path / "grouped.svg"
        assert (
            self.run(monkeypatch, str(source), str(output), "--by-attrs", "--keep-white", "--tolerance=0.1")
            == 0
        )
        out = capsys.readouterr().out
        assert "Extracted 7 path segments" in out
        assert "Tolerance: 0.1" in out
        assert "Total output paths: 4" in out
        root = ET.parse(output).getroot()
        assert len(list(root.iter(f"{SVG_NS}path"))) == 4

    def test_missing_input(self, tmp_path, monkeypatch, capsys):
        assert self.run(monkeypatch, str(tmp_path / "absent.svg")) == 1
        assert "Input file not found" in capsys.readouterr().err

    def test_no_segments(self, tmp_path, monkeypatch, capsys):
        source = write(
            tmp_path / "empty.svg",
            f'<svg xmlns="http://www.w3.org/2000/svg"><path d="M 0 0 L 1 1" stroke="{WHITE}"/></svg>',
        )
        assert self.run(monkeypatch, str(source)) == 1
        assert "No segments found to cluster" in capsys.readouterr().out
        assert not (tmp_path / "empty-clustered.svg").exists()


class TestFcstdStore:
    def run_script(self, monkeypatch, *paths: Path) -> None:
        monkeypatch.setattr(sys, "argv", ["fcstd_store.py", *map(str, paths)])
        runpy.run_path(str(SCRIPTS_DIR / "fcstd_store.py"), run_name="__main__")

    def test_rewrites_every_entry_uncompressed(self, tmp_path, monkeypatch, capsys):
        model = tmp_path / "body.FCStd"
        with zipfile.ZipFile(model, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("Document.xml", "<Document>" + "x" * 500 + "</Document>")
            archive.writestr("thumbnails/Thumbnail.png", b"\x89PNG" * 50)

        self.run_script(monkeypatch, model)

        with zipfile.ZipFile(model) as archive:
            infos = archive.infolist()
            assert [i.filename for i in infos] == ["Document.xml", "thumbnails/Thumbnail.png"]
            assert {i.compress_type for i in infos} == {zipfile.ZIP_STORED}
            assert archive.read("thumbnails/Thumbnail.png") == b"\x89PNG" * 50
        assert f"Stored: {model}" in capsys.readouterr().out

    def test_invalid_file_is_left_alone(self, tmp_path, monkeypatch):
        broken = write(tmp_path / "broken.FCStd", "not a zip archive")
        with pytest.raises(zipfile.BadZipFile):
            self.run_script(monkeypatch, broken)
        assert broken.read_text() == "not a zip archive"
