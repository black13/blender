"""Small, intrinsically verifiable meshes for interactive development."""

from __future__ import annotations

from dataclasses import dataclass

from .features import classify_feature_edges
from .specs import CameraSpec, ExpectedMeasurements, PipelineSpec, SceneSource


@dataclass(frozen=True)
class VerificationCase:
    """Small spec bundle used for debugger-friendly verification scenes.

    A verification case is deliberately *not* a prebuilt mesh/camera pair.
    Instead it keeps explicit source, camera, pipeline, and expectation specs,
    then builds the concrete objects on demand. That keeps the structure close
    to the original Freestyle 'description -> build -> process' pipeline.
    """

    name: str
    description: str
    source: SceneSource
    camera_spec: CameraSpec
    pipeline_spec: PipelineSpec
    expected: ExpectedMeasurements

    @property
    def mesh_factory(self) -> str:
        """Compatibility/display helper used in reports and summaries."""
        return self.source.summary()

    def measure(self) -> dict[str, int]:
        """Compute the expected inspection counts from the current specs.

        This intentionally rebuilds the case. It exercises the whole
        `source -> mesh -> camera -> feature extraction` path instead of
        returning cached values.
        """
        mesh = self.build_mesh()
        camera = self.build_camera()

        border_edges = len(
            classify_feature_edges(
                mesh,
                camera,
                **self.pipeline_spec.options_for_mode("border"),
            )
        )
        silhouette_edges = len(
            classify_feature_edges(
                mesh,
                camera,
                **self.pipeline_spec.options_for_mode("silhouette"),
            )
        )
        crease_edges = len(
            classify_feature_edges(
                mesh,
                camera,
                **self.pipeline_spec.options_for_mode("crease"),
            )
        )
        return {
            "border_edges": border_edges,
            "silhouette_edges": silhouette_edges,
            "crease_edges": crease_edges,
        }

    def build_mesh(self):
        """Build a fresh mesh from the case source."""
        return self.source.build_mesh()

    def build_camera(self, **kwargs):
        """Build a fresh camera from the case camera spec."""
        return self.camera_spec.build_camera(**kwargs)

    @property
    def expected_border_edges(self) -> int | None:
        """Shorthand used by older reporting code and tests."""
        return self.expected.border_edges

    @property
    def expected_silhouette_edges(self) -> int | None:
        """Shorthand used by older reporting code and tests."""
        return self.expected.silhouette_edges

    @property
    def expected_crease_edges(self) -> int | None:
        """Shorthand used by older reporting code and tests."""
        return self.expected.crease_edges


def verification_cases() -> tuple[VerificationCase, ...]:
    """Return the built-in low-face verification corpus.

    These cases are intentionally tiny and obvious by inspection. They are
    useful for debugger walks and regression tests, but they are *not* the
    target architecture for the larger Python port.
    """

    front_camera = CameraSpec(
        position=(0.0, 0.0, 5.0),
        target=(0.0, 0.0, 0.0),
        up=(0.0, 1.0, 0.0),
        image_width=800,
        image_height=600,
        projection="perspective",
        fov_y_degrees=45.0,
    )
    low_face_pipeline = PipelineSpec(crease_angle_degrees=30.0)

    return (
        VerificationCase(
            name="triangle_face",
            description="Single triangle viewed from the front.",
            source=SceneSource("regular_ngon", {"sides": 3}),
            camera_spec=front_camera,
            pipeline_spec=low_face_pipeline,
            expected=ExpectedMeasurements(border_edges=3, silhouette_edges=0, crease_edges=0),
        ),
        VerificationCase(
            name="square_face",
            description="Single quad viewed from the front.",
            source=SceneSource("regular_ngon", {"sides": 4}),
            camera_spec=front_camera,
            pipeline_spec=low_face_pipeline,
            expected=ExpectedMeasurements(border_edges=4, silhouette_edges=0, crease_edges=0),
        ),
        VerificationCase(
            name="hex_face",
            description="Single hexagon viewed from the front.",
            source=SceneSource("regular_ngon", {"sides": 6}),
            camera_spec=front_camera,
            pipeline_spec=low_face_pipeline,
            expected=ExpectedMeasurements(border_edges=6, silhouette_edges=0, crease_edges=0),
        ),
        VerificationCase(
            name="square_prism_front",
            description="A 4-sided prism viewed along its extrusion axis.",
            source=SceneSource("regular_prism", {"sides": 4, "height": 2.0}),
            camera_spec=front_camera,
            pipeline_spec=low_face_pipeline,
            expected=ExpectedMeasurements(border_edges=0, silhouette_edges=4, crease_edges=12),
        ),
        VerificationCase(
            name="hex_prism_front",
            description="A 6-sided prism viewed along its extrusion axis.",
            source=SceneSource("regular_prism", {"sides": 6, "height": 2.0}),
            camera_spec=front_camera,
            pipeline_spec=low_face_pipeline,
            expected=ExpectedMeasurements(border_edges=0, silhouette_edges=6, crease_edges=18),
        ),
        VerificationCase(
            name="octagon_prism_front",
            description="An 8-sided prism viewed along its extrusion axis.",
            source=SceneSource("regular_prism", {"sides": 8, "height": 2.0}),
            camera_spec=front_camera,
            pipeline_spec=low_face_pipeline,
            expected=ExpectedMeasurements(border_edges=0, silhouette_edges=8, crease_edges=24),
        ),
        VerificationCase(
            name="hollow_square_prism_front",
            description="A hollow 4-sided prism with an inner silhouette loop.",
            source=SceneSource(
                "hollow_prism",
                {"sides": 4, "outer_radius": 1.0, "inner_radius": 0.45, "height": 2.0},
            ),
            camera_spec=front_camera,
            pipeline_spec=low_face_pipeline,
            expected=ExpectedMeasurements(border_edges=0, silhouette_edges=8),
        ),
    )
