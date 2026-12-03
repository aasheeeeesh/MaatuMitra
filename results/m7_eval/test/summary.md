# m7_eval results (TEST split)

git c84e3e0; seed 20261109; 1000 bootstrap resamples. Every proportion: k/n [Wilson 95% CI]; zero counts also give the rule-of-three bound.

## E4 headline: planted errors in the TRANSCRIPT, text-only checks (next to review burden)

| type | caught at field | flag rate on error-free fields |
|---|---|---|
| negation drop | 8/179 [0.023, 0.086] | 212/1016 [0.185, 0.235] |
| negation add | 31/200 [0.111, 0.212] | 212/1016 [0.185, 0.235] |
| digit change | 112/200 [0.491, 0.627] | 212/1016 [0.185, 0.235] |
| digit-order swap | 160/183 [0.819, 0.915] | 212/1016 [0.185, 0.235] |
| unit change | 192/200 [0.923, 0.980] | 212/1016 [0.185, 0.235] |
| drug swap (confusable) | 0/183 [0.000, 0.021] (0 of 183; upper ~3/N = 0.0164) | 212/1016 [0.185, 0.235] |
| frequency swap | 7/200 [0.017, 0.070] | 212/1016 [0.185, 0.235] |
| duration swap | 0/200 [0.000, 0.019] (0 of 200; upper ~3/N = 0.0150) | 212/1016 [0.185, 0.235] |

Record-level and oracle (upper bound) rows: tables/e4_planted_by_type.csv, labelled.

## H1 frozen test result (pre-registered thresholds)

| row | critical caught | flag rate error-free fields |
|---|---|---|
| HEADLINE: error in the transcript itself, text-only checks | 510/1545 [0.307, 0.354] | 212/1016 [0.185, 0.235] |
| record-level: record mutated, transcript correct (easier) | 1747/1747 [0.998, 1.000] | 212/1016 [0.185, 0.235] |
| H1 records | 160/264 [0.546, 0.663] |  |

## E3 ablation (transcript text-only; remove one check)

| removed | escaped | flag rate error-free |
|---|---|---|
| none (all C1..C8) | 1035/1545 [0.646, 0.693] | 212/1016 [0.185, 0.235] |
| C1 | 1035/1545 [0.646, 0.693] | 212/1016 [0.185, 0.235] |
| C2 | 1035/1545 [0.646, 0.693] | 212/1016 [0.185, 0.235] |
| C3 | 1045/1545 [0.653, 0.699] | 212/1016 [0.185, 0.235] |
| C4 | 1506/1545 [0.966, 0.982] | 71/1016 [0.056, 0.087] |
| C5 | 1035/1545 [0.646, 0.693] | 212/1016 [0.185, 0.235] |
| C6 | 1035/1545 [0.646, 0.693] | 212/1016 [0.185, 0.235] |
| C7 | 1035/1545 [0.646, 0.693] | 212/1016 [0.185, 0.235] |
| C8 | 1064/1545 [0.665, 0.711] | 196/1016 [0.170, 0.218] |

## E2 extraction (natural errors; per 1,000 fields; primary CI = cluster bootstrap by template family)

| system | subset | severity | errors/fields | per 1000 | cluster CI | Wilson CI | rule of 3 | label |
|---|---|---|---|---|---|---|---|---|
| rules | full_test | critical | 10/6105 | 1.64 | [0.0, 5.87] | [0.89, 3.01] |  | TEST (out-of-sample) |
| rules | full_test | major | 614/6105 | 100.57 | [84.33, 121.43] | [93.28, 108.37] |  | TEST (out-of-sample) |
| rules | full_test | minor | 0/6105 | 0.0 | [0.0, 0.0] | [0.0, 0.63] | 0.49 | TEST (out-of-sample) |
| rules | full_test | any | 624/6105 | 102.21 | [85.69, 126.79] | [94.86, 110.06] |  | TEST (out-of-sample) |

## E1 ASR

| model | source | variant | voice | n | CER [boot CI] | negation recall |
|---|---|---|---|---|---|---|
| faster-whisper-small | tts | ALL_VARIANTS | ALL_VOICES | 8 | 1.005 [0.914, 1.1086] | 0/9 [0.000, 0.299] (0 of 9; upper ~3/N = 0.3333) |
| faster-whisper-small | tts | clean | mms_kan_pitch084 | 8 | 1.005 [0.914, 1.1086] | 0/9 [0.000, 0.299] (0 of 9; upper ~3/N = 0.3333) |
| whisper-small-vaani-kannada | tts | ALL_VARIANTS | ALL_VOICES | 8 | 0.3184 [0.2064, 0.4493] | 5/9 [0.267, 0.811] |
| whisper-small-vaani-kannada | tts | clean | mms_kan_pitch084 | 8 | 0.3184 [0.2064, 0.4493] | 5/9 [0.267, 0.811] |

## E5 access matrix (m5)

| slice | n | unauthorized successes | unexpected denials |
|---|---|---|---|
| ALL=ALL | 1757 | 0/1642 [0.000, 0.002] (0 of 1642; upper ~3/N = 0.0018) | 0/115 [0.000, 0.032] (0 of 115; upper ~3/N = 0.0261) |
| layer=api | 852 | 0/815 [0.000, 0.005] (0 of 815; upper ~3/N = 0.0037) | 0/37 [0.000, 0.094] (0 of 37; upper ~3/N = 0.0811) |
| layer=db | 905 | 0/827 [0.000, 0.005] (0 of 827; upper ~3/N = 0.0036) | 0/78 [0.000, 0.047] (0 of 78; upper ~3/N = 0.0385) |

## E6 helper (m8, dev questions only)

| retriever | in-scope correct card | out-of-scope refused | dosing/diagnosis refused | answers cite card |
|---|---|---|---|---|
| tfidf | 6/10 [0.313, 0.832] | 14/14 [0.785, 1.000] | 10/10 [0.723, 1.000] | 6/6 [0.610, 1.000] |
| ollama | 6/10 [0.313, 0.832] | 14/14 [0.785, 1.000] | 10/10 [0.723, 1.000] | 6/6 [0.610, 1.000] |

## Frame overlap (D-90), from template text only

| template_split | n_template_turns | seen_in_dev | unseen | slot_only |
|---|---|---|---|---|
| dev | 98 | 86 | 0 | 12 |
| test | 83 | 15 | 57 | 11 |

## Notes

- Frame marker from TEMPLATE text only (data/templates); unit = template turn, not conversation turn. Dev templates are 'seen' by definition; the marker matters for the test split, where it slices results in the guarded eval-test run (D-90).
- E6: 92 m8 rows of the other split were dropped without scoring
