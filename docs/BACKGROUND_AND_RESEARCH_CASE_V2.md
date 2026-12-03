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
