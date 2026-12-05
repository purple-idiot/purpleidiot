"""Persistent visual candidate proposals for the local Character Studio host.

Visual proposals are Studio workflow state. Image bytes remain in a private
staging directory until explicitly approved into Creative asset storage.
"""
import json
import os
import tempfile
import threading
from functools import wraps
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from ..ai import GeneratedImage, ImageGenerationReference
from ..creative import GeneratedImageAssetService
from ..creative.generated_images import validate_generated_image
from ..creative.character_studio import CharacterProposalError
from ..creative.models import CreativeProject


_SCHEMA_VERSION = 1
_MAX_BRIEF_LENGTH = 16000
_MAX_CANDIDATES = 4
_TERMINAL_PROPOSAL_STATES = ("accepted", "rejected", "failed", "stale", "expired")
_CANDIDATE_STATES = ("staged", "approved", "rejected", "expired", "failed")


class VisualProposalError(ValueError):
    """Raised when a visual proposal cannot be created or changed."""


def _now():
    return datetime.now(timezone.utc).isoformat()


def _synchronized(method):
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapped


def _safe_id(value, label):
    if not isinstance(value, str) or not value.strip() or len(value) > 128:
        raise VisualProposalError("{} must be a non-empty identifier".format(label))
    return value


@dataclass
class VisualCandidate:
    candidate_id: str
    ordinal: int
    status: str
    mime_type: str
    width: int
    height: int
    byte_size: int
    checksum_sha256: str
    staging_name: str
    asset_id: str = None
    association_id: str = None
    error: str = None


@dataclass
class VisualProposal:
    proposal_id: str
    project_id: str
    character_id: str
    base_revision: int
    correlation_id: str
    provider: str
    model: str
    brief: str
    created_at: str
    updated_at: str
    status: str = "pending"
    source_candidate_id: str = None
    settings: dict = field(default_factory=dict)
    candidates: list = field(default_factory=list)
    error: str = None


class CharacterVisualProposalStudio:
    """Generate, stage, review, and approve character visual candidates.

    The caller supplies an explicitly configured AI image service. The
    canonical Character profile is never modified by this class.
    """

    def __init__(
        self, project, profile_studio, ai_images, creative_service, storage,
        *, state_path, staging_dir, max_candidate_bytes=20 * 1024 * 1024,
        retention_seconds=7 * 24 * 60 * 60, save_project=None,
    ):
        if not isinstance(project, CreativeProject):
            raise TypeError("project must be a CreativeProject instance")
        if not callable(getattr(profile_studio, "revision", None)):
            raise TypeError("profile_studio must expose revision(character_id)")
        if not callable(getattr(ai_images, "generate", None)):
            raise TypeError("ai_images must expose generate(prompt, ...)")
        if not isinstance(max_candidate_bytes, int) or isinstance(max_candidate_bytes, bool) or max_candidate_bytes < 1:
            raise ValueError("max_candidate_bytes must be a positive integer")
        self.project = project
        self.profile_studio = profile_studio
        self.ai_images = ai_images
        self.asset_service = GeneratedImageAssetService(
            creative_service, storage, max_bytes=max_candidate_bytes
        )
        self.state_path = Path(state_path).expanduser()
        self.staging_dir = Path(staging_dir).expanduser()
        if isinstance(retention_seconds, bool) or not isinstance(retention_seconds, int) or retention_seconds < 1:
            raise ValueError("retention_seconds must be a positive integer")
        self.max_candidate_bytes = max_candidate_bytes
        self.retention_seconds = retention_seconds
        self.save_project = save_project
        self._proposals = {}
        self._lock = threading.RLock()
        self.staging_dir.mkdir(parents=True, exist_ok=True)
        if self.state_path.is_file():
            self._load()

    def _persist(self):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": _SCHEMA_VERSION,
            "project_id": self.project.project_id,
            "proposals": {
                key: asdict(value) for key, value in self._proposals.items()
            },
        }
        handle = tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n",
            dir=str(self.state_path.parent),
            prefix="." + self.state_path.name + ".", suffix=".tmp", delete=False,
        )
        temporary = Path(handle.name)
        try:
            with handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(temporary), str(self.state_path))
        except Exception:
            try:
                temporary.unlink()
            except OSError:
                pass
            raise

    def _load(self):
        try:
            payload = json.loads(self.state_path.read_text(encoding="utf-8"))
            if (
                not isinstance(payload, dict)
                or payload.get("schema_version") != _SCHEMA_VERSION
                or payload.get("project_id") != self.project.project_id
                or not isinstance(payload.get("proposals"), dict)
            ):
                raise ValueError("state header is invalid")
            loaded = {}
            characters = {item.character_id for item in self.project.characters}
            for proposal_id, raw in payload["proposals"].items():
                if not isinstance(raw, dict):
                    raise ValueError("proposal must be an object")
                raw = dict(raw)
                raw["candidates"] = [
                    VisualCandidate(**candidate) for candidate in raw.get("candidates", [])
                ]
                proposal = VisualProposal(**raw)
                if (
                    proposal.proposal_id != proposal_id
                    or proposal.project_id != self.project.project_id
                    or proposal.character_id not in characters
                    or isinstance(proposal.base_revision, bool)
                    or not isinstance(proposal.base_revision, int)
                    or proposal.base_revision < 1
                    or proposal.status not in (
                        "pending", "generating", "ready", "partially_decided",
                        "accepted", "rejected", "failed", "stale", "expired",
                    )
                ):
                    raise ValueError("proposal metadata is invalid")
                if not isinstance(proposal.settings, dict):
                    raise ValueError("proposal settings must be an object")
                for candidate in proposal.candidates:
                    if (
                        candidate.status not in _CANDIDATE_STATES
                        or Path(candidate.staging_name).name != candidate.staging_name
                        or candidate.staging_name != candidate.candidate_id + ".image"
                        or isinstance(candidate.ordinal, bool)
                        or not isinstance(candidate.ordinal, int)
                        or candidate.ordinal < 0
                        or candidate.byte_size < 1
                    ):
                        raise ValueError("candidate metadata is invalid")
                loaded[proposal_id] = proposal
        except (OSError, TypeError, KeyError, ValueError) as exc:
            raise VisualProposalError("visual proposal state is invalid") from exc
        self._proposals = loaded

    def _proposal(self, proposal_id):
        try:
            return self._proposals[_safe_id(proposal_id, "proposal_id")]
        except KeyError as exc:
            raise VisualProposalError("visual proposal was not found") from exc

    def _character_exists(self, character_id):
        character_id = _safe_id(character_id, "character_id")
        if not any(item.character_id == character_id for item in self.project.characters):
            raise VisualProposalError("character was not found in this project")
        return character_id

    def _profile_matches_revision(self, character_id, revision):
        if self.profile_studio.revision(character_id) != revision:
            return False
        versions = self.profile_studio.list_versions(character_id)
        return bool(versions) and self.profile_studio.profile_snapshot(character_id) == versions[-1].profile

    @_synchronized
    def create(self, character_id, brief, *, count=1, negative_prompt=None, model=None,
               width=None, height=None, source_candidate_id=None):
        character_id = self._character_exists(character_id)
        if not isinstance(brief, str) or not brief.strip() or len(brief) > _MAX_BRIEF_LENGTH:
            raise VisualProposalError("brief must be non-empty and within the configured length limit")
        if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= _MAX_CANDIDATES:
            raise VisualProposalError("count must be between 1 and {}".format(_MAX_CANDIDATES))
        if source_candidate_id is not None:
            source = self._find_candidate(source_candidate_id)
            if source.status not in ("staged", "approved"):
                raise VisualProposalError("variation source candidate is not available")
            source_proposal = next(
                item for item in self._proposals.values()
                if any(candidate.candidate_id == source_candidate_id for candidate in item.candidates)
            )
            if source_proposal.character_id != character_id:
                raise VisualProposalError("variation source must belong to the same character")
            if source.status == "staged":
                if source_proposal.status in _TERMINAL_PROPOSAL_STATES:
                    raise VisualProposalError("staged variation source belongs to a closed proposal")
                if not self._profile_matches_revision(
                    source_proposal.character_id, source_proposal.base_revision
                ):
                    source_proposal.status = "stale"
                    source_proposal.updated_at = _now()
                    self._persist()
                    raise CharacterProposalError(
                        "staged variation source is stale; create a new visual proposal"
                    )
            reference_bytes = self._candidate_bytes(source)
            if len(reference_bytes) > self.max_candidate_bytes:
                raise VisualProposalError("variation source exceeds the configured byte limit")
            reference_image = GeneratedImage(
                content=reference_bytes, mime_type=source.mime_type,
                width=source.width, height=source.height,
            )
            validate_generated_image(reference_image, max_bytes=self.max_candidate_bytes)
            reference_images = (ImageGenerationReference(
                content=reference_bytes, mime_type=source.mime_type,
            ),)
        else:
            reference_images = ()
        base_revision = self.profile_studio.revision(character_id)
        if not self._profile_matches_revision(character_id, base_revision):
            raise CharacterProposalError(
                "canonical character profile changed outside Character Studio; reload before creating a visual proposal"
            )
        proposal = VisualProposal(
            proposal_id=str(uuid4()),
            project_id=self.project.project_id,
            character_id=character_id,
            base_revision=base_revision,
            correlation_id=str(uuid4()),
            provider="pending",
            model=model or "unspecified",
            brief=brief.strip(),
            created_at=_now(),
            updated_at=_now(),
            source_candidate_id=source_candidate_id,
            settings={
                "count": count,
                "negative_prompt": negative_prompt,
                "model": model,
                "width": width,
                "height": height,
            },
        )
        self._proposals[proposal.proposal_id] = proposal
        try:
            self._persist()
            proposal.status = "generating"
            proposal.updated_at = _now()
            self._persist()
            response = self.ai_images.generate(
                brief.strip(), negative_prompt=negative_prompt, model=model,
                count=count, width=width, height=height,
                reference_images=reference_images,
                metadata={
                    "project_id": self.project.project_id,
                    "character_id": character_id,
                    "proposal_id": proposal.proposal_id,
                    "correlation_id": proposal.correlation_id,
                    "base_revision": proposal.base_revision,
                },
            )
            proposal.provider = response.provider
            proposal.model = response.model or model or "unspecified"
            for ordinal, generated in enumerate(response.images):
                if len(generated.content) > self.max_candidate_bytes:
                    raise VisualProposalError("generated candidate exceeds the configured byte limit")
                dimensions = validate_generated_image(
                    generated, max_bytes=self.max_candidate_bytes
                )
                candidate_id = str(uuid4())
                staging_name = candidate_id + ".image"
                destination = self.staging_dir / staging_name
                self._write_bytes(destination, generated.content)
                import hashlib
                proposal.candidates.append(VisualCandidate(
                    candidate_id=candidate_id, ordinal=ordinal, status="staged",
                    mime_type=generated.mime_type, width=dimensions[0], height=dimensions[1],
                    byte_size=len(generated.content),
                    checksum_sha256=hashlib.sha256(generated.content).hexdigest(),
                    staging_name=staging_name,
                ))
            proposal.status = "ready" if proposal.candidates else "failed"
            proposal.updated_at = _now()
            self._persist()
            return proposal
        except Exception as exc:
            for candidate in proposal.candidates:
                try:
                    (self.staging_dir / candidate.staging_name).unlink()
                except OSError:
                    pass
                candidate.status = "failed"
                candidate.error = type(exc).__name__
            proposal.status = "failed"
            proposal.error = type(exc).__name__
            proposal.updated_at = _now()
            self._persist()
            raise

    @staticmethod
    def _write_bytes(path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        handle = tempfile.NamedTemporaryFile(
            mode="wb", dir=str(path.parent), prefix="." + path.name + ".",
            suffix=".tmp", delete=False,
        )
        temporary = Path(handle.name)
        try:
            with handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(temporary), str(path))
        except Exception:
            try:
                temporary.unlink()
            except OSError:
                pass
            raise

    def _candidate_bytes(self, candidate):
        import hashlib
        if candidate.status == "staged":
            path = self.staging_dir / candidate.staging_name
            if not path.is_file():
                raise VisualProposalError("variation source candidate has expired or is unavailable")
            with path.open("rb") as stream:
                content = stream.read(self.max_candidate_bytes + 1)
        elif candidate.status == "approved" and candidate.asset_id:
            with self.asset_service.creative_service.open_asset(
                self.project, self.asset_service.storage, candidate.asset_id
            ) as stream:
                content = stream.read(self.max_candidate_bytes + 1)
        else:
            raise VisualProposalError("variation source candidate is not available")
        if len(content) > self.max_candidate_bytes:
            raise VisualProposalError("variation source exceeds the configured byte limit")
        if len(content) != candidate.byte_size or hashlib.sha256(content).hexdigest() != candidate.checksum_sha256:
            raise VisualProposalError("variation source candidate failed integrity verification")
        return content

    @_synchronized
    def preview_bytes(self, candidate_id):
        candidate = self._find_candidate(candidate_id)
        if candidate.status not in ("staged", "approved"):
            raise VisualProposalError("candidate preview is no longer available")
        return self._candidate_bytes(candidate)

    def _find_candidate(self, candidate_id):
        candidate_id = _safe_id(candidate_id, "candidate_id")
        for proposal in self._proposals.values():
            for candidate in proposal.candidates:
                if candidate.candidate_id == candidate_id:
                    return candidate
        raise VisualProposalError("visual candidate was not found")

    @_synchronized
    def preview_path(self, candidate_id):
        candidate = self._find_candidate(candidate_id)
        if candidate.status != "staged":
            raise VisualProposalError("only staged candidates can be previewed")
        path = self.staging_dir / candidate.staging_name
        if not path.is_file():
            raise VisualProposalError("candidate preview has expired or is unavailable")
        return path

    @_synchronized
    def approve(self, proposal_id, candidate_id):
        proposal = self._proposal(proposal_id)
        candidate = next(
            (item for item in proposal.candidates if item.candidate_id == candidate_id), None
        )
        if candidate is None:
            raise VisualProposalError("candidate does not belong to this proposal")
        if candidate.status != "staged":
            raise VisualProposalError("only staged candidates can be approved")
        if proposal.status in _TERMINAL_PROPOSAL_STATES:
            raise VisualProposalError("proposal is no longer reviewable")
        if not self._profile_matches_revision(proposal.character_id, proposal.base_revision):
            proposal.status = "stale"
            proposal.updated_at = _now()
            self._persist()
            raise CharacterProposalError(
                "visual proposal is stale; create a new proposal against the latest profile"
            )
        path = self.preview_path(candidate_id)
        from ..ai import GeneratedImage
        content = self._candidate_bytes(candidate)
        import hashlib
        if len(content) != candidate.byte_size or hashlib.sha256(content).hexdigest() != candidate.checksum_sha256:
            raise VisualProposalError("staged candidate failed integrity verification")
        generated = GeneratedImage(
            content=content, mime_type=candidate.mime_type,
            width=candidate.width, height=candidate.height,
        )
        asset, association = self.asset_service.register_character_image(
            self.project, proposal.character_id, generated,
            display_name="Character visual reference",
            description="Approved Character Studio visual candidate",
            purpose="character_reference",
        )
        old_status = candidate.status
        old_proposal_status = proposal.status
        old_updated_at = proposal.updated_at
        candidate.status = "approved"
        candidate.asset_id = asset.asset_id
        candidate.association_id = association.association_id
        proposal.status = (
            "accepted" if all(item.status in ("approved", "rejected") for item in proposal.candidates)
            else "partially_decided"
        )
        proposal.updated_at = _now()
        try:
            if self.save_project is not None:
                self.save_project()
            self._persist()
        except Exception:
            self.project.remove_asset_association(association.association_id)
            self.asset_service.creative_service.delete_asset(
                self.project, self.asset_service.storage, asset.asset_id
            )
            candidate.status = old_status
            candidate.asset_id = None
            candidate.association_id = None
            proposal.status = old_proposal_status
            proposal.updated_at = old_updated_at
            if self.save_project is not None:
                self.save_project()
            raise
        try:
            path.unlink()
        except OSError:
            pass
        return asset, association

    @_synchronized
    def reject(self, proposal_id, candidate_id=None):
        proposal = self._proposal(proposal_id)
        if proposal.status in _TERMINAL_PROPOSAL_STATES:
            raise VisualProposalError("proposal is no longer reviewable")
        targets = (
            [item for item in proposal.candidates if item.status == "staged"]
            if candidate_id is None else
            [item for item in proposal.candidates if item.candidate_id == candidate_id]
        )
        if not targets:
            raise VisualProposalError("no reviewable candidate was found")
        if any(candidate.status != "staged" for candidate in targets):
            raise VisualProposalError("only staged candidates can be rejected")
        previous_statuses = [candidate.status for candidate in targets]
        previous_proposal_status = proposal.status
        previous_updated_at = proposal.updated_at
        for candidate in targets:
            candidate.status = "rejected"
        all_decided = all(item.status in ("approved", "rejected") for item in proposal.candidates)
        proposal.status = (
            ("accepted" if any(item.status == "approved" for item in proposal.candidates) else "rejected")
            if all_decided else "partially_decided"
        )
        proposal.updated_at = _now()
        try:
            self._persist()
        except Exception:
            for candidate, previous in zip(targets, previous_statuses):
                candidate.status = previous
            proposal.status = previous_proposal_status
            proposal.updated_at = previous_updated_at
            raise
        for candidate in targets:
            try:
                (self.staging_dir / candidate.staging_name).unlink()
            except FileNotFoundError:
                pass
            except OSError as exc:
                raise VisualProposalError(
                    "candidate was rejected, but its staged bytes could not be removed"
                ) from exc
        return proposal

    @_synchronized
    def get(self, proposal_id):
        return self._proposal(proposal_id)

    @_synchronized
    def list(self, character_id=None):
        if character_id is not None:
            self._character_exists(character_id)
        changed = False
        for proposal in self._proposals.values():
            if (
                proposal.status not in _TERMINAL_PROPOSAL_STATES
                and not self._profile_matches_revision(
                    proposal.character_id, proposal.base_revision
                )
            ):
                proposal.status = "stale"
                proposal.updated_at = _now()
                changed = True
        if changed:
            self._persist()
        return tuple(
            item for item in self._proposals.values()
            if character_id is None or item.character_id == character_id
        )

    @_synchronized
    def cleanup_expired(self, *, now=None):
        """Expire undecided candidates older than the configured retention period.

        Hosts may call this on startup, during maintenance, or from their own
        scheduler. No background thread is created by the Studio service.
        """
        current = datetime.now(timezone.utc) if now is None else now
        if not isinstance(current, datetime) or current.tzinfo is None:
            raise ValueError("now must be a timezone-aware datetime")
        cutoff = current.timestamp() - self.retention_seconds
        older_than = datetime.fromtimestamp(cutoff, timezone.utc).isoformat()
        return self.cleanup(older_than=older_than)

    @_synchronized
    def cleanup(self, *, older_than):
        """Remove undecided staged bytes older than an ISO-8601 UTC cutoff."""
        if not isinstance(older_than, str):
            raise TypeError("older_than must be an ISO-8601 timestamp string")
        cutoff = datetime.fromisoformat(older_than)
        if cutoff.tzinfo is None:
            raise ValueError("older_than must include a timezone")
        removed = []
        changed = []
        retry_deletions = []
        for proposal in self._proposals.values():
            created = datetime.fromisoformat(proposal.created_at)
            for candidate in proposal.candidates:
                staged_path = self.staging_dir / candidate.staging_name
                if candidate.status in ("expired", "rejected", "failed", "approved"):
                    if staged_path.exists():
                        retry_deletions.append((candidate.candidate_id, staged_path))
                    continue
                if candidate.status != "staged" or created >= cutoff:
                    continue
                changed.append((proposal, candidate, proposal.status, proposal.updated_at))
                candidate.status = "expired"
                removed.append(candidate.candidate_id)
            if any(item.status == "expired" for item in proposal.candidates) and proposal.status not in ("stale", "failed"):
                if any(item.status == "staged" for item in proposal.candidates):
                    proposal.status = "partially_decided"
                elif any(item.status == "approved" for item in proposal.candidates):
                    proposal.status = "accepted"
                elif all(item.status == "expired" for item in proposal.candidates):
                    proposal.status = "expired"
                elif all(item.status in ("rejected", "expired") for item in proposal.candidates):
                    proposal.status = "rejected"
                else:
                    proposal.status = "expired"
                proposal.updated_at = _now()
        if removed:
            try:
                self._persist()
            except Exception:
                for proposal, candidate, old_status, old_updated in changed:
                    candidate.status = "staged"
                    proposal.status = old_status
                    proposal.updated_at = old_updated
                raise
            for _, candidate, _, _ in changed:
                retry_deletions.append((
                    candidate.candidate_id, self.staging_dir / candidate.staging_name
                ))
        for candidate_id, path in retry_deletions:
            try:
                path.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                # Keep expired metadata so a later cleanup invocation can retry.
                raise VisualProposalError(
                    "could not remove expired staged bytes for candidate {}".format(candidate_id)
                )
        return tuple(removed)
