# Try your own Kannada recording in the main demo

Open **http://127.0.0.1:8501**. This is the main authenticated application. The selected-case explorer on port 8502 is a separate teaching view.

1. Choose **English** for the interface if helpful. Select the synthetic **P1** doctor account and log in with the existing private local demo password.
2. On **1. Record**, upload your Kannada test recording or record with the microphone. Use a made-up conversation with no real patient details. Select a visible synthetic patient.
3. Confirm the recording contains synthetic information, then press **Transcribe audio and create draft**. Recognition runs locally, followed by extraction and verification. The app opens **2. Check** with the new draft.
4. Play the original audio and read the recognized transcript. You can do this without having a reference script.
5. For an exact text comparison, open **Compare with your reference text**, directly below the transcript. Paste the exact spoken Kannada words on the left; the recognized transcript appears on the right. Use Kannada text rather than an English translation.
6. Press **Compare transcription**. Inspect character error rate (CER), word error rate (WER), edit counts and the word differences. `−` marks reference words missing or changed; `+` marks words added or changed by recognition.
7. **Download comparison JSON** to keep the reference, actual recognized text, record ID and metrics. After editing the reference, press the comparison button again. The visible scores belong to the last submitted reference.

The live uploader accepts **PCM WAV, 8–48 kHz, one or two channels, up to 120 seconds and 20 MB**. MP3/M4A recordings need conversion to PCM WAV. Changing a filename extension does not convert the audio.

The reference text is sent to the local scoring endpoint and retained in the current browser session. It is not persisted in the clinical database or used as a recognition prompt. Logging out clears it. The audio, recognized transcript and unapproved draft follow the existing authenticated local database workflow.

## Read the result

CER is the minimum number of character insertions, deletions and substitutions divided by the reference character count. WER applies the same calculation to whitespace-separated words. Both use the existing benchmark normalization: Unicode NFC, space normalization, case folding, Kannada digits to ASCII and removal of zero-width controls. Punctuation counts in the primary CER; word differences display the original text. Insertions can make an error rate exceed 100%.

A numerical score depends on a trustworthy exact reference. With audio alone, compare by listening until a reference is available. Review medication names, doses and negation separately: a small text error can still change a clinically important field. A comparison neither resolves review flags nor approves the draft.

For a known check, the existing synthetic DEV draft for `m1-b3-000` has 9 edits / 64 reference characters = 14.1% CER, 75.0% WER, and an empty extracted medication list despite a reference paracetamol `not_taken` entry. This remains an illustrative DEV example awaiting native Kannada review.

## Follow this upload through the code

1. `m6_ui/app.py`, `_page_record`: collects the audio and synthetic-patient selection.
2. `m6_ui/gate.py`, `HttpGate.transcribe_audio`: posts the WAV to the local authenticated API.
3. `integration/live_app.py`, `upload_audio`: checks access and WAV format, runs recognition, extracts a draft and obtains its verdict.
4. `m2_asr/asr/whisper_ct2.py`, `FasterWhisperAdapter.transcribe`: the pinned local Kannada recognizer.
5. `m3_extract/rules.py`, `extract`: builds the structured record from the actual recognized text.
6. `m6_ui/app.py`, `_page_review`: retrieves the protected transcript/audio and displays the draft.
7. `m6_ui/transcription_compare.py`, `render`: collects your optional reference and displays the comparison.
8. `integration/live_app.py`, `compare_transcript`: rechecks transcript access and scores the server's actual stored transcript using `m7_eval/asr_metrics.py`, `utterance_metrics`.

`POST /records/{record_id}/transcript/compare` accepts only `{"reference_text": "..."}` (1–4000 characters). It reuses the protected transcript route and the caller's token, denies pharmacist/researcher access, preserves generic not-found responses for hidden records, and makes no record changes. The reference is never passed into ASR or extraction.
