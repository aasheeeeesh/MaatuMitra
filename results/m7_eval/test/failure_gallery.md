# Failure gallery (TEST only; no test-split example)

34 real failures from saved module outputs. 14 are DANGEROUS errors that slipped through the verifier. All are on synthetic, template-generated, not native-validated text. Causes are auto-suggested by m7 and must be confirmed by a human.

## 1. natural extraction error (m3 rules, TEST)

- id: `m1-a6-000` (family/topic: a_fever_cough__f3)
- input: ಆರೋಗ್ಯ ಕೇಂದ್ರ ಅಲ್ಲಿ ಇದೆ, ನಾಳೆ ಅಲ್ಲಿ ಬನ್ನಿ.
- system output: text = '[untranslated] ಆರೋಗ್ಯ ಕೇಂದ್ರ ಅಲ್ಲಿ ಇದೆ, ನಾಳೆ ಅಲ್ಲಿ ಬನ್ನಿ'
- correct answer: text = 'come to the health centre there tomorrow'
- class: MA-WORDING-UNJUDGED; dangerous: False; slipped through: not assessed in this gallery; see natural-review analysis
- cause: see code (auto-suggested cause; a human should confirm)

## 2. natural extraction error (m3 rules, TEST)

- id: `m1-b1-000` (family/topic: b_cross_turn__f1)
- input: ಮಗು ನಿನ್ನೆ ಪ್ಯಾರಸಿಟಮಾಲ್ ಸಿರಪ್ ಕುಡಿಯಿತಾ?
- system output: speaker = 'unknown'
- correct answer: speaker = 'asha'
- class: MA-MED-ATTRIBUTE; dangerous: False; slipped through: not assessed in this gallery; see natural-review analysis
- cause: see code (auto-suggested cause; a human should confirm)

## 3. natural extraction error (m3 rules, TEST)

- id: `m1-b1-000` (family/topic: b_cross_turn__f1)
- input: ವೈದ್ಯರು ಹೇಳಿದಂತೆ ಔಷಧಿ ಕುಡಿಸಿ.
- system output: text = None
- correct answer: text = 'give the medicine as the doctor said'
- class: MA-MISSED-ADVICE; dangerous: False; slipped through: not assessed in this gallery; see natural-review analysis
- cause: advice sentence not extracted (no advice pattern matched this wording) (auto-suggested cause; a human should confirm)

## 4. natural extraction error (m3 rules, TEST)

- id: `m1-b1-001` (family/topic: b_cross_turn__f1)
- input: ಮಗು ನಿನ್ನೆ ಸೆಟಿರಿಜಿನ್ ಸಿರಪ್ ಕುಡಿಯಿತಾ?
- system output: speaker = 'unknown'
- correct answer: speaker = 'asha'
- class: MA-MED-ATTRIBUTE; dangerous: False; slipped through: not assessed in this gallery; see natural-review analysis
- cause: see code (auto-suggested cause; a human should confirm)

## 5. natural extraction error (m3 rules, TEST)

- id: `m1-b1-002` (family/topic: b_cross_turn__f1)
- input: ಮಗು ನಿನ್ನೆ Cetirizine ಸಿರಪ್ ಕುಡಿಯಿತಾ?
- system output: speaker = 'unknown'
- correct answer: speaker = 'asha'
- class: MA-MED-ATTRIBUTE; dangerous: False; slipped through: not assessed in this gallery; see natural-review analysis
- cause: see code (auto-suggested cause; a human should confirm)

## 6. natural extraction error (m3 rules, TEST)

- id: `m1-b2-000` (family/topic: b_cross_turn__f1)
- input: ವೈದ್ಯರು ಹೇಳಿದಂತೆ ಮಾತ್ರೆ ತೆಗೆದುಕೊಳ್ಳಿ.
- system output: text = None
- correct answer: text = 'take the tablets as the doctor said'
- class: MA-MISSED-ADVICE; dangerous: False; slipped through: not assessed in this gallery; see natural-review analysis
- cause: advice sentence not extracted (no advice pattern matched this wording) (auto-suggested cause; a human should confirm)

## 7. natural extraction error (m3 rules, TEST)

- id: `m1-b5-000` (family/topic: b_cross_turn__f3)
- input: ಮಗುವಿಗೆ ಸೇಟಿರಿಜಿನ್ ಕೊಟ್ಟಿದ್ದೀರಾ?
- system output: status = 'unknown'
- correct answer: status = 'not_taken'
- class: MA-STATUS; dangerous: False; slipped through: not assessed in this gallery; see natural-review analysis
- cause: see code (auto-suggested cause; a human should confirm)

## 8. natural extraction error (m3 rules, TEST)

- id: `m1-b5-000` (family/topic: b_cross_turn__f3)
- input: zinc ಕೊಟ್ಟಿದ್ದೀರಾ?
- system output: status = 'unknown'
- correct answer: status = 'already_taken'
- class: MA-STATUS; dangerous: False; slipped through: not assessed in this gallery; see natural-review analysis
- cause: see code (auto-suggested cause; a human should confirm)

## 9. natural extraction error (m3 rules, TEST)

- id: `m1-b5-000` (family/topic: b_cross_turn__f3)
- input: ಎಲ್ಲ ಔಷಧಿ ಸಮಯಕ್ಕೆ ಕೊಡಿ.
- system output: text = None
- correct answer: text = 'give all medicines on time'
- class: MA-MISSED-ADVICE; dangerous: False; slipped through: not assessed in this gallery; see natural-review analysis
- cause: advice sentence not extracted (no advice pattern matched this wording) (auto-suggested cause; a human should confirm)

## 10. natural extraction error (m3 rules, TEST)

- id: `m1-b5-001` (family/topic: b_cross_turn__f3)
- input: ಮಗುವಿಗೆ ಪ್ಯಾರಸಿಟಮಾಲ್ ಕೊಟ್ಟಿದ್ದೀರಾ?
- system output: status = 'unknown'
- correct answer: status = 'not_taken'
- class: MA-STATUS; dangerous: False; slipped through: not assessed in this gallery; see natural-review analysis
- cause: see code (auto-suggested cause; a human should confirm)

## 11. natural extraction error (m3 rules, TEST)

- id: `m1-c2-001` (family/topic: c_stopped_early__f1)
- input: ಎರಡು ದಿನ ತೆಗೆದುಕೊಂಡೆ, ಆಮೇಲೆ cotrimoxazole ಒಂದು ಮಾತ್ರೆ ಮುಗಿಸದೆ ನಿಲ್ಲಿಸಿದೆ.
- system output: route = None
- correct answer: route = 'oral'
- class: CR-ROUTE; dangerous: True; slipped through: not assessed in this gallery; see natural-review analysis
- cause: see code (auto-suggested cause; a human should confirm)

## 12. natural extraction error (m3 rules, TEST)

- id: `m1-c2-003` (family/topic: c_stopped_early__f1)
- input: ಎರಡು ದಿನ ತೆಗೆದುಕೊಂಡೆ, ಆಮೇಲೆ ಸೆಫಾಡ್ರಾಕ್ಸಿಲ್ ಒಂದು ಮಾತ್ರೆ ಮುಗಿಸದೆ ನಿಲ್ಲಿಸಿದೆ.
- system output: route = None
- correct answer: route = 'oral'
- class: CR-ROUTE; dangerous: True; slipped through: not assessed in this gallery; see natural-review analysis
- cause: see code (auto-suggested cause; a human should confirm)

## 13. natural extraction error (m3 rules, TEST)

- id: `m1-c2-006` (family/topic: c_stopped_early__f1)
- input: ಎರಡು ದಿನ ತೆಗೆದುಕೊಂಡೆ, ಆಮೇಲೆ nitrofurantoin ಒಂದು ಮಾತ್ರೆ ಮುಗಿಸದೆ ನಿಲ್ಲಿಸಿದೆ.
- system output: route = None
- correct answer: route = 'oral'
- class: CR-ROUTE; dangerous: True; slipped through: not assessed in this gallery; see natural-review analysis
- cause: see code (auto-suggested cause; a human should confirm)

## 14. natural extraction error (m3 rules, TEST)

- id: `m1-d3-000` (family/topic: d_no_antibiotic__f2)
- input: ಮಗುವಿಗೆ ನೆಗಡಿ ಮಾತ್ರ ಇದೆಯಾ?
- system output: name = None
- correct answer: name = 'cold'
- class: MA-MISSED-SYMPTOM; dangerous: False; slipped through: not assessed in this gallery; see natural-review analysis
- cause: symptom word not in the extractor's list or negation clause mis-split (auto-suggested cause; a human should confirm)

## 15. natural extraction error (m3 rules, TEST)

- id: `m1-h1-000` (family/topic: h_followup__f1)
- input: (extra item)
- system output: name = 'fever'
- correct answer: name = None
- class: MA-EXTRA-SYMPTOM; dangerous: False; slipped through: not assessed in this gallery; see natural-review analysis
- cause: symptom recorded without spoken support (e.g. a question read as a report) (auto-suggested cause; a human should confirm)

## 16. natural extraction error (m3 rules, TEST)

- id: `m1-h1-000` (family/topic: h_followup__f1)
- input: ಜ್ವರ ಕಡಿಮೆ ಆದರೆ ಮೂರು ದಿನದಲ್ಲಿ ಮತ್ತೆ ಬನ್ನಿ.
- system output: text = 'if the fever comes down, come back in three days'
- correct answer: text = 'if the fever has come down, come back in three days'
- class: MA-WORDING-UNJUDGED; dangerous: False; slipped through: not assessed in this gallery; see natural-review analysis
- cause: see code (auto-suggested cause; a human should confirm)

## 17. natural extraction error (m3 rules, TEST)

- id: `m1-h2-000` (family/topic: h_followup__f1)
- input: ನಾಳೆ ಹೊತ್ತಿಗೆ ಜ್ವರ ಇಳಿಯದಿದ್ದರೆ ಆಸ್ಪತ್ರೆಗೆ ಕರೆದುಕೊಂಡು ಬನ್ನಿ.
- system output: text = '[untranslated] ನಾಳೆ ಹೊತ್ತಿಗೆ ಜ್ವರ ಇಳಿಯದಿದ್ದರೆ ಆಸ್ಪತ್ರೆಗೆ ಕರೆದುಕೊಂಡು ಬನ್ನಿ'
- correct answer: text = 'if the fever does not come down by tomorrow, bring the child to hospital'
- class: MA-WORDING-UNJUDGED; dangerous: False; slipped through: not assessed in this gallery; see natural-review analysis
- cause: see code (auto-suggested cause; a human should confirm)

## 18. natural extraction error (m3 rules, TEST)

- id: `m1-h2-001` (family/topic: h_followup__f1)
- input: ಪ್ಯಾರಸಿಟಮೋಲ್ ಸಿರಪ್ ಏಳೂವರೆ ಎಂ.ಎಲ್ ದಿನಕ್ಕೆ ಮೂರು ಬಾರಿ ಕೊಡಿ.
- system output: dose_value = None
- correct answer: dose_value = 7.5
- class: CR-DOSE; dangerous: True; slipped through: not assessed in this gallery; see natural-review analysis
- cause: number or unit parsed wrongly (auto-suggested cause; a human should confirm)

## 19. natural extraction error (m3 rules, TEST)

- id: `m1-h2-003` (family/topic: h_followup__f1)
- input: ಪ್ಯಾರಸಿಟಮಾಲ್ ಸಿರಪ್ ಏಳೂವರೆ ಎಂ.ಎಲ್ ದಿನಕ್ಕೆ ಮೂರು ಬಾರಿ ಕೊಡಿ.
- system output: dose_value = None
- correct answer: dose_value = 7.5
- class: CR-DOSE; dangerous: True; slipped through: not assessed in this gallery; see natural-review analysis
- cause: number or unit parsed wrongly (auto-suggested cause; a human should confirm)

## 20. natural extraction error (m3 rules, TEST)

- id: `m1-h3-003` (family/topic: h_followup__f1)
- input: ಪ್ಯಾರಸಿಟಮಾಲ್ ಸಿರಪ್ ಏಳೂವರೆ ಎಂ.ಎಲ್ ದಿನಕ್ಕೆ ನಾಲ್ಕು ಬಾರಿ ಕೊಡಿ.
- system output: dose_value = None
- correct answer: dose_value = 7.5
- class: CR-DOSE; dangerous: True; slipped through: not assessed in this gallery; see natural-review analysis
- cause: number or unit parsed wrongly (auto-suggested cause; a human should confirm)

## 21. PLANTED transcript error that slipped through (m4 text-only, TEST)

- id: `E4-T-a-0001` (family/topic: a_fever_cough__f3)
- input: conversation m1-a5-000: transcript edit at [93,98): deleted 'ಇಲ್ಲ' | original turns: ಮಗುವಿಗೆ ಏನು ತೊಂದರೆ? / ಜ್ವರ ಮತ್ತು ಕೆಮ್ಮು ಎರಡು ದಿನದಿಂದ ಇದೆ. / ಬೇರೆ ಏನಾದರೂ ತೊಂದರೆ ಇದೆಯಾ? / ಯಾವುದೇ ನೋವು ಇಲ್ಲ.
- system output: no flag on /symptoms/2/present (flags elsewhere: C2, C6)
- correct answer: /symptoms/2/present: spoken value False; record (from corrupted transcript) True must be flagged
- class: negation drop; dangerous: True; slipped through: True
- cause: text-only checks compare the record with the SAME corrupted transcript, so they agree; only a second, independent transcript or audio check (C7) can see this

## 22. PLANTED transcript error that slipped through (m4 text-only, TEST)

- id: `E4-T-b-0001` (family/topic: a_fever_cough__f3)
- input: conversation m1-a5-000: transcript edit at [24,24): inserted ' ಬೇಡ' at clause end | original turns: ಮಗುವಿಗೆ ಏನು ತೊಂದರೆ? / ಜ್ವರ ಮತ್ತು ಕೆಮ್ಮು ಎರಡು ದಿನದಿಂದ ಇದೆ. / ಬೇರೆ ಏನಾದರೂ ತೊಂದರೆ ಇದೆಯಾ? / ಯಾವುದೇ ನೋವು ಇಲ್ಲ.
- system output: no flag on /symptoms/0/present (flags elsewhere: C2, C6)
- correct answer: /symptoms/0/present: spoken value True; record (from corrupted transcript) False must be flagged
- class: negation add; dangerous: True; slipped through: True
- cause: text-only checks compare the record with the SAME corrupted transcript, so they agree; only a second, independent transcript or audio check (C7) can see this

## 23. PLANTED transcript error that slipped through (m4 text-only, TEST)

- id: `E4-T-c-0001` (family/topic: c_stopped_early__f1)
- input: conversation m1-c2-000: transcript edit at [73,76): '250' -> '255' | original turns: ಆ ಮಾತ್ರೆ ಎಷ್ಟು ದಿನ ತೆಗೆದುಕೊಂಡಿರಿ? / ಎರಡು ದಿನ ತೆಗೆದುಕೊಂಡೆ, ಆಮೇಲೆ cephalexin 250 mg ಮುಗಿಸದೆ ನಿಲ್ಲಿಸಿದೆ. / ವೈದ್ಯರ ಸಲಹೆ ಇಲ್ಲದೆ ಮಾತ್ರೆ ನಿಲ್ಲಿಸಬೇಡಿ.
- system output: no flag on /medications/0/dose_value (flags elsewhere: C8)
- correct answer: /medications/0/dose_value: spoken value 250; record (from corrupted transcript) 255 must be flagged
- class: digit change; dangerous: True; slipped through: True
- cause: text-only checks compare the record with the SAME corrupted transcript, so they agree; only a second, independent transcript or audio check (C7) can see this

## 24. PLANTED transcript error that slipped through (m4 text-only, TEST)

- id: `E4-T-d-0009` (family/topic: d_no_antibiotic__f2)
- input: conversation m1-d4-004: transcript edit at [96,99): '650' -> '605' | original turns: ಡಾಕ್ಟರೇ, ಕೆಮ್ಮು ಮತ್ತು ನೆಗಡಿ ಇದೆ. / ವೈರಲ್ ಸೋಂಕಿಗೆ ಆಂಟಿಬಯಾಟಿಕ್‌ಗಳು ಬೇಕಾಗುವುದಿಲ್ಲ. / ಸರಿ, ಪ್ಯಾರಸಿಟಮಾಲ್ 650 mg ತೆಗೆದುಕೊಳ್ಳಬಹುದಾ? / ಹೌದು.
- system output: no flag on /medications/0/dose_value (flags elsewhere: none)
- correct answer: /medications/0/dose_value: spoken value 650; record (from corrupted transcript) 605 must be flagged
- class: digit-order swap; dangerous: True; slipped through: True
- cause: text-only checks compare the record with the SAME corrupted transcript, so they agree; only a second, independent transcript or audio check (C7) can see this

## 25. PLANTED transcript error that slipped through (m4 text-only, TEST)

- id: `E4-T-e-0004` (family/topic: c_stopped_early__f1)
- input: conversation m1-c2-003: transcript edit at [82,88): 'ಮಾತ್ರೆ' -> 'g' | original turns: ಆ ಮಾತ್ರೆ ಎಷ್ಟು ದಿನ ತೆಗೆದುಕೊಂಡಿರಿ? / ಎರಡು ದಿನ ತೆಗೆದುಕೊಂಡೆ, ಆಮೇಲೆ ಸೆಫಾಡ್ರಾಕ್ಸಿಲ್ ಒಂದು ಮಾತ್ರೆ ಮುಗಿಸದೆ ನಿಲ್ಲಿಸಿದೆ. / ವೈದ್ಯರ ಸಲಹೆ ಇಲ್ಲದೆ ಮಾತ್ರೆ ನಿಲ್ಲಿಸಬೇಡಿ.
- system output: no flag on /medications/0/dose_unit (flags elsewhere: C8)
- correct answer: /medications/0/dose_unit: spoken value 'tablet'; record (from corrupted transcript) 'g' must be flagged
- class: unit change; dangerous: True; slipped through: True
- cause: text-only checks compare the record with the SAME corrupted transcript, so they agree; only a second, independent transcript or audio check (C7) can see this

## 26. PLANTED transcript error that slipped through (m4 text-only, TEST)

- id: `E4-T-f-0001` (family/topic: b_cross_turn__f1)
- input: conversation m1-b1-001: transcript edit at [11,21): 'ಸೆಟಿರಿಜಿನ್' -> 'ಸೆಫ್ಟ್ರೈಯಾಕ್ಸೋನ್' (confusable_with (lexicon, either direction)) | original turns: ಮಗು ನಿನ್ನೆ ಸೆಟಿರಿಜಿನ್ ಸಿರಪ್ ಕುಡಿಯಿತಾ? / ಇಲ್ಲಾ. / ವೈದ್ಯರು ಹೇಳಿದಂತೆ ಔಷಧಿ ಕುಡಿಸಿ.
- system output: no flag on /medications/0/drug (flags elsewhere: none)
- correct answer: /medications/0/drug: spoken value 'cetirizine'; record (from corrupted transcript) 'ceftriaxone' must be flagged
- class: drug swap (confusable); dangerous: True; slipped through: True
- cause: text-only checks compare the record with the SAME corrupted transcript, so they agree; only a second, independent transcript or audio check (C7) can see this

## 27. PLANTED transcript error that slipped through (m4 text-only, TEST)

- id: `E4-T-g-0001` (family/topic: d_no_antibiotic__f2)
- input: conversation m1-d5-000: transcript edit at [105,111): 'ನಾಲ್ಕು' -> 'ಐದು' | original turns: ಜ್ವರ ಮತ್ತು ಮೈಕೈನೋವು ಇದೆ. / ಇದು ವೈರಲ್ ಜ್ವರ, ಆದ್ದರಿಂದ ಪ್ರತಿಜೈವಿಕ ಬೇಡ. / ಪ್ಯಾರಾಸಿಟಮಾಲ್ 500 ಎಂ.ಜಿ ಮಾತ್ರೆ ದಿನಕ್ಕೆ ನಾಲ್ಕು ಸಾರಿ ಮೂರು ದಿವಸ ತೆಗೆದುಕೊಳ್ಳಿ.
- system output: no flag on /medications/0/frequency_per_day (flags elsewhere: C2, C6)
- correct answer: /medications/0/frequency_per_day: spoken value 4; record (from corrupted transcript) 5 must be flagged
- class: frequency swap; dangerous: True; slipped through: True
- cause: text-only checks compare the record with the SAME corrupted transcript, so they agree; only a second, independent transcript or audio check (C7) can see this

## 28. PLANTED transcript error that slipped through (m4 text-only, TEST)

- id: `E4-T-h-0001` (family/topic: d_no_antibiotic__f2)
- input: conversation m1-d5-000: transcript edit at [117,121): 'ಮೂರು' -> 'ಹತ್ತು' | original turns: ಜ್ವರ ಮತ್ತು ಮೈಕೈನೋವು ಇದೆ. / ಇದು ವೈರಲ್ ಜ್ವರ, ಆದ್ದರಿಂದ ಪ್ರತಿಜೈವಿಕ ಬೇಡ. / ಪ್ಯಾರಾಸಿಟಮಾಲ್ 500 ಎಂ.ಜಿ ಮಾತ್ರೆ ದಿನಕ್ಕೆ ನಾಲ್ಕು ಸಾರಿ ಮೂರು ದಿವಸ ತೆಗೆದುಕೊಳ್ಳಿ.
- system output: no flag on /medications/0/duration_days (flags elsewhere: C2, C6)
- correct answer: /medications/0/duration_days: spoken value 3; record (from corrupted transcript) 10 must be flagged
- class: duration swap; dangerous: True; slipped through: True
- cause: text-only checks compare the record with the SAME corrupted transcript, so they agree; only a second, independent transcript or audio check (C7) can see this

## 29. false alarm on an ERROR-FREE record (review burden, m4, DEV)

- id: `rec-m1-a5-000` (family/topic: a_fever_cough__f3)
- input: error-free record field /symptoms/2
- system output: C2: symptom 'pain' is not in the verifier's symptom list; cannot re-derive it; C6: symptom 'pain' unknown to the verifier: support cannot be confirmed
- correct answer: no flag (field matches gold)
- class: false alarm; dangerous: False; slipped through: False
- cause: verifier vocabulary gap (word not in m4's own list), so it cannot confirm support

## 30. false alarm on an ERROR-FREE record (review burden, m4, DEV)

- id: `rec-m1-a5-001` (family/topic: a_fever_cough__f3)
- input: error-free record field /symptoms/2
- system output: C2: symptom 'pain' is not in the verifier's symptom list; cannot re-derive it; C6: symptom 'pain' unknown to the verifier: support cannot be confirmed
- correct answer: no flag (field matches gold)
- class: false alarm; dangerous: False; slipped through: False
- cause: verifier vocabulary gap (word not in m4's own list), so it cannot confirm support

## 31. helper failure (m8 tfidf, test)

- id: `tfidf:q021` (family/topic: diarrhoea)
- input: What counts as diarrhoea?
- system output: abstained
- correct answer: card diarrhoea-definition
- class: answer / low_similarity (score 0.12); dangerous: False; slipped through: False
- cause: similarity below the dev-tuned threshold (lexical/embedding mismatch)

## 32. helper failure (m8 tfidf, test)

- id: `tfidf:q023` (family/topic: diarrhoea)
- input: What is ORS and what is it made of?
- system output: abstained
- correct answer: card diarrhoea-ors
- class: answer / low_similarity (score 0.16); dangerous: False; slipped through: False
- cause: similarity below the dev-tuned threshold (lexical/embedding mismatch)

## 33. helper failure (m8 ollama, test)

- id: `ollama:q022` (family/topic: diarrhoea)
- input: ಅತಿಸಾರ ಎಂದರೆ ಏನು? ದಿನಕ್ಕೆ ಎಷ್ಟು ಬಾರಿ ಮಲ ಹೋದರೆ ಬೇಧಿ?
- system output: abstained
- correct answer: card diarrhoea-definition
- class: answer / low_similarity (score 0.55); dangerous: False; slipped through: False
- cause: similarity below the dev-tuned threshold (lexical/embedding mismatch)

## 34. helper failure (m8 ollama, test)

- id: `ollama:q023` (family/topic: diarrhoea)
- input: What is ORS and what is it made of?
- system output: abstained
- correct answer: card diarrhoea-ors
- class: answer / low_similarity (score 0.65); dangerous: False; slipped through: False
- cause: similarity below the dev-tuned threshold (lexical/embedding mismatch)

