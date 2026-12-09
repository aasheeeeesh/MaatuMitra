# Reproduce the Kannada medicine experiments

Run from the repository root on Python 3.11. The recorded CPU environment used onnx-asr 0.12.0, onnxruntime 1.31.1, ctc-beam-decoder 0.2.0, RapidFuzz 3.14.6, faster-whisper 1.2.1, CTranslate2 4.8.5, sherpa-onnx 2.0.1 and SciPy 1.17.1. Voice runtime pins are in `voice_prototype/server/requirements.txt`. Research scoring also needs the root project's normal evaluation dependencies. The frozen experimental protocol is in `PROTOCOL.md`.

Supply the project audio root containing the indexed DEV WAV paths and the matching local model directories. The base manifest lives at `results/experiment1_20261116_v2/input_manifest.json`. Source scripts, indexed TTS text and gold labels come from the repository. Keep the original test split out of selection. Each inference command requires a new destination. Most commands can be rerun independently. Run Turbo before the noise ablation to establish the fixed 12-family selection.

```bash
python -m integration.medicine_eval.benchmark --audio-root "$AUDIO_ROOT" --model-dir "$INDIC_MODEL" --out "$OUT/context"
python -m integration.medicine_eval.heavy qwen --audio-root "$AUDIO_ROOT" --weights "$QWEN_MODEL" --out "$OUT/qwen"
python -m integration.medicine_eval.heavy qwen --audio-root "$AUDIO_ROOT" --weights "$QWEN_MODEL" --qwen-language Kannada --out "$OUT/qwen-forced"
python -m integration.medicine_eval.heavy large --audio-root "$AUDIO_ROOT" --weights "$LARGE_Q5_FILE" --whisper-cli "$WHISPER_CLI" --out "$OUT/whisper-large"
python -m integration.medicine_eval.turbo --audio-root "$AUDIO_ROOT" --model-dir "$TURBO_MODEL" --out "$OUT/turbo"
python -m integration.medicine_eval.noise --audio-root "$AUDIO_ROOT" --model-dir "$INDIC_MODEL" --sample-config "$OUT/turbo/configuration.json" --out "$OUT/noise"
python -m integration.medicine_eval.transfer "$OUT"
python -m integration.medicine_eval.report "$OUT"
python -m integration.medicine_eval.fields "$OUT"
python -m integration.medicine_eval.figures "$OUT"
python -m integration.medicine_eval.listening prepare --results "$OUT" --audio-root "$AUDIO_ROOT" --dest "$OUT/listening"
```

The 0.6B Qwen archive is the Sherpa INT8 release dated 2026-03-25. The Turbo snapshot is mydubber-org/whisper-large-v3-turbo-ct2-int8 at f255422cd82f7154f27691cfb8de76bdefab2ea5. Their hashes are under `checkpoints/`. Large-v3 uses whisper.cpp revision d1be6fde11ac6e0407606b4e42fe72d34add8037 with the Q5_0 checkpoint from ggerganov/whisper.cpp. The IndicConformer model and token hashes are pinned in `voice_prototype/server/speech.py`. Each heavy model can run on CPU without a paid API or GPU. The installed Qwen bundle includes the French runtime-control WAV.

For a demo on another computer, use the existing standalone Voice instructions in `voice_prototype/README.md`. Point `MAATUMITRA_MODEL_DIR` at the existing verified IndicConformer directory to reuse the weights. Use the **Medicine-name review (clean)** sample and expand **Compare with a reference transcript** after recognition. Uploaded synthetic WAVs support a manually entered reference. The comparison is computed after recognition and is excluded from saved patient drafts.

## Selective draft prefilling on the updated Voice demo

Use three unused output directories. The first command replays the rules on the saved primary predictions. The second decodes disputed audio excerpts with the pinned Vaani FastConformer. The third sends all original DEV WAVs through the running local demo, with audio-only inference and both silence and noise controls. It never creates patient visits.

```bash
python -m integration.medicine_eval.prefill "$OUT" "$PREFILL_OUT/replay"
python -m integration.medicine_eval.excerpts "$OUT" "$AUDIO_ROOT" "$FAST_MODEL" "$PREFILL_OUT/excerpts"
python -m integration.medicine_eval.live_prefill "$OUT" "$AUDIO_ROOT" "$PREFILL_OUT/live" --port 8331
```

For the last command, start Voice with `MAATUMITRA_SECOND_MODEL_DIR` set to the local FastConformer model directory before launching the server. The version used is the OpenVoiceOS/artpark-iisc-vaani-fastconformer-kn-onnx export at revision 0f0f0080ea1e3da6e18eb6fbbbf1a4d0340b29b2. The model loader verifies the encoder, decoder, vocabulary and configuration. Without the second model, the demo still supports primary-model agreement prefills.
