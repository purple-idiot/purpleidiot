# Project Goal Lock — Purple Idiot

Status: proposed repository governance baseline
Created from main commit: 3503d23dd500f4ee2b3070dd3c85ff0e3a84bba9

## Purpose

Keep engineering execution aligned with the product objective and the roadmap explicitly approved by the product owner. This file governs development discipline; it does not replace module-specific roadmaps or acceptance criteria.

## Authority and change control

1. The product owner is the authority for product goals, scope, roadmap structure, milestone names and milestone numbering.
2. The latest explicitly approved product roadmap is authoritative. Do not silently reinterpret, renumber, split, merge, extend or replace its milestones.
3. Any proposed scope or roadmap change must first be recorded as a proposal with its reason, impact, dependencies and alternatives. Do not implement it until the product owner approves it.
4. Engineering discoveries may clarify implementation, but do not authorize a change to the product goal.
5. Keep future ideas in a separate enhancement register. Do not turn them into active work by implication.

## Execution rules

1. Before starting work, read this file, the relevant module roadmap, its progress register, current branch, recent commits and open/recent pull requests.
2. State the current product goal, authoritative milestone, acceptance criteria, verified completion evidence and next smallest task.
3. Every task must map to an approved milestone or an explicitly approved maintenance/bug-fix item. If it does not, stop and propose where it belongs.
4. Do not equate code existence, a merged PR, passing CI or documentation claims alone with product acceptance. Check the milestone's full acceptance criteria and end-to-end behavior.
5. Distinguish implementation status, test status, CI status, integration status and product acceptance. Mark unknown or unverified items honestly.
6. Preserve existing code, APIs, data, documentation, branches, tags, commits and merged history. No deletion, rollback, renumbering or breaking change as a cleanup shortcut.
7. Work on a dedicated branch. Use focused commits and a pull request. Review the diff and run relevant tests before merge.
8. Do not merge or close work merely to make a milestone appear complete. Require the agreed acceptance evidence.
9. After each merge, update the relevant progress register and handoff checkpoint with commit, PR, CI evidence, remaining work and next task.
10. If repository evidence conflicts with the approved roadmap or progress register, report the discrepancy and preserve both the code and history. Do not silently reconcile by rewriting history or changing milestone meaning.

## Session-start checklist

- [ ] Read this goal lock and the module's authoritative roadmap.
- [ ] Read the progress register and last session handoff.
- [ ] Verify the current default-branch commit and working branch.
- [ ] Inspect recent PRs, merge commits and CI results relevant to the checkpoint.
- [ ] Confirm the current milestone and its original acceptance criteria.
- [ ] Identify whether existing work is incomplete, merely unverified, or genuinely accepted.
- [ ] Select only the next task that advances the approved goal.

## Session-end checklist

- [ ] Record exact files/areas changed and why they belong to the approved milestone.
- [ ] Record branch, PR, commit SHA and CI run/results where applicable.
- [ ] Record tests not run, failures, limitations and unresolved questions.
- [ ] Update the module progress register without changing the approved roadmap structure.
- [ ] Record the next task and the exact continuation point.

## Quenting: protected roadmap reference

The original Quenting phase plan in `docs/quenting-roadmap.md` is Q0 through Q12. Within Q3, the original milestone structure is Q3.1 through Q3.12:

1. Q3.1 — Device Digital Twin
2. Q3.2 — Reference Data
3. Q3.3 — Platform Model Contract
4. Q3.4 — Platform Registry
5. Q3.5 — Plugin Authoring Kit
6. Q3.6 — Plugin Discovery & Trust
7. Q3.7 — Reference Validation
8. Q3.8 — Reference Dataset Manifest
9. Q3.9 — Validation Benchmark Suite
10. Q3.10 — Device Calibration Data
11. Q3.11 — Hardware Adapter Contract
12. Q3.12 — Q3 Integration & Release Gate

Do not add Q3.13, Q3.14 or other numbered milestones to this original plan without explicit product-owner approval. Any already-merged work developed under additional numbering must be preserved and tracked in a clearly separate engineering-extension register until the product owner decides how it relates to the original scope.

## Quenting: current verified checkpoint at creation

- Repository: `purple-idiot/purpleidiot`
- Main baseline: `3503d23dd500f4ee2b3070dd3c85ff0e3a84bba9`
- PRs #182–#195 are merged and must be preserved.
- PRs #192–#195 added benchmark regression, suite regression, benchmark evidence archiving and reference-dataset-to-device import work under additional Q3 numbering. These additions do not, by themselves, prove completion of original Q3.10, Q3.11 or Q3.12.
- The original Q3.10, Q3.11 and Q3.12 acceptance criteria must be audited against source code, tests, integration behavior and CI evidence before being marked complete.
- Q3.1's versioned device data schema is implemented and its documented schema acceptance checks passed. This does not mean a physically predictive digital twin or validated platform physics solver exists.
- Do not begin another Quenting feature until the original Q3.10–Q3.12 gap audit is complete and the next task is tied to the approved roadmap.

## Definition of done

A milestone is complete only when:
- all approved acceptance criteria are met;
- implementation and public API behavior are tested;
- relevant regression and compatibility tests pass;
- integration with adjacent modules is verified where required;
- limitations and unsupported behavior are documented;
- required CI checks pass; and
- the product owner can review the evidence and accept the milestone.

This file is a governance baseline. Changes to this file require review and must not silently alter the product goal or roadmap.
