"""Minimal pure-Python Freestyle-style line extraction."""

from .camera import Camera, ProjectionMode
from .chaining import Chain, chain_feature_edges
from .curvature import (
    PrincipalCurvature,
    directional_curvature,
    estimate_principal_curvatures,
    radial_curvature,
)
from .features import FeatureEdge, classify_feature_edges, classify_feature_edges_we, classify_suggestive_contours
from .grid import Grid, Triangle, triangulate_winged_edge
from .kit import PyFreestyleKit, starter_kit
from .mesh import Mesh
from .pdf import FaceFillSpec, LayerSpec, chains_to_pdf_bytes, chains_to_pdf_bytes_layered, chains_to_pdf_with_faces, write_chains_pdf, write_chains_pdf_layered, write_chains_pdf_with_faces
from .session import ExtractionResult, default_camera, describe_mesh, extract_lines, orthographic_camera
from .shapes import cylinder, extrude_polygon, hollow_prism, regular_ngon, regular_prism
from .specs import CameraSpec, ExpectedMeasurements, PipelineSpec, SceneSource
from .stl import load_stl, mesh_from_stl_bytes
from .verification import VerificationCase, verification_cases
from .view_map import (
    FEdge,
    SVertex,
    ViewEdge,
    ViewMap,
    ViewShape,
    ViewVertex,
    compute_edges_visibility,
    compute_initial_view_edges,
)
from .walkthrough import WalkthroughReport, build_walkthrough_report, write_walkthrough
from .winged_edge import (
    WEdge,
    WFace,
    WingedEdge,
    WShape,
    WVertex,
    build_winged_edge,
)

__all__ = [
    "Camera",
    "CameraSpec",
    "Chain",
    "ExpectedMeasurements",
    "ExtractionResult",
    "FaceFillSpec",
    "FEdge",
    "FeatureEdge",
    "Grid",
    "LayerSpec",
    "Mesh",
    "PipelineSpec",
    "PrincipalCurvature",
    "ProjectionMode",
    "PyFreestyleKit",
    "SceneSource",
    "SVertex",
    "Triangle",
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
    "classify_suggestive_contours",
    "compute_edges_visibility",
    "compute_initial_view_edges",
    "cylinder",
    "default_camera",
    "describe_mesh",
    "directional_curvature",
    "estimate_principal_curvatures",
    "extract_lines",
    "extrude_polygon",
    "hollow_prism",
    "load_stl",
    "mesh_from_stl_bytes",
    "orthographic_camera",
    "radial_curvature",
    "regular_ngon",
    "regular_prism",
    "triangulate_winged_edge",
    "VerificationCase",
    "ViewEdge",
    "ViewMap",
    "ViewShape",
    "ViewVertex",
    "WalkthroughReport",
    "build_winged_edge",
    "build_walkthrough_report",
    "verification_cases",
    "write_chains_pdf",
    "write_chains_pdf_layered",
    "write_chains_pdf_with_faces",
    "write_walkthrough",
    "starter_kit",
]
