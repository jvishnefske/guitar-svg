# Fuzzing

Coverage-guided fuzzing with [atheris](https://github.com/google/atheris) (libFuzzer for Python) of the
SVG parsing in `scripts/`.

| Target | Entry points | Oracles |
| --- | --- | --- |
| `path_d` | `svg_path_clustering.parsing.parse_path_d`, `extract_endpoints`, `svg_template_processor.compute_bounding_box` | never raises; one command per command letter; print/parse round trip; endpoints present iff an `M`/`m` has two numbers; bounding box not inverted |
| `color` | `rgb_percent_to_hex`, `is_white_stroke` | never raises; output is the input unchanged or exactly `#RRGGBB` |
| `template` | `extract_paths` → `find_body_outline` → `classify_path_by_position` (as `process_strat_svg` runs them) | never raises; every path gets a known category |

Inputs are UTF-8 text (decoded lossily). `template` takes one path per line as `stroke<TAB>d`.

## Run locally

```sh
python3 -m venv .venv && .venv/bin/pip install atheris==3.1.0    # Python 3.12/3.13
mkdir -p fuzz/work/path_d
.venv/bin/python fuzz/fuzz_path_d.py -max_total_time=60 fuzz/work/path_d fuzz/corpus/path_d
```

The first directory collects new inputs (git-ignored); `fuzz/corpus/<target>/` holds the checked-in seeds
(the `path_d` seeds include path data from `pickguard.svg`). Reproduce a crash with
`.venv/bin/python fuzz/fuzz_<target>.py <crash-file>`.

## CI

`.github/workflows/fuzz.yml` runs every target for 60 s on pull requests and pushes to `main`, for 10 minutes
on the daily schedule, and for a chosen number of seconds via `workflow_dispatch`. The generated corpus is
carried between runs with `actions/cache`; crashing inputs are uploaded as artifacts.
