"""Deterministic process-neutral physical layout compiler for Quenting.

This compiler turns the versioned chip specification into reviewable JSON and
SVG artifacts. It performs structural geometry checks only; it is not a PDK
DRC engine, EM solver, mask writer, or fabrication sign-off system.
"""
import hashlib
import json
import math
from dataclasses import dataclass
from xml.sax.saxutils import escape

from .chip_spec import ChipSpecification, PhysicalPrimitive


LAYOUT_COMPILER_SCHEMA_VERSION = "1.0"
_LAYER_STYLES = {
    "metal": ("#1d4ed8", "none"),
    "junction": ("#dc2626", "none"),
    "dielectric": ("#d97706", "none"),
    "ground": ("#64748b", "none"),
    "keepout": ("#dc2626", "#fee2e2"),
    "annotation": ("#475569", "none"),
    "substrate": ("#94a3b8", "none"),
    "via": ("#7c3aed", "none"),
    "other": ("#0f766e", "none"),
}


@dataclass(frozen=True)
class LayoutIssue:
    code: str
    message: str
    component_id: str
    primitive_id: str

    def as_dict(self):
        return {
            "code": self.code,
            "message": self.message,
            "component_id": self.component_id,
            "primitive_id": self.primitive_id,
        }


@dataclass(frozen=True)
class PhysicalLayoutArtifact:
    design_id: str
    revision: str
    specification_digest: str
    geometry_count: int
    canonical_json: str
    svg: str
    digest: str
    warnings: tuple

    def as_dict(self):
        return {
            "schema_version": LAYOUT_COMPILER_SCHEMA_VERSION,
            "design_id": self.design_id,
            "revision": self.revision,
            "specification_digest": self.specification_digest,
            "geometry_count": self.geometry_count,
            "digest": self.digest,
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class PhysicalLayoutReport:
    passed: bool
    design_id: str
    revision: str
    specification_digest: str
    issues: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "passed": self.passed,
            "design_id": self.design_id,
            "revision": self.revision,
            "specification_digest": self.specification_digest,
            "issues": [item.as_dict() for item in self.issues],
            "warnings": list(self.warnings),
            "scope": "structural_geometry_validation_not_pdk_drc",
        }


def _polygon_area(points):
    return abs(sum(
        points[index][0] * points[(index + 1) % len(points)][1]
        - points[(index + 1) % len(points)][0] * points[index][1]
        for index in range(len(points))
    )) / 2.0


def _cross(a, b, c):
    return ((b[0] - a[0]) * (c[1] - a[1])
            - (b[1] - a[1]) * (c[0] - a[0]))


def _segments_intersect(a, b, c, d):
    eps = 1e-12
    ab_c, ab_d = _cross(a, b, c), _cross(a, b, d)
    cd_a, cd_b = _cross(c, d, a), _cross(c, d, b)
    return ((ab_c > eps and ab_d < -eps or ab_c < -eps and ab_d > eps)
            and (cd_a > eps and cd_b < -eps or cd_a < -eps and cd_b > eps))


def _polygon_self_intersects(points):
    count = len(points)
    for i in range(count):
        a, b = points[i], points[(i + 1) % count]
        for j in range(i + 1, count):
            if j == i or j == (i + 1) % count or (j + 1) % count == i:
                continue
            c, d = points[j], points[(j + 1) % count]
            if _segments_intersect(a, b, c, d):
                return True
    return False


def validate_physical_geometry(specification):
    """Check primitive integrity after specification construction.

    This is a structural check. It does not check spacing, overlap, impedance,
    critical dimensions, process layers, or electrical connectivity.
    """
    if not isinstance(specification, ChipSpecification):
        raise TypeError("specification must be a ChipSpecification")
    issues = []
    for component in specification.components:
        for primitive in component.primitives:
            code = None
            message = ""
            if primitive.kind == "polygon":
                if _polygon_area(primitive.points) <= 1e-12:
                    code, message = "ZERO_AREA_POLYGON", "polygon must enclose non-zero area"
                elif _polygon_self_intersects(primitive.points):
                    code, message = "SELF_INTERSECTING_POLYGON", "polygon edges self-intersect"
            elif primitive.kind == "path":
                if any(
                    primitive.points[index] == primitive.points[index + 1]
                    for index in range(len(primitive.points) - 1)
                ):
                    code, message = "ZERO_LENGTH_PATH_SEGMENT", "path contains a zero-length segment"
            if code:
                issues.append(LayoutIssue(code, message, component.component_id, primitive.primitive_id))
    issues.sort(key=lambda item: (item.component_id, item.primitive_id, item.code))
    warnings = (
        "No process design rules or PDK layer map were evaluated.",
        "No minimum-clearance, overlap, impedance, EM, thermal or junction-process checks were performed.",
        "A passing report is structural geometry validation, not fabrication approval.",
    )
    return PhysicalLayoutReport(
        not issues, specification.design_id, specification.revision,
        specification.digest(), tuple(issues), warnings,
    )


def _svg_primitive(primitive, height):
    stroke, fill = _LAYER_STYLES[primitive.layer_role]
    if primitive.kind == "circle":
        (x, y), = primitive.points
        return '<circle cx="{:.6f}" cy="{:.6f}" r="{:.6f}" stroke="{}" fill="{}"/>'.format(
            x, height - y, primitive.radius_um, stroke, fill
        )
    if primitive.kind == "rectangle":
        (x0, y0), (x1, y1) = primitive.points
        left, right = min(x0, x1), max(x0, x1)
        bottom, top = min(y0, y1), max(y0, y1)
        return '<rect x="{:.6f}" y="{:.6f}" width="{:.6f}" height="{:.6f}" stroke="{}" fill="{}"/>'.format(
            left, height - top, right - left, top - bottom, stroke, fill
        )
    if primitive.kind == "polygon":
        points = " ".join("{:.6f},{:.6f}".format(x, height - y)
                          for x, y in primitive.points)
        return '<polygon points="{}" stroke="{}" fill="{}"/>'.format(points, stroke, fill)
    points = " ".join("{:.6f},{:.6f}".format(x, height - y)
                      for x, y in primitive.points)
    return '<polyline points="{}" stroke="{}" fill="none" stroke-width="{:.6f}" stroke-linecap="round" stroke-linejoin="round"/>'.format(
        points, stroke, primitive.width_um
    )


def compile_physical_layout(specification):
    """Compile a ChipSpecification into canonical JSON and an SVG preview."""
    if not isinstance(specification, ChipSpecification):
        raise TypeError("specification must be a ChipSpecification")
    report = validate_physical_geometry(specification)
    if not report.passed:
        raise ValueError("physical layout compilation requires valid structural geometry")
    components = []
    svg_parts = []
    for component in sorted(specification.components, key=lambda item: item.component_id):
        primitives = []
        for primitive in sorted(component.primitives, key=lambda item: item.primitive_id):
            record = primitive.as_dict()
            record["bounds_um"] = list(primitive.bounds())
            primitives.append(record)
            svg_parts.append(
                '<g data-component="{}" data-primitive="{}" data-kind="{}">'.format(
                    escape(component.component_id), escape(primitive.primitive_id),
                    escape(primitive.kind),
                ) + _svg_primitive(primitive, specification.die_height_um) + "</g>"
            )
        components.append({
            "component_id": component.component_id,
            "kind": component.kind,
            "terminals": list(component.terminals),
            "parameters": component.parameters,
            "primitives": primitives,
        })
    payload = {
        "schema_version": LAYOUT_COMPILER_SCHEMA_VERSION,
        "design_id": specification.design_id,
        "revision": specification.revision,
        "units": "um",
        "die": {
            "width_um": specification.die_width_um,
            "height_um": specification.die_height_um,
        },
        "specification_digest": specification.digest(),
        "components": components,
        "nets": [item.as_dict() for item in specification.nets],
        "process_assumptions": specification.process_assumptions,
        "scope": "process_neutral_layout_artifact_not_mask_or_fabrication_signoff",
    }
    rendered = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {:.6f} {:.6f}" '
        'width="1200" height="720" data-design-id="{}" data-revision="{}">'.format(
            specification.die_width_um, specification.die_height_um,
            escape(specification.design_id), escape(specification.revision),
        )
        + '<rect x="0" y="0" width="{:.6f}" height="{:.6f}" fill="#f8fafc" stroke="#111827"/>'.format(
            specification.die_width_um, specification.die_height_um
        )
        + "".join(svg_parts) + "</svg>"
    )
    digest = hashlib.sha256((rendered + "\n" + svg).encode("utf-8")).hexdigest()
    return PhysicalLayoutArtifact(
        specification.design_id, specification.revision, specification.digest(),
        sum(len(item.primitives) for item in specification.components),
        rendered, svg, digest, report.warnings,
    )


__all__ = [
    "LAYOUT_COMPILER_SCHEMA_VERSION", "LayoutIssue", "PhysicalLayoutArtifact",
    "PhysicalLayoutReport", "compile_physical_layout", "validate_physical_geometry",
]
