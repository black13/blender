"""Camera helpers for feature classification and PDF projection."""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cached_property
from typing import Literal

from .geom import Vec2, Vec3, cross, dot, mul, normalize, sub

ProjectionMode = Literal["perspective", "orthographic"]


@dataclass(frozen=True)
class Camera:
    position: Vec3
    target: Vec3
    up: Vec3
    fov_y_degrees: float
    image_width: int
    image_height: int
    projection: ProjectionMode = "perspective"
    orthographic_height: float | None = None
    paper_width_mm: float = 210.0   # A4
    paper_height_mm: float = 297.0  # A4

    def __post_init__(self) -> None:
        if self.projection not in {"perspective", "orthographic"}:
            raise ValueError(f"unsupported projection: {self.projection}")
        if self.image_width <= 0 or self.image_height <= 0:
            raise ValueError("image dimensions must be positive")
        if self.paper_width_mm <= 0 or self.paper_height_mm <= 0:
            raise ValueError("paper dimensions must be positive")

    @cached_property
    def forward(self) -> Vec3:
        return normalize(sub(self.target, self.position))

    @cached_property
    def right(self) -> Vec3:
        return normalize(cross(self.forward, self.up))

    @cached_property
    def true_up(self) -> Vec3:
        return normalize(cross(self.right, self.forward))

    @cached_property
    def aspect_ratio(self) -> float:
        return float(self.image_width) / float(self.image_height)

    @cached_property
    def tan_half_fov_y(self) -> float:
        return math.tan(math.radians(self.fov_y_degrees) * 0.5)

    @cached_property
    def half_orthographic_height(self) -> float:
        if self.orthographic_height is None or self.orthographic_height <= 0.0:
            raise ValueError("orthographic_height must be positive for orthographic cameras")
        return 0.5 * self.orthographic_height

    def view_direction_at(self, point: Vec3) -> Vec3:
        if self.projection == "orthographic":
            return mul(self.forward, -1.0)
        return normalize(sub(self.position, point))

    def is_front_facing(self, point: Vec3, normal: Vec3) -> bool:
        return dot(normal, self.view_direction_at(point)) > 0.0

    def project_point(self, point: Vec3) -> Vec2:
        rel = sub(point, self.position)
        x = dot(rel, self.right)
        y = dot(rel, self.true_up)
        z = dot(rel, self.forward)
        if z <= 0.0:
            raise ValueError("point is behind the camera")

        if self.projection == "orthographic":
            ndc_x = x / (self.half_orthographic_height * self.aspect_ratio)
            ndc_y = y / self.half_orthographic_height
        else:
            ndc_x = x / (z * self.tan_half_fov_y * self.aspect_ratio)
            ndc_y = y / (z * self.tan_half_fov_y)

        screen_x = (ndc_x + 1.0) * 0.5 * self.image_width
        screen_y = (1.0 - (ndc_y + 1.0) * 0.5) * self.image_height
        return (screen_x, screen_y)

    def px_to_mm_x(self, px: float) -> float:
        """Convert pixel x coordinate to physical mm."""
        return px / float(self.image_width) * self.paper_width_mm

    def px_to_mm_y(self, px: float) -> float:
        """Convert pixel y coordinate to physical mm."""
        return px / float(self.image_height) * self.paper_height_mm

    def mm_to_px_x(self, mm: float) -> float:
        """Convert physical mm to pixel x coordinate."""
        return mm / self.paper_width_mm * float(self.image_width)

    def mm_to_px_y(self, mm: float) -> float:
        """Convert physical mm to pixel y coordinate."""
        return mm / self.paper_height_mm * float(self.image_height)
