"""Render suggestive contours on complex shapes and convert to PNGs.

Usage:
  python tools/pyfreestyle_suggestive_gallery.py
  python tools/pyfreestyle_suggestive_gallery.py --shape torus
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

_ws = Path(__file__).resolve().parent.parent
if str(_ws) not in sys.path:
    sys.path.insert(0, str(_ws))

from pyfreestyle import (
    LayerSpec,
    build_winged_edge,
    Camera,
    chain_feature_edges,
    classify_feature_edges_we,
    classify_suggestive_contours,
    Mesh,
    write_chains_pdf,
    write_chains_pdf_layered,
)


def sphere(segments=24) -> Mesh:
    """UV sphere: triangle fans at poles, quad strips in between."""
    lats = max(2, segments // 2)
    lons = segments

    verts: list[tuple[float, float, float]] = []
    # North pole
    verts.append((0.0, 0.0, 1.0))
    # Rings
    for j in range(1, lats):
        phi = math.pi * j / lats
        sin_p, cos_p = math.sin(phi), math.cos(phi)
        for i in range(lons):
            theta = 2.0 * math.pi * i / lons
            verts.append((sin_p * math.cos(theta), sin_p * math.sin(theta), cos_p))
    # South pole
    verts.append((0.0, 0.0, -1.0))

    faces: list[tuple[int, ...]] = []
    # North pole fan
    for i in range(lons):
        ni = (i + 1) % lons
        faces.append((0, 1 + ni, 1 + i))
    # Equatorial quads
    for j in range(lats - 2):
        base = 1 + j * lons
        next_base = base + lons
        for i in range(lons):
            ni = (i + 1) % lons
            faces.append((base + i, base + ni, next_base + ni, next_base + i))
    # South pole fan
    south = len(verts) - 1
    last_ring_start = 1 + (lats - 2) * lons
    for i in range(lons):
        ni = (i + 1) % lons
        faces.append((last_ring_start + i, last_ring_start + ni, south))

    return Mesh(vertices=tuple(verts), faces=tuple(faces))


def torus(segments=24, ring_segments=16, major_r=1.0, minor_r=0.4) -> Mesh:
    """Torus: major radius around Y, minor radius around the ring."""
    verts: list[tuple[float, float, float]] = []
    for j in range(ring_segments):
        phi = 2.0 * math.pi * j / ring_segments
        ring_cx = major_r * math.cos(phi)
        ring_cz = major_r * math.sin(phi)
        for i in range(segments):
            theta = 2.0 * math.pi * i / segments
            x = ring_cx + minor_r * math.cos(theta) * math.cos(phi)
            y = minor_r * math.sin(theta)
            z = ring_cz + minor_r * math.cos(theta) * math.sin(phi)
            verts.append((x, y, z))

    faces = []
    for j in range(ring_segments):
        for i in range(segments):
            a = j * segments + i
            b = j * segments + (i + 1) % segments
            c = (j + 1) % ring_segments * segments + (i + 1) % segments
            d = (j + 1) % ring_segments * segments + i
            faces.append((a, b, c, d))
    return Mesh(vertices=tuple(verts), faces=tuple(faces))


def wavy_surface(res=20, size=2.0) -> Mesh:
    """Height field: z = 0.3 * sin(2πx) * cos(2πy)"""
    verts = []
    for j in range(res + 1):
        y = -size + 2.0 * size * j / res
        for i in range(res + 1):
            x = -size + 2.0 * size * i / res
            z = 0.3 * math.sin(2 * math.pi * x / size) * math.cos(2 * math.pi * y / size)
            verts.append((x, y, z))

    faces = []
    stride = res + 1
    for j in range(res):
        for i in range(res):
            a = j * stride + i
            b = a + 1
            c = a + stride + 1
            d = a + stride
            faces.append((a, b, c, d))
    return Mesh(vertices=tuple(verts), faces=tuple(faces))


def monkey_saddle(res=16) -> Mesh:
    """z = x³ - 3xy² — has 3-fold symmetry with alternate K>0 and K<0 regions."""
    verts: list[tuple[float, float, float]] = []
    radius = 1.0
    # Fan from center
    verts.append((0.0, 0.0, 0.0))
    for i in range(res):
        ang = 2.0 * math.pi * i / res
        x = radius * math.cos(ang)
        y = radius * math.sin(ang)
        z = x**3 - 3 * x * y**2
        verts.append((x, y, z))
    faces = [(0, i + 1, (i + 1) % res + 1) for i in range(res)]
    return Mesh(vertices=tuple(verts), faces=tuple(faces))


def render_shape(name: str, mesh: Mesh, camera: Camera, output_dir: Path) -> None:
    """Render silhouette + suggestive contours for one shape/camera pair."""
    we = build_winged_edge(mesh, name=name)

    # Classify features
    sil = classify_feature_edges_we(we, camera, include_border=True, include_silhouette=True,
                                     include_crease=False, include_edge_mark=False)
    sc = classify_suggestive_contours(we, camera)

    # Build wireframe for context
    wire_all = classify_feature_edges_we(we, camera, include_border=False, include_silhouette=False,
                                          include_crease=True, include_edge_mark=False, crease_angle_degrees=0.0)

    sil_chains = chain_feature_edges(list(sil))
    sc_chains = chain_feature_edges(list(sc))
    wire_chains = chain_feature_edges(list(wire_all))

    # Generate safe filename
    safe = name.replace(" ", "_").replace("/", "_")
    fn = f"{safe}.pdf"

    write_chains_pdf_layered(str(output_dir / fn), mesh, camera,
        LayerSpec(chains=wire_chains, stroke_width=0.2, stroke="#ddeeff"),
        LayerSpec(chains=sc_chains, stroke_width=1.8, stroke="#3366cc"),
        LayerSpec(chains=sil_chains, stroke_width=2.0, stroke="#000000"),
    )

    # Print stats
    sc_info = ""
    if sc:
        sc_info = f"  SC edges: {len(sc)}"
        for fe in sc[:6]:
            sc_info += f" {fe.key}"
        if len(sc) > 6:
            sc_info += " ..."

    print(f"  {name:>16}: {len(sil)} sil/border, {len(sc)} SC → {fn}{sc_info}")


def render_all(output_dir: str = "/tmp/pyfreestyle_gallery") -> None:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("SUGGESTIVE CONTOUR GALLERY")
    print("=" * 60)
    print(f"Output: {out}/")
    print()
    print("Legend: black=silhouette, blue=suggestive contour, light=wireframe")
    print()

    # --- Torus: classic shape for suggestive contours ---
    print("--- TORUS ---")
    t = torus(segments=24, ring_segments=24, major_r=1.0, minor_r=0.4)

    # Front view: camera looking down the hole
    cam = Camera(position=(0, 0, 3.5), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=800, image_height=800)
    render_shape("torus_front", t, cam, out)

    # Top view: looking through the hole
    cam = Camera(position=(0, 3.5, 0.1), target=(0, 0, 0), up=(0, 0, 1),
                 fov_y_degrees=45, image_width=800, image_height=800)
    render_shape("torus_top", t, cam, out)

    # 3/4 angle: nice rings visible
    cam = Camera(position=(2.5, 1.5, 2.5), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=800, image_height=800)
    render_shape("torus_angle", t, cam, out)

    # --- Sphere: suggestive contours form concentric circles ---
    print("\n--- SPHERE ---")
    s = sphere(segments=24)
    cam = Camera(position=(0, 0, 3.5), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=800, image_height=800)
    render_shape("sphere_front", s, cam, out)

    cam = Camera(position=(2.5, 1.5, 2.0), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=800, image_height=800)
    render_shape("sphere_angle", s, cam, out)

    # Close-up: narrow FOV shows more suggestives
    cam = Camera(position=(0, 0.3, 2.0), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=20, image_width=800, image_height=800)
    render_shape("sphere_closeup", s, cam, out)

    # --- Wavy surface ---
    print("\n--- WAVY SURFACE ---")
    w = wavy_surface(res=20, size=2.0)
    cam = Camera(position=(0.5, 1.5, 3.5), target=(0, 0, 0), up=(0, 0, 1),
                 fov_y_degrees=35, image_width=800, image_height=800)
    render_shape("wavy_front", w, cam, out)

    cam = Camera(position=(2.5, 0.5, 2.5), target=(0, 0, 0), up=(0, 0, 1),
                 fov_y_degrees=45, image_width=800, image_height=800)
    render_shape("wavy_angle", w, cam, out)

    # --- Monkey saddle ---
    print("\n--- MONKEY SADDLE ---")
    ms = monkey_saddle(res=48)
    cam = Camera(position=(0, 0.3, 2.5), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=800, image_height=800)
    render_shape("monkey_saddle_front", ms, cam, out)

    cam = Camera(position=(1.5, 1.5, 2.0), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=800, image_height=800)
    render_shape("monkey_saddle_angle", ms, cam, out)

    print(f"\nDone. Open {out}/ to view all PDFs.")
    print(f"  open {out}/torus_angle.pdf   ← best starting point")


def to_pngs(pdf_dir: str) -> None:
    """Convert all PDFs in a directory to PNGs using pymupdf."""
    try:
        import fitz
    except ImportError:
        print("pymupdf not available — skipping PNG conversion")
        return

    d = Path(pdf_dir)
    for pdf in sorted(d.glob("*.pdf")):
        doc = fitz.open(str(pdf))
        page = doc[0]
        pix = page.get_pixmap(dpi=150)
        png = pdf.with_suffix(".png")
        pix.save(str(png))
        doc.close()
        print(f"  {pdf.name} → {png.name}")


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--shape", default=None, help="Render only one shape")
    p.add_argument("--png", action="store_true", help="Convert PDFs to PNGs")
    p.add_argument("--output", default="/tmp/pyfreestyle_gallery")
    args = p.parse_args()

    render_all(args.output)
    if args.png:
        print("\nConverting to PNGs...")
        to_pngs(args.output)
