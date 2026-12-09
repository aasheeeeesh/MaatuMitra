# Study protocol: manual entry vs voice-assisted review

Frozen on 10 December 2026, before any participant session. If a rule changes after the first session, write the change, the date and the reason at the bottom of this file. Report the frozen and changed versions separately.

## Question

Can an ASHA worker turn a short household-visit recording into a correct, reviewable draft with less effort than entering the same visit manually?

## Two hypotheses

**H1: workflow.** On matched synthetic visits, a participant reaches a correct medicine draft faster with voice-assisted review than with manual entry, without accepting more wrong medicines or leaving more visits incomplete.

- Baseline: the same participant's manual-entry visits. There is no earlier human timing, so the baseline is collected in the same session.
- Evidence against H1:
  - for most participants, the median assisted time is not lower than their median manual time;
  - or the assisted final drafts contain more wrong medicine names than the manual ones;
  - or more assisted visits are left incomplete.
- Scope: a teammate or Kannada speaker can test navigation and listening. Only sessions with ASHA workers can support a claim about ASHA workers.

**H2: medicine matching.** Holding a single-drug name back when a combination medicine containing it was heard on the same words removes the known wrong prefill (amoxicillin instead of amoxicillin-clavulanate) without losing correct prefills.

- Baseline: the 10 December pipeline on the 160 development recordings had 94/200 correct prefills, 1 wrong prefill, 42 correct and 4 wrong suggestions, and 64 misses. See `../EVIDENCE-2026-12-10.md` for the rerun on this machine.
- Evidence against H2:
  - correct prefills drop;
  - wrong prefills do not drop;
  - correct names move from fields to "missed".
- On the 160 familiar recordings this is development evidence only, because the rule was written after the error was seen there. A test needs fresh recordings that name combination and single medicines, made after this date and scored with the same counts.

## Materials

- Seven fictional visits from the synthetic DEV set, as clean TTS audio. Answer keys come from `data/gold_v2` and stay on the server (`server/study_visits.json`).
- One practice visit: `m1-i5-002`, paracetamol 2.5 ml. It is used once per mode and not scored.
- Three matched pairs. Each pair has the same template family and the same number of medicines.

  | Pair | Visit A | Visit B | Why matched |
  |---|---|---|---|
  | P1 negated | m1-c3-007: amoxicillin-clavulanate, not finished | m1-c3-006: cotrimoxazole, stopped early | 1 medicine, negated, about 9.8 s |
  | P2 single dose | m1-h6-001: erythromycin 1 tablet | m1-h6-005: metronidazole 1 tablet | 1 medicine with a dose, about 12 s |
  | P3 two medicines | m1-g5-007: cephalexin 1 capsule, ibuprofen 200 mg | m1-g5-012: doxycycline 1 capsule, paracetamol 1 tablet | 2 medicines with doses, about 14.5 s |

- P1 visit A contains the known amoxicillin vs amoxicillin-clavulanate error. Whoever gets it in assisted mode shows whether a person spots the competing names.

## Assignment (implemented in `server/study.py`)

- Each participant does a practice visit and three scored visits in one mode, then the same in the other mode: eight tasks in total.
- Odd IDs (P01, P03 …) start with manual entry; even IDs start with assisted review.
- One visit of each pair goes to each mode, so nobody hears the same conversation twice. Which visit goes to which mode flips every two participants: P01–P02 use one assignment, P03–P04 the other, and so on.
- Participants are identified only by anonymous IDs. Their actual role is recorded: teammate, Kannada speaker, ASHA worker, nurse or doctor, or other.

## The task in both modes

The participant listens to the visit and produces medicine rows with these fields:

- name, from the same 34-name formulary;
- "NOT taken / stopped / advised against";
- dose value and unit.

"Whose medicine" is recorded but not scored, because the key has no such field.

- **Manual:** the rows start empty.
- **Assisted:** the app runs the local recognizer when the timer starts, so its processing time counts. Rows start with what the app filled. Possible names appear as cards the participant can keep, choose between or reject.

## One correctness rule for both modes

A draft is correct when all of the following hold:

- its medicine names equal the key exactly, with no missing, extra or duplicate names;
- each "NOT taken" matches the key's negation;
- each dose value and unit match whenever the key has a dose.

The server returns only "correct" or "not correct yet". It never says which item is wrong. A participant gets up to 3 checks. After the third failed check, or if they stop, the visit counts as incomplete.

## Measures recorded per task

| Measure | Definition |
|---|---|
| Time to a correct draft | Seconds from Start until the check that passes. Empty if never correct. |
| Total time | Seconds from Start until the task ends, whether correct or incomplete. |
| Errors at first check | Missed names, wrong names, negation errors and dose errors. |
| Final errors | The same counts on the final rows. Wrong names in the final rows are the "wrong medicines accepted". |
| Incomplete | The visit was never correct. |
| Assisted edits | Names changed, rows removed, rows added, status changes, dose changes, and suggestions left unresolved. |
| Event log | Every play, edit, keep and reject, with a time stamp. |

Export everything from `/api/study/observations.csv`, or the full events from `/api/study/observations.jsonl`.

## Analysis plan (small pilot)

- Report every participant's individual outcomes: a table with one row per task, plus each participant's paired difference (assisted median minus manual median).
- Count how many participants were faster with assistance, and the range of differences.
- Do not report p-values or percentages with fewer than 8 participants of the same role. State that the sample is too small to generalise.
- Report teammates, Kannada speakers and ASHA workers separately. Never pool roles.
- Report practice tasks separately; they are excluded from H1.
- Order effects: compare the first-mode and second-mode medians, and report them as a limitation.

## Changes after freezing

(none yet)
