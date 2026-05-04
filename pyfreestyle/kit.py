"""Starter-kit helpers for the pyfreestyle prototype."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .session import ExtractionResult, extract_lines
from .verification import VerificationCase, verification_cases
from .walkthrough import write_walkthrough


@dataclass(frozen=True)
class PyFreestyleKit:
    """Thin convenience layer over the built-in verification corpus.

    The kit is intentionally small. It does not replace the explicit pipeline
    objects; it just provides a few repeatable entry points for rendering,
    summaries, and walkthrough generation.
    """

    cases: tuple[VerificationCase, ...]

    @property
    def case_names(self) -> tuple[str, ...]:
        """Return all case names in a debugger- and CLI-friendly form."""
        return tuple(case.name for case in self.cases)

    @property
    def modes(self) -> tuple[str, ...]:
        """Return the supported high-level inspection modes."""
        return ("border", "silhouette", "crease", "all")

    def get_case(self, name: str) -> VerificationCase:
        """Fetch one verification case by name."""
        for case in self.cases:
            if case.name == name:
                return case
        raise KeyError(f"unknown case: {name}")

    def extract_case(self, name: str, *, mode: str = "silhouette") -> ExtractionResult:
        """Run one case through the current Python feature-extraction path."""
        case = self.get_case(name)
        mesh = case.build_mesh()
        camera = case.build_camera()
        options = case.pipeline_spec.options_for_mode(mode)
        return extract_lines(mesh, camera=camera, **options)

    def render_case_pdf(
        self,
        name: str,
        path: str | Path,
        *,
        mode: str = "silhouette",
        stroke_width: float = 2.0,
        stroke: str = "#000000",
    ) -> Path:
        """Render one case to a PDF for a single inspection mode."""
        output_path = Path(path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        result = self.extract_case(name, mode=mode)
        result.write_pdf(str(output_path), stroke_width=stroke_width, stroke=stroke)
        return output_path

    def summary_lines(self) -> tuple[str, ...]:
        """Summarize each case as expected vs measured line counts."""
        lines = []
        for case in self.cases:
            measured = case.measure()
            lines.append(
                (
                    f"{case.name}: factory={case.mesh_factory} "
                    f"expected=(b:{case.expected_border_edges}, s:{case.expected_silhouette_edges}, c:{case.expected_crease_edges}) "
                    f"measured=(b:{measured['border_edges']}, s:{measured['silhouette_edges']}, c:{measured['crease_edges']})"
                )
            )
        return tuple(lines)

    def write_summary(self, path: str | Path) -> Path:
        """Write the summary lines to a text file and return the path."""
        output_path = Path(path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("\n".join(self.summary_lines()) + "\n", encoding="utf-8")
        return output_path

    def render_pack(
        self,
        output_dir: str | Path,
        *,
        mode: str = "silhouette",
        stroke_width: float = 2.0,
        stroke: str = "#000000",
    ) -> tuple[Path, ...]:
        """Render every built-in case for one mode into an output directory."""
        directory = Path(output_dir)
        directory.mkdir(parents=True, exist_ok=True)

        written = []
        for case in self.cases:
            path = directory / f"{case.name}_{mode}.pdf"
            written.append(
                self.render_case_pdf(
                    case.name,
                    path,
                    mode=mode,
                    stroke_width=stroke_width,
                    stroke=stroke,
                )
            )

        self.write_summary(directory / "summary.txt")
        return tuple(written)

    def walkthrough_case(
        self,
        name: str,
        output_dir: str | Path,
        *,
        projection: str = "perspective",
        orthographic_height: float = 4.0,
        crease_angle_degrees: float | None = None,
    ) -> Path:
        """Build the full walkthrough folder for a single verification case.

        This is the main non-IPython inspection entry point. It rebuilds the
        mesh from the source spec, rebuilds the camera from the camera spec,
        optionally overrides the projection, then emits PDFs and a text/JSON
        report through `write_walkthrough`.
        """
        case = self.get_case(name)
        if projection == "orthographic":
            camera = case.build_camera(
                projection_override="orthographic",
                orthographic_height_override=orthographic_height,
            )
        elif projection == "perspective":
            camera = case.build_camera(projection_override="perspective")
        else:
            raise ValueError(f"unsupported projection: {projection}")

        return write_walkthrough(
            output_dir,
            case.build_mesh(),
            camera,
            crease_angle_degrees=crease_angle_degrees or case.pipeline_spec.crease_angle_degrees,
        )


def starter_kit() -> PyFreestyleKit:
    """Return the default kit backed by the built-in verification corpus."""
    return PyFreestyleKit(cases=verification_cases())
