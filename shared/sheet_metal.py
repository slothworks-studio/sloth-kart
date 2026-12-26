"""Minimal zero-dependency ASCII DXF writer for OSH Cut laser-cut sheet metal plates."""

from __future__ import annotations

import math
from pathlib import Path


class SimpleDXF:
    """Writes clean R12-compatible DXF (inches) with closed polylines and circles for OSH Cut laser cutting."""

    def __init__(self) -> None:
        self.entities: list[str] = []

    def add_line(self, x0: float, y0: float, x1: float, y1: float, layer: str = "CUT") -> None:
        self.entities.append(
            f"0\nLINE\n8\n{layer}\n"
            f"10\n{x0:.4f}\n20\n{y0:.4f}\n30\n0.0\n"
            f"11\n{x1:.4f}\n21\n{y1:.4f}\n31\n0.0"
        )

    def add_polygon(self, pts: list[tuple[float, float]], layer: str = "CUT") -> None:
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            self.add_line(x0, y0, x1, y1, layer=layer)

    def add_chamfered_rect(
        self,
        cx: float,
        cy: float,
        w: float,
        h: float,
        chamfer: float = 0.5,
        layer: str = "CUT",
    ) -> None:
        hw, hh = w / 2.0, h / 2.0
        c = min(chamfer, hw * 0.4, hh * 0.4)
        pts = [
            (cx - hw + c, cy - hh),
            (cx + hw - c, cy - hh),
            (cx + hw, cy - hh + c),
            (cx + hw, cy + hh - c),
            (cx + hw - c, cy + hh),
            (cx - hw + c, cy + hh),
            (cx - hw, cy + hh - c),
            (cx - hw, cy - hh + c),
        ]
        self.add_polygon(pts, layer=layer)

    def add_circle(self, cx: float, cy: float, diameter: float, layer: str = "CUT") -> None:
        r = diameter / 2.0
        self.entities.append(
            f"0\nCIRCLE\n8\n{layer}\n"
            f"10\n{cx:.4f}\n20\n{cy:.4f}\n30\n0.0\n"
            f"40\n{r:.4f}"
        )

    def add_bolt_circle(
        self,
        cx: float,
        cy: float,
        bolt_circle_dia: float,
        count: int,
        hole_dia: float,
        start_angle_deg: float = 45.0,
        layer: str = "CUT",
    ) -> None:
        r = bolt_circle_dia / 2.0
        for i in range(count):
            a = math.radians(start_angle_deg + i * (360.0 / count))
            self.add_circle(cx + r * math.cos(a), cy + r * math.sin(a), hole_dia, layer=layer)

    def add_rect_holes(
        self,
        cx: float,
        cy: float,
        dx: float,
        dy: float,
        hole_dia: float,
        layer: str = "CUT",
    ) -> None:
        for sx in (-0.5, 0.5):
            for sy in (-0.5, 0.5):
                self.add_circle(cx + sx * dx, cy + sy * dy, hole_dia, layer=layer)

    def save(self, path: Path) -> Path:
        content = (
            "0\nSECTION\n2\nHEADER\n"
            "9\n$INSUNITS\n70\n1\n"
            "0\nENDSEC\n"
            "0\nSECTION\n2\nENTITIES\n"
            + "\n".join(self.entities)
            + "\n0\nENDSEC\n0\nEOF\n"
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path
