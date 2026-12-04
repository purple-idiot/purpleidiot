# M35.5 — Character Studio final workflow review

Status: complete. Final supported-Python CI run #590 passed on the exact code/test commit.

## Scope

Review the M35.4 Character Studio visual proposal workflow end to end without merging PR #155. The review covers proposal creation, candidate staging and preview, approval/rejection, stale revision handling, source-conditioned variations, persistence, cleanup, API integration, and packaged UI assets.

## Test procedure

1. Create a local Studio workspace and character using the HTTP API.
2. Generate candidates through a deterministic fake image provider.
3. Verify that generation stages candidates but does not mutate the canonical character profile or project asset associations.
4. Preview staged candidates and verify MIME type, response headers, and image bytes.
5. Approve a candidate, then verify Creative asset association, durable preview, and staging cleanup.
6. Create a variation from an approved source and verify the exact source bytes reach the provider as reference-image input.
7. Create a variation from a staged source and verify source identity, checksum, and profile-revision eligibility.
8. Change the canonical character profile and verify a staged source from the older revision cannot be reused.
9. Exercise approval rollback after a project-save failure, including a proposal that was already partially decided.
10. Exercise cleanup when filesystem deletion fails, then retry and verify the staging bytes are removed without deleting approved Creative assets.
11. Attempt to read an oversized/tampered staged source and verify the configured byte limit is enforced before returning/forwarding its bytes.
12. Run the complete package CI matrix on Python 3.9, 3.10, 3.11, 3.12, and 3.13, including build/install and packaged Studio UI asset checks.

## Findings and fixes

| Finding | Risk | Fix |
|---|---|---|
| Staged source candidates could be reused after their character profile revision became stale | A variation could be based on an obsolete unapproved visual draft | Re-check source proposal revision before reusing a staged source; mark the source proposal stale and reject the variation |
| Staged candidate files were read without a read-time byte bound in variation and preview paths | A tampered local staging file could cause excessive memory use | Read at most configured limit + 1 byte and reject oversized content |
| Cleanup could persist expired state and then fail to unlink bytes, with no later retry path | Temporary files could remain indefinitely after transient filesystem failure | Retry deletion of expired, rejected, failed, and approved staging copies on later cleanup calls; never delete approved Creative asset storage |
| Approval rollback reset a partially-decided proposal to ready | Proposal state could become inconsistent after project persistence failure | Restore the exact previous proposal status and update timestamp during rollback |
| Generation settings were not persisted in proposal metadata | The request provenance was incomplete | Persist count, negative prompt, requested model, width, and height |
| The image-generation guide still described the Studio UI as unfinished | Documentation contradicted the implemented workflow | Reconcile architecture and workflow documentation with the current implementation |

## Regression coverage added

- Stale staged-source variation rejection.
- Bounded staged source and preview reads.
- Cleanup retry after transient unlink failure.
- Retry of rejected candidate staging-file deletion.
- Approval rollback preserving a partially-decided proposal state.
- Persisted generation settings.
- Existing staged/approved variation, preview, approval, rejection, persistence, stale approval, checksum, and HTTP integration tests remain in the suite.

## Benefits

- Variations now use verified source bytes rather than provenance metadata alone.
- Stale unapproved visual drafts cannot silently cross character-profile revisions.
- Preview and variation reads enforce the configured byte bound at the point of use.
- Cleanup is retryable after transient filesystem failures and is limited to the private staging namespace.
- Approval rollback preserves the proposal's pre-operation lifecycle state.
- Proposal records preserve the generation settings needed to explain how candidates were requested.

## Trade-offs and remaining limitations

- Retention cleanup is deliberately host-invoked; the library does not start a hidden scheduler. The host must schedule and monitor POST /api/visual-proposals/cleanup or call the service method.
- No concrete image-generation provider is bundled. The repository tests use deterministic fake providers; provider-specific reference-image behavior still requires a separately configured adapter and real-provider acceptance test.
- Provider-neutral core does not enforce provider request timeouts or concurrent-generation limits. A concrete adapter and host must enforce those operational controls.
- The Studio remains loopback-oriented; exposing it beyond the local machine requires a separate authentication and network-security review.

## Completion criteria

- All regression tests above pass. The complete suite passed in run #590.
- Full CI run #590 passed on Python 3.9–3.13, including clean package installs and Studio UI asset validation.
- Validated code/test commit and PR #155 head: 72b8d8b7c311f4291f71af2e7efba36022c972a5.
- PR remains open and unmerged pending the user's review/merge decision.
