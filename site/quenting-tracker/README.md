# Quenting Milestone Tracker

Static review dashboard for the approved Quenting Q0–Q12 roadmap.

## Local preview

Open `index.html` in a browser. The page is self-contained and requires no build step or external JavaScript dependency.

## GitHub Pages deployment

The workflow at `.github/workflows/quenting-pages.yml` publishes this directory to GitHub Pages on pushes to `main`. In repository Settings → Pages, select **GitHub Actions** as the build and deployment source if Pages has not previously been enabled.

Expected URL: https://purple-idiot.github.io/purpleidiot/quenting-tracker/

## Maintenance rules

- Keep original Q0–Q12 phase and milestone names/numbering.
- Keep the original Q3.1–Q3.12 milestone register aligned with `PROJECT_GOAL_LOCK.md`.
- Keep PRs #192–#195 and other non-original numbered work in a separate engineering-extension section until the product owner approves a mapping.
- Update statuses only from repository evidence: source, tests, CI, merge SHA and acceptance criteria.
- A merged PR or passing CI alone does not equal product acceptance.
- Distinguish software/synthetic verification from physical QPU, foundry, instrument or qualification evidence.
- If roadmap and progress register disagree, show the discrepancy as review required; do not silently reconcile.
