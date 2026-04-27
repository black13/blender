#!/usr/bin/env python3
"""Diff Freestyle JSONL logs from two runs (e.g. Blender vs freestyle-qt5).

Reads two log directories (each containing manifest.json plus per-stage
*.jsonl files), classifies counter divergences into Tier 1 (HARD FAIL,
exact match), Tier 2 (HARD FAIL within +/- 1%), Tier 3 (SOFT WARNING,
report only), and emits a markdown report.

Exit code:
    0 if every Tier 1 and Tier 2 counter agrees on every fixture
    1 otherwise

Usage:
    diff_logs.py <log_dir_a> <log_dir_b> [--out report.md] [--label-a NAME]
                 [--label-b NAME] [--tolerance-pct 1.0]

The harness is deliberately tolerant of structural deltas: events that
exist on one side but not the other (e.g. visibility-grid events from
Blender's adaptive modes that the standalone lacks) are reported as
Tier 3 soft warnings.
"""

import argparse
import json
import math
import os
import sys
from typing import Any, Dict, List, Optional, Tuple


# ----------------------------------------------------------------------
# Tier classification — must stay in sync with INSTRUMENTATION_NOTES.md.
# ----------------------------------------------------------------------

# Tier 1: must match exactly (Δ = 0).
# Maps "<stage>.<event>.<field>" -> True
TIER1_FIELDS = {
    "loader.shape_summary.numFaces_after_clip",
    "wxedge.shape_summary.num_vertices",
    "wxedge.shape_summary.num_edges",
    "wxedge.shape_summary.num_faces",
    "wxedge.shape_summary.num_border_edges",
    "wxedge.shape_summary.num_paired_edges",
}

# Tier 2: must match within +/- 1% (or exact for purely topological).
# Value is "exact" or "pct".
TIER2_FIELDS = {
    "detector.global_stats.total_silhouette": "pct",
    "detector.global_stats.total_crease": "pct",
    "detector.global_stats.total_border": "exact",
    "detector.global_stats.total_normal_discontinuity_edges": "exact",
    "detector.global_stats.total_ff_xor_edges": "pct",
    "detector.global_stats.total_hard_silhouette_candidates": "pct",
    "detector.shape_stats.normal_discontinuity_edges": "exact",
    "detector.shape_stats.ff_xor_edges": "pct",
    "detector.shape_stats.silhouette_edges": "pct",
    "detector.shape_stats.crease_edges": "pct",
    "detector.shape_stats.border_edges": "exact",
}

# Tier 3: report-only soft warning. Fields here are still emitted in the
# report but do not affect exit code.
TIER3_FIELDS = {
    "viewmap.visibility_done.num_view_edges_total",
    "viewmap.visibility_done.num_view_edges_qi_0",
    "viewmap.visibility_done.num_view_edges_qi_1",
    "viewmap.visibility_done.num_view_edges_qi_2plus",
    "chain.summary.num_output_strokes",
    "chain.summary.total_stroke_length_2d",
    "chain.summary.mean_stroke_length",
    "chain.summary.max_stroke_length",
}


# ----------------------------------------------------------------------
# I/O helpers
# ----------------------------------------------------------------------


def read_jsonl(path: str) -> List[Dict[str, Any]]:
    """Load one JSONL file as a list of dicts."""
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            out.append(json.loads(line))
    return out


def load_log_dir(path: str) -> Dict[str, Any]:
    """Load a log directory.

    Returns:
        {
          "manifest": {...},
          "run_info": {...} or {},
          "stages": {<stage_name>: [event_dict, ...]},
        }
    """
    manifest_path = os.path.join(path, "manifest.json")
    manifest = {}
    if os.path.isfile(manifest_path):
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)

    run_info_path = os.path.join(path, "run_info.json")
    run_info = {}
    if os.path.isfile(run_info_path):
        with open(run_info_path, "r", encoding="utf-8") as f:
            run_info = json.load(f)

    stages: Dict[str, List[Dict[str, Any]]] = {}
    for fname in sorted(os.listdir(path)):
        if not fname.endswith(".jsonl"):
            continue
        stage_name = fname[: -len(".jsonl")]
        stages[stage_name] = read_jsonl(os.path.join(path, fname))

    return {"manifest": manifest, "run_info": run_info, "stages": stages}


# ----------------------------------------------------------------------
# Comparison logic
# ----------------------------------------------------------------------


def get_singleton_event(events: List[Dict[str, Any]], event_name: str) -> Optional[Dict[str, Any]]:
    """Return the single event with given name, or None if zero or multiple."""
    matches = [e for e in events if e.get("event") == event_name]
    if len(matches) == 1:
        return matches[0]
    return None


def classify_field(stage: str, event: str, field: str) -> Tuple[Optional[str], Optional[str]]:
    """Return (tier, mode) for a field.

    tier is one of "1", "2", "3", or None (untracked counter; reported
    informationally if both sides have it).
    mode is "exact" or "pct" or None.
    """
    fq = f"{stage}.{event}.{field}"
    if fq in TIER1_FIELDS:
        return "1", "exact"
    if fq in TIER2_FIELDS:
        return "2", TIER2_FIELDS[fq]
    if fq in TIER3_FIELDS:
        return "3", "report"
    return None, None


def compare_numeric(a: float, b: float, mode: str, tolerance_pct: float) -> Tuple[bool, str]:
    """Return (ok, reason).

    mode: "exact" -> ok iff a == b
          "pct"   -> ok iff |a - b| <= max(1, tolerance_pct/100 * max(|a|,|b|))
    """
    if mode == "exact":
        return (a == b), f"a={a} b={b}"
    if mode == "pct":
        scale = max(abs(a), abs(b))
        tol = max(1.0, tolerance_pct / 100.0 * scale)
        diff = abs(a - b)
        return (diff <= tol), f"a={a} b={b} diff={diff:.4g} tol={tol:.4g}"
    return True, ""


def compare_event_pair(
    stage: str,
    ea: Dict[str, Any],
    eb: Dict[str, Any],
    tolerance_pct: float,
) -> List[Dict[str, Any]]:
    """Compare two same-named events field-by-field. Returns rows."""
    event_name = ea.get("event") or eb.get("event") or "<?>"
    rows = []
    fields = sorted(set(ea.keys()) | set(eb.keys()))
    for field in fields:
        if field in ("stage", "event"):
            continue
        va = ea.get(field, None)
        vb = eb.get(field, None)
        tier, mode = classify_field(stage, event_name, field)
        # Numeric comparison only if both are numeric.
        is_num = isinstance(va, (int, float)) and isinstance(vb, (int, float))
        ok = None
        detail = ""
        if is_num:
            if tier in ("1", "2"):
                ok, detail = compare_numeric(float(va), float(vb), mode, tolerance_pct)
            elif tier == "3":
                ok, detail = True, f"a={va} b={vb}"  # always pass; just report
            else:
                ok = (va == vb)
                detail = f"a={va} b={vb}"
        else:
            ok = (va == vb)
            detail = f"a={va!r} b={vb!r}"
        rows.append({
            "stage": stage,
            "event": event_name,
            "field": field,
            "tier": tier or "-",
            "ok": ok,
            "detail": detail,
        })
    return rows


def diff_stage(
    stage: str,
    ea_list: List[Dict[str, Any]],
    eb_list: List[Dict[str, Any]],
    tolerance_pct: float,
) -> List[Dict[str, Any]]:
    """Diff two stage-event lists. For singleton events (config,
    shape_summary, global_stats, etc) we pair by event name. For
    multi-event types (edge_classified, view_edge, vertex_added) we
    just compare event-counts; per-exemplar diffing is not done here
    because exemplar IDs are unstable across implementations.
    """
    rows = []
    a_event_names = sorted({e.get("event", "") for e in ea_list})
    b_event_names = sorted({e.get("event", "") for e in eb_list})

    # Event-count diff for every distinct event type.
    all_names = sorted(set(a_event_names) | set(b_event_names))
    for name in all_names:
        ca = sum(1 for e in ea_list if e.get("event") == name)
        cb = sum(1 for e in eb_list if e.get("event") == name)
        rows.append({
            "stage": stage,
            "event": name,
            "field": "<count>",
            "tier": "-",
            "ok": (ca == cb),
            "detail": f"a={ca} b={cb}",
        })

    # Singleton-event field diffs.
    singleton_events = {
        "loader": ["shape_summary", "ifs_emitted", "transform", "input_counts", "shape_begin"],
        "wxedge": ["shape_begin", "shape_summary"],
        "detector": ["config", "shape_begin", "shape_stats", "global_stats"],
        "viewmap": ["config", "initial_view_edges", "cusps", "intersections", "visibility_done"],
        "chain": ["canvas_draw_begin", "create_input", "summary"],
    }
    for ev_name in singleton_events.get(stage, []):
        ea = get_singleton_event(ea_list, ev_name)
        eb = get_singleton_event(eb_list, ev_name)
        if ea is None and eb is None:
            continue
        if ea is None:
            rows.append({
                "stage": stage, "event": ev_name, "field": "<presence>",
                "tier": "-", "ok": False, "detail": "missing on side A",
            })
            continue
        if eb is None:
            rows.append({
                "stage": stage, "event": ev_name, "field": "<presence>",
                "tier": "-", "ok": False, "detail": "missing on side B",
            })
            continue
        rows.extend(compare_event_pair(stage, ea, eb, tolerance_pct))

    return rows


# ----------------------------------------------------------------------
# Markdown report
# ----------------------------------------------------------------------


def md_table(headers: List[str], rows: List[List[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(r) + " |")
    return "\n".join(out)


def write_report(
    label_a: str,
    label_b: str,
    log_a: Dict[str, Any],
    log_b: Dict[str, Any],
    rows: List[Dict[str, Any]],
    out_path: Optional[str],
    tolerance_pct: float,
) -> int:
    """Build the markdown report and decide exit code."""
    tier1_fails = [r for r in rows if r["tier"] == "1" and not r["ok"]]
    tier2_fails = [r for r in rows if r["tier"] == "2" and not r["ok"]]
    tier3_warns = [r for r in rows if r["tier"] == "3" and not r["ok"]]
    other_diffs = [r for r in rows if r["tier"] == "-" and not r["ok"]]

    exit_code = 1 if (tier1_fails or tier2_fails) else 0
    verdict = "PASS" if exit_code == 0 else "FAIL"

    lines: List[str] = []
    lines.append(f"# Freestyle log diff: {label_a} vs {label_b}")
    lines.append("")
    lines.append(f"**Verdict:** {verdict}")
    lines.append("")
    lines.append(f"- Tier 1 failures: **{len(tier1_fails)}**")
    lines.append(f"- Tier 2 failures: **{len(tier2_fails)}**")
    lines.append(f"- Tier 3 soft-warning differences: {len(tier3_warns)}")
    lines.append(f"- Untiered structural differences: {len(other_diffs)}")
    lines.append(f"- Tolerance: ±{tolerance_pct}% on Tier 2 percent fields")
    lines.append("")

    # Manifest comparison.
    lines.append("## Manifest")
    ma = log_a.get("manifest", {})
    mb = log_b.get("manifest", {})
    keys = sorted(set(ma.keys()) | set(mb.keys()))
    if keys:
        rs = []
        for k in keys:
            va = ma.get(k, "—")
            vb = mb.get(k, "—")
            same = "✓" if va == vb else "✗"
            rs.append([k, json.dumps(va), json.dumps(vb), same])
        lines.append(md_table(["field", label_a, label_b, "match"], rs))
    else:
        lines.append("_(no manifest on either side)_")
    lines.append("")

    # run_info comparison.
    ria = log_a.get("run_info", {})
    rib = log_b.get("run_info", {})
    if ria or rib:
        lines.append("## Run info")
        keys = sorted(set(ria.keys()) | set(rib.keys()))
        rs = []
        for k in keys:
            va = ria.get(k, "—")
            vb = rib.get(k, "—")
            same = "✓" if va == vb else "✗"
            rs.append([k, json.dumps(va), json.dumps(vb), same])
        lines.append(md_table(["field", label_a, label_b, "match"], rs))
        lines.append("")

    # Tier 1 failures
    if tier1_fails:
        lines.append("## Tier 1 failures (HARD)")
        rs = [[r["stage"], r["event"], r["field"], r["detail"]]
              for r in tier1_fails]
        lines.append(md_table(["stage", "event", "field", "detail"], rs))
        lines.append("")

    # Tier 2 failures
    if tier2_fails:
        lines.append("## Tier 2 failures (HARD, ±1%)")
        rs = [[r["stage"], r["event"], r["field"], r["detail"]]
              for r in tier2_fails]
        lines.append(md_table(["stage", "event", "field", "detail"], rs))
        lines.append("")

    # Tier 3 differences
    if tier3_warns:
        lines.append("## Tier 3 differences (SOFT WARNING)")
        rs = [[r["stage"], r["event"], r["field"], r["detail"]]
              for r in tier3_warns]
        lines.append(md_table(["stage", "event", "field", "detail"], rs))
        lines.append("")

    # Untiered structural differences
    if other_diffs:
        lines.append("## Other differences (informational)")
        rs = [[r["stage"], r["event"], r["field"], r["detail"]]
              for r in other_diffs[:50]]
        lines.append(md_table(["stage", "event", "field", "detail"], rs))
        if len(other_diffs) > 50:
            lines.append(f"_...and {len(other_diffs) - 50} more_")
        lines.append("")

    # Counter table per stage (always shown)
    lines.append("## Per-stage event counts")
    stages_seen = sorted(set(log_a["stages"].keys()) | set(log_b["stages"].keys()))
    for stage in stages_seen:
        lines.append(f"### `{stage}`")
        ea_list = log_a["stages"].get(stage, [])
        eb_list = log_b["stages"].get(stage, [])
        names = sorted({e.get("event", "") for e in ea_list} | {e.get("event", "") for e in eb_list})
        rs = []
        for name in names:
            ca = sum(1 for e in ea_list if e.get("event") == name)
            cb = sum(1 for e in eb_list if e.get("event") == name)
            same = "✓" if ca == cb else "✗"
            rs.append([name, str(ca), str(cb), same])
        lines.append(md_table(["event", label_a, label_b, "match"], rs))
        lines.append("")

    report = "\n".join(lines)
    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"wrote {out_path}", file=sys.stderr)
    else:
        print(report)
    return exit_code


# ----------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("log_a", help="path to first log directory")
    p.add_argument("log_b", help="path to second log directory")
    p.add_argument("--out", default=None,
                   help="output markdown report path (default: stdout)")
    p.add_argument("--label-a", default="A", help="display label for log_a")
    p.add_argument("--label-b", default="B", help="display label for log_b")
    p.add_argument("--tolerance-pct", type=float, default=1.0,
                   help="Tier 2 percent tolerance (default 1.0)")
    args = p.parse_args()

    log_a = load_log_dir(args.log_a)
    log_b = load_log_dir(args.log_b)

    rows: List[Dict[str, Any]] = []
    stages = sorted(set(log_a["stages"].keys()) | set(log_b["stages"].keys()))
    for stage in stages:
        ea_list = log_a["stages"].get(stage, [])
        eb_list = log_b["stages"].get(stage, [])
        rows.extend(diff_stage(stage, ea_list, eb_list, args.tolerance_pct))

    return write_report(
        args.label_a, args.label_b, log_a, log_b, rows, args.out, args.tolerance_pct,
    )


if __name__ == "__main__":
    sys.exit(main())
