"""Minimal vector PDF export for chained feature lines."""

from __future__ import annotations

from dataclasses import dataclass

from .camera import Camera
from .chaining import Chain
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


@dataclass(frozen=True)
class LayerSpec:
    """One rendering layer: chains drawn with a specific stroke width and color."""

    chains: tuple[Chain, ...] | list[Chain]
    stroke_width: float = 2.0
    stroke: str = "#000000"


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
