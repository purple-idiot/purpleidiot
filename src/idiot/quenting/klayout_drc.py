"""Run a trusted process-specific KLayout DRC deck through UEIF's adapter."""
from dataclasses import replace
import hashlib
from pathlib import Path
import tempfile
import uuid

from .gdsii_writer import ChipGDSIIExport
from .layout_engine import PhysicalLayoutArtifact
from .pdk import PDKManifest
from .gdsii_validation import verify_chip_gdsii_export


def run_klayout_drc(export_bundle, layout_artifact, pdk_manifest,
                    drc_deck_path, klayout_executable,
                    output_root, timeout_seconds=180, runner=None):
    """Execute a host-trusted KLayout DRC deck on the exact GDSII export.

    The deck and executable are host configuration, never caller-supplied
    script fragments. A successful process result means the deck ran and
    emitted a report; it does not mean the report contains zero violations.
    """
    from idiot.eda.contracts import ArtifactRef, DesignRef, EDARequest
    from idiot.eda.klayout import KLayoutBatchAdapter

    if not isinstance(export_bundle, ChipGDSIIExport):
        raise TypeError("export_bundle must be a ChipGDSIIExport")
    if not isinstance(layout_artifact, PhysicalLayoutArtifact):
        raise TypeError("layout_artifact must be a PhysicalLayoutArtifact")
    if not isinstance(pdk_manifest, PDKManifest):
        raise TypeError("pdk_manifest must be a PDKManifest")
    if (export_bundle.pdk_id != pdk_manifest.pdk_id
            or export_bundle.pdk_revision != pdk_manifest.revision
            or export_bundle.pdk_digest != pdk_manifest.digest()):
        raise ValueError("GDSII export and DRC PDK manifest do not match")
    verify_chip_gdsii_export(export_bundle, layout_artifact)

    deck = Path(drc_deck_path).expanduser()
    if deck.is_symlink() or not deck.is_file():
        raise ValueError("trusted DRC deck must be a regular non-symlink file")
    deck = deck.resolve()
    deck_digest = hashlib.sha256(deck.read_bytes()).hexdigest()
    output_root = Path(output_root).expanduser().resolve()
    output_root.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="quenting-drc-input-") as temporary:
        source = Path(temporary) / "quenting-input.gds"
        source.write_bytes(export_bundle.content)
        artifact = ArtifactRef(
            artifact_id="quenting-gdsii-input",
            role="input",
            media_type="application/octet-stream",
            location=str(source),
            sha256=export_bundle.byte_digest,
            size_bytes=len(export_bundle.content),
        )
        design_ref = DesignRef(
            domain="quenting.physical_design",
            design_id=layout_artifact.design_id,
            revision=layout_artifact.revision,
            content_digest=layout_artifact.digest,
        )
        request = EDARequest(
            request_id=uuid.uuid4().hex,
            project_id=layout_artifact.design_id,
            design_ref=design_ref,
            operation="layout.drc",
            input_artifacts=(artifact,),
            options={},
        )
        adapter = KLayoutBatchAdapter(
            executable=klayout_executable,
            output_root=output_root,
            artifact_resolver=lambda artifact_ref: source,
            drc_deck_path=deck,
            timeout_seconds=timeout_seconds,
            runner=runner,
        )
        run_id = adapter.submit(request)
        result = adapter.result(run_id)
    metadata = dict(result.provider_metadata)
    metadata.update({
        "pdk_id": pdk_manifest.pdk_id,
        "pdk_revision": pdk_manifest.revision,
        "pdk_digest": pdk_manifest.digest(),
        "drc_deck_sha256": deck_digest,
        "layout_digest": layout_artifact.digest,
        "gdsii_byte_digest": export_bundle.byte_digest,
        "scope": "drc_execution_result_report_must_be_inspected_for_violations",
    })
    return replace(result, provider_metadata=metadata)


__all__ = ["run_klayout_drc"]
