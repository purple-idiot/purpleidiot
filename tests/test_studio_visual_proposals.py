"""Tests for the persistent Character Studio visual proposal workflow."""
import io
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from idiot.ai import GeneratedImage, ImageGenerationResponse
from idiot.creative import (
    CharacterProfileStudio,
    CreativeService,
    LocalFileSystemAssetStore,
    AssetTargetType,
)
from idiot.creative.character_studio import CharacterProposalError
from idiot.studio.visual_proposals import (
    CharacterVisualProposalStudio,
    VisualProposalError,
)


def png_bytes(size=(24, 32)):
    stream = io.BytesIO()
    Image.new("RGB", size, (30, 90, 150)).save(stream, format="PNG")
    return stream.getvalue()


class FakeImageService:
    def __init__(self, images=None):
        self.images = images or [GeneratedImage(png_bytes(), "image/png", 24, 32)]
        self.calls = []

    def generate(self, prompt, **kwargs):
        self.calls.append((prompt, kwargs))
        requested = kwargs.get("count", 1)
        return ImageGenerationResponse(
            images=tuple(self.images[:requested]),
            provider="fake-images",
            model=kwargs.get("model") or "fake-model",
        )


class CharacterVisualProposalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.creative = CreativeService()
        self.project = self.creative.create_project("Visual proposals")
        self.character = self.creative.add_character(
            self.project, "Mira", appearance="Indigo coat"
        )
        self.profiles = CharacterProfileStudio(self.project)
        self.storage = LocalFileSystemAssetStore(self.root / "assets")
        self.ai = FakeImageService()
        self.studio = self.make_studio()

    def tearDown(self):
        self.temp.cleanup()

    def make_studio(self):
        return CharacterVisualProposalStudio(
            self.project, self.profiles, self.ai, self.creative, self.storage,
            state_path=self.root / "visual-proposals.json",
            staging_dir=self.root / ".visual-candidates",
        )

    def test_generation_stages_candidates_without_mutating_profile(self):
        before = self.profiles.profile_snapshot(self.character.character_id)
        proposal = self.studio.create(
            self.character.character_id, "A cinematic character portrait"
        )
        self.assertEqual(proposal.status, "ready")
        self.assertEqual(proposal.provider, "fake-images")
        self.assertEqual(proposal.model, "fake-model")
        self.assertEqual(proposal.settings, {
            "count": 1, "negative_prompt": None, "model": None,
            "width": None, "height": None,
        })
        self.assertEqual(len(proposal.candidates), 1)
        candidate = proposal.candidates[0]
        self.assertEqual(candidate.status, "staged")
        self.assertEqual(self.studio.preview_path(candidate.candidate_id).read_bytes(), png_bytes())
        self.assertEqual(self.profiles.profile_snapshot(self.character.character_id), before)
        self.assertEqual(self.project.assets, [])
        self.assertEqual(self.project.asset_associations, [])

    def test_state_and_staged_bytes_survive_reopening(self):
        proposal = self.studio.create(
            self.character.character_id, "Portrait",
            count=1, negative_prompt="No text", model="test-model",
            width=640, height=640,
        )
        candidate_id = proposal.candidates[0].candidate_id
        reopened = self.make_studio()
        loaded = reopened.get(proposal.proposal_id)
        self.assertEqual(loaded.candidates[0].candidate_id, candidate_id)
        self.assertEqual(loaded.settings, {
            "count": 1, "negative_prompt": "No text", "model": "test-model",
            "width": 640, "height": 640,
        })
        self.assertEqual(reopened.preview_path(candidate_id).read_bytes(), png_bytes())

    def test_approval_registers_creative_asset_and_preserves_profile(self):
        before = self.profiles.profile_snapshot(self.character.character_id)
        proposal = self.studio.create(self.character.character_id, "Portrait")
        candidate = proposal.candidates[0]
        asset, association = self.studio.approve(proposal.proposal_id, candidate.candidate_id)
        self.assertEqual(asset.category.value, "image")
        self.assertEqual(association.target_type, AssetTargetType.CHARACTER)
        self.assertEqual(association.target_id, self.character.character_id)
        self.assertEqual(association.purpose, "character_reference")
        self.assertEqual(candidate.status, "approved")
        self.assertEqual(proposal.status, "accepted")
        self.assertFalse((self.root / ".visual-candidates" / candidate.staging_name).exists())
        self.assertEqual(self.profiles.profile_snapshot(self.character.character_id), before)
        with self.creative.open_asset(self.project, self.storage, asset.asset_id) as stream:
            self.assertEqual(stream.read(), png_bytes())

    def test_stale_proposal_cannot_be_approved(self):
        proposal = self.studio.create(self.character.character_id, "Portrait")
        candidate = proposal.candidates[0]
        text_proposal = self.profiles.propose(
            self.character.character_id, appearance="Updated appearance"
        )
        self.profiles.accept(text_proposal.proposal_id)
        with self.assertRaises(CharacterProposalError):
            self.studio.approve(proposal.proposal_id, candidate.candidate_id)
        self.assertEqual(proposal.status, "stale")
        from datetime import datetime, timedelta, timezone
        cutoff = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        self.studio.cleanup(older_than=cutoff)
        self.assertEqual(proposal.status, "stale")
        self.assertEqual(candidate.status, "expired")
        self.assertEqual(self.project.assets, [])

    def test_reject_removes_staged_bytes_without_touching_profile(self):
        before = self.profiles.profile_snapshot(self.character.character_id)
        proposal = self.studio.create(self.character.character_id, "Portrait")
        candidate = proposal.candidates[0]
        self.studio.reject(proposal.proposal_id, candidate.candidate_id)
        self.assertEqual(candidate.status, "rejected")
        self.assertEqual(proposal.status, "rejected")
        self.assertFalse((self.root / ".visual-candidates" / candidate.staging_name).exists())
        self.assertEqual(self.profiles.profile_snapshot(self.character.character_id), before)

    def test_staged_content_checksum_is_verified_before_approval(self):
        proposal = self.studio.create(self.character.character_id, "Portrait")
        candidate = proposal.candidates[0]
        path = self.studio.preview_path(candidate.candidate_id)
        path.write_bytes(b"tampered")
        with self.assertRaises(VisualProposalError):
            self.studio.approve(proposal.proposal_id, candidate.candidate_id)
        self.assertEqual(self.project.assets, [])

    def test_cleanup_expires_old_staged_candidates_and_state_reloads(self):
        from datetime import datetime, timedelta, timezone
        proposal = self.studio.create(self.character.character_id, "Temporary portrait")
        candidate = proposal.candidates[0]
        cutoff = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        self.assertEqual(self.studio.cleanup(older_than=cutoff), (candidate.candidate_id,))
        self.assertEqual(candidate.status, "expired")
        reopened = self.make_studio()
        self.assertEqual(reopened.get(proposal.proposal_id).status, "expired")

    def test_configured_retention_expires_only_old_undecided_candidates(self):
        from datetime import datetime, timedelta, timezone
        studio = CharacterVisualProposalStudio(
            self.project, self.profiles, self.ai, self.creative, self.storage,
            state_path=self.root / "retention-proposals.json",
            staging_dir=self.root / ".retention-candidates",
            retention_seconds=60,
        )
        proposal = studio.create(self.character.character_id, "Short-lived portrait")
        candidate = proposal.candidates[0]
        future = datetime.now(timezone.utc) + timedelta(seconds=61)
        self.assertEqual(studio.cleanup_expired(now=future), (candidate.candidate_id,))
        self.assertEqual(candidate.status, "expired")
        self.assertFalse((self.root / ".retention-candidates" / candidate.staging_name).exists())

    def test_approval_rollback_restores_partially_decided_proposal_state(self):
        self.ai.images = [
            GeneratedImage(png_bytes(), "image/png", 24, 32),
            GeneratedImage(png_bytes((20, 20)), "image/png", 20, 20),
        ]
        proposal = self.studio.create(self.character.character_id, "Two options", count=2)
        first, second = proposal.candidates
        self.studio.approve(proposal.proposal_id, first.candidate_id)
        self.assertEqual(proposal.status, "partially_decided")
        previous_updated_at = proposal.updated_at
        save_calls = {"count": 0}

        def fail_once():
            save_calls["count"] += 1
            if save_calls["count"] == 1:
                raise OSError("temporary project save failure")

        self.studio.save_project = fail_once
        with self.assertRaisesRegex(OSError, "temporary project save failure"):
            self.studio.approve(proposal.proposal_id, second.candidate_id)
        self.assertEqual(proposal.status, "partially_decided")
        self.assertEqual(proposal.updated_at, previous_updated_at)
        self.assertEqual(second.status, "staged")
        self.assertEqual(len(self.project.assets), 1)
        self.assertEqual(len(self.project.asset_associations), 1)
        self.assertTrue((self.root / ".visual-candidates" / second.staging_name).exists())
        self.assertEqual(save_calls["count"], 2)

    def test_rejected_staging_file_deletion_is_retryable(self):
        from datetime import datetime, timezone
        from unittest.mock import patch
        proposal = self.studio.create(self.character.character_id, "Reject cleanup")
        candidate = proposal.candidates[0]
        path = self.root / ".visual-candidates" / candidate.staging_name
        original_unlink = Path.unlink
        failed_once = {"value": False}

        def flaky_unlink(target, *args, **kwargs):
            if target == path and not failed_once["value"]:
                failed_once["value"] = True
                raise OSError("temporary filesystem failure")
            return original_unlink(target, *args, **kwargs)

        with patch.object(Path, "unlink", flaky_unlink):
            with self.assertRaisesRegex(VisualProposalError, "could not be removed"):
                self.studio.reject(proposal.proposal_id, candidate.candidate_id)
            self.assertEqual(candidate.status, "rejected")
            self.assertTrue(path.exists())
            self.assertEqual(
                self.studio.cleanup(older_than=datetime.now(timezone.utc).isoformat()), ()
            )
        self.assertFalse(path.exists())

    def test_rejection_persistence_failure_preserves_staged_candidate(self):
        proposal = self.studio.create(self.character.character_id, "Portrait")
        candidate = proposal.candidates[0]
        path = self.studio.preview_path(candidate.candidate_id)
        original_persist = self.studio._persist
        self.studio._persist = lambda: (_ for _ in ()).throw(OSError("disk unavailable"))
        try:
            with self.assertRaisesRegex(OSError, "disk unavailable"):
                self.studio.reject(proposal.proposal_id, candidate.candidate_id)
        finally:
            self.studio._persist = original_persist
        self.assertEqual(candidate.status, "staged")
        self.assertEqual(proposal.status, "ready")
        self.assertTrue(path.is_file())

    def test_variation_passes_verified_staged_source_bytes_to_provider(self):
        source_proposal = self.studio.create(self.character.character_id, "Original portrait")
        source = source_proposal.candidates[0]
        variation = self.studio.create(
            self.character.character_id, "Change the lighting only",
            source_candidate_id=source.candidate_id,
        )
        self.assertEqual(variation.source_candidate_id, source.candidate_id)
        reference_images = self.ai.calls[-1][1]["reference_images"]
        self.assertEqual(len(reference_images), 1)
        self.assertEqual(reference_images[0].content, png_bytes())
        self.assertEqual(reference_images[0].mime_type, "image/png")
        self.assertEqual(variation.status, "ready")

    def test_variation_can_use_approved_creative_asset_as_source(self):
        source_proposal = self.studio.create(self.character.character_id, "Original portrait")
        source = source_proposal.candidates[0]
        self.studio.approve(source_proposal.proposal_id, source.candidate_id)
        variation = self.studio.create(
            self.character.character_id, "Same character, new wardrobe",
            source_candidate_id=source.candidate_id,
        )
        reference_images = self.ai.calls[-1][1]["reference_images"]
        self.assertEqual(reference_images[0].content, png_bytes())
        self.assertEqual(variation.status, "ready")

    def test_variation_rejects_staged_source_from_stale_profile_revision(self):
        source_proposal = self.studio.create(self.character.character_id, "Original portrait")
        source = source_proposal.candidates[0]
        text_proposal = self.profiles.propose(
            self.character.character_id, appearance="New canonical appearance"
        )
        self.profiles.accept(text_proposal.proposal_id)
        with self.assertRaisesRegex(CharacterProposalError, "source is stale"):
            self.studio.create(
                self.character.character_id, "Variation from obsolete draft",
                source_candidate_id=source.candidate_id,
            )
        self.assertEqual(source_proposal.status, "stale")
        self.assertEqual(len(self.ai.calls), 1)

    def test_candidate_source_reads_are_bounded(self):
        studio = CharacterVisualProposalStudio(
            self.project, self.profiles, self.ai, self.creative, self.storage,
            state_path=self.root / "bounded-proposals.json",
            staging_dir=self.root / ".bounded-candidates",
            max_candidate_bytes=1024,
        )
        proposal = studio.create(self.character.character_id, "Portrait")
        candidate = proposal.candidates[0]
        path = studio.preview_path(candidate.candidate_id)
        path.write_bytes(b"x" * 1025)
        with self.assertRaisesRegex(VisualProposalError, "byte limit"):
            studio.preview_bytes(candidate.candidate_id)
        with self.assertRaisesRegex(VisualProposalError, "byte limit"):
            studio.create(
                self.character.character_id, "Oversized source variation",
                source_candidate_id=candidate.candidate_id,
            )

    def test_cleanup_retries_expired_file_deletion(self):
        from datetime import datetime, timedelta, timezone
        from unittest.mock import patch
        proposal = self.studio.create(self.character.character_id, "Retry cleanup")
        candidate = proposal.candidates[0]
        path = self.root / ".visual-candidates" / candidate.staging_name
        original_unlink = Path.unlink
        failed_once = {"value": False}

        def flaky_unlink(target, *args, **kwargs):
            if target == path and not failed_once["value"]:
                failed_once["value"] = True
                raise OSError("temporary filesystem failure")
            return original_unlink(target, *args, **kwargs)

        cutoff = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        with patch.object(Path, "unlink", flaky_unlink):
            with self.assertRaisesRegex(VisualProposalError, "could not remove expired"):
                self.studio.cleanup(older_than=cutoff)
            self.assertEqual(candidate.status, "expired")
            self.assertTrue(path.exists())
            self.assertEqual(self.studio.cleanup(older_than=cutoff), ())
        self.assertFalse(path.exists())

    def test_variation_must_reference_same_character(self):
        other = self.creative.add_character(self.project, "Arun")
        proposal = self.studio.create(self.character.character_id, "Portrait")
        candidate_id = proposal.candidates[0].candidate_id
        with self.assertRaises(VisualProposalError):
            self.studio.create(
                other.character_id, "Variation", source_candidate_id=candidate_id
            )

    def test_approved_candidate_is_not_deleted_by_rejection_of_remaining(self):
        self.ai.images = [
            GeneratedImage(png_bytes(), "image/png", 24, 32),
            GeneratedImage(png_bytes((20, 20)), "image/png", 20, 20),
        ]
        proposal = self.studio.create(self.character.character_id, "Two portraits", count=2)
        first, second = proposal.candidates
        self.studio.approve(proposal.proposal_id, first.candidate_id)
        self.studio.reject(proposal.proposal_id, second.candidate_id)
        self.assertEqual(proposal.status, "accepted")
        self.assertEqual(first.status, "approved")
        self.assertEqual(second.status, "rejected")
        self.assertEqual(len(self.project.assets), 1)
        self.assertEqual(len(self.project.asset_associations), 1)


if __name__ == "__main__":
    unittest.main()
