"""Minimal vector PDF export for chained feature lines and face fills."""

from __future__ import annotations

from dataclasses import dataclass

from .camera import Camera
from .chaining import Chain
from .geom import Vec3, add, cross, dot, length, mul, normalize, sub
from .mesh import Mesh


def _format_number(value: float) -> str:
    if abs(value) < 1.0e-9:
        return "0"
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def _parse_hex_color(stroke: str) -> tuple[float, float, float]:
    if len(stroke) != 7 or not stroke.startswith("#"):
        raise ValueError("stroke must be in #RRGGBB format")

    return (
        int(stroke[1:3], 16) / 255.0,
        int(stroke[3:5], 16) / 255.0,
        int(stroke[5:7], 16) / 255.0,
    )


def _triangulate_mesh(mesh: Mesh) -> tuple[list, dict[int, list[int]]]:
    """Fan-triangulate mesh faces; return (triangles, face_id → tri_indices)."""
    from .grid import Triangle
    triangles = []
    face_tri_map: dict[int, list[int]] = {}
    tri_idx = 0
    for face_id, face in enumerate(mesh.faces):
        v0 = mesh.vertices[face[0]]
        face_tri_map[face_id] = []
        for i in range(1, len(face) - 1):
            v1 = mesh.vertices[face[i]]
            v2 = mesh.vertices[face[i + 1]]
            n = normalize(cross(sub(v1, v0), sub(v2, v0)))
            triangles.append(Triangle(v0, v1, v2, n))
            face_tri_map[face_id].append(tri_idx)
            tri_idx += 1
    return triangles, face_tri_map


def face_visibility(
    mesh: Mesh,
    camera: Camera,
    *,
    grid_cell_size: float | None = None,
) -> dict[int, int]:
    """Return QI (occlusion count) for every front-facing face.

    QI=0 means the face centroid has a clear line of sight to the camera.
    QI>0 means that many triangles occlude it.  Back-facing faces are omitted.

    Ray is cast from each face centroid (offset along its normal to avoid
    self-intersection) toward the camera through the mesh triangle grid.
    """
    from .grid import Grid

    triangles, face_tri_map = _triangulate_mesh(mesh)
    grid = Grid(triangles, cell_size=grid_cell_size)

    result: dict[int, int] = {}
    for face_id, (normal, center) in enumerate(zip(mesh.face_normals, mesh.face_centers)):
        if not camera.is_front_facing(center, normal):
            continue
        ray_dir = sub(camera.position, center)
        ray_len = length(ray_dir)
        if ray_len < 1e-10:
            result[face_id] = 0
            continue

        # Push origin off the surface so we don't self-intersect
        origin = add(center, mul(normal, 1e-4))
        exclude = set(face_tri_map[face_id])

        hits = grid.ray_cast(origin, ray_dir, ray_len)
        qi = sum(1 for t, ti in hits if ti not in exclude)
        result[face_id] = qi

    return result


@dataclass(frozen=True)
class LayerSpec:
    """One rendering layer: chains drawn with a specific stroke width and color."""

    chains: tuple[Chain, ...] | list[Chain]
    stroke_width: float = 2.0
    stroke: str = "#000000"


@dataclass(frozen=True)
class FaceFillSpec:
    """Fill a set of mesh faces with a solid color.

    face_ids: which face indices to fill.
    fill: fill color in #RRGGBB.
    stroke: optional stroke color for face edges (None = no stroke).
    stroke_width: stroke width for face edges.
    """

    face_ids: tuple[int, ...] | list[int]
    fill: str
    stroke: str | None = None
    stroke_width: float = 0.5


def shade_faces(
    mesh: Mesh,
    camera: Camera,
    light_dir: Vec3 | None = None,
    *,
    ambient: float = 0.15,
    dark: str = "#1a1a1a",
    light: str = "#f0f0f0",
) -> list[FaceFillSpec]:
    """Return depth-sorted, back-face-culled FaceFillSpec list for flat shading.

    Faces pointing away from the camera are excluded. The list is ordered
    back-to-front (painter's algorithm) so chains_to_pdf_with_faces() produces
    correct overlap. Partial occlusion between faces is resolved by draw order,
    not ray-casting — use face_visibility() for line visibility (QI) instead.

    light_dir: world-space direction FROM the surface TOWARD the light (defaults to
    the direction from scene toward camera — "lit from camera").
    """
    # Default: light comes from the camera position, so the toward-light direction
    # is the opposite of where the camera looks.
    light_n: Vec3 = normalize(mul(camera.forward, -1.0) if light_dir is None else light_dir)
    dark_rgb = _parse_hex_color(dark)
    light_rgb = _parse_hex_color(light)

    tagged: list[tuple[float, int, float]] = []
    for face_id, (normal, center) in enumerate(zip(mesh.face_normals, mesh.face_centers)):
        if not camera.is_front_facing(center, normal):
            continue
        depth = dot(sub(center, camera.position), camera.forward)
        diffuse = max(0.0, dot(normal, light_n))
        brightness = ambient + (1.0 - ambient) * diffuse
        tagged.append((depth, face_id, brightness))

    tagged.sort(key=lambda t: t[0], reverse=True)  # farthest first = painter's algorithm

    specs: list[FaceFillSpec] = []
    for _, face_id, brightness in tagged:
        r = dark_rgb[0] + (light_rgb[0] - dark_rgb[0]) * brightness
        g = dark_rgb[1] + (light_rgb[1] - dark_rgb[1]) * brightness
        b = dark_rgb[2] + (light_rgb[2] - dark_rgb[2]) * brightness
        color = f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"
        specs.append(FaceFillSpec(face_ids=(face_id,), fill=color))
    return specs


def _chain_commands(mesh: Mesh, camera: Camera, chains: tuple[Chain, ...] | list[Chain]) -> list[str]:
    """Build PDF path commands for one set of chains."""
    commands: list[str] = []
    for chain in chains:
        if len(chain.vertex_indices) < 2:
            continue

        projected_points: list[tuple[float, float]] = []
        for vertex_index in chain.vertex_indices:
            x, y = camera.project_point(mesh.vertices[vertex_index])
            projected_points.append((x, float(camera.image_height) - y))

        first_x, first_y = projected_points[0]
        commands.append(f"{_format_number(first_x)} {_format_number(first_y)} m")
        for x, y in projected_points[1:]:
            commands.append(f"{_format_number(x)} {_format_number(y)} l")
        if chain.closed:
            commands.append("h")
        commands.append("S")
    return commands


def _face_fill_commands(mesh: Mesh, camera: Camera, face_fill: FaceFillSpec) -> list[str]:
    """Build PDF commands for filled faces."""
    commands: list[str] = []
    red, green, blue = _parse_hex_color(face_fill.fill)

    if face_fill.stroke is not None:
        sr, sg, sb = _parse_hex_color(face_fill.stroke)
    else:
        sr = sg = sb = red
        green = blue = 0.0

    commands.append(f"{_format_number(red)} {_format_number(green)} {_format_number(blue)} rg")

    if face_fill.stroke is not None:
        commands.append(f"{_format_number(face_fill.stroke_width)} w")
        commands.append(f"{_format_number(sr)} {_format_number(sg)} {_format_number(sb)} RG")

    for face_id in face_fill.face_ids:
        face_vertices = mesh.faces[face_id]
        if len(face_vertices) < 3:
            continue

        projected: list[tuple[float, float]] = []
        all_in_front = True
        for vi in face_vertices:
            try:
                x, y = camera.project_point(mesh.vertices[vi])
                projected.append((x, float(camera.image_height) - y))
            except ValueError:
                all_in_front = False
                break

        if not all_in_front or len(projected) < 3:
            continue

        first_x, first_y = projected[0]
        commands.append(f"{_format_number(first_x)} {_format_number(first_y)} m")
        for x, y in projected[1:]:
            commands.append(f"{_format_number(x)} {_format_number(y)} l")
        commands.append("h")

        if face_fill.stroke is not None:
            commands.append("B")  # fill and stroke
        else:
            commands.append("f")  # fill only

    return commands


def _build_pdf(content: bytes, *, width: int, height: int) -> bytes:
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] "
            f"/Resources << >> /Contents 4 0 R >>"
        ).encode("ascii"),
        b"<< /Length " + str(len(content)).encode("ascii") + b" >>\nstream\n" + content + b"endstream",
    ]

    parts: list[bytes] = [b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"]
    offsets = [0]
    current_offset = len(parts[0])

    for object_index, obj in enumerate(objects, start=1):
        offsets.append(current_offset)
        header = f"{object_index} 0 obj\n".encode("ascii")
        footer = b"\nendobj\n"
        parts.extend((header, obj, footer))
        current_offset += len(header) + len(obj) + len(footer)

    xref_offset = current_offset
    parts.append(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    parts.append(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        parts.append(f"{offset:010d} 00000 n \n".encode("ascii"))
    parts.append(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return b"".join(parts)


def chains_to_pdf_bytes(
    mesh: Mesh,
    camera: Camera,
    chains: tuple[Chain, ...] | list[Chain],
    *,
    stroke_width: float = 2.0,
    stroke: str = "#000000",
) -> bytes:
    return chains_to_pdf_bytes_layered(
        mesh,
        camera,
        LayerSpec(chains=chains, stroke_width=stroke_width, stroke=stroke),
    )


def chains_to_pdf_bytes_layered(
    mesh: Mesh,
    camera: Camera,
    *layers: LayerSpec,
) -> bytes:
    """Render multiple sets of chains as PDF layers drawn back-to-front.

    Layers are drawn in order: first layer first (appears behind), last layer
    last (appears on top).  Each layer has its own stroke width and color.
    """
    commands: list[str] = []

    for layer in layers:
        if layer.stroke_width <= 0.0:
            raise ValueError("stroke_width must be positive")

        red, green, blue = _parse_hex_color(layer.stroke)

        commands.extend((
            f"{_format_number(layer.stroke_width * 0.5)} w" if layer.stroke_width < 1.0 else f"{_format_number(layer.stroke_width)} w",
            "1 J",
            "1 j",
            f"{_format_number(red)} {_format_number(green)} {_format_number(blue)} RG",
        ))
        commands.extend(_chain_commands(mesh, camera, layer.chains))

    content = ("\n".join(commands) + "\n").encode("ascii")
    return _build_pdf(content, width=camera.image_width, height=camera.image_height)


def write_chains_pdf(
    path: str,
    mesh: Mesh,
    camera: Camera,
    chains: tuple[Chain, ...] | list[Chain],
    *,
    stroke_width: float = 2.0,
    stroke: str = "#000000",
) -> None:
    with open(path, "wb") as handle:
        handle.write(
            chains_to_pdf_bytes(
                mesh,
                camera,
                chains,
                stroke_width=stroke_width,
                stroke=stroke,
            )
        )


def write_chains_pdf_layered(
    path: str,
    mesh: Mesh,
    camera: Camera,
    *layers: LayerSpec,
) -> None:
    with open(path, "wb") as handle:
        handle.write(chains_to_pdf_bytes_layered(mesh, camera, *layers))


def chains_to_pdf_with_faces(
    mesh: Mesh,
    camera: Camera,
    face_fills: list[FaceFillSpec] | None = None,
    line_layers: list[LayerSpec] | None = None,
) -> bytes:
    """Render filled faces with optional line layers on top.

    Face fills are drawn first (behind), then line layers in order (on top).
    """
    commands: list[str] = []

    # Face fills come first (background)
    if face_fills:
        for ff in face_fills:
            commands.extend(_face_fill_commands(mesh, camera, ff))

    # Line layers come after (foreground)
    if line_layers:
        for layer in line_layers:
            if layer.stroke_width <= 0.0:
                raise ValueError("stroke_width must be positive")
            red, green, blue = _parse_hex_color(layer.stroke)
            commands.extend((
                f"{_format_number(layer.stroke_width)} w",
                "1 J", "1 j",
                f"{_format_number(red)} {_format_number(green)} {_format_number(blue)} RG",
            ))
            commands.extend(_chain_commands(mesh, camera, layer.chains))

    content = ("\n".join(commands) + "\n").encode("ascii")
    return _build_pdf(content, width=camera.image_width, height=camera.image_height)


def write_chains_pdf_with_faces(
    path: str,
    mesh: Mesh,
    camera: Camera,
    face_fills: list[FaceFillSpec] | None = None,
    line_layers: list[LayerSpec] | None = None,
) -> None:
    with open(path, "wb") as handle:
        handle.write(chains_to_pdf_with_faces(mesh, camera, face_fills, line_layers))
