"""Parametric quantum-chip placement and lightweight geometric checks.

The layout model is a technology-neutral planning aid. It is not a mask editor,
GDSII/OASIS generator, PDK-aware DRC engine, or fabrication sign-off tool.
"""
import json
import math
from dataclasses import asdict, dataclass
from html import escape
from pathlib import Path


@dataclass(frozen=True)
class QubitPlacement:
    identifier: str
    x_um: float
    y_um: float
    diameter_um: float = 20.0
    kind: str = "qubit"


@dataclass(frozen=True)
class CouplerPlacement:
    identifier: str
    source: str
    target: str
    width_um: float = 2.0


@dataclass(frozen=True)
class LayoutViolation:
    code: str
    message: str
    objects: tuple


@dataclass(frozen=True)
class LayoutReport:
    passed: bool
    qubits: int
    couplers: int
    violations: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "passed": self.passed,
            "qubits": self.qubits,
            "couplers": self.couplers,
            "violations": [
                {"code": item.code, "message": item.message, "objects": list(item.objects)}
                for item in self.violations
            ],
            "warnings": list(self.warnings),
        }


class QuantumChipLayout:
    """Simple 2-D qubit/coupler placement with bounds and spacing checks."""
    def __init__(self, width_um, height_um, min_spacing_um=5.0):
        for name, value in (("width_um", width_um), ("height_um", height_um),
                            ("min_spacing_um", min_spacing_um)):
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) or value <= 0):
                raise ValueError("{} must be a finite positive number".format(name))
        self.width_um = float(width_um)
        self.height_um = float(height_um)
        self.min_spacing_um = float(min_spacing_um)
        self.qubits = {}
        self.couplers = {}

    @staticmethod
    def _identifier(value, label):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("{} identifier must be a non-empty string".format(label))
        return value.strip()

    def place_qubit(self, identifier, x_um, y_um, diameter_um=20.0, kind="qubit"):
        identifier = self._identifier(identifier, "qubit")
        if identifier in self.qubits:
            raise ValueError("duplicate qubit placement: {}".format(identifier))
        for name, value in (("x_um", x_um), ("y_um", y_um), ("diameter_um", diameter_um)):
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value)):
                raise ValueError("{} must be finite".format(name))
        if diameter_um <= 0:
            raise ValueError("diameter_um must be positive")
        if not isinstance(kind, str) or not kind.strip():
            raise ValueError("kind must be a non-empty string")
        self.qubits[identifier] = QubitPlacement(
            identifier, float(x_um), float(y_um), float(diameter_um), kind.strip()
        )
        return self

    def connect(self, identifier, source, target, width_um=2.0):
        identifier = self._identifier(identifier, "coupler")
        if identifier in self.couplers:
            raise ValueError("duplicate coupler identifier: {}".format(identifier))
        source = self._identifier(source, "source qubit")
        target = self._identifier(target, "target qubit")
        if source == target:
            raise ValueError("coupler endpoints must be different")
        if source not in self.qubits or target not in self.qubits:
            raise ValueError("coupler endpoints must reference placed qubits")
        if (isinstance(width_um, bool) or not isinstance(width_um, (int, float))
                or not math.isfinite(width_um) or width_um <= 0):
            raise ValueError("width_um must be finite and positive")
        self.couplers[identifier] = CouplerPlacement(
            identifier, source, target, float(width_um)
        )
        return self

    def check(self):
        violations = []
        for identifier, site in sorted(self.qubits.items()):
            radius = site.diameter_um / 2.0
            if (site.x_um - radius < 0 or site.y_um - radius < 0 or
                    site.x_um + radius > self.width_um or
                    site.y_um + radius > self.height_um):
                violations.append(LayoutViolation(
                    "OUT_OF_BOUNDS", "qubit footprint exceeds chip outline", (identifier,)
                ))
        placements = tuple(self.qubits[key] for key in sorted(self.qubits))
        for index, first in enumerate(placements):
            for second in placements[index + 1:]:
                distance = math.hypot(first.x_um - second.x_um, first.y_um - second.y_um)
                required = (first.diameter_um + second.diameter_um) / 2.0 + self.min_spacing_um
                if distance < required:
                    violations.append(LayoutViolation(
                        "MIN_SPACING", "qubit footprints violate declared minimum spacing",
                        (first.identifier, second.identifier),
                    ))
        # Centerline crossings are a generic connectivity warning/error: they
        # are independent of layer rules, but a straight-line preview cannot
        # silently imply a routable path when two unrelated links intersect.
        links = tuple(self.couplers[key] for key in sorted(self.couplers))
        for index, first in enumerate(links):
            a = self.qubits[first.source]
            b = self.qubits[first.target]
            for second in links[index + 1:]:
                if {first.source, first.target} & {second.source, second.target}:
                    # A shared logical endpoint is an intentional junction.
                    continue
                c = self.qubits[second.source]
                d = self.qubits[second.target]
                if self._properly_intersects(a, b, c, d):
                    violations.append(LayoutViolation(
                        "COUPLER_CROSSING",
                        "unrelated straight coupler centerlines cross",
                        (first.identifier, second.identifier),
                    ))
        violations.sort(key=lambda item: (item.code, item.objects, item.message))
        return LayoutReport(
            not violations, len(self.qubits), len(self.couplers), tuple(violations),
            ("Geometric checks use circular footprints and a generic spacing rule; no PDK rules are loaded.",),
        )

    @staticmethod
    def _properly_intersects(a, b, c, d):
        """Return whether two segments cross at an interior point.

        Endpoint touches and collinear overlap are deliberately not treated as
        crossings here. This is a coarse logical-preview check, not a routing
        or width-aware clearance calculation.
        """
        def orientation(p, q, r):
            return ((q.x_um - p.x_um) * (r.y_um - p.y_um)
                    - (q.y_um - p.y_um) * (r.x_um - p.x_um))

        first_c, first_d = orientation(a, b, c), orientation(a, b, d)
        second_a, second_b = orientation(c, d, a), orientation(c, d, b)
        return ((first_c < 0 < first_d or first_d < 0 < first_c)
                and (second_a < 0 < second_b or second_b < 0 < second_a))

    def as_dict(self):
        return {
            "schema_version": 1,
            "units": "um",
            "chip_outline": {"width_um": self.width_um, "height_um": self.height_um},
            "min_spacing_um": self.min_spacing_um,
            "qubits": [asdict(item) for item in self.qubits.values()],
            "couplers": [asdict(item) for item in self.couplers.values()],
            "scope": "parametric_layout_preview_not_fabrication_ready",
        }

    def export_json(self, path=None):
        payload = self.as_dict()
        rendered = json.dumps(payload, indent=2, sort_keys=True)
        if path is not None:
            Path(path).write_text(rendered + "\n", encoding="utf-8")
        return payload

    def export_svg(self, path=None):
        circles = []
        for site in self.qubits.values():
            circles.append(
                '<circle cx="{:.3f}" cy="{:.3f}" r="{:.3f}" fill="none" stroke="#334155" stroke-width="1.5"/>'.format(
                    site.x_um, site.y_um, site.diameter_um / 2.0
                )
            )
            circles.append(
                '<text x="{:.3f}" y="{:.3f}" text-anchor="middle" dominant-baseline="middle" font-size="8">{}</text>'.format(
                    site.x_um, site.y_um, escape(site.identifier)
                )
            )
        lines = []
        for link in self.couplers.values():
            a, b = self.qubits[link.source], self.qubits[link.target]
            lines.append(
                '<line x1="{:.3f}" y1="{:.3f}" x2="{:.3f}" y2="{:.3f}" stroke="#64748b" stroke-width="{:.3f}"/>'.format(
                    a.x_um, a.y_um, b.x_um, b.y_um, link.width_um
                )
            )
        body = "\n".join(lines + circles)
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {:.3f} {:.3f}" '
            'width="{}" height="{}"><rect width="100%" height="100%" fill="white"/>'
            '{}<rect x="0" y="0" width="{:.3f}" height="{:.3f}" fill="none" '
            'stroke="#0f172a" stroke-width="1"/></svg>'
        ).format(self.width_um, self.height_um, int(self.width_um), int(self.height_um),
                 body, self.width_um, self.height_um)
        if path is not None:
            Path(path).write_text(svg, encoding="utf-8")
        return svg
