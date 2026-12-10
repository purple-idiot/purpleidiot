"""Optional adapter to the upstream QPDK superconducting component library.

QPDK is intentionally optional because its current release requires Python
3.12+ and a separate gdsfactory stack. Quenting's base package remains usable
without QPDK installed.
"""
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
import sys


@dataclass(frozen=True)
class QPDKEnvironment:
    qpdk_version: str
    gdsfactory_version: str
    python_version: str
    pdk_name: str
    scope: str = "generic_superconducting_pdk_not_foundry_qualified"


class QPDKAdapter:
    """Lazy wrapper around QPDK's parametric superconducting components."""

    def __init__(self):
        try:
            import gdsfactory as gf
            import qpdk
            from qpdk import PDK
        except ImportError as exc:
            raise RuntimeError(
                "QPDK integration is optional; install Quenting with "
                "the 'quantum-layout' extra in a Python 3.12 or 3.13 environment"
            ) from exc
        try:
            qpdk_version = metadata.version("qpdk")
            gdsfactory_version = metadata.version("gdsfactory")
        except metadata.PackageNotFoundError as exc:
            raise RuntimeError("QPDK/gdsfactory package metadata is unavailable") from exc
        PDK.activate()
        self._gf = gf
        self._qpdk = qpdk
        self._pdk = PDK
        self.environment = QPDKEnvironment(
            qpdk_version, gdsfactory_version,
            "{}.{}.{}".format(*sys.version_info[:3]), getattr(PDK, "name", "qpdk"),
        )

    @property
    def pdk(self):
        """Return the activated upstream QPDK PDK object."""
        return self._pdk

    def transmon(self, pad_size=(250.0, 400.0), pad_gap=15.0):
        """Create a QPDK double-pad transmon cell."""
        from qpdk.cells.transmon import double_pad_transmon
        return double_pad_transmon(pad_size=pad_size, pad_gap=pad_gap)

    def resonator(self, length=4000.0, meanders=6):
        """Create a QPDK quarter-wave CPW resonator cell."""
        from qpdk.cells.resonator import resonator_quarter_wave
        return resonator_quarter_wave(
            length=length, meanders=meanders,
            open_start=False, open_end=True,
        )

    def interdigital_capacitor(self, fingers=5, finger_length=100.0,
                               finger_gap=10.0, thickness=10.0):
        """Create a QPDK interdigital capacitor cell."""
        from qpdk.cells.capacitor import interdigital_capacitor
        return interdigital_capacitor(
            fingers=fingers, finger_length=finger_length,
            finger_gap=finger_gap, thickness=thickness,
        )

    def transmon_with_readout(self, resonator_length=5000.0,
                              resonator_meanders=3,
                              probeline_coupling_length=400.0):
        """Create QPDK's composite transmon/resonator/probeline component."""
        from qpdk.cells.derived import transmon_with_resonator_and_probeline
        return transmon_with_resonator_and_probeline(
            resonator_length=resonator_length,
            resonator_meanders=resonator_meanders,
            resonator_open_end=False,
            probeline_coupling_length=probeline_coupling_length,
        )

    def build_two_qubit_readout_test_chip(self):
        """Build two QPDK transmons with readout resonators and a shared probe line.

        This is a physical readout-layout test vehicle. It does not add a
        dedicated qubit-qubit entangling coupler and must not be confused with
        Quenting's separate two-qubit coupling reference design.
        """
        from qpdk.tech import route_bundle_sbend_cpw

        chip = self._gf.Component("quenting_qpdk_two_qubit_readout")
        q0 = chip << self.transmon_with_readout(
            resonator_length=5000.0, resonator_meanders=5,
            probeline_coupling_length=400.0,
        )
        q1 = chip << self.transmon_with_readout(
            resonator_length=4600.0, resonator_meanders=3,
            probeline_coupling_length=400.0,
        )
        q0.move((2385.0, 1625.0))
        q1.move((3615.0, 1625.0))
        route_bundle_sbend_cpw(
            component=chip,
            ports1=[q0.ports["coupling_o2"]],
            ports2=[q1.ports["coupling_o1"]],
            allow_layer_mismatch=False,
            allow_type_mismatch=False,
            allow_width_mismatch=False,
        )
        chip.add_port("readout_input", port=q0.ports["coupling_o1"])
        chip.add_port("readout_output", port=q1.ports["coupling_o2"])
        chip.info["design_classification"] = "QPDK_two_transmon_readout_test_vehicle"
        chip.info["process_status"] = "generic_QPDK_not_foundry_qualified"
        chip.info["direct_qubit_qubit_coupler"] = False
        return chip

    def export_gds(self, component, output_path):
        """Export a QPDK/gdsfactory component as native GDSII."""
        path = Path(output_path)
        if path.suffix.lower() not in (".gds", ".gdsii"):
            raise ValueError("output_path must use a .gds or .gdsii suffix")
        path.parent.mkdir(parents=True, exist_ok=True)
        component.write_gds(str(path))
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError("QPDK component export did not create a non-empty GDSII file")
        return {
            "path": str(path),
            "byte_count": path.stat().st_size,
            "sha256": __import__("hashlib").sha256(path.read_bytes()).hexdigest(),
            "component_name": getattr(component, "name", ""),
            "qpdk_version": self.environment.qpdk_version,
            "gdsfactory_version": self.environment.gdsfactory_version,
            "pdk_name": self.environment.pdk_name,
            "scope": "QPDK_generic_process_layout_not_fabrication_signoff",
        }


def inspect_qpdk_environment():
    """Return installed QPDK/gdsfactory versions after activating the PDK."""
    return QPDKAdapter().environment


__all__ = ["QPDKEnvironment", "QPDKAdapter", "inspect_qpdk_environment"]
