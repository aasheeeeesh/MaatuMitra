# MaatuMitra — five-minute rehearsal and code study

Seven people, seven main slides. Appendices are only for questions. Suggested study ownership below is a preparation plan, not a claim about who originally wrote the code. Replace speaker numbers with your real names after everyone has studied their part.

## The five-minute schedule

| Person | Clock | Slide | Responsibility |
|---|---|---|---|
| 1 | 0:00–0:35 | 1 | Problem, AMR link and bounded contribution |
| 2 | 0:35–1:10 | 2 | Hypotheses, metrics and success thresholds |
| 3 | 1:10–1:45 | 3 | Dataset, splits, provenance and limitations |
| 4 | 1:45–2:20 | 4 | Architecture, evidence and role boundaries |
| 5 | 2:20–3:25 | 5 | One prepared draft and one denied access |
| 6 | 3:25–4:15 | 6 | Actual results, uncertainty and failed H1 |
| 7 | 4:15–5:00 | 7 | Feasibility, delivered improvements, future evidence |

## Speaking script

### Person 1 — 35 seconds

“MaatuMitra is our Kannada speech friend for clinic records and antibiotic-awareness counselling. WHO identifies primary care as an important setting for appropriate antibiotic use. We study an earlier step: preserving documentation and controlling access. A missed ‘not’ or a changed dose could alter a record. Our question is whether a voice workflow can preserve that meaning and keep it within the right role. This is a synthetic class experiment; we have not measured reduced antimicrobial resistance.”

### Person 2 — 35 seconds

“We fixed measurable hypotheses before the original test. H1 requires at least 95 percent critical-error detection with at most 20 percent clean-field flags. H2 compares the same audio using paired character-error differences and uncertainty. H3 requires zero unauthorized successes in at least 500 access tests. H4 measures card retrieval and refusal, including all dosing and diagnosis requests. Keeping these thresholds lets a negative result teach us something; we did not lower the targets after seeing results.”

### Person 3 — 35 seconds

“Our corpus contains 592 synthetic conversations from 59 templates, with a 34-drug lexicon. Development has 328 conversations; the original test has 264, separated by template family. The audit found no shared IDs, family IDs or exact normalized texts, although fifteen test turn frames reuse development wording. Noise and pitch variants do not create independent speakers. References express script intent and lack native audio review. We therefore report controlled synthetic performance, not real-world Kannada accuracy.”

### Person 4 — 35 seconds

“A synthetic recording reaches the authenticated local API, then Kannada ASR and structured extraction. Every extracted item points to exact transcript offsets. Word timing enables playback where alignment is available. Eight checks examine consistency, but all live ASR drafts also require explicit audio review. Only a physician can finalize a reviewed draft. PostgreSQL enforces household and facility scope. Pharmacists get active-patient medication orders; researchers get a consented pseudonymous view, which is not a guarantee of anonymity.”

### Person 5 — 65 seconds including clicks

Use the exact local demo record from the generated demo result. Keep a prepared draft open and a second browser session ready for P3, whose facility cannot open that record. If demonstrating fresh upload, start it before speaking; do not spend the minute waiting for inference.

- **2:20–2:30:** “This synthetic draft was transcribed locally. I’m showing a prepared result so we can inspect the review step.” Open its draft ID as P1. If it was freshly uploaded, say that instead.
- **2:30–2:45:** Point to transcript text, a structured field, its evidence and the audio player. “The evidence links the field to the recognized words, not automatically to clinical truth.”
- **2:45–3:05:** Show the unresolved audio-review row and disabled final approval. “The physician must check the source audio and resolve the current flags. Our software test simulates those confirmations; we do not claim native review.” Do not finalize a Kannada record as clinically checked.
- **3:05–3:25:** Switch to P3 and enter the exact same record ID. Show “not found.” “The API/database refuses this user; hiding a button is not the access control.”

If upload exceeds ten seconds, continue with the clearly identified prepared draft. If the service fails, show the saved software-test JSON and say that it is a recorded automated result. Never claim a fallback was live.

### Person 6 — 50 seconds

“On the original eight paired clean synthetic files, the Kannada-adapted model lowered mean character error from 100.5 to 31.8 percent, with a paired interval excluding zero. That is not clinical accuracy: exact medication recall was zero of eleven. Access tests had zero unauthorized successes in 1,642 expected denials, with an approximate upper bound of 0.18 percent for those cases. The primary safety hypothesis failed: only 510 of 1,545 planted critical transcript errors were caught, or 33 percent, with 20.9 percent clean-field flags. Agreement with a flawed transcript cannot certify what was spoken, which is why audio review remains mandatory.”

### Person 7 — 45 seconds

“The prototype now runs locally from audio to a database draft and an explicit physician save gate. We added real word timing, restricted pharmacist and researcher screens, and a guard against wholly undetected speech. Development experiments also exposed non-speech hallucinations and a harmful glossary prompt; we retained those results. No paid inference API is required. Next we need native Kannada audio references, independent speakers, qualified clinical content review and a consented usability study. Our class contribution is a reproducible workflow and measured failure analysis. Clinical safety and reduced antimicrobial resistance remain unproven.”

## Demo preparation

1. Open the workspace's `start-maatumitra.command` in the outputs folder. It preserves the existing project database. The UI is at http://127.0.0.1:8501 and API at http://127.0.0.1:8000.
2. Refresh the browser after the v2 update. Choose **P1 — physician** from the synthetic-account selector; use the private local password file already supplied. Keep that file off the projector and out of submissions.
3. Use the supplied synthetic demo WAV and the prepared draft ID from `MaatuMitra-v2-demo-result.json`. It remains a draft with no real clinical approval. The DEV example is deliberately selected to contain observable fields for demonstration, not to estimate average accuracy. The corresponding P3 read attempt is recorded as a denial.
4. Keep P3 in a separate session/browser profile. Enter the P1 draft ID to demonstrate denial. The project uses one shared synthetic demo password locally, but each account has a signed role/scope token.
5. Practice the pharmacist screen with the seeded active-patient ID in the demo result. Activate it and show orders only. The researcher account is **R1**; show pseudonymous consented rows and the absence of general record/audio browsing.
6. Keep a copy of the deck open before starting. The seven main slides total exactly five minutes; skip hidden appendices. A precomputed draft is a legitimate, explicitly labelled demonstration aid.

## Code study: one boundary per person

All paths in this section are relative to the source package's repository root. Read the functions, then follow one input through a test. Do not claim actual authorship from this study assignment.

| Person | Start here | Be able to explain | Practical check |
|---|---|---|---|
| 1 | `docs/BACKGROUND_AND_RESEARCH_CASE_V2.md`, `m8_helper/helper.py` | Why documentation relates to stewardship; why card quoting/refusal is bounded | Ask a dosing question; identify the refusal and card status |
| 2 | `docs/hypothesis.md`, `m7_eval/asr_metrics.py`, `m7_eval/stats.py` | CER numerator/denominator; paired bootstrap; Wilson interval; flag burden | Hand-calculate one short CER and explain why it can exceed 1 |
| 3 | `m1_data/audio_build.py`, `integration/dataset_audit_v2.py` | Template families, conversation vs audio units, clean/noisy correlation, v1/v2 hashes | Trace an audio ID into its reference, variant and regeneration row |
| 4 | `integration/live_app.py`, `m2_asr/asr/whisper_ct2.py`, `alignment.py` | Input checks, model settings, reject-only guard, exact offsets and null timing | Explain why accepted audio is not trimmed and unmatched words stay unknown |
| 5 | `m6_ui/app.py`, `m6_ui/review.py`, `m6_ui/gate.py` | Review state, edits/reverification, physician resolution and role UI | Demonstrate unresolved save, immutable saved state and unauthorized access |
| 6 | `m3_extract/rules.py`, `evidence.py`, `m4_verify/checks.py`, `integration/verifier_adapter.py` | Deterministic extraction; grounding vs spoken truth; C1–C8; human control | Trace a dose or negation error through evidence and a check |
| 7 | `m5_backend/app/main.py`, `m5_backend/migrations/020_rls.sql`, `integration/tests/test_live_audio_database.py` | Runtime DB role, forced RLS, stored verdict, audit trail and test limits | Show which server check refuses another facility, then explain simulated approval |

Everyone should also understand the common sequence:

```text
synthetic WAV → transcript.v1 → record.v2 → verdict.v1
             → reviewed database record
```

ASR is a neural model. Extraction and verification largely use explicit rules/lexicons. The bounded helper retrieves cards; it is not a free-form prescribing chatbot. Module names m1–m8 do not mean eight clinical decision-making AI agents run during a visit.

## Viva questions with defensible answers

**Why is this an AMR project if you did not measure resistance?** Documentation of antibiotic exposure and counselling is a possible upstream stewardship input. We evaluated that documentation/control mechanism. AMR benefit is a future hypothesis, not an outcome of this experiment.

**What is original?** The integration, exact evidence contracts, scope-enforced review workflow and controlled evaluation. We reuse speech models, PostgreSQL, JSON Schema and established stewardship references; we did not invent those components.

**How do you benchmark without a Kannada speaker?** Use known synthetic script references for mechanical CER/gCER/WER and critical-term comparisons. State that TTS may deviate from script intent, so these are provisional reference scores. Native checked audio is necessary for stronger spoken-language claims.

**Is 1−CER the transcription accuracy?** No. CER is (substitutions + deletions + insertions)/reference characters. Insertions can make it exceed 1; it weights all characters equally and does not measure clinical meaning.

**Why not rely on high confidence?** The probabilities are not clinically calibrated, and a dropped word has no emitted-word confidence. In the DEV beam-3 audit, 52/90 critical reference tokens were unmatched. High confidence on remaining words cannot repair those omissions.

**Why did H1 fail?** A record can faithfully reflect an already-wrong transcript. Text consistency detects some structured mistakes but cannot reconstruct speech that recognition omitted. We preserve the failed result and add an explicit human audio-review control.

**Does mandatory human review make H1 pass?** No. It is a separate workflow control. We never count the always-required manual-review flag as automatic critical-error detection.

**What do C1–C8 check?** C1 span grounding; C2 negation; C3 number/unit consistency; C4 dose/range rules; C5 look-alike/sound-alike names; C6 patient consistency; C7 ASR confidence/disagreement risk; C8 ambiguity. Read the registry for exact implementation and v2 field extensions. The root human-audio review requirement is an integration control labelled with C7, not a new empirical detector.

**Why did the glossary make things worse?** It changed decoding and performed worse on this small DEV sample. We reject it rather than asserting all vocabulary prompts improve transcription. We have no native explanation of every error.

**Why use a speech guard but not VAD trimming?** Both controls produced hallucinated words without a guard. Trimming worsened DEV speech CER. The deployed guard only rejects inputs with no detected speech, keeping accepted recordings intact. Two controls are insufficient to validate a speech detector in real clinics.

**How strong is “zero unauthorized successes”?** It applies to the tested case distribution. With 1,642 expected denials the rule-of-three upper bound is about 0.18%; it is not proof that an attacker can never find a bypass. No independent penetration test was performed.

**Why not just hide unauthorized records in the UI?** UI filtering is insufficient. The API and forced PostgreSQL row-level policies enforce scope on each request, including guessed record IDs. Pharmacist and researcher screens call restricted server views.

**Is research data anonymous?** It is consented and pseudonymous with suppression rules. Linkability and rare clinical combinations can still create risk. We do not claim irreversible anonymisation or legal compliance from this experiment.

**What if someone chooses “physician” on the page?** In live mode, account selection only chooses a public synthetic UUID. The API authenticates it and signs a role/scope token. Changing page state does not grant database permissions. The shared local demo password is not production identity management.

**What if the record is edited after verification?** A stored verdict applies to particular record content. Edits require server verification again; stale or unresolved verdicts cannot finalize the draft.

**Are the Kannada counselling cards approved?** No. They are draft class content. Clinical/native approval is future work. The helper demonstrates bounded retrieval and refusal; it must not be presented as approved clinical counselling.

**Does the number of tests prove safety?** No. Tests establish specified software behaviours. A real-model test with simulated physician confirmations proves the workflow, not language correctness, human review quality or clinical outcomes.

**Why use different template families if wording can overlap?** It reduces one form of leakage, but template IDs do not guarantee new wording. The audit found fifteen reused test turn frames; the report discloses this.

**Why are v2 audio hashes different?** DSP/FFmpeg/platform differences can change output bytes. We preserve frozen v1 hashes, identify exact rebuilds and give other outputs separate v2 paths/hashes. We do not silently rewrite a test set to make it pass.

**What would you do with another month?** First obtain native checked audio/reference pairs and qualified clinical content review, then freeze an independent prospective speaker/wording set. Next evaluate review burden and correction time with consented users, and seek an independent policy/security review. Select models/thresholds on DEV only.

## Rehearsal checks

Do three timed run-throughs: first check understanding, second practice exact clicks, third run all handoffs without interruption. Every member should answer at least one question outside their assigned module. Keep the live demo to one draft and one denial, and let the appendix carry numerical detail. State failed results plainly. Do not invent time savings, clinician endorsements, native validation, clinical safety or grade guarantees.
