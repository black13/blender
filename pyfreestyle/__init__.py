"""Minimal pure-Python Freestyle-style line extraction."""

from .bezier import BezierSegment, fit_curves
from .camera import Camera, ProjectionMode
from .canvas import Canvas
from .chaining import Chain, chain_feature_edges
from .curvature import (
    PrincipalCurvature,
    directional_curvature,
    estimate_principal_curvatures,
    radial_curvature,
)
from .features import FeatureEdge, classify_feature_edges, classify_feature_edges_we, classify_material_boundaries, classify_ridges_and_valleys, classify_suggestive_contours
from .grid import Grid, Triangle, triangulate_winged_edge
from .hatching import FacetGroup, bucket_faces, hatch_faces
from .kit import PyFreestyleKit, starter_kit
from .mesh import Mesh
from .noise import noise_1d, noise_2d, turbulence, turbulent_offset
from .pdf import FaceFillSpec, LayerSpec, chains_to_pdf_bytes, chains_to_pdf_bytes_layered, chains_to_pdf_with_faces, face_visibility, shade_faces, write_chains_pdf, write_chains_pdf_layered, write_chains_pdf_with_faces
from .session import ExtractionResult, default_camera, describe_mesh, extract_lines, orthographic_camera
from .shapes import cylinder, extrude_polygon, hollow_prism, icosphere, regular_ngon, regular_prism
from .specs import CameraSpec, ExpectedMeasurements, PipelineSpec, SceneSource
from .steerable import SteerableViewMap
from .stl import load_stl, mesh_from_stl_bytes
from .style import (
    AlongStrokeColorShader,
    AlongStrokeThicknessShader,
    AndUP1D,
    BlendShader,
    ConstantColorShader,
    ConstantThicknessShader,
    IncreasingThicknessShader,
    JitterShader,
    NatureUP1D,
    Operators,
    OrUP1D,
    Predicate1D,
    QuantitativeInvisibilityUP1D,
    Shader,
    SteerableUP1D,
    Stroke,
    StrokeVertex,
    StyleModule,
    TaperedThicknessShader,
    TextureThicknessShader,
    TrueUP1D,
    strokes_to_layered_pdf,
)
from .textures import StrokeTexture, burin_taper, needle_point, random_grain, roulette_wheel, wave_pattern
from .verification import VerificationCase, verification_cases
from .view_map import (
    FEdge,
    SVertex,
    ViewEdge,
    ViewMap,
    ViewShape,
    ViewVertex,
)
from .view_map_builder import (
    compute_edges_visibility,
    compute_initial_view_edges,
    compute_t_vertices,
    split_fedges_at_tvertices,
)
from .walkthrough import WalkthroughReport, build_walkthrough_report, write_walkthrough
from .winged_edge import (
    WEdge,
    WFace,
    WingedEdge,
    WShape,
    WVertex,
    build_winged_edge,
    compute_vertex_curvatures,
)

__all__ = [
    "AlongStrokeColorShader",
    "AlongStrokeThicknessShader",
    "AndUP1D",
    "BezierSegment",
    "BlendShader",
    "Camera",
    "CameraSpec",
    "Canvas",
    "Chain",
    "ExpectedMeasurements",
    "ExtractionResult",
    "face_visibility",
    "FaceFillSpec",
    "FEdge",
    "FeatureEdge",
    "bucket_faces",
    "FacetGroup",
    "Grid",
    "hatch_faces",
    "icosphere",
    "JitterShader",
    "LayerSpec",
    "Mesh",
    "NatureUP1D",
    "Operators",
    "noise_1d",
    "noise_2d",
    "OrUP1D",
    "PipelineSpec",
    "Predicate1D",
    "PrincipalCurvature",
    "ProjectionMode",
    "PyFreestyleKit",
    "SceneSource",
    "shade_faces",
    "split_fedges_at_tvertices",
    "SteerableUP1D",
    "SteerableViewMap",
    "Shader",
    "starter_kit",
    "Stroke",
    "StrokeTexture",
    "StrokeVertex",
    "StyleModule",
    "SVertex",
    "TaperedThicknessShader",
    "Triangle",
    "TrueUP1D",
    "VerificationCase",
    "ViewEdge",
    "ViewMap",
    "ViewShape",
    "ViewVertex",
    "WEdge",
    "WFace",
    "WingedEdge",
    "WShape",
    "WVertex",
    "chain_feature_edges",
    "chains_to_pdf_bytes",
    "chains_to_pdf_bytes_layered",
    "chains_to_pdf_with_faces",
    "classify_feature_edges",
    "classify_feature_edges_we",
    "classify_material_boundaries",
    "classify_ridges_and_valleys",
    "classify_suggestive_contours",
    "compute_edges_visibility",
    "compute_initial_view_edges",
    "compute_t_vertices",
    "ConstantColorShader",
    "ConstantThicknessShader",
    "cylinder",
    "default_camera",
    "describe_mesh",
    "directional_curvature",
    "estimate_principal_curvatures",
    "extract_lines",
    "extrude_polygon",
    "hollow_prism",
    "icosphere",
    "load_stl",
    "mesh_from_stl_bytes",
    "orthographic_camera",
    "QuantitativeInvisibilityUP1D",
    "radial_curvature",
    "regular_ngon",
    "regular_prism",
    "triangulate_winged_edge",
    "WalkthroughReport",
    "build_winged_edge",
    "build_walkthrough_report",
    "verification_cases",
    "write_chains_pdf",
    "write_chains_pdf_layered",
    "write_chains_pdf_with_faces",
    "write_walkthrough",
]
