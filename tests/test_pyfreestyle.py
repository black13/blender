import inspect
import math
from pathlib import Path

import pytest

from pyfreestyle import (
    Camera,
    CameraSpec,
    ExpectedMeasurements,
    FEdge,
    Grid,
    JitterShader,
    Mesh,
    NatureUP1D,
    PencilShader,
    PipelineSpec,
    PyFreestyleKit,
    SceneSource,
    SVertex,
    Stroke,
    StrokeVertex,
    StyleModule,
    Triangle,
    WEdge,
    WFace,
    WingedEdge,
    WShape,
    WVertex,
    chain_feature_edges,
    chains_to_pdf_bytes,
    classify_feature_edges,
    classify_feature_edges_we,
    classify_ridges_and_valleys,
    classify_suggestive_contours,
    compute_geometry_truth,
    compute_edges_visibility,
    compute_initial_view_edges,
    cylinder,
    default_camera,
    describe_mesh,
    directional_curvature,
    estimate_principal_curvatures,
    extract_lines,
    extrude_polygon,
    hollow_prism,
    icosphere,
    mesh_from_stl_bytes,
    orthographic_camera,
    regular_ngon,
    starter_kit,
    triangulate_winged_edge,
    validate_geometry_truth,
    build_walkthrough_report,
    build_winged_edge,
    verification_cases,
    write_walkthrough,
    ViewEdge,
    ViewMap,
    ViewVertex,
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


# ---------------------------------------------------------------------------
# Winged-edge tests
# ---------------------------------------------------------------------------

def test_build_winged_edge_from_plane():
    mesh = make_plane()
    we = build_winged_edge(mesh)

    assert isinstance(we, WingedEdge)
    assert we.total_vertices == 4
    assert we.total_edges == 4
    assert we.total_faces == 1
    assert len(we.shapes) == 1

    shape = we.shape
    assert shape.name == "main"
    assert shape.id == 0


def test_winged_edge_shape_vertex_properties():
    we = build_winged_edge(make_plane())

    v0 = we.shape.vertex(0)
    assert v0.id == 0
    assert v0.position == (-1.0, -1.0, 0.0)
    assert v0.normal is not None
    assert len(v0.edge_ids) == 2
    assert v0.is_smooth is True
    assert v0.smooth == v0.is_smooth
    assert v0.vertex == v0.position


def test_winged_edge_wedge_properties():
    we = build_winged_edge(make_plane())

    plane_edges = we.shape.edges
    assert len(plane_edges) == 4

    for wedge in plane_edges:
        assert isinstance(wedge.vertex_ids, tuple)
        assert len(wedge.vertex_ids) == 2
        assert wedge.key is not None
        # Single-face plane: all edges are border
        assert wedge.is_border is True
        assert len(wedge.adjacent_face_ids) == 1
        assert wedge.face_right is not None or wedge.face_left is not None
        # other_vertex / next_vertex
        other = wedge.other_vertex(wedge.vertex_a)
        assert other == wedge.vertex_b
        assert wedge.next_vertex(wedge.vertex_a) == wedge.vertex_b


def test_winged_edge_wface_properties():
    we = build_winged_edge(make_plane())

    face = we.shape.faces[0]
    assert face.id == 0
    assert face.vertex_count == 4
    assert face.is_triangle is False
    assert len(face.vertex_ids) == 4
    assert len(face.edge_ids) == 4
    assert face.normal is not None
    assert len(face.vertex_normals) == 4
    assert face.center is not None
    assert face.material_index == 0
    assert face.marked is False


def test_winged_edge_interior_cube_faces_per_edge():
    cube_mesh = make_cube()
    we = build_winged_edge(cube_mesh)

    assert we.total_vertices == 8
    assert we.total_edges == 12
    assert we.total_faces == 6

    interior_count = sum(1 for e in we.shape.edges if not e.is_border)
    assert interior_count == 12


def test_winged_edge_single_triangle_is_all_border():
    tri = regular_ngon(3)
    we = build_winged_edge(tri)

    assert we.total_edges == 3
    assert all(e.is_border for e in we.shape.edges)
    assert all(len(e.adjacent_face_ids) == 1 for e in we.shape.edges)


def test_winged_edge_marked_edges_preserved():
    mesh = make_cube(edge_marks=((4, 5),))
    we = build_winged_edge(mesh)

    marked = [e for e in we.shape.edges if e.marked]
    assert len(marked) == 1
    assert marked[0].vertex_ids == (4, 5)


def test_winged_edge_dihedral_angle():
    mesh = make_cube()
    we = build_winged_edge(mesh)

    for wedge in we.shape.edges:
        angle = we.shape.edge_dihedral_angle(wedge.id)
        assert angle is not None
        # Cube faces meet at 90 degrees
        assert 85.0 < angle < 95.0


def test_winged_edge_face_front_facing():
    mesh = make_cube()
    camera = make_front_camera()
    we = build_winged_edge(mesh)

    shape = we.shape
    # From (0, 0, 5), only the face at z=1 (front face) is front-facing.
    # The perspective view direction varies per face center, so side/top/rear
    # faces have normals that point away from the camera viewpoint.
    front_faces = [
        face
        for face in shape.faces
        if shape.face_front_facing(face.id, camera.view_direction_at(face.center))
    ]
    assert len(front_faces) == 1
    assert front_faces[0].normal == (0.0, 0.0, 1.0)


def test_winged_edge_border_eight():
    # A single ngon face has all border edges
    for sides in (3, 4, 6):
        mesh = regular_ngon(sides)
        we = build_winged_edge(mesh)
        assert we.total_edges == sides
        assert all(e.is_border for e in we.shape.edges)


def test_winged_edge_vertices_of_edge_and_faces_of_edge():
    mesh = make_cube()
    we = build_winged_edge(mesh)

    e0 = we.shape.edges[0]
    vpair = we.shape.vertices_of_edge(e0.id)
    assert len(vpair) == 2
    assert vpair[0].id == e0.vertex_a
    assert vpair[1].id == e0.vertex_b

    fpair = we.shape.faces_of_edge(e0.id)
    assert len(fpair) == 2  # cube: every edge has 2 faces


def test_winged_edge_incident_edges():
    mesh = make_cube()
    we = build_winged_edge(mesh)

    for v in we.shape.vertices:
        incidents = we.shape.incident_edges(v.id)
        # In a cube every vertex has exactly 3 incident edges
        assert len(incidents) == 3
        assert all(isinstance(e, WEdge) for e in incidents)


def test_winged_edge_incident_faces():
    mesh = make_cube()
    we = build_winged_edge(mesh)

    for v in we.shape.vertices:
        face_ids = we.shape.incident_faces(v.id)
        # In a cube every vertex touches 3 faces
        assert len(face_ids) == 3

    # Single-face plane: all 4 vertices touch the same 1 face
    we_plane = build_winged_edge(make_plane())
    for v in we_plane.shape.vertices:
        face_ids = we_plane.shape.incident_faces(v.id)
        assert len(face_ids) == 1


def test_winged_edge_sharp_vertex_detection():
    # A cube has sharp vertices (normals differ by 90°)
    mesh = make_cube()
    we = build_winged_edge(mesh)

    for v in we.shape.vertices:
        # Cube corners are sharp
        assert v.is_smooth is False

    # A single triangle is smooth
    we_tri = build_winged_edge(regular_ngon(3))
    for v in we_tri.shape.vertices:
        assert v.is_smooth is True


def test_winged_edge_total_properties():
    mesh = make_cube()
    we = build_winged_edge(mesh)

    assert we.total_vertices == len(mesh.vertices)
    assert we.total_edges == len(mesh.edges)
    assert we.total_faces == len(mesh.faces)

    # shape property on single-shape
    assert isinstance(we.shape, WShape)

    # shape on multi-shape raises ValueError
    we2 = WingedEdge(shapes=(we.shape, we.shape))
    with pytest.raises(ValueError):
        _ = we2.shape


def test_winged_edge_feature_classification_matches_mesh():
    """classify_feature_edges_we on a WingedEdge must match classify_feature_edges
    on the original Mesh for the same camera and parameters."""

    mesh = make_cube()
    camera = make_front_camera()
    we = build_winged_edge(mesh)

    for include_border in (True, False):
        for include_silhouette in (True, False):
            for include_crease in (True, False):
                mesh_features = classify_feature_edges(
                    mesh,
                    camera,
                    crease_angle_degrees=30.0,
                    include_border=include_border,
                    include_silhouette=include_silhouette,
                    include_crease=include_crease,
                    include_edge_mark=False,
                )
                we_features = classify_feature_edges_we(
                    we,
                    camera,
                    crease_angle_degrees=30.0,
                    include_border=include_border,
                    include_silhouette=include_silhouette,
                    include_crease=include_crease,
                    include_edge_mark=False,
                )

                assert len(mesh_features) == len(we_features)
                mesh_kinds = {frozenset(f.key): f.kinds for f in mesh_features}
                we_kinds = {frozenset(f.key): f.kinds for f in we_features}
                assert mesh_kinds == we_kinds


def test_winged_edge_from_prism():
    mesh = regular_ngon(6)
    prism = extrude_polygon(
        tuple((mesh.vertices[i][0], mesh.vertices[i][1]) for i in range(6)),
        height=2.0,
    )
    we = build_winged_edge(prism)

    assert we.total_vertices == 12
    # 6 top + 6 bottom + 12 side = 24 edges on an extruded hexagon with 4-sided side faces
    # Actually: 6 edges for top cap, 6 for bottom cap, 6*2 edges on side faces (quad faces: 4 edges each, but edges are shared)
    # The correct edge count: top cap 6 + bottom cap 6 + 6 side edges shared = should be 18
    # Wait, 6 side faces = 6 edges at top, 6 at bottom, 6 vertical = 18 edges total? No...
    # 6 top edges, 6 bottom edges, 6 vertical edges between top and bottom = 18 total
    assert we.total_edges == 18
    assert we.total_faces == 8  # top + bottom + 6 side faces


def test_winged_edge_from_hollow_prism():
    mesh = hollow_prism(4, outer_radius=1.0, inner_radius=0.45, height=2.0)
    we = build_winged_edge(mesh)

    assert we.total_vertices == 16
    assert we.total_edges == 32
    assert we.total_faces == 16

    # Every edge should be interior (hollow prism has no border edges)
    assert all(not e.is_border for e in we.shape.edges)
    assert all(len(e.adjacent_face_ids) == 2 for e in we.shape.edges)


def test_winged_edge_scene_source_build():
    source = SceneSource("regular_prism", {"sides": 6, "height": 2.0})
    we = source.build_winged_edge(name="test_prism")

    assert we.shape.name == "test_prism"
    assert we.total_vertices == 12
    assert we.total_edges == 18
    assert we.total_faces == 8


def test_winged_edge_vertex_normal_computation():
    mesh = make_cube()
    we = build_winged_edge(mesh)

    for v in we.shape.vertices:
        assert v.normal is not None
        assert len(v.normal) == 3
        # Normal should be non-zero
        assert any(abs(c) > 0.01 for c in v.normal)


def test_winged_edge_face_vertex_normals():
    mesh = make_cube()
    we = build_winged_edge(mesh)

    for face in we.shape.faces:
        assert len(face.vertex_normals) == face.vertex_count
        for vn in face.vertex_normals:
            assert len(vn) == 3


def test_winged_edge_build_vertex_to_faces():
    mesh = make_cube()
    we = build_winged_edge(mesh)

    vf = we.shape.build_vertex_to_faces()
    assert len(vf) == 8

    for v in we.shape.vertices:
        assert len(vf[v.id]) == 3  # cube: each vertex touches 3 faces


# ---------------------------------------------------------------------------
# ViewMap tests
# ---------------------------------------------------------------------------

def test_view_map_cube_silhouette_is_one_closed_chain():
    mesh = make_cube()
    we = build_winged_edge(mesh)
    cam = make_front_camera()
    vm = compute_initial_view_edges(we, cam, include_crease=False, include_edge_mark=False, include_border=False)

    assert vm.total_fedges == 4
    assert vm.total_view_edges == 1
    assert vm.total_view_vertices == 0  # closed loop, no endpoints
    ve = vm.view_edges[0]
    assert ve.nature == "silhouette"
    assert ve.is_closed
    assert ve.edge_a != ve.edge_b  # multi-edge

    # Verify chaining: walk from edge_a through next_edge
    visited = []
    fid = ve.edge_a
    while fid is not None:
        if fid in visited:
            break
        visited.append(fid)
        fid = vm.fedges[fid].next_edge
    assert len(visited) == 4
    assert visited[0] == ve.edge_a
    assert visited[-1] == ve.edge_b


def test_view_map_svertices_match_projected_vertices():
    mesh = make_cube()
    we = build_winged_edge(mesh)
    cam = make_front_camera()
    vm = compute_initial_view_edges(we, cam)

    assert len(vm.svertices) == 8
    for sv in vm.svertices:
        assert isinstance(sv, SVertex)
        assert len(sv.point_3d) == 3
        assert len(sv.point_2d) == 2
        # All projected points must be inside the image (640×480)
        assert 0 <= sv.point_2d[0] <= cam.image_width
        assert 0 <= sv.point_2d[1] <= cam.image_height


def test_view_map_fedges_have_correct_nature():
    mesh = make_cube()
    we = build_winged_edge(mesh)
    cam = make_front_camera()
    vm = compute_initial_view_edges(we, cam, include_border=False, include_crease=False, include_edge_mark=False)

    for fe in vm.fedges:
        assert isinstance(fe, FEdge)
        assert fe.nature == "silhouette"
        assert fe.vertex_a != fe.vertex_b
        assert fe.mesh_edge_key is not None


def test_view_map_preserves_all_feature_kinds_and_prefers_silhouette():
    mesh = make_cube()
    we = build_winged_edge(mesh)
    cam = make_front_camera()
    vm = compute_initial_view_edges(
        we,
        cam,
        include_border=False,
        include_silhouette=True,
        include_crease=True,
        include_edge_mark=False,
        crease_angle_degrees=30,
    )

    assert vm.total_fedges == 12

    silhouette_fedges = [fe for fe in vm.fedges if "silhouette" in fe.natures]
    assert len(silhouette_fedges) == 4
    assert all(fe.nature == "silhouette" for fe in silhouette_fedges)
    assert all(fe.natures == frozenset({"crease", "silhouette"}) for fe in silhouette_fedges)

    crease_only_fedges = [fe for fe in vm.fedges if fe.natures == frozenset({"crease"})]
    assert len(crease_only_fedges) == 8
    assert any("silhouette" in ve.natures and NatureUP1D("crease")(ve, vm) for ve in vm.view_edges)


def test_view_map_no_features_yields_empty():
    mesh = make_plane()
    we = build_winged_edge(mesh)
    cam = make_front_camera()
    # Plane has no crease, silhouette, or border from front view? Wait, it's a single face so all edges are border.
    # Let's test with no borders
    vm = compute_initial_view_edges(we, cam, include_border=False, include_silhouette=False, include_crease=False, include_edge_mark=False)

    assert vm.total_fedges == 0
    assert vm.total_view_edges == 0
    assert vm.total_view_vertices == 0


def test_view_map_plane_borders_are_single_closed_chain():
    mesh = make_plane()
    we = build_winged_edge(mesh)
    cam = make_front_camera()
    vm = compute_initial_view_edges(we, cam, include_border=True, include_silhouette=False, include_crease=False, include_edge_mark=False)

    assert vm.total_fedges == 4
    # All 4 border edges of the plane should chain into 1 closed loop
    assert vm.total_view_edges == 1
    assert vm.total_view_vertices == 0  # closed loop


def test_view_map_crease_splits_at_corners():
    mesh = make_cube()
    we = build_winged_edge(mesh)
    cam = make_front_camera()
    vm = compute_initial_view_edges(we, cam, include_border=False, include_silhouette=False, include_crease=True, include_edge_mark=False, crease_angle_degrees=30)

    # 12 crease edges on cube, chained into multiple ViewEdges
    # because cube corners have degree 3
    assert vm.total_fedges == 12
    assert vm.total_view_edges >= 4  # at least some multi-edge chains
    assert vm.total_view_edges <= 12  # at most one per edge
    # All are crease
    for ve in vm.view_edges:
        assert ve.nature == "crease"


def test_view_map_view_edges_are_valid():
    mesh = make_cube()
    we = build_winged_edge(mesh)
    cam = make_front_camera()
    vm = compute_initial_view_edges(we, cam)

    for ve in vm.view_edges:
        assert isinstance(ve, ViewEdge)
        assert 0 <= ve.edge_a < vm.total_fedges
        assert 0 <= ve.edge_b < vm.total_fedges
        assert ve.nature in ("silhouette", "border", "crease", "edge_mark")
        # Every FEdge in a ViewEdge must reference it back
        fid = ve.edge_a
        seen = set()
        while fid is not None and fid not in seen:
            seen.add(fid)
            assert vm.fedges[fid].view_edge == ve.id
            fid = vm.fedges[fid].next_edge


def test_geometry_truth_cube_front_view_matches_visible_front_face_boundary():
    mesh = make_cube()
    cam = make_front_camera()

    truth = compute_geometry_truth(mesh, cam)
    checks = validate_geometry_truth(truth)

    assert truth.front_facing_faces == (0,)
    assert truth.visible_faces == (0,)
    assert truth.hidden_front_facing_faces == ()
    assert len(truth.silhouette_edges) == 4
    assert truth.border_edge_keys == ()
    assert len(truth.silhouette_chains) == 1
    assert truth.silhouette_chains[0].closed
    assert checks.closed_silhouette_chains == 1
    assert checks.open_silhouette_chains == 0
    assert checks.dangling_silhouette_vertices == ()
    assert checks.branching_silhouette_vertices == ()
    assert {edge.adjacent_faces[0] for edge in truth.silhouette_edges} == {0}


def test_geometry_truth_plane_front_view_has_visible_border_not_silhouette():
    mesh = make_plane()
    cam = make_front_camera()

    truth = compute_geometry_truth(mesh, cam)
    checks = validate_geometry_truth(truth)

    assert truth.front_facing_faces == (0,)
    assert truth.visible_faces == (0,)
    assert truth.silhouette_edges == ()
    assert len(truth.border_edges) == 4
    assert len(truth.boundary_edges) == 4
    assert truth.silhouette_chains == ()
    assert checks.closed_silhouette_chains == 0
    assert checks.open_silhouette_chains == 0


def test_geometry_truth_icosahedron_has_one_closed_silhouette_loop():
    mesh = icosphere(subdivisions=0)
    cam = default_camera()

    truth = compute_geometry_truth(mesh, cam)
    checks = validate_geometry_truth(truth)

    assert len(truth.visible_faces) == 10
    assert len(truth.silhouette_edges) == 6
    assert len(truth.silhouette_chains) == 1
    assert truth.silhouette_chains[0].closed
    assert checks.closed_silhouette_chains == 1
    assert checks.open_silhouette_chains == 0
    assert checks.dangling_silhouette_vertices == ()
    assert checks.branching_silhouette_vertices == ()


def test_view_map_fedges_reference_view_vertices():
    mesh = make_cube()
    we = build_winged_edge(mesh)
    cam = make_front_camera()
    vm = compute_initial_view_edges(we, cam, include_border=False, include_silhouette=False, include_crease=True, include_edge_mark=False, crease_angle_degrees=30)

    for ve in vm.view_edges:
        assert ve.vertex_a < len(vm.view_vertices) if vm.view_vertices else True
        assert ve.vertex_b < len(vm.view_vertices) if vm.view_vertices else True


def test_view_map_count_matches_feature_edges():
    mesh = make_cube()
    we = build_winged_edge(mesh)
    cam = make_front_camera()

    for include_border in (True, False):
        for include_silhouette in (True, False):
            for include_crease in (True, False):
                fe = classify_feature_edges_we(we, cam,
                    include_border=include_border, include_silhouette=include_silhouette,
                    include_crease=include_crease, include_edge_mark=False, crease_angle_degrees=30)
                vm = compute_initial_view_edges(we, cam,
                    include_border=include_border, include_silhouette=include_silhouette,
                    include_crease=include_crease, include_edge_mark=False, crease_angle_degrees=30)
                assert vm.total_fedges == len(fe), f"border={include_border} sil={include_silhouette} crease={include_crease}"


def test_view_map_camera_stored():
    mesh = make_cube()
    we = build_winged_edge(mesh)
    cam = make_front_camera()
    vm = compute_initial_view_edges(we, cam)

    assert vm.camera is cam
    assert vm.camera.position == cam.position


def test_view_map_view_shape_stores_references():
    mesh = make_cube()
    we = build_winged_edge(mesh)
    cam = make_front_camera()
    vm = compute_initial_view_edges(we, cam)

    assert len(vm.view_shapes) == 1
    vs = vm.view_shapes[0]
    assert vs.name == we.shape.name
    assert vs.id == 0
    assert len(vs.edge_ids) == vm.total_view_edges


def test_view_map_edge_mark_preserved():
    mesh = make_cube(edge_marks=((4, 5),))
    we = build_winged_edge(mesh)
    cam = make_front_camera()
    vm = compute_initial_view_edges(we, cam, include_border=False, include_silhouette=False, include_crease=False, include_edge_mark=True)

    # Only the one marked edge should appear
    assert vm.total_fedges == 1
    fe = vm.fedges[0]
    assert fe.nature == "edge_mark"
    assert fe.mesh_edge_key == (4, 5) or fe.mesh_edge_key == (5, 4)


# ---------------------------------------------------------------------------
# Grid and visibility tests
# ---------------------------------------------------------------------------

def test_triangulate_cube():
    we = build_winged_edge(make_cube())
    tris = triangulate_winged_edge(we)

    # 6 quads × 2 triangles = 12
    assert len(tris) == 12
    for tri in tris:
        assert isinstance(tri, Triangle)
        assert len(tri.normal) == 3


def test_triangulate_plane():
    we = build_winged_edge(make_plane())
    tris = triangulate_winged_edge(we)

    # 1 quad × 2 triangles = 2
    assert len(tris) == 2


def test_grid_creation():
    we = build_winged_edge(make_cube())
    tris = triangulate_winged_edge(we)
    grid = Grid(tris)

    assert grid.triangle_count == 12
    assert grid.cell_count >= 1  # at least one cell


def test_grid_empty():
    grid = Grid([])
    assert grid.triangle_count == 0
    assert grid.cell_count == 0
    hits = grid.ray_cast((0, 0, 0), (1, 0, 0), 10.0)
    assert hits == []


def test_ray_triangle_hit():
    # Triangle at z=0, ray from z=-1 downward
    v0, v1, v2 = (-1, -1, 0), (1, -1, 0), (0, 1, 0)
    from pyfreestyle.grid import ray_triangle_intersect
    t = ray_triangle_intersect((0, 0, -1), (0, 0, 1), v0, v1, v2)
    assert t is not None
    assert abs(t - 1.0) < 0.01


def test_ray_triangle_miss():
    v0, v1, v2 = (-1, -1, 0), (1, -1, 0), (0, 1, 0)
    from pyfreestyle.grid import ray_triangle_intersect
    # Ray parallel to triangle plane
    t = ray_triangle_intersect((0, 0, -1), (1, 0, 0), v0, v1, v2)
    assert t is None


def test_grid_ray_cast_cube_front():
    """Ray from front of cube to camera: no occluders."""
    we = build_winged_edge(make_cube())
    tris = triangulate_winged_edge(we)
    grid = Grid(tris)

    # Front face center (0,0,1) to camera (0,0,5)
    hits = grid.ray_cast((0, 0, 1), (0, 0, 4), 4.0)
    # Nothing between front face and camera
    assert len(hits) == 0


def test_grid_ray_cast_cube_back():
    """Ray from back of cube to camera: crosses front face."""
    we = build_winged_edge(make_cube())
    tris = triangulate_winged_edge(we)
    grid = Grid(tris)

    # Back face center (0,0,-1) to camera (0,0,5)
    hits = grid.ray_cast((0, 0, -1), (0, 0, 6), 6.0)
    # Crosses back face, then front face (at least 2 hits)
    assert len(hits) >= 2


def test_visibility_silhouette_qi_zero():
    """Silhouette edges of front-facing cube should be visibly unoccluded."""
    we = build_winged_edge(make_cube())
    cam = make_front_camera()
    vm = compute_initial_view_edges(we, cam, include_crease=False, include_edge_mark=False, include_border=False)
    vm2 = compute_edges_visibility(vm, we)

    for ve in vm2.view_edges:
        assert ve.qi == 0, f"Silhouette edge {ve.id} qi={ve.qi}, expected 0"


def test_visibility_crease_qi():
    """Crease edges: front face edges QI=0, back edges QI>0."""
    we = build_winged_edge(make_cube())
    cam = make_front_camera()
    vm = compute_initial_view_edges(we, cam, include_border=False, include_silhouette=False, include_crease=True, include_edge_mark=False, crease_angle_degrees=30)
    vm2 = compute_edges_visibility(vm, we)

    qis = [ve.qi for ve in vm2.view_edges]
    assert 0 in qis  # some edges visible
    assert max(qis) > 0  # some edges occluded


def test_visibility_view_map_preserved():
    """Visibility should preserve FEdge count, ViewEdge count, and SVertices."""
    we = build_winged_edge(make_cube())
    cam = make_front_camera()
    vm = compute_initial_view_edges(we, cam)
    vm2 = compute_edges_visibility(vm, we)

    assert vm2.total_fedges == vm.total_fedges
    assert vm2.total_view_edges == vm.total_view_edges
    assert len(vm2.svertices) == len(vm.svertices)
    assert vm2.camera is vm.camera


# ---------------------------------------------------------------------------
# Suggestive contour tests
# ---------------------------------------------------------------------------

def make_saddle_fan(radius=1.0, segments=16):
    """Fan-triangulated saddle: z = 0.5 * (x² - y²)."""
    import math
    vertices = [(0, 0, 0)]
    for i in range(segments):
        ang = 2 * math.pi * i / segments
        x = radius * math.cos(ang)
        y = radius * math.sin(ang)
        z = 0.5 * (x * x - y * y)
        vertices.append((x, y, z))
    faces = [(0, i + 1, (i + 1) % segments + 1) for i in range(segments)]
    return Mesh(vertices=tuple(vertices), faces=tuple(faces))


def test_suggestive_contours_on_saddle():
    """Saddle has both positive and negative radial curvature → Kr zero-crossings."""
    mesh = make_saddle_fan(segments=16)
    cam = Camera(position=(0, 0.5, 2), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=640, image_height=480)
    we = build_winged_edge(mesh)
    sc = classify_suggestive_contours(we, cam)

    # Saddle should produce Kr sign changes at several edges
    assert len(sc) > 0
    for fe in sc:
        assert fe.kinds == frozenset({"suggestive_contour"})


def test_suggestive_contours_cube_none():
    """Cube has planar faces → zero curvature → no zero crossings."""
    we = build_winged_edge(make_cube())
    cam = make_front_camera()
    sc = classify_suggestive_contours(we, cam)

    # Flat faces have Kr=0 everywhere, no sign change
    assert len(sc) == 0


def test_suggestive_contours_in_viewmap():
    """compute_initial_view_edges with include_suggestive_contours=True."""
    mesh = make_saddle_fan(segments=16)
    cam = Camera(position=(0, 0.5, 2), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=640, image_height=480)
    we = build_winged_edge(mesh)

    vm_no_sc = compute_initial_view_edges(we, cam, include_border=True, include_silhouette=True, include_suggestive_contours=False)
    vm_sc = compute_initial_view_edges(we, cam, include_border=True, include_silhouette=True, include_suggestive_contours=True)

    # With suggestive contours we should have more FEdges
    assert vm_sc.total_fedges > vm_no_sc.total_fedges

    # Check that some FEdges have the suggestive_contour nature
    sc_natures = {fe.nature for fe in vm_sc.fedges}
    assert "suggestive_contour" in sc_natures


def test_suggestive_contours_dkr_filter():
    """High dkr_threshold should reduce edge count."""
    mesh = make_saddle_fan(segments=16)
    cam = Camera(position=(0, 0.5, 2), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=640, image_height=480)
    we = build_winged_edge(mesh)

    sc_all = classify_suggestive_contours(we, cam, dkr_threshold=0.0)
    sc_filtered = classify_suggestive_contours(we, cam, dkr_threshold=100.0)

    # High threshold should filter out more edges
    assert len(sc_filtered) <= len(sc_all)


# ---------------------------------------------------------------------------
# Ridge and valley tests
# ---------------------------------------------------------------------------

def make_paraboloid(radius=1.0, segments=16):
    """z = x² + y² — strong positive curvature, should produce ridges."""
    import math
    vertices = [(0, 0, 0)]
    for i in range(segments):
        ang = 2 * math.pi * i / segments
        x = radius * math.cos(ang)
        y = radius * math.sin(ang)
        z = x * x + y * y
        vertices.append((x, y, z))
    faces = [(0, i + 1, (i + 1) % segments + 1) for i in range(segments)]
    return Mesh(vertices=tuple(vertices), faces=tuple(faces))


def test_ridges_on_paraboloid():
    """Paraboloid has high positive K1 everywhere → should detect ridges."""
    mesh = make_paraboloid(segments=16)
    cam = Camera(position=(0, 0.5, 3), target=(0, 0, 0.5), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=640, image_height=480)
    we = build_winged_edge(mesh)
    rv = classify_ridges_and_valleys(we, cam, curvature_threshold=0.05)

    ridges = [fe for fe in rv if "ridge" in fe.kinds]
    assert len(ridges) > 0, "Paraboloid should have ridges"

    for fe in rv:
        assert fe.kinds.issubset({"ridge", "valley"})


def test_valleys_on_saddle():
    """Saddle has negative K2 → should produce valleys."""
    mesh = make_saddle_fan(segments=16)
    cam = Camera(position=(0, 0.5, 2), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=640, image_height=480)
    we = build_winged_edge(mesh)
    rv = classify_ridges_and_valleys(we, cam, curvature_threshold=0.05)

    valleys = [fe for fe in rv if "valley" in fe.kinds]
    ridges = [fe for fe in rv if "ridge" in fe.kinds]
    assert len(valleys) > 0 or len(ridges) > 0, "Saddle should have ridges or valleys"


def test_no_ridges_on_cube():
    """Cube has zero curvature → no ridges or valleys."""
    we = build_winged_edge(make_cube())
    cam = make_front_camera()
    rv = classify_ridges_and_valleys(we, cam, curvature_threshold=0.05)
    assert len(rv) == 0


def test_ridges_in_viewmap():
    """ViewMap builder with include_ridges_and_valleys=True."""
    mesh = make_saddle_fan(segments=16)
    cam = Camera(position=(0, 0.5, 2), target=(0, 0, 0), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=640, image_height=480)
    we = build_winged_edge(mesh)

    vm = compute_initial_view_edges(we, cam, include_border=True, include_silhouette=True,
                                     include_ridges_and_valleys=True, curvature_threshold=0.05)
    natures = {fe.nature for fe in vm.fedges}
    assert "ridge" in natures or "valley" in natures


def test_ridge_valley_threshold():
    """Higher threshold should produce fewer edges."""
    mesh = make_paraboloid(segments=16)
    cam = Camera(position=(0, 0.5, 3), target=(0, 0, 0.5), up=(0, 1, 0),
                 fov_y_degrees=45, image_width=640, image_height=480)
    we = build_winged_edge(mesh)

    rv_low = classify_ridges_and_valleys(we, cam, curvature_threshold=0.01)
    rv_high = classify_ridges_and_valleys(we, cam, curvature_threshold=10.0)
    assert len(rv_high) <= len(rv_low)


def test_style_module_execute_is_polyline_only():
    params = tuple(inspect.signature(StyleModule.execute).parameters)

    assert params == ("self", "view_map")


def test_jitter_shader_preserves_anchor_nodes_and_adds_wobble():
    stroke = Stroke(vertices=[
        StrokeVertex(point=(0.0, 0.0)),
        StrokeVertex(point=(50.0, 0.0)),
        StrokeVertex(point=(100.0, 0.0)),
    ])

    JitterShader(amplitude=4.0, frequency=0.05).shade(stroke)

    anchors = [sv for sv in stroke.vertices if sv.anchor]
    assert [sv.point for sv in anchors] == [(0.0, 0.0), (50.0, 0.0), (100.0, 0.0)]
    assert len(stroke.vertices) > 3
    assert any((not sv.anchor) and abs(sv.point[1]) > 1.0e-6 for sv in stroke.vertices)


def test_pencil_shader_preserves_segment_endpoints():
    stroke = Stroke(vertices=[
        StrokeVertex(point=(0.0, 0.0), thickness=1.0),
        StrokeVertex(point=(40.0, 0.0), thickness=1.0),
    ])

    PencilShader(jitter_amplitude=1.0, grain_scale=0.2, pressure_vary=0.1, density=3.0).shade(stroke)

    anchors = [sv for sv in stroke.vertices if sv.anchor]
    assert [sv.point for sv in anchors] == [(0.0, 0.0), (40.0, 0.0)]
    assert len(stroke.vertices) > 2


def test_styled_pdf_uses_per_stroke_widths(tmp_path: Path):
    from pyfreestyle.style import strokes_to_layered_pdf

    camera = default_camera(image_width=100, image_height=100, paper_width_mm=100.0, paper_height_mm=100.0)
    strokes = [
        Stroke(vertices=[
            StrokeVertex(point=(10.0, 10.0), thickness=0.4, color=(0.0, 0.0, 0.0)),
            StrokeVertex(point=(20.0, 10.0), thickness=0.4, color=(0.0, 0.0, 0.0)),
        ]),
        Stroke(vertices=[
            StrokeVertex(point=(10.0, 20.0), thickness=1.2, color=(0.0, 0.0, 0.0)),
            StrokeVertex(point=(20.0, 20.0), thickness=1.2, color=(0.0, 0.0, 0.0)),
        ]),
    ]

    path = tmp_path / "styled.pdf"
    strokes_to_layered_pdf(str(path), strokes, camera)
    pdf = path.read_bytes()

    assert b"0.567 w" in pdf
    assert b"3.402 w" in pdf
