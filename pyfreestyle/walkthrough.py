"""Command-line friendly walkthroughs of mesh, face, and feature-edge state."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from .camera import Camera
from .chaining import Chain, chain_feature_edges
from .features import classify_feature_edges, feature_edges_from_mesh_edges
from .geom import angle_degrees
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
                lines.append(
                    f"    chain {chain.index}: closed={chain.closed} kinds={kinds_text} vertices={chain.vertex_indices} edges={chain.edge_keys}"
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


def _chain_records(chains: list[Chain]) -> tuple[ChainRecord, ...]:
    return tuple(
        ChainRecord(
            index=index,
            edge_keys=tuple(chain.edge_keys),
            vertex_indices=tuple(chain.vertex_indices),
            kinds=tuple(sorted(chain.kinds)),
            closed=chain.closed,
        )
        for index, chain in enumerate(chains)
    )


def build_walkthrough_report(
    mesh: Mesh,
    camera: Camera,
    *,
    crease_angle_degrees: float = 60.0,
) -> WalkthroughReport:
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
    for mode_name in ("facet", "border", "silhouette", "crease", "all"):
        features = mode_edge_sets[mode_name]
        chains = chain_feature_edges(features)
        modes.append(
            WalkthroughMode(
                name=mode_name,
                edge_count=len(features),
                chain_count=len(chains),
                chains=_chain_records(chains),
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

    for mode_name in ("facet", "border", "silhouette", "crease", "all"):
        chains = chain_feature_edges(mode_features[mode_name])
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
