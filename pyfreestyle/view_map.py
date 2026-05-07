"""ViewMap data structures — the 2D image-space view graph.

Mirrors the C++ classes:
  view_map/ViewMap.h    — ViewMap, ViewVertex, ViewEdge, ViewShape
  view_map/Silhouette.h — SVertex, FEdge

The builder functions are in view_map_builder.py (mirroring the C++
separation of ViewMapBuilder from ViewMap).
"""

from __future__ import annotations

from dataclasses import dataclass

from .camera import Camera
from .geom import Vec2, Vec3
from .mesh import EdgeKey


# ---------------------------------------------------------------------------
# SVertex — a projected point in 2D with its 3D backing
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SVertex:
    """A silhouette vertex: the image-space projection of a 3D mesh vertex.

    Mirrors the C++ SVertex class (Silhouette.h):
      _Point3D  → point_3d
      _Point2D  → point_2d   (x, y are screen coords; z is not stored here)
      _Id       → id
    """

    id: int
    point_3d: Vec3
    point_2d: Vec2
    nature: frozenset[str] = frozenset()


# ---------------------------------------------------------------------------
# FEdge — the fundamental 1D element (a projected line segment)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FEdge:
    """A feature edge in image space: a 2D line between two SVertices.

    Mirrors the C++ FEdge / FEdgeSharp classes (Silhouette.h):
      _VertexA / _VertexB  → vertex_a / vertex_b (SVertex IDs)
      _Nature              → nature
      _NextEdge            → next_edge (FEdge ID, linked list)
      _PreviousEdge        → prev_edge (FEdge ID, linked list)
      _ViewEdge            → view_edge (ViewEdge ID)
    """

    id: int
    vertex_a: int  # SVertex ID
    vertex_b: int  # SVertex ID
    nature: str    # "silhouette", "border", "crease", "edge_mark", etc.
    natures: frozenset[str] = frozenset()
    mesh_edge_key: EdgeKey | None = None
    next_edge: int | None = None
    prev_edge: int | None = None
    view_edge: int | None = None

    def __post_init__(self) -> None:
        if not self.natures:
            object.__setattr__(self, "natures", frozenset({self.nature}))

    @property
    def is_smooth(self) -> bool:
        return False


# ---------------------------------------------------------------------------
# ViewVertex — where edge nature or visibility changes
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ViewVertex:
    """A view vertex marks a point where edges meet, split, or change nature.

      NonTVertex — sits on a single SVertex (feature endpoint / corner)
      TVertex    — sits on two SVertices (2D intersection, front+back)

    Mirrors the C++ ViewVertex / NonTVertex / TVertex (ViewMap.h).
    """

    id: int
    nature: frozenset[str]
    svertex: int | None = None
    front_svertex: int | None = None
    back_svertex: int | None = None

    @property
    def is_tvertex(self) -> bool:
        return "T_VERTEX" in self.nature


# ---------------------------------------------------------------------------
# ViewEdge — a chain of FEdges with uniform nature
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ViewEdge:
    """A continuous chain of FEdges sharing the same edge nature.

    Mirrors the C++ ViewEdge class (ViewMap.h):
      _FEdgeA / _FEdgeB  → edge_a / edge_b (first/last FEdge IDs)
      __A / __B           → vertex_a / vertex_b (ViewVertex IDs)
      _Nature             → nature
      _qi                 → qi (Quantitative Invisibility)
    """

    id: int
    edge_a: int
    edge_b: int
    vertex_a: int
    vertex_b: int
    nature: str
    natures: frozenset[str] = frozenset()
    qi: int = 0
    closed: bool = False

    def __post_init__(self) -> None:
        if not self.natures:
            object.__setattr__(self, "natures", frozenset({self.nature}))

    @property
    def is_closed(self) -> bool:
        return self.closed


# ---------------------------------------------------------------------------
# ViewShape — a labelled group of ViewEdges from one input shape
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ViewShape:
    """Groups the ViewEdges originating from a single WShape.

    Mirrors the C++ ViewShape class (ViewMap.h).
    """

    id: int
    name: str
    vertex_ids: tuple[int, ...]
    edge_ids: tuple[int, ...]


# ---------------------------------------------------------------------------
# ViewMap — the master container
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ViewMap:
    """The complete image-space view graph.

    Mirrors the C++ ViewMap singleton (ViewMap.h):
      _SVertices  → svertices
      _FEdges     → fedges
      _VVertices  → view_vertices
      _VEdges     → view_edges
      _VShapes    → view_shapes
    """

    camera: Camera
    svertices: tuple[SVertex, ...]
    fedges: tuple[FEdge, ...]
    view_vertices: tuple[ViewVertex, ...]
    view_edges: tuple[ViewEdge, ...]
    view_shapes: tuple[ViewShape, ...]

    @property
    def total_fedges(self) -> int:
        return len(self.fedges)

    @property
    def total_view_edges(self) -> int:
        return len(self.view_edges)

    @property
    def total_view_vertices(self) -> int:
        return len(self.view_vertices)

    def fedge(self, fid: int) -> FEdge:
        return self.fedges[fid]

    def view_edge(self, vid: int) -> ViewEdge:
        return self.view_edges[vid]

    def view_vertex(self, vid: int) -> ViewVertex:
        return self.view_vertices[vid]
