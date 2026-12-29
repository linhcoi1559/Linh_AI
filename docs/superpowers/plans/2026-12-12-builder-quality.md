# Five-channel editorial quality Implementation Plan

> For agentic workers: execute inline using executing-plans; no per-task delegation required.

Goal: stop still-image fallback, video looping and duplicate source intervals used solely to fill runtime in the five remaining channel builders.
Architecture: shared media-range/coverage validation with provenance ledger, enforced by documentary/survival/English and sports builders; story-driven narration duration. Update build instructions, preserving every schedule expression and publisher.
Tech stack: Python,FFmpeg,existing Playwright renderer; no new dependency.
Spec: user request 12/12/2026, preserve all six channels schedules and personal data.

## Constraints
No publishing, server restart, account or cron changes. Back up source and SQLite before applying. Existing queued videos are reviewed read-only; do not claim already-rendered media fixed by code changes. Missing sources must be reported rather than padded. Product/archive evidence images require explicit purpose and bounded display.

## Review focus
Insufficient source after seek; repeated source under a different filename; parallel builds reserving overlapping spans; explicit shots ignored; audio shorter than forced minimum; source fetch failure falling back to an image.

- [x] Task 1: Reproduce padding paths and add range/planned-shot validation tests. Implement shared provenance/coverage helper.
- [x] Task 2: Enforce it in documentary/survival/English and sports builders, honor distinct shots, remove silent video loops/image fallback and minimum-duration padding. Run focused regression tests and real local render tests.
- [x] Task 3: Update production prompts/instructions for all five channels to require meaningful shots/content review and story-driven duration, without changing schedule.
- [x] Task 4: Inventory pending videos, inspect metadata/narration and sampled frames individually; document missing facts/source/duplicate evidence separately from technical checks.
- [x] Task 5: Verify backup, builder imports, tests, unchanged cron/publishers/canonical files and Nova health. Record limitations and provide reports.

## Execution results
27 focused tests passed. Seven real isolated render outputs fully decoded; all seven newly marked outputs now block publishing until file-bound editorial review. Ten reviewed replacements promoted atomically under runner locks with originals backed up. All 29 recurring schedule records remain identical; Nova API responds. Publisher and selector gates were expanded beyond initial builder-only plan because audited queued videos had factual/visual mismatches; no live publishing, restart, cron/account or posted-receipt edit was performed. Camera long remains held; this is not certification that all daily slots are populated.
