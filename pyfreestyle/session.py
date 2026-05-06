"""IPython-friendly helpers for interactive geometry and line experiments."""

from __future__ import annotations

from dataclasses import dataclass

from .camera import Camera
from .chaining import Chain, chain_feature_edges
from .features import FeatureEdge, classify_feature_edges
from .mesh import Mesh
from .pdf import chains_to_pdf_bytes


@dataclass(frozen=True)
class ExtractionResult:
    mesh: Mesh
    camera: Camera
    feature_edges: tuple[FeatureEdge, ...]
    chains: tuple[Chain, ...]

    @property
    def feature_count(self) -> int:
        return len(self.feature_edges)

    @property
    def chain_count(self) -> int:
        return len(self.chains)

    def to_pdf_bytes(self, *, stroke_width: float = 2.0, stroke: str = "#000000") -> bytes:
        return chains_to_pdf_bytes(
            self.mesh,
            self.camera,
            self.chains,
            stroke_width=stroke_width,
            stroke=stroke,
        )

    def write_pdf(self, path: str, *, stroke_width: float = 2.0, stroke: str = "#000000") -> None:
        with open(path, "wb") as handle:
            handle.write(self.to_pdf_bytes(stroke_width=stroke_width, stroke=stroke))


def default_camera(
    *,
    position: tuple[float, float, float] = (3.5, 2.5, 4.0),
    target: tuple[float, float, float] = (0.0, 0.0, 0.0),
    up: tuple[float, float, float] = (0.0, 1.0, 0.0),
    fov_y_degrees: float = 45.0,
    image_width: int = 595,
    image_height: int = 842,
    projection: str = "perspective",
    orthographic_height: float | None = None,
    paper_width_mm: float = 210.0,
    paper_height_mm: float = 297.0,
) -> Camera:
    return Camera(
        position=position,
        target=target,
        up=up,
        fov_y_degrees=fov_y_degrees,
        image_width=image_width,
        image_height=image_height,
        projection=projection,
        orthographic_height=orthographic_height,
        paper_width_mm=paper_width_mm,
        paper_height_mm=paper_height_mm,
    )


def orthographic_camera(
    *,
    position: tuple[float, float, float] = (3.5, 2.5, 4.0),
    target: tuple[float, float, float] = (0.0, 0.0, 0.0),
    up: tuple[float, float, float] = (0.0, 1.0, 0.0),
    orthographic_height: float = 6.0,
    image_width: int = 800,
    image_height: int = 600,
) -> Camera:
    return Camera(
        position=position,
        target=target,
        up=up,
        fov_y_degrees=45.0,
        image_width=image_width,
        image_height=image_height,
        projection="orthographic",
        orthographic_height=orthographic_height,
    )


def describe_mesh(mesh: Mesh) -> dict[str, int]:
    return {
        "vertices": len(mesh.vertices),
        "faces": len(mesh.faces),
        "edges": len(mesh.edges),
    }


def extract_lines(
    mesh: Mesh,
    *,
    camera: Camera | None = None,
    crease_angle_degrees: float = 60.0,
    include_border: bool = True,
    include_silhouette: bool = True,
    include_crease: bool = True,
    include_edge_mark: bool = True,
) -> ExtractionResult:
    chosen_camera = default_camera() if camera is None else camera
    feature_edges = tuple(
        classify_feature_edges(
            mesh,
            chosen_camera,
            crease_angle_degrees=crease_angle_degrees,
            include_border=include_border,
            include_silhouette=include_silhouette,
            include_crease=include_crease,
            include_edge_mark=include_edge_mark,
        )
    )
    chains = tuple(chain_feature_edges(list(feature_edges)))
    return ExtractionResult(
        mesh=mesh,
        camera=chosen_camera,
        feature_edges=feature_edges,
        chains=chains,
    )
