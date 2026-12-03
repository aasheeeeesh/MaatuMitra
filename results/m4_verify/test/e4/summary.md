# E4 planted-mistake results (m4_verify)

Gold source: `results/m4_verify/test/gold_input`: 264 conversations loaded (0 files not in dev.txt, never opened). Lexicon: `data/lexicon/drugs.csv`. Seed 20261114, up to 200 injections per type (repeats of the same mutation are counted ONCE). C7 threshold 0.6 (UNTUNED placeholder (no DEV ASR run yet)). Verdicts validated against verdict.v1: 5464 (errors: 0).

PLANTED errors on SYNTHETIC text (not native-validated). Every proportion is k/n over UNIQUE mutations with a Wilson 95% CI in brackets. No clinical claim is made.

## Review burden on the SAME error-free records (read this next to every recall number)

| unit | n | flagged (any) | Wilson 95% CI | flagged excl. cannot_verify | Wilson 95% CI |
|---|---|---|---|---|---|
| record | 264 | 160 (0.6061) | [0.546, 0.6631] | 60 (0.2273) | [0.1808, 0.2815] |
| field | 1016 | 212 (0.2087) | [0.1848, 0.2347] | 71 (0.0699) | [0.0558, 0.0872] |

Flags on error-free records by check and reason code (cannot_verify = the rules cannot check this value; it is not evidence of an error):

`C2:uncoded` 55, `C4:cannot_verify:count_unit` 68, `C4:cannot_verify:liquid_strength` 16, `C4:cannot_verify:no_range` 57, `C4:cannot_verify:paediatric` 8, `C6:uncoded` 55, `C8:uncoded` 16

## Catch rate per planted type (unique mutations)

`caught` = a flag on the injected field; `detected` = such a flag that is not cannot_verify and is new compared with the error-free record; `to review` = any flag anywhere in the record.

| level | condition | type | n_unique | caught at field [CI] | detected [CI] | to review [CI] | injections |
|---|---|---|---|---|---|---|---|
| record | no_encounter_index | i wrong patient_ref | 200 | 0/200 [0.0, 0.0188] | 0/200 [0.0, 0.0188] | 110/200 [0.4808, 0.6174] | 200 |
| record | with_encounter_index | a negation drop | 179 | 179/179 [0.979, 1.0] | 179/179 [0.979, 1.0] | 179/179 [0.979, 1.0] | 200 |
| record | with_encounter_index | b negation add | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200 |
| record | with_encounter_index | c digit change | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200 |
| record | with_encounter_index | d digit-order swap | 192 | 192/192 [0.9804, 1.0] | 192/192 [0.9804, 1.0] | 192/192 [0.9804, 1.0] | 200 |
| record | with_encounter_index | e unit change | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200 |
| record | with_encounter_index | f drug swap (confusable) | 186 | 186/186 [0.9798, 1.0] | 186/186 [0.9798, 1.0] | 186/186 [0.9798, 1.0] | 200 |
| record | with_encounter_index | g frequency swap | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200 |
| record | with_encounter_index | h duration swap | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200 |
| record | with_encounter_index | i wrong patient_ref | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200 |
| transcript | oracle_second_transcript_upper_bound | a negation drop | 179 | 179/179 [0.979, 1.0] | 179/179 [0.979, 1.0] | 179/179 [0.979, 1.0] | 200 |
| transcript | oracle_second_transcript_upper_bound | b negation add | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200 |
| transcript | oracle_second_transcript_upper_bound | c digit change | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200 |
| transcript | oracle_second_transcript_upper_bound | d digit-order swap | 183 | 183/183 [0.9794, 1.0] | 183/183 [0.9794, 1.0] | 183/183 [0.9794, 1.0] | 200 |
| transcript | oracle_second_transcript_upper_bound | e unit change | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200 |
| transcript | oracle_second_transcript_upper_bound | f drug swap (confusable) | 183 | 183/183 [0.9794, 1.0] | 183/183 [0.9794, 1.0] | 183/183 [0.9794, 1.0] | 200 |
| transcript | oracle_second_transcript_upper_bound | g frequency swap | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200 |
| transcript | oracle_second_transcript_upper_bound | h duration swap | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] | 200 |
| transcript | text_only | a negation drop | 179 | 8/179 [0.0228, 0.0857] | 8/179 [0.0228, 0.0857] | 103/179 [0.5022, 0.6455] | 200 |
| transcript | text_only | b negation add | 200 | 31/200 [0.1114, 0.2116] | 31/200 [0.1114, 0.2116] | 124/200 [0.5511, 0.6844] | 200 |
| transcript | text_only | c digit change | 200 | 112/200 [0.4907, 0.627] | 47/200 [0.1816, 0.2984] | 156/200 [0.7176, 0.8318] | 200 |
| transcript | text_only | d digit-order swap | 183 | 160/183 [0.8185, 0.9148] | 121/183 [0.5899, 0.7258] | 174/183 [0.9092, 0.9739] | 200 |
| transcript | text_only | e unit change | 200 | 192/200 [0.9231, 0.9796] | 127/200 [0.5663, 0.6986] | 198/200 [0.9643, 0.9973] | 200 |
| transcript | text_only | f drug swap (confusable) | 183 | 0/183 [0.0, 0.0206] | 0/183 [0.0, 0.0206] | 130/183 [0.6409, 0.7712] | 200 |
| transcript | text_only | g frequency swap | 200 | 7/200 [0.0171, 0.0705] | 7/200 [0.0171, 0.0705] | 152/200 [0.6963, 0.8139] | 200 |
| transcript | text_only | h duration swap | 200 | 0/200 [0.0, 0.0188] | 0/200 [0.0, 0.0188] | 141/200 [0.6384, 0.7639] | 200 |

## Per field (unique mutations)

| level | condition | field | n_unique | caught at field [CI] | detected [CI] |
|---|---|---|---|---|---|
| record | no_encounter_index | patient_ref | 200 | 0/200 [0.0, 0.0188] | 0/200 [0.0, 0.0188] |
| record | with_encounter_index | dose_unit | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] |
| record | with_encounter_index | dose_value | 258 | 258/258 [0.9853, 1.0] | 258/258 [0.9853, 1.0] |
| record | with_encounter_index | drug | 186 | 186/186 [0.9798, 1.0] | 186/186 [0.9798, 1.0] |
| record | with_encounter_index | duration_days | 269 | 269/269 [0.9859, 1.0] | 269/269 [0.9859, 1.0] |
| record | with_encounter_index | frequency_per_day | 255 | 255/255 [0.9852, 1.0] | 255/255 [0.9852, 1.0] |
| record | with_encounter_index | negated | 257 | 257/257 [0.9853, 1.0] | 257/257 [0.9853, 1.0] |
| record | with_encounter_index | patient_ref | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] |
| record | with_encounter_index | present | 122 | 122/122 [0.9695, 1.0] | 122/122 [0.9695, 1.0] |
| transcript | oracle_second_transcript_upper_bound | dose_unit | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] |
| transcript | oracle_second_transcript_upper_bound | dose_value | 383 | 383/383 [0.9901, 1.0] | 383/383 [0.9901, 1.0] |
| transcript | oracle_second_transcript_upper_bound | drug | 183 | 183/183 [0.9794, 1.0] | 183/183 [0.9794, 1.0] |
| transcript | oracle_second_transcript_upper_bound | duration_days | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] |
| transcript | oracle_second_transcript_upper_bound | frequency_per_day | 200 | 200/200 [0.9812, 1.0] | 200/200 [0.9812, 1.0] |
| transcript | oracle_second_transcript_upper_bound | negated | 257 | 257/257 [0.9853, 1.0] | 257/257 [0.9853, 1.0] |
| transcript | oracle_second_transcript_upper_bound | present | 122 | 122/122 [0.9695, 1.0] | 122/122 [0.9695, 1.0] |
| transcript | text_only | dose_unit | 200 | 192/200 [0.9231, 0.9796] | 127/200 [0.5663, 0.6986] |
| transcript | text_only | dose_value | 383 | 272/383 [0.6628, 0.7534] | 168/383 [0.3898, 0.4887] |
| transcript | text_only | drug | 183 | 0/183 [0.0, 0.0206] | 0/183 [0.0, 0.0206] |
| transcript | text_only | duration_days | 200 | 0/200 [0.0, 0.0188] | 0/200 [0.0, 0.0188] |
| transcript | text_only | frequency_per_day | 200 | 7/200 [0.0171, 0.0705] | 7/200 [0.0171, 0.0705] |
| transcript | text_only | negated | 257 | 23/257 [0.0604, 0.1307] | 23/257 [0.0604, 0.1307] |
| transcript | text_only | present | 122 | 16/122 [0.0824, 0.2025] | 16/122 [0.0824, 0.2025] |

## Conditions

- `with_encounter_index`: record-level mutation, encounter index given (patient link checkable)
- `no_encounter_index`: record-level wrong patient_ref, no encounter index (known blind spot)
- `text_only`: ASR-like transcript edit; record agrees with the corrupted text; text-only checks
- `oracle_second_transcript_upper_bound`: same, plus C7 against the UNCORRUPTED gold text as second transcript: an UPPER BOUND (a real second ASR output has its own errors)

Transcript level: `text_only` = detectable by text-only checks; anything caught only under `oracle_second_transcript_upper_bound` NEEDS an audio/ASR cross-check, and that row is an UPPER BOUND (the second transcript is the uncorrupted gold text). C7 word confidence was not evaluated: synthetic injections have no real confidences and inventing them would be circular.

Drug swaps (type f) use only lexicon confusable pairs: 178 of 352 medication items have a drug with no listed confusable and are never swapped.

Per check: `per_check.csv` (unique mutations where the check flagged at the field / detected / was the only detector). Raw rows: `injection_results.jsonl`; logs: `injection_log_*.jsonl`.
