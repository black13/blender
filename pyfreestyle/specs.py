"""Explicit scene, camera, and pipeline specifications."""

from __future__ import annotations

from dataclasses import dataclass, field

from .camera import Camera, ProjectionMode
from .mesh import Mesh
from .shapes import cylinder, extrude_polygon, hollow_prism, regular_ngon, regular_prism
from .stl import load_stl
from .winged_edge import WingedEdge, build_winged_edge


@dataclass(frozen=True)
class SceneSource:
    """Declarative description of where a mesh comes from.

    This is intentionally *not* the mesh itself. The original Freestyle code
    was organized around imported scene descriptions that were then loaded and
    processed through later stages. `SceneSource` is the first Python step
    toward that style of pipeline.
    """

    kind: str
    parameters: dict[str, object] = field(default_factory=dict)

    def summary(self) -> str:
        """Return a stable human-readable summary for logs and reports."""
        if not self.parameters:
            return self.kind
        params = ", ".join(f"{key}={value!r}" for key, value in sorted(self.parameters.items()))
        return f"{self.kind}({params})"

    def build_mesh(self) -> Mesh:
        """Materialize the scene source into an in-memory `Mesh`.

        For now this supports a small set of procedural and STL-backed sources.
        The important design point is that the *source* and the *built mesh*
        remain distinct concepts.
        """
        params = dict(self.parameters)

        if self.kind == "regular_ngon":
            return regular_ngon(**params)
        if self.kind == "regular_prism":
            return regular_prism(**params)
        if self.kind == "hollow_prism":
            return hollow_prism(**params)
        if self.kind == "extrude_polygon":
            return extrude_polygon(**params)
        if self.kind == "cylinder":
            return cylinder(**params)
        if self.kind == "stl":
            path = params.pop("path")
            weld_tolerance = params.pop("weld_tolerance", 1.0e-6)
            if params:
                raise ValueError(f"unsupported STL parameters: {sorted(params)}")
            return load_stl(path, weld_tolerance=weld_tolerance)

        raise ValueError(f"unsupported scene source kind: {self.kind}")

    def build_winged_edge(self, *, name: str = "main") -> WingedEdge:
        """Build a WingedEdge structure from this scene source.

        This mirrors the original Freestyle pipeline where scene geometry
        passes through a winged-edge builder before feature classification.
        """
        return build_winged_edge(self.build_mesh(), name=name)


@dataclass(frozen=True)
class CameraSpec:
    """Declarative camera description.

    The spec stores the parameters needed to reconstruct a movable camera.
    Keeping this separate from the `Camera` object makes the pipeline easier to
    inspect and closer in spirit to the original Freestyle code, where camera
    state is part of the scene/render configuration rather than a hidden helper.
    """

    position: tuple[float, float, float]
    target: tuple[float, float, float]
    up: tuple[float, float, float]
    image_width: int
    image_height: int
    projection: ProjectionMode = "perspective"
    fov_y_degrees: float = 45.0
    orthographic_height: float | None = None

    def build_camera(
        self,
        *,
        projection_override: ProjectionMode | None = None,
        orthographic_height_override: float | None = None,
    ) -> Camera:
        """Build a concrete `Camera`, optionally overriding projection details.

        The override path is used by debugger tools and walkthrough scripts when
        we want to inspect the same scene under a different projection without
        mutating the original specification.
        """
        projection = self.projection if projection_override is None else projection_override
        orthographic_height = self.orthographic_height
        if orthographic_height_override is not None:
            orthographic_height = orthographic_height_override

        return Camera(
            position=self.position,
            target=self.target,
            up=self.up,
            fov_y_degrees=self.fov_y_degrees,
            image_width=self.image_width,
            image_height=self.image_height,
            projection=projection,
            orthographic_height=orthographic_height,
        )


@dataclass(frozen=True)
class PipelineSpec:
    """Declarative controls for which line-finding stages are enabled.

    The current Python implementation only realizes a small subset of the
    historical Freestyle pipeline, but the spec already carries flags for later
    researcher-facing stages so the pipeline shape stays explicit.
    """

    crease_angle_degrees: float = 30.0
    compute_quantitative_invisibility: bool = False
    compute_ridges_and_valleys: bool = False
    compute_suggestive_contours: bool = False
    compute_material_boundaries: bool = False

    def options_for_mode(self, mode: str) -> dict[str, object]:
        """Translate a high-level inspection mode into extractor options."""
        if mode == "border":
            return {
                "crease_angle_degrees": self.crease_angle_degrees,
                "include_border": True,
                "include_silhouette": False,
                "include_crease": False,
                "include_edge_mark": False,
            }
        if mode == "silhouette":
            return {
                "crease_angle_degrees": self.crease_angle_degrees,
                "include_border": False,
                "include_silhouette": True,
                "include_crease": False,
                "include_edge_mark": False,
            }
        if mode == "crease":
            return {
                "crease_angle_degrees": self.crease_angle_degrees,
                "include_border": False,
                "include_silhouette": False,
                "include_crease": True,
                "include_edge_mark": False,
            }
        if mode == "all":
            return {
                "crease_angle_degrees": self.crease_angle_degrees,
                "include_border": True,
                "include_silhouette": True,
                "include_crease": True,
                "include_edge_mark": False,
            }
        raise ValueError(f"unsupported mode: {mode}")


@dataclass(frozen=True)
class ExpectedMeasurements:
    """Expected line counts for small verification scenes.

    This is purely for sanity checking. It is intentionally separate from the
    source and pipeline specs so that 'what we built' and 'what we expect to
    observe' do not get mixed together.
    """

    border_edges: int | None = None
    silhouette_edges: int | None = None
    crease_edges: int | None = None
