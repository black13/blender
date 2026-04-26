# Instrumentation Notes

Per-file notes for the Freestyle JSONL instrumentation work. Each entry
describes what was added, why, and what the standalone (`freestyle-qt5`) would
need to mirror to produce comparable logs.

## Stage 1 — Build system and logging primitive

### `source/blender/freestyle/intern/probe/FreestyleLog.h`

Public API for the toggleable JSONL logger. Declares `Freestyle::Log::init()`,
`shutdown()`, `enabled()`, `write(stage, event, payload)`,
`writeManifest(payload)`, and `newId(entity_kind)`. Also declares the
in-house `JsonWriter` class with field/array/escape-hatch methods. The
entire header is wrapped in `#ifdef FREESTYLE_LOG_ENABLE`; without that
macro, including this header is harmless.

**Standalone mirror:** the standalone needs the same `Freestyle::Log::*`
namespace and `JsonWriter` to produce structurally compatible JSONL. The
header can be copied verbatim once the standalone learns the `WITH_FREESTYLE_LOG`
build flag.

### `source/blender/freestyle/intern/probe/FreestyleLog.cpp`

Implementation of the logger. Reads `FREESTYLE_LOG_DIR` from the
environment in `init()`, creates the directory if needed, lazily opens
one `std::ofstream` per stage on first write, holds a per-write mutex
sufficient for the single-threaded probe path. `JsonWriter` builds JSON
inline into a caller-owned `std::string` with proper escaping for
control characters and `"`/`\\`. Numbers use `%.17g` for double
round-trip. NaN/Inf produce JSON `null`. Per-entity-kind ID counters
live in a `std::unordered_map` guarded by a separate mutex; the same
`entity_kind` string returns a monotonic counter starting at 1.

The whole file is `#ifdef FREESTYLE_LOG_ENABLE`. With the macro
undefined, the compiled object file contains no symbols (verified at
build time as a 680-byte empty `.o` vs. 780 KB / 797 symbols when ON).

**Standalone mirror:** copy verbatim. Only `<filesystem>` and the C++17
standard library are required — no Blender or external dependencies.

### `source/blender/freestyle/CMakeLists.txt`

Added `option(WITH_FREESTYLE_LOG ... OFF)` cache flag and added
`FreestyleLog.{cpp,h}` to `FREESTYLE_RAW_PROBE_SRC`. When the option is
ON, the target gets `target_compile_definitions(... PRIVATE
FREESTYLE_LOG_ENABLE)`. When OFF, the source files compile to empty
object files and the binary is functionally identical to the
no-instrumentation build.

**Standalone mirror:** the standalone's top-level `CMakeLists.txt` will
need the same `option()` and a guarded `target_compile_definitions(...
FREESTYLE_LOG_ENABLE)` on `freestyle_3ds_probe`.

### `source/blender/freestyle/intern/probe/raw_viewmap_probe.cc`

Added two `#ifdef FREESTYLE_LOG_ENABLE` blocks: one at the top of
`main()` that calls `Log::init()` and writes the run manifest, one at
each return point that calls `Log::shutdown()`. The manifest captures
`blender_version`, `source`, `scene`, `argc`, `argv` so two runs of the
same scene with the same arguments produce byte-identical manifests.

**Standalone mirror:** the same init/shutdown/manifest pattern needs
to be added at `tools/freestyle_3ds_probe.cpp`'s `main()` entry and exit.
The manifest payload should match keys exactly (`source` would be
`"freestyle_3ds_probe"` instead of `"freestyle_raw_probe"`).

## Build verification

Both builds pass on macOS 12.7.1 / Apple Clang 14:

| Build | `WITH_FREESTYLE_LOG` | `FREESTYLE_LOG_DIR` | Probe outputs | Logs written |
|---|---|---|---|---|
| OFF | unset | unset | normal | none |
| OFF | unset | set | normal | none (compile gate) |
| ON | set | unset | normal | none (runtime gate) |
| ON | set | set | normal | `manifest.json` written |

Object-file proof of compile-time gate: with `WITH_FREESTYLE_LOG=OFF`,
`FreestyleLog.cpp.o` is 680 bytes with no symbols. With ON, it is
780 KB with 797 symbols. The compile-time gate is doing what the plan
required.
