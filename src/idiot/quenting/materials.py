"""Quantum-chip material catalog and bill-of-materials records."""
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class MaterialSpec:
    identifier: str
    name: str
    grade: str
    unit: str
    supplier: str = ""
    specification: str = ""

    def __post_init__(self):
        for field_name in ("identifier", "name", "grade", "unit"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(field_name))


@dataclass(frozen=True)
class BOMLine:
    reference: str
    material_id: str
    quantity: float
    unit: str
    criticality: str = "standard"
    notes: str = ""

    def __post_init__(self):
        for field_name in ("reference", "material_id", "unit", "criticality"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(field_name))
        if (isinstance(self.quantity, bool) or not isinstance(self.quantity, (int, float))
                or not math.isfinite(self.quantity) or self.quantity <= 0):
            raise ValueError("quantity must be finite and positive")


@dataclass(frozen=True)
class BOMReport:
    passed: bool
    material_count: int
    line_count: int
    missing_materials: tuple
    duplicate_references: tuple

    def as_dict(self):
        return {
            "passed": self.passed,
            "material_count": self.material_count,
            "line_count": self.line_count,
            "missing_materials": list(self.missing_materials),
            "duplicate_references": list(self.duplicate_references),
        }


class BillOfMaterials:
    """Standalone material and quantity register; no TACTO integration."""
    def __init__(self, chip_name):
        if not isinstance(chip_name, str) or not chip_name.strip():
            raise ValueError("chip_name must not be empty")
        self.chip_name = chip_name.strip()
        self.materials = {}
        self.lines = []

    def add_material(self, material):
        if not isinstance(material, MaterialSpec):
            raise TypeError("material must be a MaterialSpec")
        if material.identifier in self.materials:
            raise ValueError("duplicate material identifier")
        self.materials[material.identifier] = material
        return self

    def add_line(self, line):
        if not isinstance(line, BOMLine):
            raise TypeError("line must be a BOMLine")
        if any(existing.reference == line.reference for existing in self.lines):
            raise ValueError("duplicate BOM reference")
        self.lines.append(line)
        return self

    def validate(self):
        missing = tuple(sorted({line.material_id for line in self.lines
                                if line.material_id not in self.materials}))
        refs = [line.reference for line in self.lines]
        duplicates = tuple(sorted({ref for ref in refs if refs.count(ref) > 1}))
        return BOMReport(
            bool(self.lines) and not missing and not duplicates, len(self.materials), len(self.lines),
            missing, duplicates,
        )

    def as_dict(self):
        return {
            "schema_version": 1,
            "chip_name": self.chip_name,
            "materials": [asdict(item) for item in self.materials.values()],
            "lines": [asdict(item) for item in self.lines],
            "validation": self.validate().as_dict(),
            "scope": "engineering_bom_not_procurement_or_fab_authorization",
        }

    def export(self, path=None):
        payload = self.as_dict()
        if path is not None:
            Path(path).write_text(
                json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n",
                encoding="utf-8",
            )
        return payload
