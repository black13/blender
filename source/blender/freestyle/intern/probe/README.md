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
