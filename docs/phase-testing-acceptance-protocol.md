# Phase Testing and Acceptance Protocol

## Status

Mandatory project-wide procedure for all repository testing phases. This document records the agreed reporting and acceptance standard. It does not itself certify any phase as complete or authorize implementation changes.

## Required report for every phase

Every testing phase must conclude with a written report containing all sections below.

### 1. Test definition

Record:

- Objective and explicit scope of the phase.
- Requirements, contracts, and expected behavior under test.
- Test cases, including normal, boundary, failure, and recovery paths where applicable.
- Acceptance criteria established before execution.

### 2. Test procedure

Record:

- Exact commands, steps, and execution sequence.
- Repository commit SHA and branch tested.
- Operating environment, runtime, dependencies, and Python versions.
- Test data, fixtures, mocks, and prerequisites.
- Whether tests were executed locally, in CI, or through another verified environment.
- Any deviation from the planned procedure and its reason.

### 3. Findings

Record:

- Passed, failed, skipped, blocked, and not-run test counts.
- Reproducible failures with exact evidence, affected files/symbols, and reproduction steps.
- Defects, coverage gaps, contract/documentation mismatches, and unresolved risks.
- Severity and impact for each finding.
- Distinguish observed facts from hypotheses or unverified concerns.

### 4. Pros

Record demonstrated strengths, working behavior, architectural advantages, and reliability or maintainability benefits. Support claims with test or source evidence.

### 5. Cons

Record demonstrated weaknesses, missing safeguards, fragile behavior, coverage gaps, compatibility concerns, and limitations. Do not present an untested possibility as a confirmed defect.

### 6. Fixes and corrective actions

For every finding, record:

- Proposed corrective action and priority.
- Rationale and expected impact.
- Required regression test(s).
- Implementation status: proposed, approved, implemented, or verified.
- Changed files and commit SHA when implemented.
- Verification evidence after implementation.

**Proposed fixes and implemented fixes must be reported separately.** A fix must not be described as complete until the change exists and the relevant regression and broader validation tests have passed. Do not silently change public contracts, dependencies, versions, release configuration, or unrelated modules.

### 7. Phase acceptance

Record:

- Outcome: complete, partially complete, or blocked.
- Acceptance criteria met and not met.
- Outstanding findings and accepted risks, with rationale and owner where applicable.
- Evidence references, test run IDs, branch names, and commit SHAs.
- Explicit recommendation to proceed, hold, or repeat testing.

A phase is not complete solely because the existing CI suite is green. Acceptance must be based on the phase-specific criteria and recorded evidence.

## Evidence and integrity rules

1. Pin every phase's audit and test results to an exact repository commit SHA.
2. State clearly whether a test was actually executed or only inspected in source.
3. Never infer a passing result from the existence of a test or from a different commit's CI run.
4. Report the exact test counts and environment. Matrix repetitions are executions, not unique tests.
5. Preserve logs or stable links to CI runs and relevant commits where available.
6. Record failed, skipped, blocked, and untested areas; do not omit them from summaries.
7. Keep the scope of each phase controlled. Do not jump to a later phase without recording the current phase's status.
8. Do not modify the protected baseline or perform release/version/publication actions without the required separate authorization.
9. Make corrective changes traceable and regression-tested. Separate test/audit changes from production fixes where practical.
10. If evidence is unavailable, mark the item unverified rather than assuming success.

## Standard phase report template

Use this structure for every phase:

```markdown
# Phase [number] — [name] Test and Acceptance Report

- Repository:
- Branch:
- Commit SHA:
- Date:
- Overall status:

## 1. Test definition
- Objective:
- Scope:
- Requirements/contracts:
- Test cases:
- Acceptance criteria:

## 2. Test procedure
- Environment:
- Prerequisites:
- Exact commands/steps:
- Execution source (local/CI/other):
- Deviations:

## 3. Findings
- Passed:
- Failed:
- Skipped:
- Blocked:
- Not run:
- Findings and evidence:
- Severity and impact:
- Coverage gaps:

## 4. Pros
- Demonstrated strengths:

## 5. Cons
- Demonstrated weaknesses and limitations:

## 6. Fixes and corrective actions
| Finding | Proposed action | Priority | Status | Regression test | Verification/commit |
|---|---|---|---|---|---|

## 7. Phase acceptance
- Acceptance criteria met:
- Outstanding items:
- Accepted risks:
- Evidence references:
- Decision: complete / partially complete / blocked
- Recommendation: proceed / hold / repeat
```

## Governance

This protocol applies to every phase in the project testing action plan. The final consolidated testing report must retain the phase-level outcomes and evidence, summarize cross-phase defects and risks, and distinguish verified fixes from open recommendations.

This protocol defines how testing is reported and accepted; it does not authorize code changes. Changes to production code require an explicit implementation decision and must be validated before being marked complete.
