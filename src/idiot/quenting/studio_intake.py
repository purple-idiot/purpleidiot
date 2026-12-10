"""Project-scoped persistence for Quenting engineering cases and design artifacts.

Every edit is stored as a new immutable result artifact. Earlier case/proposal
revisions remain available through the existing Quenting results workspace.
"""
from .case import Case
from .proposal import (
    EngineeringProposal,
    available_reference_design_profiles,
)
from .architecture import build_chip_specification_from_approved_requirements
from .chip_spec import ChipSpecification
from .layout_engine import (
    PhysicalLayoutArtifact,
    compile_physical_layout,
    validate_physical_geometry,
)
from .pdk import PDKManifest, build_synthetic_reference_pdk_manifest, import_pdk_manifest
from .gdsii_writer import (
    ChipGDSIIExport,
    PhysicalLayerBinding,
    build_chip_spec_gdsii_export,
)
from .gdsii_validation import verify_chip_gdsii_export
from .physics_analysis import analyze_reference_transmon_spectrum
from .physics_optimization import optimize_reference_transmon_parameters
from .physical_design_release import (
    PhysicalDesignEvidence,
    PhysicalDesignReleaseGate,
    PhysicalDesignReleaseRequest,
)
from .lab import ExperimentPlan, ExperimentSpec, MeasurementRecord
from .characterization_benchmark import CharacterizationBenchmarkManifest
from .characterization_release import (
    CharacterizationEvidenceBundle,
    CharacterizationReleaseGate,
    DigitalTwinCorrelationReport,
    DigitalTwinCorrelationValue,
)
from .manufacturing_reliability_qualification import (
    QualificationPlan,
    QualificationEvidence,
    ReliabilityQualificationLedger,
    ReliabilityTestPlan,
    ReliabilityExposure,
)
from .manufacturing_genealogy import ManufacturingTraceabilityGraph
import base64
import hashlib
import json
import os
import io
import zipfile


class QuentingIntakeStore:
    """Persist case and proposal snapshots through the project result store."""

    def __init__(self, result_store):
        self.result_store = result_store

    def _persist(self, project_id, record_type, record_id, revision, document,
                 parent_artifact_id=None, approved_specification=None, extra_data=None,
                 classification="engineering_record"):
        artifact_type = {
            "engineering_case": "engineering_case",
            "design_proposal": "design_proposal",
            "chip_specification": "chip_specification",
            "physical_layout": "physical_layout",
            "pdk_manifest": "pdk_manifest",
            "gdsii_export": "gdsii_export",
            "klayout_readback": "klayout_readback",
            "drc_run": "drc_run",
            "pre_foundry_package": "pre_foundry_package",
            "lifecycle_evidence": "lifecycle_evidence",
            "physics_analysis": "physics_analysis",
            "physics_optimization": "physics_optimization",
        }[record_type]
        labels = {
            "engineering_case": "Engineering case",
            "design_proposal": "Design proposal",
            "chip_specification": "Chip specification",
            "physical_layout": "Physical layout",
            "pdk_manifest": "PDK manifest",
            "gdsii_export": "GDSII export",
            "klayout_readback": "KLayout read-back",
            "drc_run": "KLayout DRC run",
            "pre_foundry_package": "Pre-foundry engineering package",
            "lifecycle_evidence": "Downstream lifecycle evidence",
            "physics_analysis": "Ideal transmon physics analysis",
            "physics_optimization": "Ideal transmon parameter optimization",
        }
        title = "{} {} r{}".format(labels[record_type], record_id, revision)
        objective = document.get("objective") or document.get("name", "")
        summary = (objective or "Draft engineering record awaiting user input.")[:4000]
        data = {
            "record_type": record_type,
            "record_id": record_id,
            "revision": revision,
            "document": document,
            "parent_artifact_id": parent_artifact_id,
        }
        if approved_specification is not None:
            data["approved_specification"] = approved_specification
        if extra_data:
            data.update(extra_data)
        artifact = self.result_store.create_artifact(project_id, {
            "title": title[:160],
            "artifact_type": artifact_type,
            "classification": classification,
            "summary": summary,
            "data": data,
            "provenance": {
                "module": "idiot.quenting.studio_intake",
                "record_type": record_type,
                "record_id": record_id,
                "revision": revision,
                "parent_artifact_id": parent_artifact_id,
            },
        })
        return self._view(artifact)

    @staticmethod
    def _view(artifact):
        data = artifact["data"]
        view = {
            "artifact_id": artifact["artifact_id"],
            "classification": artifact["classification"],
            "record_id": data["record_id"],
            "record_type": data["record_type"],
            "revision": data["revision"],
            "document": data["document"],
            "created_at": artifact["created_at"],
            "content_digest": artifact["content_digest"],
            "parent_artifact_id": data.get("parent_artifact_id"),
        }
        if "approved_specification" in data:
            view["approved_specification"] = data["approved_specification"]
        for key in ("specification_digest", "parameter_source", "layout_digest", "canonical_json", "svg", "validation_report", "source_specification_digest", "pdk_manifest_digest", "pdk_manifest_artifact_id", "layer_bindings", "gdsii_base64", "source_layout_digest", "cell_name", "byte_count", "readback_status", "readback_report", "analysis_digest", "solver_status", "optimization_digest", "optimization_status", "message", "drc_status", "drc_deck_sha256", "report_artifacts", "provider_metadata", "error_code", "package_zip_base64", "package_sha256", "package_bytes", "release_gate_report", "release_decision", "blockers", "release_gate_bundle_digest", "evidence_status", "evidence_kind", "source_system", "evidence_classification", "source_artifact_digest", "source_reference", "validation_report", "design_id", "design_revision", "pdk_manifest_artifact_id", "device_id", "qualification_report", "reliability_summary", "genealogy_report"):
            if key in data:
                view[key] = data[key]
        return view

    def _load(self, project_id, artifact_id, expected_type):
        artifact = self.result_store.get_artifact(artifact_id)
        if artifact["project_id"] != project_id:
            raise ValueError("engineering artifact does not belong to this project")
        if artifact["artifact_type"] != expected_type:
            raise ValueError("artifact is not a {}".format(expected_type))
        data = artifact["data"]
        if data.get("record_type") != expected_type:
            raise ValueError("engineering artifact record type mismatch")
        latest = self._list_latest(project_id, expected_type)
        current = next(
            (item for item in latest if item["record_id"] == data["record_id"]),
            None,
        )
        if current is not None and current["artifact_id"] != artifact_id:
            raise ValueError("stale engineering artifact revision; reload the latest snapshot")
        return artifact, data

    def _list_latest(self, project_id, record_type):
        metadata = self.result_store.list_artifacts(project_id)["artifacts"]
        expected_type = record_type
        latest = {}
        for item in metadata:
            if item["artifact_type"] != expected_type:
                continue
            artifact = self.result_store.get_artifact(item["artifact_id"])
            data = artifact["data"]
            if data.get("record_type") != record_type:
                continue
            record_id = data["record_id"]
            current = latest.get(record_id)
            if current is None or data["revision"] > current["data"]["revision"]:
                latest[record_id] = artifact
        return [
            self._view(item)
            for item in sorted(
                latest.values(),
                key=lambda value: (value["created_at"], value["artifact_id"]),
                reverse=True,
            )
        ]

    def list_cases(self, project_id):
        cases = self._list_latest(project_id, "engineering_case")
        for item in cases:
            case = Case.from_dict(item["document"])
            item["discovery_questions"] = case.discovery_questions()
        return {"project_id": project_id, "cases": cases}

    def create_case(self, project_id, objective=""):
        if not isinstance(objective, str):
            raise TypeError("objective must be a string")
        case = Case(objective=objective)
        result = self._persist(
            project_id, "engineering_case", case.case_id, case.revision,
            case.as_dict(),
        )
        result["discovery_questions"] = case.discovery_questions()
        return result

    def answer_case(self, project_id, artifact_id, question_id, answer, actor="user"):
        parent, data = self._load(project_id, artifact_id, "engineering_case")
        case = Case.from_dict(data["document"])
        case.answer_discovery_question(question_id, answer, actor=actor)
        result = self._persist(
            project_id, "engineering_case", case.case_id, case.revision,
            case.as_dict(), parent_artifact_id=artifact_id,
        )
        result["discovery_questions"] = case.discovery_questions()
        return result

    def create_proposal(self, project_id, case_artifact_id, profile_id):
        parent, data = self._load(
            project_id, case_artifact_id, "engineering_case"
        )
        case = Case.from_dict(data["document"])
        proposal = case.propose_reference_design(profile_id)
        return self._persist(
            project_id, "design_proposal", proposal.proposal_id,
            proposal.revision, proposal.as_dict(),
            parent_artifact_id=case_artifact_id,
        )

    def list_proposals(self, project_id):
        proposals = self._list_latest(project_id, "design_proposal")
        for item in proposals:
            proposal = EngineeringProposal.from_dict(item["document"])
            if proposal.ready_for_specification:
                item["approved_specification"] = proposal.to_approved_specification()
        return {"project_id": project_id, "proposals": proposals}

    def set_design_name(self, project_id, artifact_id, name):
        parent, data = self._load(project_id, artifact_id, "design_proposal")
        proposal = EngineeringProposal.from_dict(data["document"])
        proposal.set_design_name(name)
        approved = (
            proposal.to_approved_specification()
            if proposal.ready_for_specification else None
        )
        return self._persist(
            project_id, "design_proposal", proposal.proposal_id,
            proposal.revision, proposal.as_dict(),
            parent_artifact_id=artifact_id,
            approved_specification=approved,
        )

    def list_physics_optimizations(self, project_id):
        return {
            "project_id": project_id,
            "physics_optimizations": self._list_latest(project_id, "physics_optimization"),
        }

    def optimize_ideal_transmon_parameters(self, project_id, specification_artifact_id):
        parent, data = self._load(
            project_id, specification_artifact_id, "chip_specification"
        )
        specification = ChipSpecification.from_dict(data["document"])
        report = optimize_reference_transmon_parameters(specification)
        report_digest = hashlib.sha256(json.dumps(
            report, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")).hexdigest()
        record_id = "{}-ideal-fit-{}".format(
            specification.design_id, report_digest[:10]
        )
        for existing in self._list_latest(project_id, "physics_optimization"):
            if (
                existing.get("parent_artifact_id") == specification_artifact_id
                and existing.get("optimization_digest") == report_digest
            ):
                return existing
        return self._persist(
            project_id,
            "physics_optimization",
            record_id,
            data["revision"],
            report,
            parent_artifact_id=specification_artifact_id,
            extra_data={
                "optimization_digest": report_digest,
                "optimization_status": report["optimization_status"],
            },
        )

    def list_physics_analyses(self, project_id):
        return {
            "project_id": project_id,
            "physics_analyses": self._list_latest(project_id, "physics_analysis"),
        }

    def run_ideal_transmon_analysis(self, project_id, specification_artifact_id):
        parent, data = self._load(
            project_id, specification_artifact_id, "chip_specification"
        )
        specification = ChipSpecification.from_dict(data["document"])
        report = analyze_reference_transmon_spectrum(specification)
        report_digest = hashlib.sha256(json.dumps(
            report, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")).hexdigest()
        record_id = "{}-ideal-spectrum-{}".format(
            specification.design_id, report_digest[:10]
        )
        for existing in self._list_latest(project_id, "physics_analysis"):
            if (
                existing.get("parent_artifact_id") == specification_artifact_id
                and existing.get("analysis_digest") == report_digest
            ):
                return existing
        return self._persist(
            project_id,
            "physics_analysis",
            record_id,
            data["revision"],
            report,
            parent_artifact_id=specification_artifact_id,
            extra_data={
                "analysis_digest": report_digest,
                "solver_status": report["solver_status"],
            },
        )

    def list_pdk_manifests(self, project_id):
        return {
            "project_id": project_id,
            "pdk_manifests": self._list_latest(project_id, "pdk_manifest"),
        }

    def import_project_pdk_manifest(self, project_id, document):
        imported = import_pdk_manifest(document)
        if not imported.report.passed:
            raise ValueError("PDK manifest validation failed: {}".format(
                "; ".join(item.message for item in imported.report.errors)
            ))
        manifest = imported.manifest
        record_id = "{}@{}".format(manifest.pdk_id, manifest.revision)
        for existing in self._list_latest(project_id, "pdk_manifest"):
            if existing["record_id"] == record_id:
                if existing.get("pdk_manifest_digest") == manifest.digest():
                    return existing
                raise ValueError("an immutable PDK manifest revision already exists with different content")
        return self._persist(
            project_id, "pdk_manifest", record_id, 1,
            manifest.as_dict(),
            extra_data={
                "pdk_manifest_digest": manifest.digest(),
                "validation_report": imported.report.as_dict(),
            },
        )

    def create_synthetic_reference_pdk_manifest(self, project_id):
        manifest = build_synthetic_reference_pdk_manifest()
        return self.import_project_pdk_manifest(project_id, manifest.as_dict())

    def list_gdsii_exports(self, project_id):
        return {
            "project_id": project_id,
            "gdsii_exports": self._list_latest(project_id, "gdsii_export"),
        }

    def generate_gdsii_export(self, project_id, layout_artifact_id,
                              pdk_manifest_artifact_id, layer_bindings,
                              cell_name="QUENTING_CHIP"):
        layout_parent, layout_data = self._load(
            project_id, layout_artifact_id, "physical_layout"
        )
        pdk_parent, pdk_data = self._load(
            project_id, pdk_manifest_artifact_id, "pdk_manifest"
        )
        manifest = PDKManifest.from_dict(pdk_data["document"])
        if manifest.digest() != pdk_data.get("pdk_manifest_digest"):
            raise ValueError("PDK manifest artifact digest mismatch")
        if not isinstance(layer_bindings, list):
            raise TypeError("layer_bindings must be a list")
        bindings = tuple(PhysicalLayerBinding(**item) for item in layer_bindings)
        layout_document = layout_data["document"]
        layout = PhysicalLayoutArtifact(
            design_id=layout_document["design_id"],
            revision=layout_document["revision"],
            specification_digest=layout_document["specification_digest"],
            geometry_count=layout_document["geometry_count"],
            canonical_json=layout_data["canonical_json"],
            svg=layout_data["svg"],
            digest=layout_data["layout_digest"],
            warnings=tuple(layout_document.get("warnings", ())),
        )
        export = build_chip_spec_gdsii_export(
            layout, manifest, bindings, cell_name=cell_name
        )
        readback = verify_chip_gdsii_export(export, layout)
        record_id = "{}-gds-{}-{}".format(
            layout.design_id, manifest.digest()[:8], export.byte_digest[:8]
        )
        for existing in self._list_latest(project_id, "gdsii_export"):
            if (
                existing.get("parent_artifact_id") == layout_artifact_id
                and existing.get("pdk_manifest_artifact_id") == pdk_manifest_artifact_id
                and existing["document"].get("byte_digest") == export.byte_digest
            ):
                return existing
        return self._persist(
            project_id,
            "gdsii_export",
            record_id,
            layout_data["revision"],
            export.as_dict(),
            parent_artifact_id=layout_artifact_id,
            extra_data={
                "pdk_manifest_artifact_id": pdk_manifest_artifact_id,
                "pdk_manifest_digest": manifest.digest(),
                "layer_bindings": [
                    {"layer_role": item.layer_role, "layer_name": item.layer_name, "purpose": item.purpose}
                    for item in bindings
                ],
                "gdsii_base64": base64.b64encode(export.content).decode("ascii"),
                "validation_report": readback.as_dict(),
                "source_layout_digest": layout.digest,
                "cell_name": export.cell_name,
                "byte_count": len(export.content),
            },
        )

    def list_pre_foundry_packages(self, project_id):
        packages = self._list_latest(project_id, "pre_foundry_package")
        for item in packages:
            item.pop("package_zip_base64", None)
        return {
            "project_id": project_id,
            "pre_foundry_packages": packages,
        }

    def get_pre_foundry_package(self, project_id, artifact_id):
        _, data = self._load(project_id, artifact_id, "pre_foundry_package")
        return self._view(self.result_store.get_artifact(artifact_id))

    def build_pre_foundry_package(self, project_id, export_artifact_id):
        """Build a deterministic handoff archive and a fail-closed release assessment."""
        export_artifact, export_data = self._load(
            project_id, export_artifact_id, "gdsii_export"
        )
        layout_artifact_id = export_data["parent_artifact_id"]
        layout_artifact = self.result_store.get_artifact(layout_artifact_id)
        if layout_artifact["project_id"] != project_id or layout_artifact["artifact_type"] != "physical_layout":
            raise ValueError("GDSII parent must be a physical layout in this project")
        layout_data = layout_artifact["data"]

        specification_artifact_id = layout_data["parent_artifact_id"]
        specification_artifact = self.result_store.get_artifact(specification_artifact_id)
        if specification_artifact["project_id"] != project_id or specification_artifact["artifact_type"] != "chip_specification":
            raise ValueError("layout parent must be a chip specification in this project")
        specification_data = specification_artifact["data"]
        proposal_artifact_id = specification_data["parent_artifact_id"]
        proposal_artifact = self.result_store.get_artifact(proposal_artifact_id)
        if proposal_artifact["project_id"] != project_id or proposal_artifact["artifact_type"] != "design_proposal":
            raise ValueError("chip specification parent must be an approved proposal in this project")
        proposal_data = proposal_artifact["data"]
        if proposal_data["document"].get("status") != "approved":
            raise ValueError("pre-foundry package requires an approved engineering proposal")

        proposal_chain = []
        visited_proposals = set()
        cursor = proposal_artifact
        while cursor["artifact_type"] == "design_proposal":
            if cursor["artifact_id"] in visited_proposals:
                raise ValueError("proposal revision lineage contains a cycle")
            visited_proposals.add(cursor["artifact_id"])
            if cursor["data"]["record_id"] != proposal_data["record_id"]:
                raise ValueError("proposal lineage changes design proposal identity")
            proposal_chain.append(cursor)
            parent_id = cursor["data"].get("parent_artifact_id")
            if not parent_id:
                raise ValueError("proposal revision lineage does not reach an engineering case")
            cursor = self.result_store.get_artifact(parent_id)
            if cursor["project_id"] != project_id:
                raise ValueError("proposal revision lineage crosses project boundaries")
        if cursor["artifact_type"] != "engineering_case":
            raise ValueError("proposal revision lineage must terminate at an engineering case")
        case_artifact = cursor

        pdk_artifact_id = export_data["pdk_manifest_artifact_id"]
        pdk_artifact = self.result_store.get_artifact(pdk_artifact_id)
        if pdk_artifact["project_id"] != project_id or pdk_artifact["artifact_type"] != "pdk_manifest":
            raise ValueError("GDSII export PDK reference must resolve to a project PDK manifest")
        pdk_data = pdk_artifact["data"]
        manifest = PDKManifest.from_dict(pdk_data["document"])
        if manifest.digest() != export_data["pdk_manifest_digest"]:
            raise ValueError("GDSII export PDK digest does not match the saved manifest")

        specification = specification_data["document"]
        layout_document = layout_data["document"]
        layout_model = PhysicalLayoutArtifact(
            design_id=layout_document["design_id"],
            revision=layout_document["revision"],
            specification_digest=layout_document["specification_digest"],
            geometry_count=layout_document["geometry_count"],
            canonical_json=layout_data["canonical_json"],
            svg=layout_data["svg"],
            digest=layout_data["layout_digest"],
            warnings=tuple(layout_document.get("warnings", ())),
        )
        export_document = export_data["document"]
        export_model = ChipGDSIIExport(
            content=base64.b64decode(export_data["gdsii_base64"], validate=True),
            byte_digest=export_document["byte_digest"],
            layout_digest=export_document["layout_digest"],
            specification_digest=export_document["specification_digest"],
            pdk_id=export_document["pdk_id"],
            pdk_revision=export_document["pdk_revision"],
            pdk_digest=export_document["pdk_digest"],
            layer_bindings=tuple(
                PhysicalLayerBinding(**item)
                for item in export_document["layer_bindings"]
            ),
            cell_name=export_document["cell_name"],
        )
        specification_model = ChipSpecification.from_dict(specification)
        if specification_model.digest() != layout_model.specification_digest:
            raise ValueError("physical layout digest is not bound to the selected chip specification")
        if (
            export_model.pdk_id != manifest.pdk_id
            or export_model.pdk_revision != manifest.revision
            or export_model.pdk_digest != manifest.digest()
        ):
            raise ValueError("GDSII export is not bound to the selected PDK manifest")
        structural_readback = verify_chip_gdsii_export(export_model, layout_model)
        if not structural_readback.passed:
            raise ValueError("GDSII export failed in-process structural read-back")
        if layout_data["parent_artifact_id"] != specification_artifact_id:
            raise ValueError("physical layout is not linked to the selected chip specification")
        if export_data["parent_artifact_id"] != layout_artifact_id:
            raise ValueError("GDSII export is not linked to the selected physical layout")
        design_id = specification["design_id"]
        design_revision = str(specification["revision"])
        pdk_digest = manifest.digest()
        release_id = "{}-r{}-{}".format(
            design_id, design_revision, specification_artifact["content_digest"][:12]
        )

        files = {
            "README.md": (
                "# Quenting pre-foundry engineering handoff\n\n"
                "This archive is a reproducible software handoff snapshot. "
                "Its release assessment is fail-closed. A blocked assessment "
                "must not be interpreted as foundry readiness or fabrication authorization.\n"
            ).encode("utf-8"),
            "requirements/engineering_case.json": json.dumps(
                case_artifact["data"]["document"], sort_keys=True, indent=2,
                ensure_ascii=False, allow_nan=False,
            ).encode("utf-8"),
            "requirements/approved_proposal.json": json.dumps(
                proposal_data["document"], sort_keys=True, indent=2,
                ensure_ascii=False, allow_nan=False,
            ).encode("utf-8"),
            "design/chip_specification.json": json.dumps(
                specification, sort_keys=True, indent=2,
                ensure_ascii=False, allow_nan=False,
            ).encode("utf-8"),
            "physical/layout.json": layout_data["canonical_json"].encode("utf-8"),
            "physical/layout.svg": layout_data["svg"].encode("utf-8"),
            "process/pdk_manifest.json": json.dumps(
                pdk_data["document"], sort_keys=True, indent=2,
                ensure_ascii=False, allow_nan=False,
            ).encode("utf-8"),
            "manufacturing/design.gds": base64.b64decode(
                export_data["gdsii_base64"], validate=True
            ),
            "verification/gdsii_readback.json": json.dumps(
                export_data["validation_report"], sort_keys=True, indent=2,
                ensure_ascii=False, allow_nan=False,
            ).encode("utf-8"),
        }

        for revision_artifact in proposal_chain:
            revision = revision_artifact["data"]["revision"]
            files["requirements/proposal_history/revision_{}.json".format(revision)] = json.dumps(
                revision_artifact["data"]["document"], sort_keys=True, indent=2,
                ensure_ascii=False, allow_nan=False,
            ).encode("utf-8")
        source_artifacts = [
            case_artifact, *proposal_chain, specification_artifact,
            layout_artifact, pdk_artifact, export_artifact,
        ]
        for readback in self._list_latest(project_id, "klayout_readback"):
            if readback.get("parent_artifact_id") == export_artifact_id:
                artifact = self.result_store.get_artifact(readback["artifact_id"])
                source_artifacts.append(artifact)
                files["verification/klayout_readback_{}.json".format(readback["artifact_id"])] = json.dumps(
                    artifact["data"]["document"], sort_keys=True, indent=2,
                    ensure_ascii=False, allow_nan=False,
                ).encode("utf-8")
        for drc in self._list_latest(project_id, "drc_run"):
            if drc.get("parent_artifact_id") == export_artifact_id:
                artifact = self.result_store.get_artifact(drc["artifact_id"])
                source_artifacts.append(artifact)
                drc_data = artifact["data"]
                drc_document = dict(drc_data["document"])
                provider_metadata = dict(drc_document.get("provider_metadata", {}))
                provider_metadata.pop("report_artifacts", None)
                drc_document["provider_metadata"] = provider_metadata
                reports = drc_data.get("report_artifacts", [])
                drc_document["report_artifacts"] = [
                    {
                        "artifact_id": item["artifact_id"],
                        "media_type": item["media_type"],
                        "sha256": item["sha256"],
                        "size_bytes": item["size_bytes"],
                    }
                    for item in reports
                ]
                files["verification/drc_execution_{}.json".format(drc["artifact_id"])] = json.dumps(
                    drc_document, sort_keys=True, indent=2,
                    ensure_ascii=False, allow_nan=False,
                ).encode("utf-8")
                if reports:
                    files["verification/drc_{}.lyrdb".format(reports[0]["artifact_id"])] = base64.b64decode(
                        reports[0]["content_base64"], validate=True
                    )
        for record_type, directory, filename in (
            ("physics_analysis", "physics", "ideal_transmon_spectrum.json"),
            ("physics_optimization", "physics", "ideal_transmon_fit.json"),
        ):
            for record in self._list_latest(project_id, record_type):
                if record.get("parent_artifact_id") == specification_artifact_id:
                    artifact = self.result_store.get_artifact(record["artifact_id"])
                    source_artifacts.append(artifact)
                    files[directory + "/" + filename] = json.dumps(
                        artifact["data"]["document"], sort_keys=True, indent=2,
                        ensure_ascii=False, allow_nan=False,
                    ).encode("utf-8")

        evidence = []

        def add_evidence(kind, status, artifact, source, scope, artifact_sha=None,
                         provenance=None):
            evidence.append(PhysicalDesignEvidence(
                evidence_id="{}:{}".format(kind, artifact["artifact_id"]),
                evidence_kind=kind,
                status=status,
                design_id=design_id,
                design_revision=design_revision,
                pdk_id=manifest.pdk_id,
                pdk_revision=manifest.revision,
                pdk_manifest_digest=pdk_digest,
                source=source,
                artifact_name=artifact["artifact_id"],
                artifact_location="project-artifact://{}".format(artifact["artifact_id"]),
                artifact_sha256=artifact_sha or artifact["content_digest"],
                provenance={
                    "artifact_id": artifact["artifact_id"],
                    "artifact_content_digest": artifact["content_digest"],
                    "scope": scope,
                    **(provenance or {}),
                },
            ))

        add_evidence(
            "pdk_manifest", "passed", pdk_artifact, "quenting.pdk.import",
            "schema_and_layer_metadata_only",
            provenance={
                "source_provenance": pdk_data["document"]["source_provenance"],
                "source_authenticity": "not_authenticated",
            },
        )
        layout_validation = layout_data.get("validation_report", {})
        add_evidence(
            "geometry", "passed" if layout_validation.get("passed") else "failed",
            layout_artifact, "quenting.structural_geometry_validator",
            "primitive_integrity_only_not_process_spacing_or_connectivity",
        )
        export_validation = export_data.get("validation_report", {})
        add_evidence(
            "layout_export", "passed" if export_validation.get("passed") else "failed",
            export_artifact, "quenting.gdsii_writer_and_in_process_readback",
            "gdsii_record_structure_and_declared_layer_mapping_only",
        )

        drc_records = [
            item for item in self._list_latest(project_id, "drc_run")
            if item.get("parent_artifact_id") == export_artifact_id
        ]
        for drc in drc_records:
            drc_artifact = self.result_store.get_artifact(drc["artifact_id"])
            drc_data = drc_artifact["data"]
            provider = drc_data["document"].get("provider_metadata", {})
            deck_digest = provider.get("drc_deck_sha256")
            if deck_digest:
                deck_status = "not_run" if provider.get("pdk_digest") == pdk_digest else "failed"
                evidence.append(PhysicalDesignEvidence(
                    evidence_id="design_rule_deck:{}".format(drc["artifact_id"]),
                    evidence_kind="design_rule_deck",
                    status=deck_status,
                    design_id=design_id,
                    design_revision=design_revision,
                    pdk_id=manifest.pdk_id,
                    pdk_revision=manifest.revision,
                    pdk_manifest_digest=pdk_digest,
                    source="host_configured_klayout_drc",
                    artifact_name="configured-rule-deck",
                    artifact_location="host-configured://{}".format(provider.get("deck", "deck")),
                    artifact_sha256=deck_digest,
                    provenance={
                        "pdk_digest_allowlist_match": provider.get("pdk_digest") == pdk_digest,
                        "drc_execution_status": drc_data["document"]["status"],
                        "deck_authenticity": "host_configured_not_independently_authenticated",
                    },
                ))
            execution_status = drc_data["document"]["status"]
            drc_gate_status = "failed" if execution_status == "failed" else "not_run"
            add_evidence(
                "drc", drc_gate_status, drc_artifact, "host_configured_klayout_drc",
                "execution_record_only_report_requires_engineering_interpretation",
                provenance={
                    "execution_status": execution_status,
                    "report_reviewed": False,
                    "zero_violations_established": False,
                },
            )

        request = PhysicalDesignReleaseRequest(
            release_id=release_id,
            design_id=design_id,
            design_revision=design_revision,
            pdk_id=manifest.pdk_id,
            pdk_revision=manifest.revision,
            pdk_manifest_digest=pdk_digest,
            metadata={
                "package_type": "pre_foundry_engineering_handoff",
                "source_specification_artifact_id": specification_artifact_id,
                "source_gdsii_artifact_id": export_artifact_id,
            },
        )
        gate_bundle = PhysicalDesignReleaseGate().build_bundle(request, tuple(evidence))
        gate_report = gate_bundle.report.as_dict()

        blockers = [
            "No technology-authenticated PDK source or process-owner approval is recorded.",
            "Structural geometry validation is not process-aware spacing, overlap, DRC or LVS.",
            "GDSII in-process read-back is structural; independent KLayout read-back is not DRC/LVS.",
            "No LVS result is available.",
            "No coupled-chip, geometry-derived EM, thermal or measured-device solver evidence is available.",
            "No independent engineering review or foundry sign-off is recorded.",
            "No fabrication, lab/QPU or measured characterization evidence is included.",
        ]
        blockers.extend(
            "Required evidence missing: {}".format(kind)
            for kind in gate_report["missing_evidence_kinds"]
        )
        blockers.extend(
            "Failed evidence: {}".format(item)
            for item in gate_report["failed_evidence_ids"]
        )

        file_manifest = [
            {
                "path": name,
                "size_bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            }
            for name, content in sorted(files.items())
        ]
        artifact_manifest = [
            {
                "artifact_id": item["artifact_id"],
                "artifact_type": item["artifact_type"],
                "content_digest": item["content_digest"],
                "parent_artifact_id": item["data"].get("parent_artifact_id"),
            }
            for item in sorted(source_artifacts, key=lambda value: value["artifact_id"])
        ]
        manifest_document = {
            "schema_version": 1,
            "package_type": "quenting_pre_foundry_engineering_handoff",
            "release_id": release_id,
            "design": {
                "design_id": design_id,
                "name": specification.get("name", ""),
                "revision": design_revision,
                "specification_digest": specification_artifact["content_digest"],
            },
            "process": {
                "pdk_id": manifest.pdk_id,
                "pdk_revision": manifest.revision,
                "pdk_manifest_digest": pdk_digest,
                "source_authenticity": "caller_declared_not_authenticated",
            },
            "source_artifacts": artifact_manifest,
            "files": file_manifest,
            "release_gate": gate_report,
            "release_gate_bundle_digest": gate_bundle.digest(),
            "release_decision": "blocked" if not gate_report["passed"] else "evidence_complete_external_review_required",
            "blockers": blockers,
            "scope": "reproducible_pre_foundry_software_handoff_not_foundry_release_or_fabrication_authorization",
        }
        files["manifest.json"] = json.dumps(
            manifest_document, sort_keys=True, indent=2,
            ensure_ascii=False, allow_nan=False,
        ).encode("utf-8")

        archive = io.BytesIO()
        with zipfile.ZipFile(archive, mode="w", compression=zipfile.ZIP_STORED) as bundle:
            for name, content in sorted(files.items()):
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_STORED
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                bundle.writestr(info, content)
        package_bytes = archive.getvalue()
        if len(package_bytes) > 1_300_000:
            raise ValueError(
                "pre-foundry archive exceeds the current project result-store size limit; "
                "export large artifacts separately until external artifact storage is connected"
            )
        package_digest = hashlib.sha256(package_bytes).hexdigest()
        package_record_id = "{}-pre-foundry-{}".format(
            release_id, package_digest[:12]
        )
        for existing in self._list_latest(project_id, "pre_foundry_package"):
            if existing["record_id"] == package_record_id:
                existing.pop("package_zip_base64", None)
                return existing
        created = self._persist(
            project_id,
            "pre_foundry_package",
            package_record_id,
            specification_data["revision"],
            manifest_document,
            parent_artifact_id=export_artifact_id,
            extra_data={
                "package_zip_base64": base64.b64encode(package_bytes).decode("ascii"),
                "package_sha256": package_digest,
                "package_bytes": len(package_bytes),
                "release_gate_report": gate_report,
                "release_gate_bundle_digest": gate_bundle.digest(),
                "release_decision": manifest_document["release_decision"],
                "blockers": blockers,
            },
        )
        created.pop("package_zip_base64", None)
        return created

    def list_drc_runs(self, project_id):
        records = self._list_latest(project_id, "drc_run")
        for item in records:
            item["report_artifacts"] = [
                {key: report[key] for key in ("artifact_id", "media_type", "sha256", "size_bytes")}
                for report in item.get("report_artifacts", [])
            ]
        return {"project_id": project_id, "drc_runs": records}

    def get_drc_run(self, project_id, artifact_id):
        self._load(project_id, artifact_id, "drc_run")
        return self._view(self.result_store.get_artifact(artifact_id))

    def run_project_klayout_drc(self, project_id, export_artifact_id):
        """Run only a host-configured DRC deck bound to an exact PDK digest."""
        executable = os.environ.get("QUENTING_KLAYOUT_EXECUTABLE")
        deck_path = os.environ.get("QUENTING_DRC_DECK_PATH")
        output_root = os.environ.get("QUENTING_DRC_OUTPUT_ROOT")
        approved_pdk_digest = os.environ.get("QUENTING_DRC_PDK_DIGEST")
        if not all((executable, deck_path, output_root, approved_pdk_digest)):
            return {
                "status": "not_configured",
                "message": (
                    "Host DRC requires QUENTING_KLAYOUT_EXECUTABLE, "
                    "QUENTING_DRC_DECK_PATH, QUENTING_DRC_OUTPUT_ROOT and "
                    "QUENTING_DRC_PDK_DIGEST."
                ),
            }

        export_artifact, data = self._load(
            project_id, export_artifact_id, "gdsii_export"
        )
        layout_artifact_id = data["parent_artifact_id"]
        layout_record = self.result_store.get_artifact(layout_artifact_id)
        if layout_record["project_id"] != project_id:
            raise ValueError("GDSII export layout belongs to another project")
        pdk_artifact_id = data["pdk_manifest_artifact_id"]
        pdk_record = self.result_store.get_artifact(pdk_artifact_id)
        if pdk_record["project_id"] != project_id:
            raise ValueError("GDSII export PDK manifest belongs to another project")

        manifest = PDKManifest.from_dict(pdk_record["data"]["document"])
        if manifest.digest() != data["pdk_manifest_digest"]:
            raise ValueError("stored PDK manifest digest does not match GDSII lineage")
        if manifest.digest() != approved_pdk_digest:
            return {
                "status": "blocked",
                "message": "Configured DRC deck is not approved for this exact PDK manifest digest.",
                "pdk_manifest_digest": manifest.digest(),
            }

        layout_data = layout_record["data"]
        layout_document = layout_data["document"]
        layout = PhysicalLayoutArtifact(
            design_id=layout_document["design_id"],
            revision=layout_document["revision"],
            specification_digest=layout_document["specification_digest"],
            geometry_count=layout_document["geometry_count"],
            canonical_json=layout_data["canonical_json"],
            svg=layout_data["svg"],
            digest=layout_data["layout_digest"],
            warnings=tuple(layout_document.get("warnings", ())),
        )
        export_document = data["document"]
        export = ChipGDSIIExport(
            content=base64.b64decode(data["gdsii_base64"], validate=True),
            byte_digest=export_document["byte_digest"],
            layout_digest=export_document["layout_digest"],
            specification_digest=export_document["specification_digest"],
            pdk_id=export_document["pdk_id"],
            pdk_revision=export_document["pdk_revision"],
            pdk_digest=export_document["pdk_digest"],
            layer_bindings=tuple(
                PhysicalLayerBinding(**item)
                for item in export_document["layer_bindings"]
            ),
            cell_name=export_document["cell_name"],
        )

        from .klayout_drc import run_klayout_drc
        result = run_klayout_drc(
            export, layout, manifest, deck_path, executable, output_root,
        )
        provider_metadata = dict(result.provider_metadata)
        report_artifacts = provider_metadata.pop("report_artifacts", [])
        document = {
            "schema_version": 1,
            "status": result.status,
            "summary": result.summary,
            "error_code": result.error_code,
            "request_digest": result.request_digest,
            "adapter_id": result.adapter_id,
            "adapter_version": result.adapter_version,
            "tool_name": result.tool_name,
            "tool_version": result.tool_version,
            "provider_metadata": provider_metadata,
            "report_artifacts": [
                {key: item[key] for key in ("artifact_id", "media_type", "sha256", "size_bytes")}
                for item in report_artifacts
            ],
            "source_gdsii_artifact_id": export_artifact_id,
            "source_layout_artifact_id": layout_artifact_id,
            "source_pdk_manifest_artifact_id": pdk_artifact_id,
        }
        digest = hashlib.sha256(json.dumps(
            document, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")).hexdigest()
        record_id = "{}-drc-{}".format(data["record_id"], digest[:12])
        for existing in self._list_latest(project_id, "drc_run"):
            if existing["record_id"] == record_id:
                return existing
        saved = self._persist(
            project_id,
            "drc_run",
            record_id,
            data["revision"],
            document,
            parent_artifact_id=export_artifact_id,
            extra_data={
                "drc_status": result.status,
                "drc_deck_sha256": provider_metadata.get("drc_deck_sha256"),
                "report_artifacts": report_artifacts,
                "provider_metadata": provider_metadata,
                "error_code": result.error_code,
            },
        )
        return saved

    def list_klayout_readbacks(self, project_id):
        return {
            "project_id": project_id,
            "klayout_readbacks": self._list_latest(project_id, "klayout_readback"),
        }

    def inspect_gdsii_export_with_klayout(self, project_id, export_artifact_id):
        from .klayout_validation import inspect_gdsii_with_klayout

        artifact, data = self._load(
            project_id, export_artifact_id, "gdsii_export"
        )
        layout_artifact_id = data["parent_artifact_id"]
        layout_artifact = self.result_store.get_artifact(layout_artifact_id)
        if layout_artifact["project_id"] != project_id:
            raise ValueError("GDSII export parent layout belongs to another project")
        pdk_artifact = self.result_store.get_artifact(data["pdk_manifest_artifact_id"])
        if pdk_artifact["project_id"] != project_id:
            raise ValueError("GDSII export PDK manifest belongs to another project")
        layout_data = layout_artifact["data"]
        layout_document = layout_data["document"]
        layout = PhysicalLayoutArtifact(
            design_id=layout_document["design_id"],
            revision=layout_document["revision"],
            specification_digest=layout_document["specification_digest"],
            geometry_count=layout_document["geometry_count"],
            canonical_json=layout_data["canonical_json"],
            svg=layout_data["svg"],
            digest=layout_data["layout_digest"],
            warnings=tuple(layout_document.get("warnings", ())),
        )
        export_document = data["document"]
        export = ChipGDSIIExport(
            content=base64.b64decode(data["gdsii_base64"], validate=True),
            byte_digest=export_document["byte_digest"],
            layout_digest=export_document["layout_digest"],
            specification_digest=export_document["specification_digest"],
            pdk_id=export_document["pdk_id"],
            pdk_revision=export_document["pdk_revision"],
            pdk_digest=export_document["pdk_digest"],
            layer_bindings=tuple(
                PhysicalLayerBinding(**item)
                for item in export_document["layer_bindings"]
            ),
            cell_name=export_document["cell_name"],
        )
        try:
            report = inspect_gdsii_with_klayout(export, layout)
        except FileNotFoundError as exc:
            return {"status": "not_available", "message": str(exc)}
        except (RuntimeError, ValueError) as exc:
            report_document = {"status": "failed", "message": str(exc)}
            status = "failed"
        else:
            report_document = report.as_dict()
            status = "passed"

        report_digest = hashlib.sha256(json.dumps(
            report_document, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")).hexdigest()[:10]
        record_id = "{}-klayout-{}".format(data["record_id"], report_digest)
        for existing in self._list_latest(project_id, "klayout_readback"):
            if existing["record_id"] == record_id:
                return {"status": status, "report": report_document, "artifact": existing}
        saved = self._persist(
            project_id,
            "klayout_readback",
            record_id,
            data["revision"],
            report_document,
            parent_artifact_id=export_artifact_id,
            extra_data={"readback_status": status},
        )
        return {"status": status, "report": report_document, "artifact": saved}

    def list_physical_layouts(self, project_id):
        return {
            "project_id": project_id,
            "physical_layouts": self._list_latest(project_id, "physical_layout"),
        }

    def generate_physical_layout(self, project_id, specification_artifact_id):
        parent, data = self._load(
            project_id, specification_artifact_id, "chip_specification"
        )
        for existing in self._list_latest(project_id, "physical_layout"):
            if existing.get("parent_artifact_id") == specification_artifact_id:
                return existing
        specification = ChipSpecification.from_dict(data["document"])
        report = validate_physical_geometry(specification)
        if not report.passed:
            raise ValueError("structural geometry validation failed; layout was not generated")
        layout = compile_physical_layout(specification)
        return self._persist(
            project_id,
            "physical_layout",
            specification.design_id,
            data["revision"],
            layout.as_dict(),
            parent_artifact_id=specification_artifact_id,
            extra_data={
                "layout_digest": layout.digest,
                "canonical_json": layout.canonical_json,
                "svg": layout.svg,
                "validation_report": report.as_dict(),
                "source_specification_digest": specification.digest(),
            },
        )

    def list_chip_specifications(self, project_id):
        return {
            "project_id": project_id,
            "chip_specifications": self._list_latest(project_id, "chip_specification"),
        }

    def generate_chip_specification(self, project_id, proposal_artifact_id,
                                    parameter_source):
        parent, data = self._load(
            project_id, proposal_artifact_id, "design_proposal"
        )
        proposal = EngineeringProposal.from_dict(data["document"])
        if not proposal.ready_for_specification:
            raise ValueError("proposal must be approved before chip specification generation")
        approved = proposal.to_approved_specification()
        for existing in self._list_latest(project_id, "chip_specification"):
            if (
                existing.get("parent_artifact_id") == proposal_artifact_id
                and existing.get("parameter_source") == parameter_source
            ):
                return existing
        specification = build_chip_specification_from_approved_requirements(
            approved, parameter_source=parameter_source
        )
        return self._persist(
            project_id,
            "chip_specification",
            specification.design_id,
            proposal.revision,
            specification.as_dict(),
            parent_artifact_id=proposal_artifact_id,
            extra_data={
                "specification_digest": specification.digest(),
                "parameter_source": parameter_source,
            },
        )

    def decide_requirement(self, project_id, artifact_id, requirement_id,
                           decision, actor="user", rationale=""):
        parent, data = self._load(project_id, artifact_id, "design_proposal")
        proposal = EngineeringProposal.from_dict(data["document"])
        if decision == "accepted":
            proposal.accept(requirement_id, actor=actor, rationale=rationale)
        elif decision == "rejected":
            proposal.reject(requirement_id, actor=actor, rationale=rationale)
        else:
            raise ValueError("decision must be accepted or rejected")
        approved = (
            proposal.to_approved_specification()
            if proposal.ready_for_specification else None
        )
        return self._persist(
            project_id, "design_proposal", proposal.proposal_id,
            proposal.revision, proposal.as_dict(),
            parent_artifact_id=artifact_id,
            approved_specification=approved,
        )


__all__ = ["QuentingIntakeStore", "available_reference_design_profiles"]
