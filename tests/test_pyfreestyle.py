import math
from pathlib import Path

import pytest

from pyfreestyle import (
    Camera,
    CameraSpec,
    ExpectedMeasurements,
    Mesh,
    PipelineSpec,
    PyFreestyleKit,
    SceneSource,
    chain_feature_edges,
    chains_to_pdf_bytes,
    classify_feature_edges,
    cylinder,
    default_camera,
    describe_mesh,
    directional_curvature,
    estimate_principal_curvatures,
    extract_lines,
    extrude_polygon,
    hollow_prism,
    mesh_from_stl_bytes,
    orthographic_camera,
    regular_ngon,
    starter_kit,
    build_walkthrough_report,
    verification_cases,
    write_walkthrough,
)
from pyfreestyle.cli import main as cli_main


def make_plane() -> Mesh:
    return Mesh(
        vertices=(
            (-1.0, -1.0, 0.0),
            (1.0, -1.0, 0.0),
            (1.0, 1.0, 0.0),
            (-1.0, 1.0, 0.0),
        ),
        faces=((0, 1, 2, 3),),
    )


def make_cube(edge_marks=()) -> Mesh:
    return Mesh(
        vertices=(
            (-1.0, -1.0, -1.0),
            (1.0, -1.0, -1.0),
            (1.0, 1.0, -1.0),
            (-1.0, 1.0, -1.0),
            (-1.0, -1.0, 1.0),
            (1.0, -1.0, 1.0),
            (1.0, 1.0, 1.0),
            (-1.0, 1.0, 1.0),
        ),
        faces=(
            (4, 5, 6, 7),  # front
            (0, 3, 2, 1),  # back
            (0, 4, 7, 3),  # left
            (1, 2, 6, 5),  # right
            (3, 7, 6, 2),  # top
            (0, 1, 5, 4),  # bottom
        ),
        edge_marks=frozenset(edge_marks),
    )


def make_front_camera() -> Camera:
    return Camera(
        position=(0.0, 0.0, 5.0),
        target=(0.0, 0.0, 0.0),
        up=(0.0, 1.0, 0.0),
        fov_y_degrees=45.0,
        image_width=640,
        image_height=480,
    )


def make_front_orthographic_camera() -> Camera:
    return orthographic_camera(
        position=(0.0, 0.0, 5.0),
        target=(0.0, 0.0, 0.0),
        up=(0.0, 1.0, 0.0),
        orthographic_height=4.0,
        image_width=640,
        image_height=480,
    )


def make_surface_fan(height_fn, *, radius: float = 1.0, segments: int = 8) -> Mesh:
    vertices = [(0.0, 0.0, height_fn(0.0, 0.0))]
    for index in range(segments):
        angle = (2.0 * math.pi * index) / float(segments)
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)
        vertices.append((x, y, height_fn(x, y)))

    faces = []
    for index in range(segments):
        faces.append((0, index + 1, ((index + 1) % segments) + 1))

    return Mesh(vertices=tuple(vertices), faces=tuple(faces))


def test_plane_border_edges_form_one_closed_chain():
    mesh = make_plane()
    camera = make_front_camera()
    feature_edges = classify_feature_edges(
        mesh,
        camera,
        include_border=True,
        include_silhouette=False,
        include_crease=False,
        include_edge_mark=False,
    )

    assert len(feature_edges) == 4
    assert all(edge.kinds == frozenset({"border"}) for edge in feature_edges)

    chains = chain_feature_edges(feature_edges)
    assert len(chains) == 1
    assert chains[0].closed
    assert len(chains[0].edge_keys) == 4


def test_cube_silhouette_detection_from_front_view():
    mesh = make_cube()
    camera = make_front_camera()
    feature_edges = classify_feature_edges(
        mesh,
        camera,
        include_border=False,
        include_silhouette=True,
        include_crease=False,
        include_edge_mark=False,
    )

    assert len(feature_edges) == 4
    assert all("silhouette" in edge.kinds for edge in feature_edges)


def test_cube_crease_and_edge_mark_detection():
    mesh = make_cube(edge_marks=((4, 5),))
    camera = make_front_camera()

    crease_edges = classify_feature_edges(
        mesh,
        camera,
        include_border=False,
        include_silhouette=False,
        include_crease=True,
        include_edge_mark=False,
        crease_angle_degrees=30.0,
    )
    marked_edges = classify_feature_edges(
        mesh,
        camera,
        include_border=False,
        include_silhouette=False,
        include_crease=False,
        include_edge_mark=True,
    )

    assert len(crease_edges) == 12
    assert len(marked_edges) == 1
    assert marked_edges[0].vertices == (4, 5)


def test_pdf_export_contains_vector_strokes():
    mesh = make_plane()
    camera = make_front_camera()
    feature_edges = classify_feature_edges(
        mesh,
        camera,
        include_border=True,
        include_silhouette=False,
        include_crease=False,
        include_edge_mark=False,
    )
    chains = chain_feature_edges(feature_edges)
    pdf = chains_to_pdf_bytes(mesh, camera, chains)

    assert pdf.startswith(b"%PDF-1.4")
    assert b"/MediaBox [0 0 640 480]" in pdf
    assert b" m\n" in pdf or b" m\r\n" in pdf
    assert b"\nS\n" in pdf or b"\nS\r\n" in pdf


def test_perspective_projection_shrinks_with_depth():
    camera = make_front_camera()
    near_x, _ = camera.project_point((1.0, 0.0, 1.0))
    far_x, _ = camera.project_point((1.0, 0.0, -1.0))

    assert near_x > far_x


def test_orthographic_projection_preserves_scale_with_depth():
    camera = make_front_orthographic_camera()
    near_x, _ = camera.project_point((1.0, 0.0, 1.0))
    far_x, _ = camera.project_point((1.0, 0.0, -1.0))

    assert abs(near_x - far_x) < 1.0e-6


def test_orthographic_front_camera_detects_same_cube_silhouette_count():
    mesh = make_cube()
    camera = make_front_orthographic_camera()
    feature_edges = classify_feature_edges(
        mesh,
        camera,
        include_border=False,
        include_silhouette=True,
        include_crease=False,
        include_edge_mark=False,
    )

    assert len(feature_edges) == 4


def test_invalid_projection_name_is_rejected():
    with pytest.raises(ValueError):
        Camera(
            position=(0.0, 0.0, 5.0),
            target=(0.0, 0.0, 0.0),
            up=(0.0, 1.0, 0.0),
            fov_y_degrees=45.0,
            image_width=640,
            image_height=480,
            projection="cabinet",
        )


def test_plane_curvature_is_zero():
    mesh = make_surface_fan(lambda x, y: 0.0)
    center = estimate_principal_curvatures(mesh)[0]

    assert abs(center.max_value) < 1.0e-6
    assert abs(center.min_value) < 1.0e-6


def test_paraboloid_center_has_positive_curvature():
    mesh = make_surface_fan(lambda x, y: 0.5 * (x * x + y * y))
    center = estimate_principal_curvatures(mesh)[0]

    assert center.max_value > 0.7
    assert center.min_value > 0.7
    assert center.max_value < 1.3
    assert center.min_value < 1.3


def test_saddle_center_has_opposite_principal_curvatures():
    mesh = make_surface_fan(lambda x, y: 0.5 * (x * x - y * y))
    center = estimate_principal_curvatures(mesh)[0]

    assert center.max_value > 0.7
    assert center.min_value < -0.7

    curvature_x = directional_curvature(center, (1.0, 0.0, 0.0))
    curvature_y = directional_curvature(center, (0.0, 1.0, 0.0))

    assert curvature_x > 0.7
    assert curvature_y < -0.7


def test_regular_ngon_produces_single_ngon_face():
    mesh = regular_ngon(6, radius=2.0)

    assert len(mesh.vertices) == 6
    assert mesh.faces == ((0, 1, 2, 3, 4, 5),)
    assert len(mesh.edges) == 6


def test_extruded_polygon_produces_caps_and_side_faces():
    mesh = extrude_polygon(((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)), height=4.0)

    assert len(mesh.vertices) == 8
    assert len(mesh.faces) == 6
    assert all(len(face) == 4 for face in mesh.faces)


def test_cylinder_produces_expected_prism_topology():
    mesh = cylinder(segments=12, radius=1.5, height=3.0)

    assert len(mesh.vertices) == 24
    assert len(mesh.faces) == 14
    assert len(mesh.faces[0]) == 12
    assert len(mesh.faces[1]) == 12
    assert all(len(face) == 4 for face in mesh.faces[2:])


def test_hollow_prism_produces_inner_and_outer_shell_faces():
    mesh = hollow_prism(4, outer_radius=1.0, inner_radius=0.45, height=2.0)

    assert len(mesh.vertices) == 16
    assert len(mesh.faces) == 16
    assert all(len(face) == 4 for face in mesh.faces)


def test_ascii_stl_loader_welds_shared_vertices():
    data = b"""solid quad
facet normal 0 0 1
  outer loop
    vertex 0 0 0
    vertex 1 0 0
    vertex 1 1 0
  endloop
endfacet
facet normal 0 0 1
  outer loop
    vertex 0 0 0
    vertex 1 1 0
    vertex 0 1 0
  endloop
endfacet
endsolid quad
"""

    mesh = mesh_from_stl_bytes(data)

    assert len(mesh.vertices) == 4
    assert len(mesh.faces) == 2


def test_binary_stl_loader_reads_single_triangle():
    import struct

    header = b"binary stl".ljust(80, b"\0")
    facet_count = struct.pack("<I", 1)
    facet = struct.pack(
        "<12fH",
        0.0,
        0.0,
        1.0,
        0.0,
        0.0,
        0.0,
        1.0,
        0.0,
        0.0,
        0.0,
        1.0,
        0.0,
        0,
    )

    mesh = mesh_from_stl_bytes(header + facet_count + facet)

    assert len(mesh.vertices) == 3
    assert mesh.faces == ((0, 1, 2),)


def test_extract_lines_session_helper_builds_pdf_ready_result():
    mesh = cylinder(segments=8, radius=1.0, height=2.0)
    result = extract_lines(
        mesh,
        camera=default_camera(position=(0.0, 0.0, 5.0)),
        include_border=False,
        include_silhouette=True,
        include_crease=True,
    )

    assert describe_mesh(mesh) == {"vertices": 16, "faces": 10, "edges": 24}
    assert result.feature_count > 0
    assert result.chain_count > 0
    assert result.to_pdf_bytes().startswith(b"%PDF-1.4")


def test_low_face_verification_cases_match_expected_counts():
    for case in verification_cases():
        measured = case.measure()
        if case.expected_border_edges is not None:
            assert measured["border_edges"] == case.expected_border_edges, case.name
        if case.expected_silhouette_edges is not None:
            assert measured["silhouette_edges"] == case.expected_silhouette_edges, case.name
        if case.expected_crease_edges is not None:
            assert measured["crease_edges"] == case.expected_crease_edges, case.name


def test_verification_case_uses_explicit_source_camera_and_pipeline_specs():
    case = next(case for case in verification_cases() if case.name == "square_prism_front")

    assert isinstance(case.source, SceneSource)
    assert isinstance(case.camera_spec, CameraSpec)
    assert isinstance(case.pipeline_spec, PipelineSpec)
    assert isinstance(case.expected, ExpectedMeasurements)

    mesh = case.build_mesh()
    camera = case.build_camera()

    assert len(mesh.vertices) == 8
    assert camera.position == (0.0, 0.0, 5.0)
    assert camera.projection == "perspective"
    assert case.pipeline_spec.crease_angle_degrees == 30.0
    assert case.expected.silhouette_edges == 4


def test_hollow_prism_case_has_interior_silhouette_loop():
    case = next(case for case in verification_cases() if case.name == "hollow_square_prism_front")
    report = build_walkthrough_report(case.build_mesh(), case.build_camera(projection_override="orthographic", orthographic_height_override=4.0))

    silhouette_mode = next(mode for mode in report.modes if mode.name == "silhouette")
    outer_mode = next(mode for mode in report.modes if mode.name == "silhouette_outer")
    interior_mode = next(mode for mode in report.modes if mode.name == "silhouette_interior")

    assert silhouette_mode.chain_count == 2
    assert outer_mode.chain_count == 1
    assert interior_mode.chain_count == 1
    assert any(chain.projected_role == "interior" for chain in silhouette_mode.chains)
    assert outer_mode.chains[0].projected_role == "outer"
    assert interior_mode.chains[0].projected_role == "interior"


def test_starter_kit_exposes_expected_cases_and_modes():
    kit = starter_kit()

    assert isinstance(kit, PyFreestyleKit)
    assert "square_prism_front" in kit.case_names
    assert kit.modes == ("border", "silhouette", "crease", "all")


def test_starter_kit_can_render_case_pdf(tmp_path):
    kit = starter_kit()
    output_path = tmp_path / "square_prism_front.pdf"

    written = kit.render_case_pdf("square_prism_front", output_path, mode="silhouette")

    assert written == output_path
    assert output_path.read_bytes().startswith(b"%PDF-1.4")


def test_starter_kit_can_render_pack_and_summary(tmp_path):
    kit = starter_kit()
    output_dir = tmp_path / "pack"

    written = kit.render_pack(output_dir, mode="silhouette")

    assert len(written) == len(kit.cases)
    assert all(path.exists() for path in written)
    assert (output_dir / "summary.txt").exists()


def test_cli_render_case_writes_pdf(tmp_path):
    output_path = tmp_path / "triangle_face.pdf"

    exit_code = cli_main(["render-case", "triangle_face", str(output_path), "--mode", "border"])

    assert exit_code == 0
    assert output_path.read_bytes().startswith(b"%PDF-1.4")


def test_walkthrough_report_contains_expected_modes():
    case = next(case for case in verification_cases() if case.name == "square_prism_front")
    report = build_walkthrough_report(case.build_mesh(), case.build_camera())

    assert len(report.faces) == 6
    assert len(report.edges) == 12
    assert tuple(mode.name for mode in report.modes) == (
        "facet",
        "border",
        "silhouette",
        "crease",
        "all",
        "silhouette_outer",
        "silhouette_interior",
    )


def test_write_walkthrough_creates_reports_and_pdfs(tmp_path):
    case = next(case for case in verification_cases() if case.name == "square_prism_front")
    output_dir = tmp_path / "walkthrough"

    written = write_walkthrough(output_dir, case.build_mesh(), case.build_camera())

    assert written == output_dir
    assert (output_dir / "report.txt").exists()
    assert (output_dir / "report.json").exists()
    for name in ("facet", "border", "silhouette", "silhouette_outer", "silhouette_interior", "crease", "all"):
        assert (output_dir / f"{name}.pdf").read_bytes().startswith(b"%PDF-1.4")


def test_cli_walkthrough_case_writes_directory(tmp_path):
    output_dir = tmp_path / "walkthrough"

    exit_code = cli_main(
        [
            "walkthrough-case",
            "square_prism_front",
            str(output_dir),
            "--projection",
            "orthographic",
        ]
    )

    assert exit_code == 0
    assert (output_dir / "report.txt").exists()
    assert (output_dir / "silhouette.pdf").exists()
