# MaatuMitra progress — 14 November 2026

Core synthetic-data class prototype: completed. Scientific safety/rarity targets: not met. Native Kannada/clinical validation and a real user study: future work by user decision.
Unfinished m3 record.v2 migration (unverified): branch wip/m3-record-v2 - verify before merging.

| Work | Status | Verification |
|---|---|---|
| record.v2 migration and boundaries | done | 328 DEV records validated; boundary checks pass |
| Live synthetic audio upload, actual local ASR, draft/review/save | done | real ASR + PostgreSQL workflow test; approval simulated only for software testing |
| PostgreSQL access/save/audit controls | done | 180 backend tests; fresh E5 1,757 cases, 0/1,642 unauthorized successes |
| Existing end-to-end integration | done | 11 tests passed |
| Live login and account picker | done | actual Streamlit P1 login verified; password authentication retained |
| Live counselling route | done | normal mode refuses unreviewed cards; draft demo mode explicit |
| Frozen experiment | done with stated limits | all 264 text cases; same eight clean synthetic ASR files/model; infrastructure continuation logged; no tuning |
| Held-out audio regeneration | partial limitation | 2,112 clean/noise hashes verified; speed mismatch preserved, not accepted |
| Full release verification | done | 1,491 tests passed, 0 skipped; lint/format passed; dependency audit clear; secret scan clear after exact widget-key false-positive exceptions |
| Fresh-checkout DEV reproduction | done | locked dependencies installed; make eval completed, 0 test files opened |
| Final report / five-minute script / source package | done | docs/final_report_draft.md, docs/DEMO_SCRIPT.md; outputs supplied to user |
| Native Kannada / clinical / real-user study | future work | no native/clinical review or clinical-impact claim |
| Optional local-LLM comparison | future work | stale outputs not scored as current |
| Hosted CI and repository licence | owner follow-up | CI configured but hosted run unverified; licence not selected |

Experiment source checkpoints: bfeedef (initial test run), c84e3e0 (infrastructure-only ASR continuation). Test access and continuation are logged in results/test_access_log.md. Subsequent changes correct report labels, add a labelled post-hoc routing appendix and improve login; model/rule/threshold settings were not tuned on the test results.

The earlier progress log is preserved at docs/PROGRESS_HISTORY_PRE_RELEASE.md.
