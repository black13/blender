"""Command-line friendly walkthroughs of mesh, face, and feature-edge state.

This module is intentionally debugger-oriented. It does not try to hide the
intermediate decisions that later Freestyle-style stages will depend on.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from .camera import Camera
from .chaining import Chain, chain_feature_edges
from .features import classify_feature_edges, feature_edges_from_mesh_edges
from .geom import Vec2, angle_degrees
from .mesh import Mesh
from .pdf import write_chains_pdf


@dataclass(frozen=True)
class FaceRecord:
    index: int
    vertices: tuple[int, ...]
    center: tuple[float, float, float]
    normal: tuple[float, float, float]
    front_facing: bool


@dataclass(frozen=True)
class EdgeRecord:
    key: tuple[int, int]
    vertices: tuple[int, int]
    adjacent_faces: tuple[int, ...]
    marked: bool
    dihedral_angle_degrees: float | None
    kinds: tuple[str, ...]


@dataclass(frozen=True)
class ChainRecord:
    index: int
    edge_keys: tuple[tuple[int, int], ...]
    vertex_indices: tuple[int, ...]
    kinds: tuple[str, ...]
    closed: bool
    projected_role: str | None = None
    containment_depth: int | None = None
    projected_area: float | None = None


@dataclass(frozen=True)
class WalkthroughMode:
    name: str
    edge_count: int
    chain_count: int
    chains: tuple[ChainRecord, ...]


@dataclass(frozen=True)
class WalkthroughReport:
    camera: dict[str, object]
    vertices: tuple[tuple[float, float, float], ...]
    faces: tuple[FaceRecord, ...]
    edges: tuple[EdgeRecord, ...]
    modes: tuple[WalkthroughMode, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "camera": self.camera,
            "vertices": list(self.vertices),
            "faces": [asdict(face) for face in self.faces],
            "edges": [asdict(edge) for edge in self.edges],
            "modes": [asdict(mode) for mode in self.modes],
        }

    def to_text(self) -> str:
        lines: list[str] = []
        lines.append("Camera")
        for key in sorted(self.camera):
            lines.append(f"  {key}: {self.camera[key]}")

        lines.append("")
        lines.append("Vertices")
        for index, vertex in enumerate(self.vertices):
            lines.append(f"  v{index}: {vertex}")

        lines.append("")
        lines.append("Faces")
        for face in self.faces:
            orientation = "front" if face.front_facing else "back"
            lines.append(
                f"  f{face.index}: vertices={face.vertices} center={face.center} normal={face.normal} facing={orientation}"
            )

        lines.append("")
        lines.append("Edges")
        for edge in self.edges:
            angle_text = (
                "none"
                if edge.dihedral_angle_degrees is None
                else f"{edge.dihedral_angle_degrees:.3f}"
            )
            kinds_text = ",".join(edge.kinds) if edge.kinds else "none"
            lines.append(
                f"  e{edge.key}: vertices={edge.vertices} faces={edge.adjacent_faces} angle={angle_text} marked={edge.marked} kinds={kinds_text}"
            )

        lines.append("")
        lines.append("Modes")
        for mode in self.modes:
            lines.append(f"  {mode.name}: edges={mode.edge_count} chains={mode.chain_count}")
            for chain in mode.chains:
                kinds_text = ",".join(chain.kinds) if chain.kinds else "none"
                role_text = chain.projected_role if chain.projected_role is not None else "none"
                depth_text = "none" if chain.containment_depth is None else str(chain.containment_depth)
                area_text = "none" if chain.projected_area is None else f"{chain.projected_area:.3f}"
                lines.append(
                    f"    chain {chain.index}: closed={chain.closed} kinds={kinds_text} role={role_text} depth={depth_text} area={area_text} vertices={chain.vertex_indices} edges={chain.edge_keys}"
                )

        lines.append("")
        return "\n".join(lines)


def _camera_record(camera: Camera) -> dict[str, object]:
    return {
        "position": camera.position,
        "target": camera.target,
        "up": camera.up,
        "projection": camera.projection,
        "fov_y_degrees": camera.fov_y_degrees,
        "orthographic_height": camera.orthographic_height,
        "image_width": camera.image_width,
        "image_height": camera.image_height,
        "forward": camera.forward,
        "right": camera.right,
        "true_up": camera.true_up,
    }


def _project_chain_points(mesh: Mesh, camera: Camera, chain: Chain) -> tuple[Vec2, ...]:
    """Project one chain's vertices into image space."""
    return tuple(camera.project_point(mesh.vertices[vertex_index]) for vertex_index in chain.vertex_indices)


def _polygon_without_duplicate_closure(points: tuple[Vec2, ...]) -> tuple[Vec2, ...]:
    """Drop a repeated terminal vertex from a closed polyline if present."""
    if len(points) > 1 and points[0] == points[-1]:
        return points[:-1]
    return points


def _polygon_area(points: tuple[Vec2, ...]) -> float:
    """Return the signed image-space area of a closed polygon."""
    polygon = _polygon_without_duplicate_closure(points)
    if len(polygon) < 3:
        return 0.0

    area = 0.0
    for index, point in enumerate(polygon):
        next_point = polygon[(index + 1) % len(polygon)]
        area += point[0] * next_point[1] - next_point[0] * point[1]
    return 0.5 * area


def _point_in_polygon(point: Vec2, polygon: tuple[Vec2, ...]) -> bool:
    """Return whether a point lies inside a polygon using ray casting."""
    if len(polygon) < 3:
        return False

    inside = False
    x_value, y_value = point
    previous = polygon[-1]
    for current in polygon:
        x0, y0 = previous
        x1, y1 = current
        intersects = (y0 > y_value) != (y1 > y_value)
        if intersects:
            edge_x = ((x1 - x0) * (y_value - y0) / (y1 - y0)) + x0
            if x_value < edge_x:
                inside = not inside
        previous = current
    return inside


def _projected_chain_metadata(
    mesh: Mesh,
    camera: Camera,
    chains: list[Chain],
) -> list[dict[str, object]]:
    """Classify closed projected chains as outer or interior loops.

    This is a small projected-space helper for the walkthrough tools. It is not
    the full Freestyle visibility or ViewMap logic. For the low-face
    verification scenes, we distinguish loops by projected containment:

    - `outer`: not contained by any larger closed projected loop
    - `interior`: contained by one or more larger closed projected loops

    The "larger" restriction matters for concentric shapes like hollow prisms.
    A naive centroid-in-polygon test would mark both loops as interior because
    the centroid of both loops lies near the common center.
    """
    metadata: list[dict[str, object]] = []
    polygons: list[tuple[Vec2, ...] | None] = []
    areas: list[float | None] = []

    for chain in chains:
        polygon = None
        area = None
        if chain.closed:
            projected_points = _project_chain_points(mesh, camera, chain)
            polygon = _polygon_without_duplicate_closure(projected_points)
            if len(polygon) >= 3:
                area = abs(_polygon_area(projected_points))
        polygons.append(polygon)
        areas.append(area)
        metadata.append({"projected_area": area, "containment_depth": None, "projected_role": None})

    for index, polygon in enumerate(polygons):
        if polygon is None:
            continue
        sample_point = (
            sum(point[0] for point in polygon) / float(len(polygon)),
            sum(point[1] for point in polygon) / float(len(polygon)),
        )
        depth = 0
        for other_index, other_polygon in enumerate(polygons):
            if other_index == index or other_polygon is None:
                continue
            if areas[other_index] is None or areas[index] is None:
                continue
            if areas[other_index] <= (areas[index] + 1.0e-9):
                continue
            if _point_in_polygon(sample_point, other_polygon):
                depth += 1

        metadata[index]["containment_depth"] = depth
        metadata[index]["projected_role"] = "interior" if depth > 0 else "outer"

    return metadata


def _chain_records_from_metadata(
    chains: list[Chain],
    metadata: list[dict[str, object]],
) -> tuple[ChainRecord, ...]:
    """Attach precomputed projected-loop metadata to a list of chains."""
    return tuple(
        ChainRecord(
            index=index,
            edge_keys=tuple(chain.edge_keys),
            vertex_indices=tuple(chain.vertex_indices),
            kinds=tuple(sorted(chain.kinds)),
            closed=chain.closed,
            projected_role=metadata[index]["projected_role"],
            containment_depth=metadata[index]["containment_depth"],
            projected_area=metadata[index]["projected_area"],
        )
        for index, chain in enumerate(chains)
    )


def _chain_records(mesh: Mesh, camera: Camera, chains: list[Chain]) -> tuple[ChainRecord, ...]:
    """Attach projected-loop metadata to a list of chains."""
    metadata = _projected_chain_metadata(mesh, camera, chains)
    return _chain_records_from_metadata(chains, metadata)


def _filter_chains_by_projected_role(
    chains: list[Chain],
    metadata: list[dict[str, object]],
    *,
    role: str,
) -> tuple[list[Chain], list[dict[str, object]]]:
    """Filter chains and metadata by their projected loop role."""
    filtered_chains = []
    filtered_metadata = []
    for chain, info in zip(chains, metadata):
        if info["projected_role"] == role:
            filtered_chains.append(chain)
            filtered_metadata.append(info)
    return filtered_chains, filtered_metadata


def _mode_record(mesh: Mesh, camera: Camera, name: str, chains: list[Chain]) -> WalkthroughMode:
    """Build one walkthrough mode record from its chains."""
    return WalkthroughMode(
        name=name,
        edge_count=sum(len(chain.edge_keys) for chain in chains),
        chain_count=len(chains),
        chains=_chain_records(mesh, camera, chains),
    )


def _mode_record_from_metadata(
    name: str,
    chains: list[Chain],
    metadata: list[dict[str, object]],
) -> WalkthroughMode:
    """Build one walkthrough mode record using metadata from the parent set."""
    return WalkthroughMode(
        name=name,
        edge_count=sum(len(chain.edge_keys) for chain in chains),
        chain_count=len(chains),
        chains=_chain_records_from_metadata(chains, metadata),
    )


def build_walkthrough_report(
    mesh: Mesh,
    camera: Camera,
    *,
    crease_angle_degrees: float = 60.0,
) -> WalkthroughReport:
    """Build the full debugger-facing walkthrough report for one mesh/camera."""
    face_front_facing = tuple(
        camera.is_front_facing(center, normal)
        for center, normal in zip(mesh.face_centers, mesh.face_normals)
    )

    faces = tuple(
        FaceRecord(
            index=index,
            vertices=tuple(mesh.faces[index]),
            center=mesh.face_centers[index],
            normal=mesh.face_normals[index],
            front_facing=face_front_facing[index],
        )
        for index in range(len(mesh.faces))
    )

    all_features = classify_feature_edges(
        mesh,
        camera,
        crease_angle_degrees=crease_angle_degrees,
        include_border=True,
        include_silhouette=True,
        include_crease=True,
        include_edge_mark=True,
    )
    kinds_by_edge = {edge.key: tuple(sorted(edge.kinds)) for edge in all_features}

    edges = []
    for edge in mesh.edges:
        dihedral_angle = None
        if len(edge.faces) == 2:
            face_a, face_b = edge.faces
            dihedral_angle = angle_degrees(mesh.face_normals[face_a], mesh.face_normals[face_b])
        edges.append(
            EdgeRecord(
                key=edge.key,
                vertices=edge.vertices,
                adjacent_faces=edge.faces,
                marked=edge.marked,
                dihedral_angle_degrees=dihedral_angle,
                kinds=kinds_by_edge.get(edge.key, ()),
            )
        )

    mode_edge_sets = {
        "facet": feature_edges_from_mesh_edges(mesh, kind="facet"),
        "border": classify_feature_edges(
            mesh,
            camera,
            crease_angle_degrees=crease_angle_degrees,
            include_border=True,
            include_silhouette=False,
            include_crease=False,
            include_edge_mark=False,
        ),
        "silhouette": classify_feature_edges(
            mesh,
            camera,
            crease_angle_degrees=crease_angle_degrees,
            include_border=False,
            include_silhouette=True,
            include_crease=False,
            include_edge_mark=False,
        ),
        "crease": classify_feature_edges(
            mesh,
            camera,
            crease_angle_degrees=crease_angle_degrees,
            include_border=False,
            include_silhouette=False,
            include_crease=True,
            include_edge_mark=False,
        ),
        "all": all_features,
    }

    modes = []
    silhouette_chains = chain_feature_edges(mode_edge_sets["silhouette"])
    silhouette_metadata = _projected_chain_metadata(mesh, camera, silhouette_chains)
    silhouette_outer_chains, silhouette_outer_metadata = _filter_chains_by_projected_role(
        silhouette_chains,
        silhouette_metadata,
        role="outer",
    )
    silhouette_interior_chains, silhouette_interior_metadata = _filter_chains_by_projected_role(
        silhouette_chains,
        silhouette_metadata,
        role="interior",
    )

    for mode_name in ("facet", "border", "silhouette", "crease", "all"):
        features = mode_edge_sets[mode_name]
        chains = chain_feature_edges(features)
        modes.append(_mode_record(mesh, camera, mode_name, chains))
    modes.append(_mode_record_from_metadata("silhouette_outer", silhouette_outer_chains, silhouette_outer_metadata))
    modes.append(
        _mode_record_from_metadata(
            "silhouette_interior",
            silhouette_interior_chains,
            silhouette_interior_metadata,
        )
    )

    return WalkthroughReport(
        camera=_camera_record(camera),
        vertices=tuple(mesh.vertices),
        faces=faces,
        edges=tuple(edges),
        modes=tuple(modes),
    )


def write_walkthrough(
    output_dir: str | Path,
    mesh: Mesh,
    camera: Camera,
    *,
    crease_angle_degrees: float = 60.0,
    stroke_width: float = 2.0,
) -> Path:
    """Write PDFs and text/JSON reports for one walkthrough run."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)

    report = build_walkthrough_report(mesh, camera, crease_angle_degrees=crease_angle_degrees)

    mode_features = {
        "facet": feature_edges_from_mesh_edges(mesh, kind="facet"),
        "border": classify_feature_edges(
            mesh,
            camera,
            crease_angle_degrees=crease_angle_degrees,
            include_border=True,
            include_silhouette=False,
            include_crease=False,
            include_edge_mark=False,
        ),
        "silhouette": classify_feature_edges(
            mesh,
            camera,
            crease_angle_degrees=crease_angle_degrees,
            include_border=False,
            include_silhouette=True,
            include_crease=False,
            include_edge_mark=False,
        ),
        "crease": classify_feature_edges(
            mesh,
            camera,
            crease_angle_degrees=crease_angle_degrees,
            include_border=False,
            include_silhouette=False,
            include_crease=True,
            include_edge_mark=False,
        ),
        "all": classify_feature_edges(
            mesh,
            camera,
            crease_angle_degrees=crease_angle_degrees,
            include_border=True,
            include_silhouette=True,
            include_crease=True,
            include_edge_mark=True,
        ),
    }

    silhouette_chains = chain_feature_edges(mode_features["silhouette"])
    silhouette_metadata = _projected_chain_metadata(mesh, camera, silhouette_chains)
    silhouette_outer_chains, _ = _filter_chains_by_projected_role(
        silhouette_chains,
        silhouette_metadata,
        role="outer",
    )
    silhouette_interior_chains, _ = _filter_chains_by_projected_role(
        silhouette_chains,
        silhouette_metadata,
        role="interior",
    )
    mode_chains = {
        "facet": chain_feature_edges(mode_features["facet"]),
        "border": chain_feature_edges(mode_features["border"]),
        "silhouette": silhouette_chains,
        "silhouette_outer": silhouette_outer_chains,
        "silhouette_interior": silhouette_interior_chains,
        "crease": chain_feature_edges(mode_features["crease"]),
        "all": chain_feature_edges(mode_features["all"]),
    }

    for mode_name in ("facet", "border", "silhouette", "silhouette_outer", "silhouette_interior", "crease", "all"):
        chains = mode_chains[mode_name]
        write_chains_pdf(
            str(directory / f"{mode_name}.pdf"),
            mesh,
            camera,
            chains,
            stroke_width=stroke_width,
        )

    (directory / "report.txt").write_text(report.to_text(), encoding="utf-8")
    (directory / "report.json").write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    return directory
