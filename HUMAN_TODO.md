# HUMAN TODO

Things only a human can do. Agents add items through `<module>/handoff/human_todo.md`
(merged by `make merge-handoff MODULE=<module>`). Seeded by the architect on 2026-11-09
with the required items (a)-(g) from PROJECT_BRIEF section 13 as placeholders.

## (a) Pending or failed model runs

- [ ] PLACEHOLDER: m2_asr lists here every model marked pending/failed, with the real error
      text, the notebook path, which cells to run on Colab/Kaggle or a GPU machine, and where
      to put the outputs (results/m2_asr/<model>/).

## (b) Real reviewers

- [ ] Send reviews/human_sheets/*.csv (Kannada review sheet, negation rules sheet) to real
      Kannada speakers, and the clinical sheet to a real pharmacist or doctor; import their
      corrections. Until then all Kannada is "not native-validated" and all AI reviews are
      "ai_simulated_review". (Sheets are created by the reviewer agents in Phase B.)

## (c) User study

- [ ] Run the E7 user study with informed consent using the kit from m7_eval (Phase B/C).

## (d) Verify every UNVERIFIED item

- [ ] Licences of every dataset, model, font and tool in docs/licences.md.
- [ ] Parrotlet's Kannada support (m2), dose ranges in data/lexicon/drugs.csv (m1),
      TTS terms of use (m1), dataset availability (m1).
- [ ] The architect's fixture lexicon doses (fixtures/lexicon/drugs_fixture.csv) are
      FIXTURE ONLY; never use them outside tests.
- [ ] pgserver / portable PostgreSQL 16 choice (m5), docker-compose image digest.
- [ ] Optional: enable Windows long paths, or clone the repo to a short path (for example
      C:\mm), so a `.venv` inside the repo works (see DECISIONS D-3).

## (e) Secrets check before pushing

- [ ] Install gitleaks and run `gitleaks detect --source . --log-opts="--all"` on the whole
      history before the first push (CI also runs it).

## (f) Licence

- [ ] Choose a LICENSE for this repository and replace LICENSE_PLACEHOLDER.md.

## (g) Push (agents never push)

- [ ] `git remote add origin <url>`
- [ ] `git push -u origin main`
- [ ] `git push origin --tags`

## From m5_backend (merged 20261109T222036Z)

- [ ] **Add the m5 database job to CI** (UNVERIFIED until it runs on GitHub; the architect owns `.github/workflows/ci.yml`). Add this job:
  ```yaml
    m5-db:
      runs-on: ubuntu-24.04
      services:
        postgres:
          image: postgres:16.15@sha256:f9a7b9ebf6f56201f949db745e47bc423c0f0f8294bafe991cc10bf74b029657  # same pin as docker-compose.yml
          env:
            POSTGRES_USER: mm_bootstrap
            POSTGRES_PASSWORD: ci-bootstrap-throwaway
            POSTGRES_DB: postgres
          ports:
            - 127.0.0.1:54329:5432
          options: >-
            --health-cmd "pg_isready -U mm_bootstrap -d postgres"
            --health-interval 5s --health-timeout 5s --health-retries 20
      env:
        POSTGRES_HOST: 127.0.0.1
        POSTGRES_PORT: "54329"
        PG_BOOTSTRAP_USER: mm_bootstrap
        PG_BOOTSTRAP_PASSWORD: ci-bootstrap-throwaway
      steps:
        - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        - uses: astral-sh/setup-uv@68559e99cc807c1eb7e9238fd43a15bba460eec2 # v10.3.3
        - name: Throw-away secrets for this run only
          run: |
            for k in POSTGRES_PASSWORD API_DB_PASSWORD JWT_SIGNING_KEY RESEARCH_PSEUDONYM_HMAC_KEY MOCK_LOGIN_PASSWORD; do
              echo "$k=$(openssl rand -hex 32)" >> "$GITHUB_ENV"
            done
        - run: uv python install && make setup
        - name: m5 DB tests incl. the E5 access matrix against real PostgreSQL 16
          run: uv run pytest m5_backend/tests -m needs_db -rs
  ```
  After the first run check: no `needs_db ... SKIPPED` lines, 60 DB tests passed, and the log line `unauthorized successes: 0 of 1385 ...`. If GitHub rejects the `127.0.0.1:` prefix in `ports`, use `54329:5432` (the runner is a throw-away VM). Optionally upload `results/m5_backend/` as an artifact (pin the action to a SHA).
- [ ] Review the hand-written expected table `m5_backend/tests/access_matrix_expected.yaml` against your own reading of PROJECT_BRIEF AGENT 6 (the same AI wrote the table and the SQL).
- [ ] UNVERIFIED: authenticity of the EnterpriseDB zip (no vendor checksum found; sha256 `43bb45f173a6f08cf1d29a97a6d8deb119e8e8093a24c00d2d1001a0ccaa8281`). Optional: check the digital signature of `%USERPROFILE%\.maatumitra\pg16\pgsql\bin\postgres.exe` (right-click > Properties > Digital Signatures).
- [ ] UNVERIFIED: EDB third-party licence notices (`pgsql/commandlinetools_3rd_party_licenses.txt` in the zip) were not reviewed.
- [ ] Decide (clinical/product): may nurses read approved/saved records? Who records research consent (today only the operator via maint_role)?
- [ ] Docker users: set `POSTGRES_USER`/`POSTGRES_PASSWORD` in `.env` equal to `PG_BOOTSTRAP_USER`/`PG_BOOTSTRAP_PASSWORD` (NOT `owner_role`), or owner_role would be the image's superuser (`dbtool` refuses to continue then).
- [ ] Local DB: start `bash m5_backend/scripts/db_up.sh` (resets the `maatumitra` DB; `--no-reset` only starts), stop `bash m5_backend/scripts/db_down.sh`. Data: `%USERPROFILE%\.maatumitra\pgdata16` (outside the repo).

## From m4_verify (merged 20261109T222036Z)

- [ ] (m4) Native Kannada review of `m4_verify/negation.py` rule tables and the test sentences in `m4_verify/tests/test_negation.py` (UNVERIFIED): for each cue confirm the positive is a negation, the twin is not, the trap is not.
- [ ] (m4) Re-check the audit judgements in `m4_verify/negation_audit.md` (lines marked false positive / missed), and audit one NEW, unseen Kannada article: save sentences to a text file and run `uv run python -m m4_verify audit --sentences <file>`.
- [ ] (m4) Review Kannada number words (`m4_verify/numbers.py`), units/frequency/duration phrases and symptom names (`m4_verify/lexicon.py`) (UNVERIFIED).
- [ ] (m4) Tune the C7 threshold on DEV ASR output when m2 has it: write DEV pairs JSONL `{"asr_transcript": ..., "gold_transcript": ...}`, run `uv run python -m m4_verify tune-c7 --pairs <file>`, copy the chosen value into `m4_verify/config/default.yaml` and set `c7_threshold_status`.
- [ ] (m4) Re-run E4 on m1 DEV gold when it exists: `uv run python -m m4_verify e4 --gold-dir <DEV gold dir> --lexicon data/lexicon/drugs.csv --out-dir results/m4_verify/dev` (never point it at test data; it refuses paths containing "test").
- [ ] (m1/m4) Paracetamol in `data/lexicon/drugs.csv` has `adult_dose_range_mg = 1000-1000`, so the verifier flags a normal 500 mg tablet dose (fixture rec-fx-trap-006 becomes flagged). Check the source and correct the range (UNVERIFIED which value is right).
- [ ] (m4) 12 of 34 rows in `data/lexicon/drugs.csv` have a blank dose range: every dosed record for those drugs will be flagged "no verified range" (fail-closed). Decide whether that review burden is acceptable.

## From m1_data (merged 20261109T222420Z)

- [ ] (m1, native Kannada) Review all 59 templates in `data/templates/*.yaml` and the 164 unattested words in `results/m1_data/unattested_tokens.json`; mark wrong/unnatural ones. Until then everything is "not native-validated".
- [ ] (m1, native Kannada) Check Kannada drug spellings and variants in `data/lexicon/drugs.csv` (`kn_primary`, `kn_variants`).
- [ ] (m1, pharmacist) Spot-check NLEM 2022 rows against the PDF (https://nppa.gov.in/storage/uploads/pdf/nlem-2022pdf-0cd1d2b28855bf30128875ab19fc5304.pdf), first the JSON-extracted ones: ibuprofen 2.1.3, ondansetron 17.2.3, metformin 18.3.1.6, iron-folic acid 8.1.3; also cefadroxil ("Tablet 100 mg") and levofloxacin ("Tablet 300 mg") odd printed strengths; cephalexin, erythromycin, ORS, amlodipine, omeprazole were NOT found by our queries.
- [ ] (m1, pharmacist) Check each `adult_dose_range_mg` / `max_daily_mg` against the cited openFDA label URL in `source_url`; decide whether US label ranges are acceptable for an Indian setting (paracetamol 1000-1000 mg comes from a US OTC label).
- [ ] (m1, clinician) Decide the gold convention "medicine stopped before finishing = negated: true" (docs/annotation_guide.md section 4).
- [ ] (m1) Verify licences in `m1_data/handoff/licences.md` marked UNVERIFIED (NLEM, WHO AWaRe portal, ISMP list, Wikipedia page licences, news18 and CARE Hospitals pages: only single words used).
- [ ] (m1) Confirm the split interpretation (families inside categories) is acceptable before the first `make eval-test`.

## From m6_ui (merged 20261110T081219Z)

- [ ] **Native Kannada review of the UI strings.** Open `m6_ui/i18n/kn.json`, read every value next to `m6_ui/i18n/en.json`, fix unnatural wording (keep the `{placeholders}`), set `_meta.native_validated` only after a real native speaker signed off, bump `_meta.version`, run `mingw32-make m6-test`.
- [ ] **Check Kannada conjunct rendering by eye (UNVERIFIED on Android/Linux).** Run `mingw32-make m6-mock`, open `results/m6_ui/conjunct_test_page.html` (or the "Letter test" screen in the app) on a cheap Android phone (Chrome) and on Linux (Firefox/Chrome). Each line must show joined letters, no dotted circles, no loose halant; note what the two ZWNJ lines look like. Record device, browser and result in `m6_ui/handoff/decisions.md` as a new entry.
- [ ] **Check the 360 px layout (UNVERIFIED).** Run `M6_DEMO_ROLE=nurse M6_DEMO_PAGE=review M6_DEMO_RECORD=rec-m6-xss M6_DEMO_LANG=kn mingw32-make m6-run`, open http://127.0.0.1:8501 in Chrome DevTools device mode at 360 px width: no horizontal scroll, buttons at least 48 px tall, flagged items at the top in red with "!" and a text label. Repeat with `M6_DEMO_PAGE=record` and tap the microphone to see the recording state.
- [ ] **Decide the "human confirmed a flag" save path (open question).** With m5's current rule, a reviewer's "Yes, this is correct" can never be saved while the verifier still flags. Decide with the architect whether a reviewer override (with reason + audit) is wanted; it needs a contract change.
- [ ] **Run live mode once (UNVERIFIED).** Start m5 (`mingw32-make m5-db-up`, `uv run python -m m5_backend.app.main`), create a record, write `{"<record_id>": "<m5 uuid>"}` to a JSON file, then `MODE=live API_URL=http://127.0.0.1:8000 M6_API_USER=<uuid> M6_API_PASSWORD=<sandbox pw from .env> M6_SERVER_IDS=<file> mingw32-make m6-run`; approve a clean record (expect "Saved") and a flagged one (expect the red refusal).

## From m3_extract (merged 20261110T084736Z)

- [ ] (m3, Kannada review) A native Kannada speaker checks `m3_extract/data/symptoms.yaml` (is each word the usual spoken word for the English name? are common spoken variants missing, e.g. inflected ಜ್ವರವಿದೆ?) and `m3_extract/data/phrases.yaml` (do the English glosses match the Kannada?). Mark each line OK / wrong / missing variant. Nothing in m3 is native-validated.
- [ ] (m3, UNVERIFIED words) Confirm with a grammar reference or speaker: ಬಾರಿ = "times" (Wiktionary has no entry, 404 on 2026-11-10), ಸಾರಿ = "times", ಒಮ್ಮೆ = "once", ದಿನಕ್ಕೆ = "per day", ಚಮಚ -> teaspoon, and the number words 11, 12, 16, 20, 30, 100 in `m3_extract/numbers.py` (marked UNVERIFIED there).
- [ ] (m3, ASR) When m2_asr publishes transcripts, run `uv run python -m m3_extract run-rules --transcripts results/m2_asr/<model_dir>` (files must be named `<conversation_id>__<anything>.json`) and score them; extraction from ASR text has NOT been run yet.
- [ ] (m3, licence) Open the upstream Qwen3-4B-Instruct model card and confirm the Apache-2.0 licence that `ollama show qwen3:4b-instruct` prints (not fetched by us).
- [ ] (m3, clinical) A clinician decides whether "stopped before finishing" (ಮುಗಿಸದೆ ನಿಲ್ಲಿಸಿದೆವು) should be `negated: true` (current convention from the annotation guide) or a separate status.
- [ ] (m3, scores) Read `results/m3_extract/failures_dev.md`; the 0-error dev_tune score is in-sample (rules were written while reading those conversations). Only the dev_holdout row (and later the frozen test split via `make eval-test`) estimates performance on new wording.

## From m5_backend (merged 20261110T160937Z)

- [ ] m5 fix pass: re-read `m5_backend/app/main.py` (`save_record`, `verify_record`), `m5_backend/sql/050_gate.sql` and the new line `attacks.save_gate` in `m5_backend/tests/access_matrix_expected.yaml`; confirm they match D-80 and the brief.
- [ ] m5 integration: wire the real m4 verifier into the API (`create_app(..., verifier=fn)`, fn(record_json) -> verdict.v1) and adapt m6_ui to `/records/{id}/verify` + `/save` with `{verdict_id, resolutions}` (see m5_backend/CONTRACT.md). Until then the default verifier flags every record for manual review.
- [ ] UNVERIFIED: run the Docker path once (`docker compose up`, `POSTGRES_USER=mm_bootstrap`, `OWNER_DB_PASSWORD` set, then `uv run python -m m5_backend.scripts.dbtool all`) and confirm owner_role and the bootstrap superuser have different passwords. Add `OWNER_DB_PASSWORD` to your local `.env` if you move away from `POSTGRES_USER=owner_role`.
- [ ] Decide whether k = 5 (drop small groups) is acceptable for the research export, or ask for merging instead.
- [ ] Optional (audit condition 8): extra step (audio playback or second confirmation) before a critical flag (C3, C4) can be confirmed; not built.
- [ ] Still open from the audit: run gitleaks with a verified checksum on the tree and history; re-run the R-order check with data spanning several months.

## From m1_data (merged 20261110T180301Z)

- [ ] Native Kannada reviewer: check the syrup wording (ಸಿರಪ್ ಐದು ಎಂ.ಎಲ್ ... ಕೊಡಿ), the rewritten twins of h5/e7/h2, ಓ.ಆರ್.ಎಸ್, and the artefact form "ಕೊಡ ಬೇಡಿ" (reviews/human_sheets/kannada_review_sheet.csv). ai_simulated_review only so far.
- [ ] Real pharmacist/doctor: confirm paracetamol 500-1000/4000, ondansetron 4-24, metformin 500-1000, ibuprofen 200-800 and that synthetic syrup volumes 2.5/5/7.5/10 ml are acceptable as non-advice text. Fill NLEM-based rows (metronidazole, cotrimoxazole stay UNVERIFIED).
- [ ] Decide negative-question (-ಲ್ವಾ) gold polarity (table NEG-S07 is not generated).

## From infra (merged 20261110T180301Z)

- [ ] (D-110) Kannada native check: is "ಕೊಡ ಬೇಡಿ" (with a space) acceptable in the data, or should every case be "ಕೊಡಬೇಡಿ"? Only changeable before the first `make eval-test`.
- [ ] (D-110) Paediatric check: child paracetamol syrup volumes in templates e8, h2, h3, i5 (2.5-10 ml) are synthetic and not matched to an age or weight table (UNVERIFIED).

## From m4_verify (merged 20261111T141428Z)

## m4_verify fix pass (2026-11-11)

- [ ] **Kannada (native speaker): check the new negation forms.** Open m4_verify/tests/test_negation_fixpass.py. For every sentence say (a) is it natural spoken Kannada, (b) is the "negated / not negated" reading right. Forms to check: ತಗೋಬೇಡಿ, ಕೊಡ್ಬೇಡಿ, ತಿನ್ಬೇಡ, ತಗೋಬೇಡಾ, ಬೇಡಾ, ಬೇಡವಾ, ಇಲ್ರೀ, ಇಲ್ಲಪ್ಪ, ಕುಡಿಯಲ್ವಾ?, "ಜ್ವರ ಇದೆ ಕೆಮ್ಮು ಇಲ್ಲ", "ಇಲ್ಲ ಅಕ್ಕ", "ಹೌದ್ರೀ", "ಪ್ಯಾರಸಿಟಮಾಲ್ 500 ಎಂ.ಜಿ. ... ತೆಗೆದುಕೊಳ್ಳಬೇಡಿ". Write the answers into reviews/human_sheets/negation_rules_review_sheet.csv (new rows S-LVA, S-BEDI/S-BEDA fused, clause split after predicate, multi-word answers, abbreviation dots).
- [ ] **Kannada: child words.** Confirm or extend the child word list in m4_verify/lexicon.py (CHILD_PREFIXES_KN). Should ಮಗ / ಮಗಳು (son / daughter) count as "child"? Should an age like "ಐದು ವರ್ಷದ" count?
- [ ] **Clinician / pharmacist: allowed units per drug.** Check m4_verify/config/default.yaml (allowed_units_by_drug) and the units derived from data/lexicon/drugs.csv notes: run `uv run python -c "from m4_verify.config import default_config; from m4_verify.lexicon import load_lexicon; L=load_lexicon('data/lexicon/drugs.csv'); c=default_config(); [print(g, c.units_for(g, L), c.units_source(g, L)) for g in L.drugs]"` and mark wrong rows. UNVERIFIED rows: paracetamol ml (syrup strength not fetched), iron-folic acid mg+mcg, every drug on the default (cephalexin, erythromycin, amlodipine, omeprazole).
- [ ] **Clinician: is "flag every dose in a conversation that mentions a child" acceptable** as a fail-closed rule, or is it too broad (it also flags an adult's own dose in a visit about a child)?
- [ ] **Confusable drug pairs.** The E4 drug swaps use data/lexicon/drugs.csv confusable_with, which is mostly AI-proposed. A pharmacist should check the pairs or provide a real list (ISMP or Indian equivalent); paracetamol, ibuprofen, zinc, ORS and others have no pair and are never swapped.
- [ ] **Real second ASR transcript for C7.** When m2 has two ASR outputs for the same DEV audio, run the verifier with `--second-transcript` on DEV records and report the clean-record flag rate; the current E4 C7 row uses a perfect (oracle) transcript and is only an upper bound.
- [ ] **Never set ALLOW_TEST=1 for m4 commands.** If you ever must, also set PURPOSE="..." and check results/m4_verify/test_access_log.md afterwards.

## From m3_extract (merged 20261111T144008Z)

- [ ] UNVERIFIED (native speaker): confirm the ಜ್ವರವಿಲ್ಲ / ಕೆಮ್ಮಿಲ್ಲ / ವಾಂತಿಯಿಲ್ಲ / ನೋವಿಲ್ಲ spelling rule, ಪ್ಯಾಕೆಟ್ (sachet), ಎರಡೂವರೆ (2.5), ಆಗಿದ್ದರೆ (fever follow-up); use reviews/human_sheets.
- [ ] Optional (about 25 min, needs Ollama running with qwen3:4b-instruct): `mingw32-make m3-run-llm-dev` to replace the STALE rules-vs-LLM comparison; read holdout-only rows, not pooled ones.
- [ ] After the first real ASR run: `uv run python -m m3_extract run-rules --transcripts <dir>` and check whether ASR writes the short-vowel ಒ.ಆರ್.ಎಸ್.

## From infra (merged 20261111T145546Z)

- [ ] (m3 clinical review, 2026-11-11) Real clinician: which fields a record needs for child syrup (strength, age, weight); is negated:true acceptable for an unfinished course; which advice items count as CRITICAL; ಚಮಚ = teaspoon or tablespoon; omeprazole "after food" in template e4.
- [ ] (m6 reviews, 2026-11-11) Native Kannada clinic staff read the m6 screens aloud and check the new m6_ rows in reviews/human_sheets/kannada_review_sheet.csv, especially the safety strings.
- [ ] (m6 security, 2026-11-11) Run gitleaks (not installed during the audit) and test m6 live mode against m5 in the final security audit.

## From contracts (merged 20261111T233150Z)

- [ ] Clinician: confirm the record.v2 age bands (infant < 1 y, child 1-9 y, adolescent 10-17 y, adult 18-64 y, older_adult >= 65 y) and the rule "ಮಗು without an age = child". Edit contracts/README.md "Annotation conventions" and, if they change, bump to record.v3. (UNVERIFIED: no source fetched.)
- [ ] Clinician or pharmacist: confirm the strength-versus-dose convention ("500 mg ಮಾತ್ರೆ" with no count -> dose 500 mg, strength null; "500 mg, ಎರಡು ಮಾತ್ರೆ" -> dose 2 tablet, strength 500 mg). See contracts/README.md.
- [ ] Clinician: confirm the docs/severity.md record.v2 mapping note (status "given" vs "not given" flip = CR-NEG; other status and attribute mismatches = MAJOR) BEFORE the first `make eval-test`.
- [ ] Native Kannada speaker: check the three new fixture sentences in fixtures/build_fixtures.py (CONVS_V2_NEW: fx-child-007, fx-inj-008, fx-past-009), especially "ಮಗುವಿಗೆ ಒಂದು ವರ್ಷ, ತೂಕ 10 kg" and "Ibuprofen ಕೊಡಬೇಡಿ". Not native-validated.
- [ ] Check the child syrup fixture (1 year, 10 kg, paracetamol 120 mg/5 ml, 5 ml) against a fetched paediatric dosing source; it currently follows the NHS page quoted in reviews/m3_extract/2026-11-11-clinical.md (fetched by the simulated reviewer, not re-fetched by the architect).
- [ ] Orchestrator: after this merge, schedule the Phase C module migrations listed in contracts/README.md ("What each module must change"): m3, m4, m5, m6, m7, m1 gold.v2.

## From m1_data (merged 20261111T234406Z)

- [ ] (m1, audio) Free disk space, then build the audio. Steps: restart Windows (shrinks the 25 GB pagefile) or delete caches; check `df -h /c` shows >= 8 GB free; then in Git Bash: `export UV_PROJECT_ENVIRONMENT=$USERPROFILE/.venvs/maatumitra; uv sync --inexact --extra tts; mingw32-make m1-audio` (about 150 MB model download + about 1.5 GB audio + about 110 MB FLEURS). Expected: 3360 TTS files, 270 FLEURS files, test.lock gains lines only. Then run `mingw32-make m1-audio-verify split-lock`.
- [ ] (m1, optional upgrade) Get a Hugging Face read token (huggingface.co/settings/tokens), accept the terms at https://huggingface.co/ai4bharat/indic-parler-tts, put `HF_TOKEN=...` in .env, and ask for the Parler upgrade (real speakers Suresh and Anu). UNVERIFIED: speed on the RTX 3050 Ti was never measured.
- [ ] (m1, audio) Listen to 10 clean files of each voice (data/audio/tts/test/mms_kan_base/clean/*.wav and mms_kan_pitch084/clean/*.wav) and 5 FLEURS files; write down any file where a drug name or a negation word is not audible. The Kannada spellings used for the English drug words are in m1_data/tts_pronounce.py and are not native-validated.
- [ ] (m1, licences) Open https://huggingface.co/facebook/mms-tts-kan and https://huggingface.co/datasets/google/fleurs and confirm the licence boxes (CC-BY-NC-4.0 and CC-BY-4.0). Ask the supervisor whether CC-BY-NC audio may be redistributed with the coursework report.
- [ ] (m1, optional) Common Voice Kannada, IndicVoices and Kathbath need a login or an agreement click; if wanted, accept the licences on their official pages and give a token.

## From m8_helper (merged 20261111T234650Z)

- [ ] A real clinician reviews all 16 cards in m8_helper/cards/ against the WHO URL in each card. Only then set clinician_reviewed=true for approved ones; normal mode serves nothing until then.
- [ ] A native Kannada speaker checks kn_text of every card, ABSTAIN_KN in m8_helper/helper.py, the Kannada questions in m8_helper/eval/questions.jsonl and the Kannada gate patterns (UNVERIFIED).
- [ ] Fetch ICMR / NCDC / MoHFW pages (and any official Kannada leaflet) for the missing topics (finish the course, leftovers, colds, when to see a doctor) and extend to 20-30 cards; none were fetched here.
- [ ] Optional: run `mingw32-make m8-eval` with a multilingual embedding model (multilingual-e5 or BGE-M3, licence to verify) when disk allows and compare on dev.

## From m7_eval (merged 20261112T002415Z)

- [ ] Copy (or link) results/m7_eval/dev/cost_report.md to infra/cost_report.md and add an infra/inventory.md line: "m7_eval: local CPU only, no GPU hours, no cloud, nothing created or deleted" (m7 was not allowed to write infra/).
- [ ] When m2_asr has run: put transcripts at results/m2_asr/<run>/dev/transcripts.jsonl (transcript.v1 per line, audio_id `<conv>__<voice>__<variant>`), then `mingw32-make eval`; E1 fills in automatically.
- [ ] Refresh the STALE rules-vs-LLM comparison: start Ollama (qwen3:4b-instruct) and run `mingw32-make m7-e2-llm-refresh` (about 25 min).
- [ ] Phase C: make m3 and m4 write their guarded test runs to results/m3_extract/test/rules/ and results/m4_verify/test/e4/ (or change `inputs.test` in m7_eval/configs/eval.yaml) BEFORE the single `ALLOW_TEST=1 PURPOSE="..." mingw32-make eval-test`.
- [ ] Verify the E3 ablation assumption (UNVERIFIED): m4 checks C1..C8 do not use each other's results; better, have m4 re-run E4 with one check disabled at a time.
- [ ] E7 user study: have a Kannada speaker review m7_eval/e7_kit/consent_form_kn.md and the 20 packets; ask the instructor whether ethics approval is needed; check the SUS wording; then run m7_eval/e7_kit/protocol.md and `uv run python -m m7_eval e7-analyse <filled sheet> --out results/m7_eval/e7`.
- [ ] Confirm or correct the auto-suggested failure causes in results/m7_eval/dev/failure_gallery.md.

## From m1_data (merged 20261112T004444Z)

- [ ] On another machine run `uv run python -m m1_data audio-verify --materialise-sample 50` (dev only) to confirm bit-exact rebuild; re-check the FLEURS CC-BY-4.0 licence page.

## From m6_ui (merged 20261112T005833Z)

- [ ] Native review of CHANGED Kannada strings (m6_ui/i18n/kn.json v1.1.0): reason.C3, C4, C6, C7, reason.none, reason.code.* (10 keys), reason.cannot_verify_note, badge.ok, badge.confirmed, approve.ready, approve.blocked, app.mock_banner, app.live_banner, fail.blind_spot, help.not_clinician, help.clinician, gate.code.* (8 new), login.*, v2.* and v2val.* (about 35 keys). Add them to reviews/human_sheets; a clinician should read the child-dose, liquid-strength and route sentences. UNVERIFIED.
- [ ] Open the live app in a real phone browser: `bash m5_backend/scripts/db_up.sh`, `uv run python -m m5_backend.app.main`, then `MODE=live API_URL=http://127.0.0.1:8000 mingw32-make m6-run`; log in with a user id from m5_backend/seed/synthetic_users.json and the sandbox password from .env; check the 360 px layout of the login and review screens and that [U+202E] text displays as a marker. Stop with `bash m5_backend/scripts/db_down.sh`. UNVERIFIED (no browser run).
- [ ] After any m5 change to /save or /approve, re-run `uv run pytest m6_ui/tests/test_live_m5.py` with the DB and API up.

## From m5_backend (merged 20261112T011746Z)

- [ ] Phase C integration: set `MAATUMITRA_VERIFIER=<m4 adapter module>:<function>` in .env, start the API, call `POST /records/{id}/verify` on a record and check `verifier_version` in the response (UNVERIFIED).
- [ ] Check that M5_AUDIO_DIR and M5_TRANSCRIPT_DIR are not readable by other OS users (UNVERIFIED, outside the database).

## From integration (merged 20261112T013023Z)

- [ ] UNVERIFIED: only run on this laptop. Repeat: `bash m5_backend/scripts/db_up.sh`, then `uv run pytest integration -q`, then `bash m5_backend/scripts/db_down.sh`.
- [ ] UNVERIFIED: integration with real ASR text for template ids (none exists yet) and with record.v2 (m3/m4 not migrated).
- [ ] Decide who fixes the stale-verdict behaviour (m5 or m6); see decisions.md finding 1.

## From m5_backend (merged 20261112T014107Z)

- [ ] UNVERIFIED: run the live m6 screen against the new API. Reopen a saved record (it must call GET /records/{id}/review, not POST /verify). Press verify in two tabs on the same record, then save from the first tab.
- [ ] Read the new trigger in m5_backend/sql/050_gate.sql (function app.records_saved_gate) and the unique index. Rebuild any existing dev database with `bash m5_backend/scripts/db_up.sh`.
- [x] (Phase C, 2026-11-12, fixed) Integration tests rewrite timestamps in tracked results/integration/asr_mock/*.json on every run; make them write to a temp folder or fix the timestamp (integration-qa, before the fresh-clone check).

## From m6_ui (merged 20261112T015224Z)

- [ ] Native Kannada check of the 3 new keys review.saved_readonly, review.resolutions_title, review.no_stored_verdict in m6_ui/i18n/kn.json (not native-validated). Visual check of the saved banner at 360 px in a real browser (UNVERIFIED; only AppTest ran).

## From m2_asr (merged 20261112T020635Z)

- [ ] (m2) Run the gated models on a machine with an account and disk: `ai4bharat/indic-conformer-600m-multilingual` (MIT per API, gated, 2.56 GB, ONNX + custom code) and `ekacare/parrotlet-a-en-5b` (gated, English-only per card tag, ~10 GB; expected negative result for Kannada). Steps: (1) `huggingface-cli login`, accept the model terms on the model page; (2) free >= 6 GB; (3) read `model_onnx.py` before running any custom code and pin the revision; (4) write an adapter next to `m2_asr/asr/whisper_ct2.py` implementing `ASRAdapter.transcribe`; (5) `uv run python -m m2_asr run --model <name>` on the SAME `results/m2_asr/common_subset.json`; (6) `uv run python -m m2_asr summarise`. Never compare on a different subset.
- [ ] (m2) `facebook/mms-1b-all` (CC-BY-NC-4.0, 3.86 GB safetensors) was not run (disk). Run it on Colab or a machine with >= 6 GB free using the same subset and the Kannada adapter `kan`; keep the non-commercial licence note.
- [ ] (m2) UNVERIFIED: the model card of `ARTPARK-IISc/whisper-small-vaani-kannada` lists `language: hi` in its metadata and uses language code `ka` (Georgian in Whisper) in the usage example. Check with the model authors which language token it was trained with; our dev run used `kn`.
- [ ] (m2) UNVERIFIED: does the Vaani Kannada fine-tune's training data overlap the FLEURS clips we use as public_real? The card says FLEURS was part of training/evaluation. If it overlaps, its public_real numbers are optimistic. Check the card's dataset section and FLEURS split lists.
- [ ] (m2) UNVERIFIED: licences of Python packages (faster-whisper, ctranslate2, papermill, jiwer) were not re-read. Check on PyPI before publishing.
- [ ] (m2) GPU runs: install a CUDA build of ctranslate2 plus cuBLAS/cuDNN (about 1 GB, free disk needed) and run `whisper-large-v3` on the RTX 3050 Ti 4 GB (int8_float16 may fit; UNVERIFIED) or on Colab.
- [ ] (m2) Phase C (test run): after approval run the same adapters on the test subset with ALLOW_TEST via the orchestrator's guarded path. The dev runner refuses test audio by design; a separate wrapper that sets the paths must be added and logged in results/test_access_log.md.
- [ ] (m2) A native Kannada reader should read 20 of `results/m2_asr/dev/<model>/*.json` outputs next to the reference text to confirm that the CER numbers match what a reader sees (all Kannada here is not native-validated).
- [ ] (m2) Ask a Kannada reviewer to approve a list of spelling variants (for example ಇಲ್ಲ / ಇಲ್ಲಾ, drug-name transliterations) so critical-term recall can be variant-tolerant; until then recall numbers in results/m2_asr/summary.csv are lower bounds.

## From m1_data (merged 20261112T022716Z)

- [ ] (UNVERIFIED, clinician or native speaker) Review the gold.v2 status/route conventions: open `data/templates/*.yaml`, search `status_neg`, and for each template check that the status named for the "ಇಲ್ಲ" / "ಹೌದು" / "ಬೇಡ" case matches what the sentence means. Record corrections in `reviews/human_sheets/`.
- [ ] Decide whether to add test-split templates for injection, as-needed, spoken strength and "continue the same medicine" (the test split has 0 of each, so CR-ROUTE for injection and CR-LIQUID-STRENGTH with a stated strength cannot be tested there). This needs a new freeze decision.

## From m4_verify (merged 20261112T060659Z)

- [ ] Native Kannada review of m4_verify/v2rules.py word lists (route, past tense, advice-against, command, ongoing-use, permission-question, finish, as-needed, food-timing). For each list, mark wrong or missing forms; re-run `uv run pytest m4_verify` after edits.
- [ ] Decide the oral-route convention: contracts/README.md says route null when only the formulation implies it, but data/gold_v2 sets "oral" on ಮಾತ್ರೆ/ಸಿರಪ್ spans. m4 accepts both (D-? oral route). Tell the architect which is right.
- [ ] Make "strength drop" measurable: add a stated strength (e.g. "120 mg/5 ml") to some m1 syrup templates, regenerate gold_v2, then run `make m4-e4-v2-dev`.
- [ ] Clinician check: is a stated regimen with no verb ("X 10 mg ದಿನಕ್ಕೆ ಒಂದು ಬಾರಿ") safe to read as "prescribed"? Is "prescribed vs already taken" really MAJOR (docs/severity.md) and not CRITICAL (double dosing)?

## Current submission disposition (14 November 2026)

The earlier sections are a historical backlog. Core local runtime, role/access tests, real-ASR upload flow, frozen text/verifier run and small paired held-out ASR comparison are now completed; see docs/final_report_draft.md and PROGRESS.md for exact scope. Future work: native Kannada and qualified clinical review (deferred by user), a consented real-user study, independent security/privacy/licence review, genuinely unseen helper questions and independent real speakers. The owners still choose the repository licence and whether/when to publish or run hosted CI. Speed-variant regeneration and the optional LLM comparison remain limitations; no failed test data hash was changed.
