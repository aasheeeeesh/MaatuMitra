# MaatuMitra: trace the examples yourself

## Open the explorer

Double-click **start-maatumitra-traces.command** in this chat's outputs folder, or open http://127.0.0.1:8502 if it is already running. The explorer uses the project’s real extraction and verification code with saved outputs from the local Kannada model. It reads only the four selected synthetic development cases and does not save clinical records.

The sidebar selects an example, decoder and audio condition. The default is **Cough and fever retained**, **beam3**, **clean**. Each example has a WAV player and five tabs:

1. **Transcript:** reference script, recognized text, CER/WER and exact critical-term counts.
2. **Structured fields:** reference symptom/medication values beside the actual extracted values. “Missing” means the expected entry is absent; “different” means the value changed.
3. **Evidence and checks:** exact character slices, audio timestamps and automatic C1–C8 results.
4. **Compare decoders:** four settings applied to the same case/audio condition.
5. **Run and inspect:** source-file paths, full trace JSON and a button to run the local ASR model again. Fresh runs preserve the saved benchmark files.

On another machine, start the explorer from the configured project environment with `python -m streamlit run integration/trace_lab.py --server.address 127.0.0.1 --server.port 8502`. The supplied .command launcher is for this Mac.

The explorer compares decoder settings on the same pinned Kannada model. The presentation’s original Whisper-small versus Kannada-adapted comparison uses a separate eight-clip test experiment.

## Example 1: symptoms retained

Choose **Cough and fever retained** (`m1-a2-004`), beam3, clean.

The synthetic reference labels contain cough=true and fever=true. The output retains both. CER is **9/76 = 11.8%**. In **Evidence and checks**, choose the cough item: its evidence uses characters **39–45** of the recognized transcript. The exact slice equals the quoted evidence. Its audio timing supports playback of that segment.

Open **Structured fields** and expand both JSON records. Find the `symptoms` list. Then open the full trace and locate the word offsets. The same item appears in screenshot `01-symptoms.jpg` and slide 4.

## Example 2: low CER, missing medication

Choose **Medication entry lost despite low character error** (`m1-b3-000`), beam3, clean.

The reference labels include paracetamol with `status="not_taken"`, plus headache=false. The ASR-to-record output keeps headache=false but has `medications=[]`. CER is **9/64 = 14.1%**. The extractor fed the reference text produces the medication entry, while the extractor fed the recognized spelling does not. This exposes both recognition changes and the extractor’s spelling sensitivity.

In **Structured fields**, compare the missing medication entry, missing `paracetamol.status` and matching headache field. In **Transcript**, compare the reference drug spelling with the recognized text. In **Evidence and checks**, inspect what the automatic checks can assess from that text. The clinical app adds a separate, always-required human audio-review control; it is not an automatic detection of this missing medication.

This is the example on slide 5. Appendix slide 14 shows its exact reference and recognized text side by side. A fresh rerun through the explorer’s ASR button reproduced 14.1% CER and an empty medication list; the JSON is included as `manual-rerun-m1-b3-000.json`.

## Example 3: changed symptom polarity

Choose **Negation attaches to the wrong symptom** (`m1-d2-004`), beam3, clean.

The reference labels say cold=true. The output says cold=false. The structured comparison marks this as **different**, even though the record’s quoted evidence satisfies the schema/evidence contract. Read the full recognized text, the extraction log and the check messages. A valid transcript slice proves where the field came from; it does not prove that recognition or clinical meaning is correct.

## Example 4: missing drug and dose

Choose **Drug and dose lost in the structured output** (`m1-e5-008`), beam3, clean.

The synthetic labels include cefadroxil with a 500 mg dose and a separate negated paracetamol mention. The structured output has no medication entries. Compare the reference labels with the recognized drug spellings. Then compare beam3 with the glossary run. Keep the reference and audio condition fixed when comparing settings.

## Compare the saved runs

These are illustrative **clean DEV cases**, not a random or held-out performance sample. Each also includes a white-noise SNR10 audio version. Switch the audio condition to see the noisy results for the same conversation.

| Example | Greedy CER | Beam 3 CER | Glossary CER | VAD trimming CER |
|---|---:|---:|---:|---:|
| m1-a2-004 | 13.2% | 11.8% | 181.6% | 11.8% |
| m1-b3-000 | 14.1% | 14.1% | 214.1% | 14.1% |
| m1-d2-004 | 14.1% | 42.4% | 49.5% | 42.4% |
| m1-e5-008 | 21.4% | 17.9% | 91.0% | 30.3% |

Greedy uses beam size 1. Beam3 uses beam size 3. The glossary supplies a fixed general vocabulary, never the case’s reference answer. The VAD configuration trims speech segments before decoding. The deployed clinical app instead uses a reject-only speech guard and retains accepted recordings intact.

## Trace the clinical app as well

1. Open http://127.0.0.1:8501 and choose **P1**. Use the private local demo password already supplied.
2. Upload `m1-a2-004/clean.wav` from the example folder, choose a visible synthetic patient, confirm synthetic audio and create a draft. Check that both symptom fields have quoted evidence.
3. Repeat with `m1-b3-000/clean.wav`. Compare the medication list against its `reference.txt` and reference labels. The prepared live records and their IDs are in `live/index.json` if you want to inspect those instead of creating another draft.
4. Leave the audio-review checkbox unresolved to inspect the locked approval state. These drafts have no native/clinical approval.
5. For access control, log in as **P3 (F2)** and enter the exact P1/F1 record ID. The app should refuse it with “not found.” P1 can inspect the draft; P3 cannot. This is the screenshot on appendix slide 11.
6. **Ph1** opens only active-patient medication orders. **R1** sees the synthetic consented research export. These are appendix slide 12. Pseudonymous export is not proof of anonymity.

## Follow the code

From the repository root:

```python
from integration.trace_examples import trace

result = trace("m1-b3-000", "beam3", "clean")
print(result["transcript"]["text"])
print(result["record"]["medications"])
print(result["field_comparison"])
```

For the evidence example:

```python
result = trace("m1-a2-004", "beam3", "clean")
item = result["record"]["symptoms"][0]
ev = item["evidence"]
text = result["transcript"]["text"]
print(text[ev["char_start"] : ev["char_end"]])
assert text[ev["char_start"] : ev["char_end"]] == ev["span_text"]
```

Read these functions in sequence:

| Stage | Function / file |
|---|---|
| Local recognition | `FasterWhisperAdapter.transcribe`, `m2_asr/asr/whisper_ct2.py` |
| Word timing and offsets | `align_words`, `m2_asr/asr/alignment.py` |
| Structured extraction | `extract`, `m3_extract/rules.py` |
| Quoted evidence | `evidence_for`, `m3_extract/evidence.py` |
| Automatic checks | `verify`, `m4_verify/verifier.py` and `m4_verify/checks.py` |
| Live audio-review requirement | `verify_record`, `integration/verifier_adapter.py` |
| Database permission/save boundary | `m5_backend/app/main.py` and `m5_backend/sql/020_rls.sql` |
| This example exporter and explorer | `integration/trace_examples.py` and `integration/trace_lab.py` |

To export the 32 traces again, run `python -m integration.trace_examples --output-dir /absolute/path/to/a/new/folder` in the project environment. It uses saved actual ASR outputs and reruns extraction/checks. To obtain fresh recognition, use the explorer’s ASR button. The references express synthetic script intent and still need native Kannada audio verification.

## What is in the example package

Four cases, clean/noisy WAVs, reference scripts, 32 decoder/condition trace JSONs, two freshly transcribed unapproved live drafts, one fresh explorer rerun, and actual app screenshots with full-viewport companions. The screenshots have no generated UI overlays. All data are synthetic. No clinical draft was approved for this presentation.
