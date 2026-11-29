# Drug-vocabulary CTC decoding — pre-registered protocol (DEV selection only)

Written and committed **before any decoding** for this experiment (2026-11-16, parent commit
`5edaf99`). Results that do not follow these rules must be reported as deviations, not
silently adjusted.

## Question

Does biasing IndicConformer's CTC beam search toward a **fixed list of drug names** recover
drug names (and therefore medication rows in the structured record) that greedy decoding
misses — **without inventing drugs that were not said**?

## Fixed inputs

- Plan: `results/v4/asr_reliability/plan.json` (sha256 `e83ec0fd…ddeeec`), phase
  **selection** only: 9 DEV conversations × {clean, white_snr10} = 18 speech clips, plus the
  2 non-speech controls (silence, noise). The 36-clip confirmation phase is **not** used here.
- Machine: this Windows 11 x86 PC, CPU only. All configurations run here, so comparisons are
  paired on one machine (Mac and Windows outputs differ; see commit `5edaf99`).
- Acoustic model: `indicconformer-kannada-int8` (pinned revision `9fa6d9a7…`, weight sha256
  `cd402a37…f9e649`). Model outputs are computed **once per clip** and shared by every
  decoder below, so the decoder is the only thing that varies.
- Features: `onnx_asr` 0.12.0 `NemoPreprocessorNumpy("nemo80")` on 16 kHz mono audio decoded
  by `faster_whisper.audio.decode_audio`. Non-speech guard: the same Silero VAD check as the
  existing adapters (no speech detected → empty transcript; accepted audio is never trimmed).
- Decoder: `ctc-beam-decoder` 0.2.0 (Apache-2.0), beam width 128, `token_min_logp=-12`,
  `beam_prune_logp=-15`, no language model, over the model's finite (Kannada + blank) columns.
- Lexicon: `data/lexicon/drugs.csv` (sha256 `2f232e57…2f95c3`).

## Vocabularies (fixed for every recording; references are never used to build them)

- **V6**: the `kn_primary` names of amoxicillin, azithromycin, cefixime, metronidazole,
  paracetamol, ibuprofen (the list used in the earlier probes). Covers 12 of the 20 selection
  drug mentions.
- **V34**: the `kn_primary` name of every row in the lexicon (the drugs the app must handle).
  Covers all 20 selection drug mentions.

## Configurations

| id | decoder | vocabulary | hotword weight |
|---|---|---|---|
| `greedy` | CTC greedy (argmax, collapse repeats, drop blanks) | – | – |
| `beam` | beam search | none | – |
| `v6_w{3,6,10,15,20}` | beam search | V6 | 3, 6, 10, 15, 20 |
| `v34_w{3,6,10,15,20}` | beam search | V34 | 3, 6, 10, 15, 20 |

## Measures (same code as `integration/asr_reliability.py`)

Corpus micro CER and WER; exact critical-term hits and **extras** (words output that the
reference does not contain) for drug, number, unit and negation; non-empty outputs on the two
controls; structured-record comparison against `data/gold_v2`: **medication entries missing**
(gold entry absent), **false medication entries** (entry not in gold), and field counts.

## Selection rule (decided now)

A vocabulary configuration is **eligible** only if, on the 18 selection clips + 2 controls:

1. both controls give empty output;
2. drug-name extras on speech ≤ 1 in total;
3. false medication entries ≤ (those of `beam`) + 1;
4. micro CER ≤ `greedy` CER + 0.02 (absolute);
5. number hits ≥ `greedy` number hits, and negation hits ≥ `greedy` negation hits.

Among eligible configurations choose the one with the most drug hits; ties → fewest missing
medication entries → lower weight → V34.

**Gain gate:** the chosen configuration is carried forward only if it has drug hits ≥
`greedy` drug hits + 4 **and** fewer missing medication entries than `greedy`. Otherwise the
result is "no vocabulary setting is justified on selection; keep greedy".

If carried forward, the configuration and all hashes are frozen in `results/v4/vocab/frozen.json`
**before** any confirmation-phase decoding. The confirmation comparison against the deployed
Whisper model is a separate, later step.

## Limits stated in advance

18 clips from 9 conversations, one synthetic TTS voice, DEV data, references not
native-validated. Exact-match term scoring is a lower bound for recognition. Gains here do not
establish clinical reliability; any false drug insertion is a safety problem in itself.
