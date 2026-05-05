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


def icosphere(subdivisions: int = 3) -> Mesh:
    """Geodesic sphere via subdivided icosahedron. All faces equal area, no poles.

    Subdivisions 0 = icosahedron (20 faces), 1 = 80 faces, 2 = 320, 3 = 1280, etc.
    """
    phi = (1 + math.sqrt(5)) / 2
    raw_verts = [
        (-1, phi, 0), (1, phi, 0), (-1, -phi, 0), (1, -phi, 0),
        (0, -1, phi), (0, 1, phi), (0, -1, -phi), (0, 1, -phi),
        (phi, 0, -1), (phi, 0, 1), (-phi, 0, -1), (-phi, 0, 1),
    ]
    verts = []
    for v in raw_verts:
        mag = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)
        verts.append((v[0] / mag, v[1] / mag, v[2] / mag))

    faces: list[tuple[int, int, int]] = [
        (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
        (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
        (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
        (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
    ]

    for _ in range(subdivisions):
        new_verts = list(verts)
        mid_cache: dict[tuple[int, int], int] = {}
        new_faces: list[tuple[int, int, int]] = []

        def midpoint(a: int, b: int) -> int:
            key = (min(a, b), max(a, b))
            if key in mid_cache:
                return mid_cache[key]
            va, vb = new_verts[a], new_verts[b]
            mid = ((va[0] + vb[0]) / 2, (va[1] + vb[1]) / 2, (va[2] + vb[2]) / 2)
            mag = math.sqrt(mid[0] ** 2 + mid[1] ** 2 + mid[2] ** 2)
            idx = len(new_verts)
            new_verts.append((mid[0] / mag, mid[1] / mag, mid[2] / mag))
            mid_cache[key] = idx
            return idx

        for a, b, c in faces:
            ab = midpoint(a, b)
            bc = midpoint(b, c)
            ca = midpoint(c, a)
            new_faces.extend([(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)])

        verts = new_verts
        faces = new_faces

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

    # --- Icosphere (geodesic sphere) ---
    print("\n--- ICOSPHERE ---")
    ico = icosphere(subdivisions=3)

    # Note: a sphere has uniform positive curvature (K>0 everywhere),
    # so radial curvature Kr never crosses zero.  On a perfect sphere,
    # Kr = 0 only at the silhouette rim itself — there is no separate
    # suggestive contour region.  Zero SC is the correct result.
    cam = Camera(position=(0, 0, 3.5), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=800, image_height=800)
    render_shape("icosphere_front", ico, cam, out)

    cam = Camera(position=(2.5, 1.5, 2.0), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=800, image_height=800)
    render_shape("icosphere_angle", ico, cam, out)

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
