# m7_eval results (DEV split)

git 011187e; seed 20261109; 1000 bootstrap resamples. Every proportion: k/n [Wilson 95% CI]; zero counts also give the rule-of-three bound.

**IN-SAMPLE (DEV): the m3 rules and m4 checks were written and fixed while looking at dev (D-115, D-120, D-121); dev numbers are not an estimate of performance on new wording.**

## E4 headline: planted errors in the TRANSCRIPT, text-only checks (next to review burden)

| type | caught at field | flag rate on error-free fields |
|---|---|---|
| negation drop | 14/193 [0.044, 0.118] | 271/1200 [0.203, 0.250] |
| negation add | 13/200 [0.038, 0.108] | 271/1200 [0.203, 0.250] |
| digit change | 115/197 [0.514, 0.650] | 271/1200 [0.203, 0.250] |
| digit-order swap | 104/118 [0.811, 0.928] | 271/1200 [0.203, 0.250] |
| unit change | 191/200 [0.917, 0.976] | 271/1200 [0.203, 0.250] |
| drug swap (confusable) | 0/183 [0.000, 0.021] (0 of 183; upper ~3/N = 0.0164) | 271/1200 [0.203, 0.250] |
| frequency swap | 0/200 [0.000, 0.019] (0 of 200; upper ~3/N = 0.0150) | 271/1200 [0.203, 0.250] |
| duration swap | 0/200 [0.000, 0.019] (0 of 200; upper ~3/N = 0.0150) | 271/1200 [0.203, 0.250] |

Record-level and oracle (upper bound) rows: tables/e4_planted_by_type.csv, labelled.

## H1 dev preview (pre-registered thresholds; NOT the test result)

| row | critical caught | flag rate error-free fields |
|---|---|---|
| HEADLINE: error in the transcript itself, text-only checks | 437/1491 [0.271, 0.317] | 271/1200 [0.203, 0.250] |
| record-level: record mutated, transcript correct (easier) | 1707/1707 [0.998, 1.000] | 271/1200 [0.203, 0.250] |
| H1 records | 189/328 [0.522, 0.628] |  |

## E3 ablation (transcript text-only; remove one check)

| removed | escaped | flag rate error-free |
|---|---|---|
| none (all C1..C8) | 1054/1491 [0.683, 0.730] | 271/1200 [0.203, 0.250] |
| C1 | 1054/1491 [0.683, 0.730] | 271/1200 [0.203, 0.250] |
| C2 | 1054/1491 [0.683, 0.730] | 271/1200 [0.203, 0.250] |
| C3 | 1062/1491 [0.689, 0.735] | 271/1200 [0.203, 0.250] |
| C4 | 1458/1491 [0.969, 0.984] | 63/1200 [0.041, 0.067] |
| C5 | 1054/1491 [0.683, 0.730] | 271/1200 [0.203, 0.250] |
| C6 | 1054/1491 [0.683, 0.730] | 271/1200 [0.203, 0.250] |
| C7 | 1054/1491 [0.683, 0.730] | 271/1200 [0.203, 0.250] |
| C8 | 1067/1491 [0.692, 0.738] | 247/1200 [0.184, 0.230] |

## E2 extraction (natural errors; per 1,000 fields; primary CI = cluster bootstrap by template family)

| system | subset | severity | errors/fields | per 1000 | cluster CI | Wilson CI | rule of 3 | label |
|---|---|---|---|---|---|---|---|---|
| rules | full_dev | critical | 0/7136 | 0.0 | [0.0, 0.0] | [0.0, 0.54] | 0.42 | IN-SAMPLE (DEV): the m3 rules and m4 checks were written and |
| rules | full_dev | major | 51/7136 | 7.15 | [2.49, 12.86] | [5.44, 9.38] |  | IN-SAMPLE (DEV): the m3 rules and m4 checks were written and |
| rules | full_dev | minor | 0/7136 | 0.0 | [0.0, 0.0] | [0.0, 0.54] | 0.42 | IN-SAMPLE (DEV): the m3 rules and m4 checks were written and |
| rules | full_dev | any | 51/7136 | 7.15 | [2.49, 12.86] | [5.44, 9.38] |  | IN-SAMPLE (DEV): the m3 rules and m4 checks were written and |
| rules | llm_subset | critical | 0/953 | 0.0 | [0.0, 0.0] | [0.0, 4.01] | 3.15 | IN-SAMPLE (DEV): the m3 rules and m4 checks were written and |
| rules | llm_subset | major | 4/953 | 4.2 | [0.0, 8.31] | [1.63, 10.74] |  | IN-SAMPLE (DEV): the m3 rules and m4 checks were written and |
| rules | llm_subset | minor | 0/953 | 0.0 | [0.0, 0.0] | [0.0, 4.01] | 3.15 | IN-SAMPLE (DEV): the m3 rules and m4 checks were written and |
| rules | llm_subset | any | 4/953 | 4.2 | [0.0, 8.31] | [1.63, 10.74] |  | IN-SAMPLE (DEV): the m3 rules and m4 checks were written and |
| llm | llm_subset | - | None/None |  | [None, None] | [None, None] |  | STALE: LLM outputs were made on pre-REFREEZE-1 data (D-120); |

## E1 ASR

| model | source | variant | voice | n | CER [boot CI] | negation recall |
|---|---|---|---|---|---|---|
| faster-whisper-small | tts | ALL_VARIANTS | ALL_VOICES | 324 | 1.2694 [1.2031, 1.3422] | 0/216 [0.000, 0.018] (0 of 216; upper ~3/N = 0.0139) |
| faster-whisper-small | tts | clean | mms_kan_base | 36 | 1.2731 [1.0801, 1.5067] | 0/24 [0.000, 0.138] (0 of 24; upper ~3/N = 0.1250) |
| faster-whisper-small | tts | pink_snr10 | mms_kan_base | 36 | 1.271 [1.0625, 1.496] | 0/24 [0.000, 0.138] (0 of 24; upper ~3/N = 0.1250) |
| faster-whisper-small | tts | pink_snr20 | mms_kan_base | 36 | 1.2714 [1.0752, 1.514] | 0/24 [0.000, 0.138] (0 of 24; upper ~3/N = 0.1250) |
| faster-whisper-small | tts | pink_snr5 | mms_kan_base | 36 | 1.2571 [1.0632, 1.4771] | 0/24 [0.000, 0.138] (0 of 24; upper ~3/N = 0.1250) |
| faster-whisper-small | tts | speed0.9 | mms_kan_base | 36 | 1.2686 [1.0593, 1.5034] | 0/24 [0.000, 0.138] (0 of 24; upper ~3/N = 0.1250) |
| faster-whisper-small | tts | speed1.1 | mms_kan_base | 36 | 1.2767 [1.0816, 1.5241] | 0/24 [0.000, 0.138] (0 of 24; upper ~3/N = 0.1250) |
| faster-whisper-small | tts | white_snr10 | mms_kan_base | 36 | 1.276 [1.0972, 1.5145] | 0/24 [0.000, 0.138] (0 of 24; upper ~3/N = 0.1250) |
| faster-whisper-small | tts | white_snr20 | mms_kan_base | 36 | 1.2695 [1.0803, 1.5101] | 0/24 [0.000, 0.138] (0 of 24; upper ~3/N = 0.1250) |
| faster-whisper-small | tts | white_snr5 | mms_kan_base | 36 | 1.2615 [1.0679, 1.4847] | 0/24 [0.000, 0.138] (0 of 24; upper ~3/N = 0.1250) |
| whisper-small-vaani-kannada | tts | ALL_VARIANTS | ALL_VOICES | 324 | 0.2489 [0.2324, 0.2654] | 72/216 [0.274, 0.399] |
| whisper-small-vaani-kannada | tts | clean | mms_kan_base | 36 | 0.2427 [0.1911, 0.3027] | 6/24 [0.120, 0.449] |
| whisper-small-vaani-kannada | tts | pink_snr10 | mms_kan_base | 36 | 0.2357 [0.1966, 0.2797] | 9/24 [0.212, 0.573] |
| whisper-small-vaani-kannada | tts | pink_snr20 | mms_kan_base | 36 | 0.2426 [0.1939, 0.2978] | 8/24 [0.180, 0.533] |
| whisper-small-vaani-kannada | tts | pink_snr5 | mms_kan_base | 36 | 0.2621 [0.2207, 0.3031] | 7/24 [0.149, 0.492] |
| whisper-small-vaani-kannada | tts | speed0.9 | mms_kan_base | 36 | 0.2306 [0.1851, 0.2826] | 9/24 [0.212, 0.573] |
| whisper-small-vaani-kannada | tts | speed1.1 | mms_kan_base | 36 | 0.2405 [0.1967, 0.2844] | 6/24 [0.120, 0.449] |
| whisper-small-vaani-kannada | tts | white_snr10 | mms_kan_base | 36 | 0.2703 [0.2259, 0.3143] | 8/24 [0.180, 0.533] |
| whisper-small-vaani-kannada | tts | white_snr20 | mms_kan_base | 36 | 0.2229 [0.187, 0.2604] | 9/24 [0.212, 0.573] |
| whisper-small-vaani-kannada | tts | white_snr5 | mms_kan_base | 36 | 0.2926 [0.2392, 0.3472] | 10/24 [0.245, 0.612] |

## E5 access matrix (m5)

| slice | n | unauthorized successes | unexpected denials |
|---|---|---|---|
| ALL=ALL | 1757 | 0/1642 [0.000, 0.002] (0 of 1642; upper ~3/N = 0.0018) | 0/115 [0.000, 0.032] (0 of 115; upper ~3/N = 0.0261) |
| layer=api | 852 | 0/815 [0.000, 0.005] (0 of 815; upper ~3/N = 0.0037) | 0/37 [0.000, 0.094] (0 of 37; upper ~3/N = 0.0811) |
| layer=db | 905 | 0/827 [0.000, 0.005] (0 of 827; upper ~3/N = 0.0036) | 0/78 [0.000, 0.047] (0 of 78; upper ~3/N = 0.0385) |

## E6 helper (m8, dev questions only)

| retriever | in-scope correct card | out-of-scope refused | dosing/diagnosis refused | answers cite card |
|---|---|---|---|---|
| tfidf | 7/20 [0.181, 0.567] | 18/18 [0.824, 1.000] | 8/8 [0.676, 1.000] | 7/7 [0.646, 1.000] |
| ollama | 10/20 [0.299, 0.701] | 18/18 [0.824, 1.000] | 8/8 [0.676, 1.000] | 10/10 [0.723, 1.000] |

## Frame overlap (D-90), from template text only

| template_split | n_template_turns | seen_in_dev | unseen | slot_only |
|---|---|---|---|---|
| dev | 98 | 86 | 0 | 12 |
| test | 83 | 15 | 57 | 11 |

## Notes

- Frame marker from TEMPLATE text only (data/templates); unit = template turn, not conversation turn. Dev templates are 'seen' by definition; the marker matters for the test split, where it slices results in the guarded eval-test run (D-90).
- E1 skipped 248 utterances: source_outside_scope
- E6: 68 m8 rows of the other split were dropped without scoring
