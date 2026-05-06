"""Canvas — multi-layer stroke compositing for ordered rendering.

Mirrors the C++ stroke/Canvas.h pattern: named layers of strokes
rendered back-to-front with configurable view transforms.
"""

from __future__ import annotations

from .camera import Camera
from .style import Stroke, strokes_to_layered_pdf


class Canvas:
    """Multi-layer stroke compositor.

    Layers are drawn back-to-front (first added = background, last = foreground).
    Each layer has a name and a list of styled strokes.
    """

    def __init__(self) -> None:
        self._layers: list[tuple[str, list[Stroke]]] = []

    def add_layer(self, name: str, strokes: list[Stroke]) -> None:
        """Add a named layer of strokes (drawn in order, last on top)."""
        self._layers.append((name, strokes))

    @property
    def layer_names(self) -> list[str]:
        return [name for name, _ in self._layers]

    def render_pdf(self, path: str, camera: Camera) -> None:
        """Render all layers to a single PDF, back-to-front."""
        all_strokes: list[Stroke] = []
        for _, strokes in self._layers:
            all_strokes.extend(strokes)
        strokes_to_layered_pdf(path, all_strokes, camera)
