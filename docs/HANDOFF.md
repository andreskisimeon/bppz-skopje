# Handoff: context from the first session (2026-11-13)

Read `docs/PLAN.md` first. Short context:

- The user is a member of the Skopje fire brigade, tasked by their commander to build an
  internal system **reachable from the internet with logins** (decided).
- Two inputs:
  1. `reference/access-tppe/`: the user's MS Access system for fire report sheets P-1 / P-2
     (`README_HANDOFF.md` has a 13-point checklist with exact expected values; use it as acceptance tests).
  2. `reference/commander-demo/`: compiled copy of the commander's AI Studio shift-schedule demo
     (React + Firebase Firestore collection `leaves`, no login, so the database is probably open; logo path bug).
- Chosen stack: Django 5 + PostgreSQL 16 + htmx/Tailwind, 2-step login, roles, audit log.
- Still missing from the user: `Obrasci/` photos of the paper forms; original AI Studio source export;
  decisions listed at the end of PLAN.md (hosting, official name ТППЕ vs БППЗ, roles, data protection officer).
- Next step agreed in principle: Phase 0 (project skeleton, logins + 2-step, roles, audit, import 43 codebooks
  from `analysis/codebooks/*.csv`).
- Tools installed in the first session (not persisted): `mdbtools` and `libarchive-tools` via apt.
