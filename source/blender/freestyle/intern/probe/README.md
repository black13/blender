# Freestyle Raw Probe

This probe is a minimal Freestyle host for the raw `ViewMap` pipeline.

It does:

- build a hardcoded cube already in camera space
- run `WXEdgeBuilder`
- run `FEdgeXDetector`
- run `ViewMapBuilder`
- write:
  - `input_camera_space.obj`
  - `raw_fedges.svg`
  - `raw_viewedges.svg`
  - `stats.txt`

It does not do:

- Blender scene loading
- Python style modules
- stroke creation
- `.3ds` import

## Scenes

- `cube`: one cube in camera space, for basic correctness
- `occlusion`: two offset cubes, for visibility and overlap debugging

## Build

```bash
cmake --build /Users/jjosburn/temp/build_darwin --target freestyle_raw_probe -j4
```

## Debug Build

```bash
cmake -S /Users/jjosburn/temp/blender-3.6.23 \
  -B /Users/jjosburn/temp/blender-3.6.23/build_probe_debug \
  -DCMAKE_BUILD_TYPE=Debug

cmake --build /Users/jjosburn/temp/blender-3.6.23/build_probe_debug \
  --target freestyle_raw_probe -j4
```

## Run

```bash
arch -x86_64 /Users/jjosburn/temp/build_darwin/bin/freestyle_raw_probe \
  --out-dir /Users/jjosburn/temp/blender-3.6.23/freestyle_probe_out
```

For the occlusion scene:

```bash
/Users/jjosburn/temp/blender-3.6.23/build_probe_debug/bin/freestyle_raw_probe \
  --scene occlusion \
  --out-dir /Users/jjosburn/temp/blender-3.6.23/freestyle_probe_out_occlusion
```

## Output

The probe logs stage boundaries to stdout:

- `stage: build input scene`
- `stage: build winged edge`
- `stage: detect feature edges`
- `stage: build view map`
- `stage: write outputs`

If it fails, the last printed stage tells you which pipeline segment to inspect first.

## Run Under LLDB

```bash
lldb /Users/jjosburn/temp/blender-3.6.23/build_probe_debug/bin/freestyle_raw_probe
```

Inside `lldb`, use:

```lldb
breakpoint set --name Freestyle::ViewMapBuilder::BuildViewMap
breakpoint set --name Freestyle::ViewMapBuilder::ComputeEdgesVisibility
breakpoint set --name Freestyle::ViewMapBuilder::ComputeIntersections
breakpoint set --name Freestyle::FEdgeXDetector::processShapes
run -- --out-dir /Users/jjosburn/temp/blender-3.6.23/freestyle_probe_out
```

To isolate the visibility path, rerun with:

```lldb
run -- --no-qi --out-dir /Users/jjosburn/temp/blender-3.6.23/freestyle_probe_out_no_qi
```

## VS Code

The workspace now includes [.vscode/launch.json](/Users/jjosburn/temp/blender-3.6.23/.vscode/launch.json)
with two launch profiles:

- `Freestyle Raw Probe (Debug)`
- `Freestyle Raw Probe (Debug, no QI)`
- `Freestyle Raw Probe (Debug, occlusion)`

These use the `lldb` debug type and point at the debug binary in
`build_probe_debug/bin/freestyle_raw_probe`.

## Logged probe runs

The probe can emit structured JSONL logs for each pipeline stage when
built with `WITH_FREESTYLE_LOG=ON` and run with `FREESTYLE_LOG_DIR` set.
Stage events follow the schema documented in `INSTRUMENTATION_NOTES.md`.

### Build the logging-enabled probe

```bash
cmake -S /Users/jjosburn/temp/blender-3.6.23 \
      -B /Users/jjosburn/temp/blender-3.6.23/build_probe_log \
      -DCMAKE_BUILD_TYPE=Debug -DWITH_FREESTYLE_LOG=ON
cmake --build /Users/jjosburn/temp/blender-3.6.23/build_probe_log \
      --target freestyle_raw_probe -j4
```

### Run with logging

Either invoke the probe directly:

```bash
FREESTYLE_LOG_DIR=/tmp/fslog \
  /Users/jjosburn/temp/blender-3.6.23/build_probe_log/bin/freestyle_raw_probe \
  --out-dir /tmp/fs_probe_out
```

…or use the `run_logged.sh` wrapper, which captures additional
reproducibility metadata (git rev, fixture sha, host/user/timestamp)
into `run_info.json` alongside the probe's `manifest.json`:

```bash
source/blender/freestyle/intern/probe/run_logged.sh \
  /tmp/fslog --out-dir /tmp/fs_probe_out
```

The log directory afterwards contains:

- `manifest.json` — written by the probe at init (blender_version,
  source, scene, argv)
- `run_info.json` — written by `run_logged.sh` (git_rev, fixture_sha,
  probe_sha, timestamp, host, user)
- `wxedge.jsonl` — winged-edge build events (Stage 3)
- `detector.jsonl` — feature classification events (Stage 4)
- `viewmap.jsonl` — view-map build events (Stage 5)
- (`loader.jsonl` and `chain.jsonl` are written only when Stage 8 has
  promoted the logger into `bf_freestyle` and a full Blender render
  produces them)

### Diff two log directories

The `diff_logs.py` harness compares two log directories and produces a
markdown report. It classifies divergences by tier:

- Tier 1 — exact match required, hard fail
- Tier 2 — match within ±1% (or exact for purely topological), hard fail
- Tier 3 — report-only soft warning (visibility / chain output)

```bash
python3 source/blender/freestyle/intern/probe/diff_logs.py \
  /tmp/fslog_blender /tmp/fslog_standalone \
  --label-a blender --label-b standalone \
  --out /tmp/diff.md
```

Exit code is `0` if all Tier 1 and Tier 2 counters agree, `1` otherwise.

### Self-test

To verify the harness on a single platform, run the probe twice into
separate directories and diff them — expected verdict is PASS:

```bash
source/blender/freestyle/intern/probe/run_logged.sh /tmp/fslog_a --out-dir /tmp/probe_a
source/blender/freestyle/intern/probe/run_logged.sh /tmp/fslog_b --out-dir /tmp/probe_b
python3 source/blender/freestyle/intern/probe/diff_logs.py /tmp/fslog_a /tmp/fslog_b
```
