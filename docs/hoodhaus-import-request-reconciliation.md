# Imported downloads and request reconciliation

Tracking: [HoodHaus #69](https://gitlab.com/mahood73/hoodhaus/-/issues/69).

## Upstream alignment — 30 November 2026

The fork develop head `388eff5eb9a2b657a5c5e9dcd8abaddca35affb2` contains
all upstream develop commits through `62ee01e139286a57c0d695651876034232707840`:
0 commits behind, 45 ahead. Upstream main `9d3d7033168da50de36dd7162b72b5438ff91d9d`
has four additional release merge commits but an identical tree to upstream
develop. No upstream code merge is needed for this repair.

Sources: [fork/upstream comparison](https://github.com/mahood73/bookkeep/compare/boludo00:develop...develop),
[upstream release comparison](https://github.com/boludo00/bookkeep/compare/develop...main).
These moving comparisons must be rechecked before a later upstream refresh.

Upstream [#87](https://github.com/boludo00/bookkeep/issues/87) reports the same
direct-download/completed-request symptom and remains open with no discussion.
Open [PR #95](https://github.com/boludo00/bookkeep/pull/95) addresses discovery
availability and matching; it does not repair the selected-download request
transition or persisted scheduler deadlines. It is not a dependency of this fix.

## Observed production symptom

Both *Summer Morning, Summer Night* (Hardcover 13296, Grimmory 2368) and
*I Sing the Body Electric! & Other Stories* (Hardcover 429785, Grimmory 2367)
have imported EPUBs in Grimmory. Bookkeep .12 shows their 16 November download
tasks as Complete / Imported and their book details as eBook Available, while
the ebook requests remain Approved. The identifiers agree between applications.

The selected-download route leaves existing requests Approved. The five-minute
checker only considers Processing requests, so it cannot reconcile those rows.
A disposable SQLite reproduction using the exact .12 function bodies reproduced
this transition gap; the Processing control and daily library-sync control pass.

Scheduler initialization also rebuilds each interval from the time of startup,
ignoring stored deadlines. An overdue daily sync is consequently deferred another
24 hours. Today's startup logs show initialization of that 86400-second job and
the UI shows a deadline the next day. The available logs do not establish the
complete history of missed or failed syncs over the preceding two weeks.

## Candidate repair

- Once a selected release successfully starts, move matching Approved or Not
  Found requests to Processing and invalidate their request caches. Keep failed
  starts, Pending approvals, Denied requests and the other format unchanged.
- During the existing five-minute check, reconcile Pending, Approved, Processing
  and Not Found requests when the same local book and format has a Complete /
  Imported task. Preserve Denied and already Available requests. Only Processing
  requests retain the existing six-hour timeout. Do not create or retry downloads.
- Invalidate individual Hardcover request caches and batch caches after status
  updates commit, including recovery of old rows.
- At startup restore saved future deadlines, or run one overdue occurrence
  promptly. Fall back to last execution plus the saved interval when there is
  no stored next deadline. New schedules keep their normal first interval and
  disabled schedules stay disabled. Keep UTC handling and manual-run scheduling
  behaviour from the existing jobs fix.

This retains Bookkeep's existing meaning of task Imported: transfer/staging by
its download orchestrator. It does not add an acknowledgement from Grimmory
that its catalogue import finished. The separate library sync remains the source
of catalogue reconciliation. The two production books were independently
confirmed in Grimmory during diagnosis.

## Validation and adoption

Regressions use real SQLAlchemy records, the HTTP download router and actual
APScheduler jobs. External workers/providers are inert fixtures; no production
jobs, provider searches or transfers are triggered. Cover both formats, existing
requests, rejected/failed starts, denied requests, format isolation, failed or
unfinished imports, unchanged processing timeouts, repeated reconciliation,
cache invalidation, saved future/overdue deadlines, missing next deadlines,
new schedules and disabled jobs.

Validation on 30 November 2026: the full backend suite passed, **612 tests**
on Python 3.11. The targeted request/download/jobs group passed 83 tests.
Image builds and production acceptance remain outstanding.

Review and merge through the fork workflow. A merge into develop publishes a
new fork image automatically; deployment remains a separate HoodHaus image-pin
change and Mark-operated Komodo rollout. After deployment, verify both requests
become Available on the normal five-minute checker without redownloads, then
remain correct after the next normal library sync. Check that a restart retains
an upcoming sync deadline. Keep #69 open until production acceptance is complete.
