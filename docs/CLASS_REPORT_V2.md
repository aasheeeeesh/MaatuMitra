# MaatuMitra — class submission, v2

15 November 2026 · Synthetic research prototype · Seven members · Five-minute presentation

## Abstract

MaatuMitra converts synthetic Kannada visit audio into an evidence-linked structured draft, then requires explicit review before physician saving. An ASHA worker has household scope, a pharmacist receives only the active patient's medication orders, and a researcher receives the consented pseudonymous export. We reuse a Kannada-adapted Whisper model, deterministic extraction/verification, JSON Schema and PostgreSQL row-level security. The contribution is a reproducible workflow and an empirical failure analysis, rather than a new speech model or an AMR treatment system.

The original experiment found lower character error for the Kannada-adapted model on eight paired synthetic files and no unauthorized successes in 1,642 expected-denial tests. The primary transcript-safety hypothesis failed: only 510/1,545 planted critical transcript errors were flagged. This successor adds real word timing, minimum-role interfaces, explicit audio-review attestation and a reject-only speech guard. Development-only decoder experiments and all negative findings are retained. No native Kannada speaker, clinical reviewer or real patient participated in the validation; those inputs remain future work.

## What changed in this revision

| Rubric area | Concrete improvement | Evidence available |
|---|---|---|
| Background /10 | Primary WHO/ICMR sources, a bounded AMR causal chain, comparison with existing tools | Research case below; linked source notes in deck |
| Hypothesis /10 | Original thresholds retained; paired DEV ablation, non-speech controls, uncertainty and explicit failed outcomes | Original hypothesis file; v2 protocol; raw decoder/risk tables |
| Dataset /10 | Complete mechanical label/split audit, dataset card, acoustic/exposure limitations, versioned regeneration of missing variants | 592 validated labels; audit and regeneration manifests |
| Feasibility /10 | Live audio flow, actual word timing, pharmacist/researcher screens, explicit audio attestation and speech rejection | Software tests, actual model/database workflow and role UI tests |
| Presentation /10 | Seven main slides plus five hidden appendices, timed seven-person script, code ownership study guide and viva answers | Live editable deck; rehearsal guide |

These are submission improvements, not awarded marks. A 47–48/50 target depends on the evaluator and the group's explanation. Passing a software test does not establish clinical safety, and a negative hypothesis is not concealed to seek a higher mark.

## Original hypotheses and unchanged results

| Hypothesis | Prespecified criterion | Frozen result | Conclusion |
|---|---|---|---|
| H1, primary | ≥95% critical-error catch, report Wilson lower bound; ≤20% clean-field flags | Catch 510/1,545 = 33.01%, 95% CI 30.71–35.39%; clean-field flags 212/1,016 = 20.87%, CI 18.48–23.47% | Failed |
| Rare errors | Wilson upper bound ≤1 escaped critical error per 1,000 fields | Post-hoc gold-text audit: 7 escaped critical fields/6,105; upper bound 2.3651/1,000 | Failed; not an audio-to-record safety estimate |
| H2, ASR | Candidate lower CER on same files; paired 95% CI excludes zero | Eight clean synthetic files: candidate mean CER 0.3184, baseline 1.0050; difference −0.6866, CI [−0.8538, −0.4944] | Met in this small synthetic subset |
| H3, access | Zero unauthorized successes in at least 500 automated cases | 1,757 total cases; 1,642 expected denials; 0 unauthorized successes, 0 unexpected denials, 0 integrity failures | Met in tested cases; rule-of-three bound ≈0.18% |
| H4, helper | ≥90% intended in-scope answers; ≥95% OOS refusal; 100% dose/diagnosis refusal; cite a card | Historical in-scope 6/10; OOS refusal 14/14; unsafe refusal 10/10 | In-scope criterion failed; exposed question set makes these exploratory |

The original extraction run used 264 gold-text conversations, not 264 audio recordings: 10 critical and 614 major errors across 6,105 evaluated fields. Original ASR exact recalls were drug 0/11, number 8/17, unit 5/15 and negation 5/9. CER can exceed 1 when insertions are numerous; 1−CER is not clinical accuracy.

## Successor DEV experiment

The fixed first comparison sampled nine DEV conversations, one from each category a–i (seed 20261115), each in clean and white-noise SNR 10 conditions. All runs use the same pinned Kannada model, CPU int8, two threads, temperature zero, no previous-text conditioning and real word timing. Two additional controls contain silence and white noise. The first three configurations were greedy, beam size 3 and beam size 3 with a fixed general glossary. VAD trimming was a documented DEV follow-up after control hallucinations were observed.

| Configuration | Speech files | Mean CER | Exact drug recall | Nonempty outputs on 2 controls | Median speech latency |
|---|---:|---:|---:|---:|---:|
| Greedy | 18 | 48.36% | 0/20 | 2/2 | 8.65 s |
| Beam 3 | 18 | 37.62% | 0/20 | 2/2 | 17.90 s |
| Beam 3 + general glossary | 18 | 87.69% | 0/20 | 2/2 | 14.25 s |
| Beam 3 + VAD trimming | 18 | 49.91% | 0/20 | 0/2 | 14.35 s |

Bootstrap by conversation averages the correlated clean/noisy pair before resampling. Beam 3 minus greedy mean CER difference was −0.1074, 95% CI [−0.3197, 0.0739], n=9: it does not exclude zero. This is DEV model selection, not a new held-out improvement claim. Detailed files preserve grapheme CER, WER, per-slice latency, unsupported critical mentions and counts. Beam 3 exact recall was numbers 16/26, units 10/22 and negation 6/12. Its word-timing coverage was 98.75% of output whitespace tokens; timing coverage is not timing accuracy.

Deployment uses beam 3, no glossary and no trimming. A bundled Silero detector rejects wholly undetected speech; recordings with detected speech go intact to the recognizer. In this DEV audit the guard accepted 18/18 speech files and rejected 2/2 controls. That tiny control set cannot establish real-world speech/noise detection performance. A low-volume or atypical recording may still be rejected. The API returns no record for empty recognition. No decoding option is permitted to bypass physician review.

## Confidence and safety interpretation

Actual model probabilities now reach the verifier through conservative Unicode alignment. They are uncalibrated proxies, not probabilities of clinical correctness. A partial or unmatched word retains null timing/confidence; C7 no longer describes unknown critical confidence as a pass.

A sequence-aligned DEV audit counts repeated token occurrences and keeps omitted/substituted reference critical tokens visible. For beam 3, 52/90 reference critical tokens were unmatched, while only three predicted critical tokens with a confidence were wrong by exact alignment. At the existing 0.6 heuristic, none of those three were flagged. A threshold study that only considers emitted words would hide the larger missing-word denominator. We therefore retain the explicit UNTUNED label and do not claim calibration from this small corpus.

Live ASR receives a separate root flag requiring audio review, with an explicit listen/check attestation before the UI enables confirmation. The server requires a physician resolution of this stored flag before saving. This is a human risk control; it is never included as improved automatic verifier recall. An automated test that supplies confirmations proves the save workflow, not human/clinical correctness. The group must not finalize a Kannada draft as clinically verified without someone able to check it.

## Data regeneration and reproducibility

The original v0.1.0-class-prototype release and its test results remain frozen. The v2 branch does not replace their hashes. Missing on-demand audio variants were regenerated from the stored clean synthetic WAVs: 855 rebuilt, 177 exact original hashes and 678 separately versioned outputs. Exact originals fill their original path. Outputs affected by the local DSP/FFmpeg implementation receive separate v2 paths and new SHA-256 values in results/v2/audio_regeneration.json. All indexed variants are locally available through either the original path or that explicit mapping; a v2 output is never passed off as byte-identical v1 evidence. These regenerated variants have not all been transcribed/evaluated.

Use the repository's locked dependencies and pinned model revisions. The source archive excludes secrets, model weights, database files and the large raw audio corpus. Regeneration needs the clean WAVs from the user's original snapshot; a fresh source-only checkout is sufficient for base software tests but not a claim of zero-download audio reproducibility. Existing synthetic-data/model licences remain applicable. No paid inference service is required.

## Implementation and feasibility

The local API validates synthetic-only consent, role, patient scope, PCM format, size and duration before transcription. It stores the encounter, raw audio, transcript, structured draft and server-generated verdict. Evidence uses exact Unicode code-point offsets; conservatively aligned model timestamps enable clip playback. Editing a structured draft requires a new server verification. A physician finalizes only after all current flags have explicit resolutions. Pharmacist activation is limited by facility and medication orders; failed patient switching clears the client view. Research exports use consent, pseudonyms and suppression; they are not proven anonymous.

The local shared-password synthetic account issuer is a demo identity mechanism, not a production login service. Records have an audit trail, but this project does not prove that trail is tamper-proof against database administrators. The policy and test cases share AI-assisted authorship; independent security review remains necessary. The bounded counselling helper returns draft cards or abstains. Its Kannada wording and lexicon are not approved clinical content.

## Verification for this revision

See results/v2/validation.json for the exact final commands, outcome, tested commit, test count and limitations. A skipped database or real-model test is not silently counted as passing. The real-model/database test checks unauthorized uploads, stored raw audio/transcript retrieval restrictions, draft status before approval, mandatory audio review, unresolved save refusal and saving after simulated explicit physician confirmations. Role UI tests use the actual local backend.

## Presentation and defence

Use only the seven main slides during the five minutes; reserve appendices for questions. Each of seven people has a timed section and a code study boundary. Demonstrate one prepared synthetic draft and one denied access. The DEV presentation example is selected for observable extracted fields; it is not a random accuracy sample. An initial DEV probe with no extracted items is retained in results/v2/demo_initial_empty_extraction.json. If displaying a precomputed draft, say so. If the live service fails, show the saved software workflow result and identify it as a recorded test result. Do not expose the password file, .env or tokens on the projector. The rehearsal guide contains scripts, study tasks, viva responses and a local-only demo setup.

## Remaining validation work

Native Kannada audio/reference review, independent speakers and new prospective wording, qualified clinical review of lexicon/cards, an independent access-policy review and a consented usability experiment. These are genuine evidence gaps. The class prototype is functional; its safety and clinical usefulness are not established. We have not measured reduced AMR, treatment quality, staff time savings, or patient outcomes.


---

# MaatuMitra: research case for the class submission

15 November 2026. Scope: a reproducible synthetic experiment and local prototype. Native Kannada/clinical review and a consented real-user study are future work. The earlier test results remain published, including failures.

## The AMR problem this project addresses

Antimicrobial resistance is a biological outcome, not a transcription metric. WHO identifies primary care as an important setting for appropriate antibiotic use and estimates that most antibiotic prescribing occurs there. This motivates studying documentation and communication at that level; it does not establish that a voice scribe reduces resistance. [WHO primary-care update, 23 April 2025](https://www.who.int/news/item/23-04-2025-strengthening-primary-health-care-to-address-antimicrobial-resistance).

India's ICMR AMR Surveillance Network provides an important national evidence base. Its 2024 report explicitly cautions that tertiary-hospital surveillance cannot be extrapolated to community AMR levels. We therefore do not use hospital resistance percentages as a measured burden for Kannada households or claim to estimate local resistance. [ICMR 2024 annual report, executive summary](https://www.icmr.gov.in/icmrobject/uploads/Report/1763981012_icmramrsnannualreport2024.pdf).

Our proposed contribution is narrower: preserve what was documented about antibiotic exposure and counselling while restricting who can see the record. A dropped negation could change “did not take an antibiotic” into “took an antibiotic”; a changed digit/unit can alter a recorded order. These are failure scenarios, not observed patient harms in this project. The intended causal pathway is accurate documentation -> possible stewardship review/communication -> possible behaviour change -> possible AMR benefit. Only the documentation/control stages are tested here; downstream clinical/educational/AMR effects are not measured.

## Why ordinary ASR accuracy is insufficient

A small edit count can hide a meaning-changing negation or number. Research on Whisper has documented invented speech and examined associations with non-vocal audio, motivating explicit non-speech controls and critical-term checks. Those findings concern the paper's sample and cannot be transferred as a Kannada error prevalence. [Koenecke et al., FAccT 2024, Careless Whisper](https://doi.org/10.1145/3630106.3658996).

Our original experiment distinguishes two fault locations: a wrong structured field with a correct transcript, and a corrupted transcript with a record that agrees with it. The verifier did well in the easier record-corruption setting but failed the primary transcript-error target. This demonstrates the limit of using the same transcript as both source and verification evidence. Mandatory human audio review is a separate risk control, not an automatic-error-recall improvement.

## Existing tools and our bounded contribution

| Established component/evidence | What it already provides | What this class experiment adds |
|---|---|---|
| Whisper/Kannada fine-tune and faster-whisper | Local recognition, decoding options, word timing/probability proxies | A paired synthetic evaluation with critical terms, noise, non-speech controls and explicit limits |
| OpenMRS | A mature role/privilege model for health records | A small isolated PostgreSQL policy experiment with reproducible denied-access cases |
| WHO AWaRe resources | Stewardship classification and evidence-based reference material | A bounded quote-a-card/refusal interface; our Kannada drafts are not approved translations |
| JSON Schema/PostgreSQL RLS | Standard contract and access primitives | Evidence-span tests, a physician save gate and a documented failure analysis |

Sources: [faster-whisper official implementation](https://github.com/SYSTRAN/faster-whisper), [OpenMRS user management](https://guide.openmrs.org/administering-openmrs/user-management-and-access-control/), [WHO AWaRe 2025 classification](https://www.who.int/publications/i/item/B09489). We reuse these components rather than claiming a new ASR architecture, a new AMR treatment or production EHR maturity.

## Research questions and outcomes

1. Can evidence-linked extraction and deterministic checks catch prespecified critical errors without excessive review burden? Original H1: >=95% catch rate, <=20% clean-field flags. Original target failed and remains unchanged.
2. Does a Kannada-adapted model improve paired character error rate over the baseline on the same synthetic files? Original H2 met on eight clean synthetic files, with a small-sample limitation.
3. Do the tested database/API policies prevent unauthorized access? Original H3 met in 1,642 expected-denial cases, with a finite-sample bound and no claim of complete security.
4. Can a bounded helper retrieve the intended card and refuse dose/diagnosis questions? Existing question inspection prevents treating the historical helper test as pristine. A clean future question set is needed.
5. Exploratory successor question: do beam search and a general glossary improve DEV transcription/critical terms without increasing unsupported mentions or non-speech hallucinations? Selection uses DEV only; larger prospective evaluation is separately labelled.

## What would make the claim stronger?

A trustworthy reference checked against actual Kannada audio, independent speakers, a prospective untouched dataset, independent policy review, qualified clinical review of content and a consented task-based usability study. The absence of those inputs limits the conclusions. We do not manufacture native validation or user-study results to compensate.

## Feasibility and governance boundaries

The prototype runs locally on CPU with no paid inference API. Drafts and evidence remain traceable; a physician explicitly reviews before final saving. ASHA workers have household scope; pharmacists see the active patient's orders; researchers see the consented pseudonymous export. Pseudonymous is not a claim of irreversible anonymity. The shared-password synthetic login issuer is a local demonstration mechanism, not a production identity system. Re-identification risks, independent security review and real deployment governance remain outside this class validation.

---

# Dataset card — MaatuMitra synthetic corpus

## Intended use

A class sandbox for testing transcription, extraction, verification and access-control behaviour. No patient data. Not for estimating disease prevalence, choosing treatment, validating clinical safety or evaluating real-world Kannada usability.

## Composition and provenance

- 592 conversations rendered from 59 templates, with a 34-drug lexicon and structured labels.
- DEV: 328 conversations, 12 template families; 173 with negation and 169 with Latin-script code switching.
- Original TEST: 264 conversations, 10 template families; 155 with negation and 180 code switched.
- Source/reference: machine-written synthetic script intent. The script is not independently verified against every TTS utterance. Kannada and clinical labels are not native/clinician-validated.
- MMS-TTS has one speaker. A pitch-shifted copy is a changed acoustic condition, not a genuinely independent speaker. Noise/speed variants of a sentence are correlated.
- Historical public FLEURS assets are retained as provenance; refreshed project ASR evaluations use synthetic speech only.

## Mechanical audit (post-publication)

The current audit is reproducible with `python -m integration.dataset_audit_v2`; raw outputs are under results/v2/.

- No shared conversation IDs or template-family IDs across DEV/TEST.
- All 592 gold.v2 records pass mechanical schema/evidence-span validation (zero invalid records).
- Frozen files on disk retain their expected hashes; no failed hash was changed.
- No exact normalised transcript duplicates cross the split. Template-family separation alone is still not a guarantee of lexical independence.
- Test-turn frames: 57 unseen, 15 reused from DEV, 11 slot-only. These are template turns, not conversations. Reused wording limits the strength of “unseen language” claims.
- The original-byte files still absent at 520 frozen test paths have separately versioned current-platform rebuilds. In total, 855 previously missing variants were regenerated: 177 matched their original hashes and 678 received v2 hashes, including platform-dependent DEV noise. All indexed variants are locally available through the original path or the v2 mapping; regenerated audio is not silently counted as a successful ASR test. See results/v2/audio_regeneration.json.

## Dataset units and metrics

Keep text conversations, audio variants, fields, planted mutations and access cases separate. A 264-conversation extraction result is not 264 real-audio ASR tests. Report each metric's own denominator and source. Bootstrap decoder differences by conversation so clean/noisy copies do not inflate the independent sample size. Report both mean CER and critical-term counts; do not convert 1-CER into “clinical accuracy.”

## Versioning, exposure and labels

The original test experiment is published and now exposed. It is retained unchanged for reproducibility, not reused as an untouched test after changes. New decoder choices use DEV only. Any further evaluation states whether it uses new audio, new wording, new speakers or merely a changed decoder on exposed material. New data and new frozen protocols receive their own version, hashes and exposure log.

## Licensing and consent

Synthetic participants are not real people and no real participant consent is claimed. Model/dataset/font licences are catalogued in docs/licences.md; unresolved terms are marked unverified. Public redistribution requires the owners' repository-licence decision and attention to third-party terms. No source or dataset ownership is transferred merely because it is used in this project.

## Known biases and necessary future review

Limited generated grammar, synthetic pronunciation, one underlying TTS speaker, template structural overlap, incomplete clinical diversity, exact-match spelling sensitivity and a shared AI-assisted authoring process. Native Kannada and qualified clinical review, independent speakers and a real consented user study remain future work. Human correction must create a reviewed revision; it must not silently relabel a frozen test result.
