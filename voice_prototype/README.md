# MaatuMitra Voice

**A voice-first visit recorder for India's frontline health workers.** An ASHA worker or nurse
speaks with a family in their own language; the app turns the conversation into a draft record
of symptoms and medicines (with dose, days and "taken / NOT taken"), reads it back, asks the
worker to confirm each critical item by voice, and sends it to a doctor who must check every
item and approve before anything is saved. Focus: antibiotic use, where a missed "not" or a
wrong dose changes the record.

Theme: **Healthcare access**. Prototype with synthetic demo patients only; not for clinical use.

## Demo video (3 min)

[![MaatuMitra Voice demo video](https://img.youtube.com/vi/Oc9DIaw2gTk/hqdefault.jpg)](https://youtu.be/Oc9DIaw2gTk)

▶ **Watch on YouTube: https://youtu.be/Oc9DIaw2gTk**: patient by voice, recording a Kannada
visit, voice confirmation, the dose warning, and doctor review and approval.

## Run it in the cloud (GitHub Codespaces, nothing to install)

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/aasheeeeesh/maatumitra-voice?quickstart=1)

Click the button (or **Code → Codespaces → Create codespace on main**). GitHub builds the app
from `.devcontainer/devcontainer.json`, starts it, and opens it in a new browser tab on port
3000. The first start downloads the Kannada speech model (~660 MB, a few minutes; the yellow
bar shows progress). The microphone works there because the link is HTTPS. If the tab does not
open, use the **Ports** panel → port 3000 → globe icon. The link is private to your GitHub
account unless you set the port to Public. Codespaces use your free monthly hours and stop
when idle.

## Run it (one command, no keys)

```bash
docker compose up --build
```

Open **http://localhost:3000** for the homepage (what it does, what to say, demo patients),
then press **Start recording a visit** (the voice app is at http://localhost:3000/app). The main
screen appears immediately. On the first start the
app downloads the open Kannada speech model (about 660 MB, MIT licence, checksum-verified)
into a Docker volume; the yellow bar shows progress. Later starts reuse it. No API key,
account or `.env` file is needed (`.env.example` lists the optional settings).

Without Docker: `pip install -r server/requirements.txt`, then from `server/`:
`uvicorn main:app --port 3000`.

## Try the voice flow

1. **Health worker** role, language **ಕನ್ನಡ Kannada**. The screen lists the 12 synthetic demo
   patients (for example ರಮೇಶ್ Ramesh, ಗಣೇಶ್ Ganesh, ಬಸವರಾಜ್ Basavaraj, ಪ್ರಕಾಶ್ Prakash,
   ಪದ್ಮಾ Padma, ಲಕ್ಷ್ಮಿ Lakshmi). The app says (and shows)
   "ನಮಸ್ಕಾರ. ರೋಗಿಯ ಹೆಸರು ಹೇಳಿ" – *Hello. Say the patient's name.*
2. Tap the mic and say the name (or press the sample **"ರೋಗಿಯ ಹೆಸರು ಲಕ್ಷ್ಮಿ"**). The app
   replies "Lakshmi, age 34, Hosahalli. Start the visit?" – answer **ಹೌದು ಹೌದು** (yes) or
   **ಇಲ್ಲ ಇಲ್ಲ** (no), or tap ✓ Yes / ✗ No. Repeating the word helps: a single short "ಹೌದು" is
   often clipped by the recognizer, so the app also accepts clipped forms such as "ಹವು" and shows
   what it heard when an answer is unclear.
3. Tap the mic and talk through the visit, then tap again to stop (or play
   **"Visit: cefazolin"**). The app shows what it heard and one card per medicine or symptom:
   *cefazolin – 1000 mg – 5 days – antibiotic*, with the exact words it came from.
4. For every critical item (any medicine, dose, number or "not") it asks:
   "cefazolin 1000 mg 5 days. Correct? Say yes or no." Say **ಹೌದು** to confirm or **ಇಲ್ಲ** to
   say it again; after two "no"s it offers a keypad. Each card has **▶ Play this part**, which
   plays only the words that card came from.
   Try the sample **"Unusual dose (5000 mg)"**: the app warns "Please check: this dose is
   unusual (much higher than the usual 1000 mg strength)" before asking for confirmation.
5. **Send to doctor** → "Nothing is saved until the doctor approves."
6. Switch to **Doctor**: play the recording or just the words behind any card, edit any card,
   mark each item checked;
   **Approve and save** stays locked until every item is checked. Every change is logged.
   On first start the doctor screen already holds 5 **demo records** (4 drafts, 1 approved),
   made from the bundled sample recordings and the recognizer's real output on them, so you can
   see a review before recording anything. Turn this off with `MAATUMITRA_DEMO_VISITS=off`.

The live demo records and transcribes Kannada locally. The existing Hindi and Tamil text packs are retained for earlier prototype records.

## When things go wrong

| Situation | What the app does |
|---|---|
| Silence, or noise with no speech | "I didn't hear anyone speaking" – nothing is filled in (energy and signal-to-noise check before recognition) |
| Noisy room | Warns "It's noisy here. Move closer…", marks the visit *noisy*, still shows what it heard |
| Word heard unclearly | Underlined; its card is marked **Needs check** instead of guessing |
| Drug name not on the list | Shown only as "Possible drug: paracetamol? (unconfirmed)" – never added to the record |
| Same item said two ways ("no cough… yes, cough") | Later answer kept, card marked **Needs check / said both ways** |
| Dose outside the usual range (misheard or mistaken number) | Spoken warning and **Needs check**, e.g. "much higher than the usual 1000 mg strength"; checked against each drug's usual adult dose and daily maximum |
| Mixed languages | English words inside Kannada speech are expected; doses are written as digits ("1000 mg") |
| Spelling or accent variants | Language packs list variants (e.g. ಇಲ್ಲ / ಇಲ್ಲಾ); dialect words are never "corrected" |
| Yes/no not clear | Shows what it heard ("I heard “ಹ”…"), asks again, big ✓ / ✗ buttons as a fallback |
| Speech model still downloading or unavailable | Clear status bar; samples wait until the local model is ready |

## How it works

```
mic (Web Audio, 16 kHz WAV) ─► /api/transcribe ─► IndicConformer 600M Kannada (ONNX, CPU)
                                                 ─► CTC beam search ─► script repair
                             ─► /api/extract ─► language pack rules (drugs, numbers, units, negation)
                                              ─► cards + unconfirmed suggestions
browser speech synthesis ◄── prompts in the user's language (English fallback if no voice)
SQLite (visits, audio) ◄── /api/visits … /approve (doctor only, every item checked, audit log)
```

- `server/speech.py` – model download/verification, audio checks, decoding, per-word confidence.
- `server/extract.py` – language-pack rules: written form, drugs, symptoms, doses, days,
  negation, conflicts, dose safety check, suggestions, yes/no, patient matching, and the
  time span of the words behind each card.
- `server/main.py` – API; `server/store.py` – SQLite; `server/static/` – homepage (`home.html`)
  and the voice UI (`index.html`, `app.js`, `wave.js` for the marked recording, `style.css`, `icons.svg`).
  `study.css` keeps the study page as it was when the protocol was frozen.
- `server/packs/{kn,hi,ta}.json` – language packs (Kannada built from the research project's
  34-drug lexicon and negation table; Hindi and Tamil are small, unverified starter packs).

The recognizer settings are the ones tested in the MaatuMitra research rounds: on 40 synthetic
conversations no recognizer had seen, this configuration had a punctuation-free word error of
31.7% versus 80.2% for the earlier Whisper model, with no invented drugs.

## Tests

```bash
pip install pytest httpx && cd server && pytest -q
```

40 tests: extraction rules, negation, suggestions never entering the record, conflicts, dose
safety check, word timings behind each card, yes/no, patient matching, silence/noise detection,
API roles and the doctor approval gate.

## Honest limits

- Synthetic, single-voice test audio; no native-speaker or clinical review yet.
- Very short single words (a name alone) are often misheard; short phrases work better.
- Roles are a demo switch, not real login; the full research project enforces access in PostgreSQL.
- Dose reference values come from a 34-drug list that has not had clinical review; the check
  only asks for a second look and never changes or blocks a dose.
- Sample recordings are synthetic speech from facebook/mms-tts-kan (CC BY-NC 4.0).


## End-semester study and evidence (10 December 2026)

- Run the demo natively (Python 3.11, from the repository root, models already downloaded):

  ```bash
  MAATUMITRA_MODEL_DIR=<indicconformer dir> MAATUMITRA_SECOND_MODEL_DIR=<fastconformer dir>     uvicorn main:app --app-dir voice_prototype/server --port 8331
  ```

  Without local models, `python run_demo.py` from the team's 10 December handoff downloads them once.
- **http://127.0.0.1:8331/app** is the worker and doctor demo. **http://127.0.0.1:8331/study** is the manual-entry vs voice-assisted comparison. Read `study_kit/README.md` first.
- `EVIDENCE-2026-12-10.md` covers the medicine-matching change, the thread-count speed-up, and what is still unmeasured.
- `MAATUMITRA_THREADS` now defaults to 4, or the CPU count if lower.

## Review a medicine from an uploaded visit

Open `/app`, select the Kannada patient-name sample and confirm the patient. Choose **Medicine-name review (clean)** or upload a synthetic 16-bit PCM WAV. The new sample is the clean DEV recording m1-g6-012. Its script mentions cefixime and paracetamol. The current build prefills cefixime in the draft and misses paracetamol.

Since 10 December the **worker** can act on every medicine before sending:
- **Keep** a possible name, or **choose** between two names heard on the same words.
- Pick a **different name** from the 34-name formulary.
- Set the **status** (only mentioned, taken, NOT taken), the **dose**, and **whose medicine** it is (this patient, or a family member's medicine that is not a prescription).
- Mark a name **unclear** for the doctor, **remove** a name that was not said, or **add a missed medicine**.

Every action is logged and sent with the draft. The **Two names, same words: amoxiclav** sample (DEV recording m1-c3-007) shows the app holding back "amoxicillin" because the same words also sound like amoxicillin-clavulanate.

In **Doctor → Review**, the doctor first sees what was heard and **what the health worker changed**. Then they replay the highlighted span and check each name, or choose **Remove this name** for a prefilled or worker-added name. For a weaker suggestion, choose **I heard this medicine** or **Dismiss**. Names start as **mentioned** with an empty dose. Check each field to approve the record. The original speech transcript and the doctor's edits remain available. The standalone prototype stores these synthetic visits in local SQLite. The PostgreSQL research app has a separate review workflow.

The default combined mode shares one IndicConformer encoder pass between plain decoding and a second beam biased toward 34 fixed Kannada drug names. A spelling matcher also checks adjacent words. Matching evidence on the same words can prefill the medicine name. Competing or unsupported names stay in suggestions. The worker may flag a prefill and send the draft without confirming each such name aloud. The alternative transcript reading requires both methods to agree on the same name at overlapping times. Set `MAATUMITRA_MEDICINE_MODE=span` to use only the spelling matcher for additional candidates. Set `MAATUMITRA_SECOND_MODEL_DIR` to the local pinned Vaani FastConformer TDT INT8 directory to check unresolved candidate audio excerpts. Checks use 250 ms of surrounding speech and the same fixed dictionary. No further download occurs. On systems without the native beam decoder the app falls back to greedy recognition and spelling suggestions.
