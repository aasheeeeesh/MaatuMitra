"""Write voice_prototype/server/packs/{kn,hi,ta}.json.

Kannada comes from the project's own lists (data/lexicon/drugs.csv, m3_extract symptoms, the
kannada-nlp negation table, the round-v7 number words and written-form table). Hindi and Tamil
are small hand-written starter packs: AI-composed, NOT native-validated.

    python voice_prototype/tools/make_packs.py
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "voice_prototype/server/packs"
sys.path.insert(0, str(ROOT))
from integration.asr_v7_data import HALVES, number_words  # noqa: E402

COMMON_DRUGS = (  # (id, antibiotic, hindi, tamil)
    ("paracetamol", False, "पैरासिटामोल", "பாராசிட்டமால்"),
    ("amoxicillin", True, "एमोक्सिसिलिन", "அமாக்ஸிசிலின்"),
    ("azithromycin", True, "एज़िथ्रोमाइसिन", "அசித்ரோமைசின்"),
    ("cefixime", True, "सेफिक्साइम", "செஃபிக்சைம்"),
    ("ciprofloxacin", True, "सिप्रोफ्लोक्सासिन", "சிப்ரோஃப்ளாக்சசின்"),
    ("metronidazole", True, "मेट्रोनिडाज़ोल", "மெட்ரோனிடசோல்"),
    ("doxycycline", True, "डॉक्सीसाइक्लिन", "டாக்ஸிசைக்ளின்"),
    ("ibuprofen", False, "आइबुप्रोफेन", "ஐபுப்ரோஃபென்"),
    ("cetirizine", False, "सेटिरिज़िन", "செட்ரிசின்"),
    ("ors", False, "ओआरएस", "ஓஆர்எஸ்"),
    ("zinc", False, "जिंक", "ஜிங்க்"),
)
ANTIBIOTIC_CLASSES = {"antibiotic"}


def kannada() -> dict:
    drugs = []
    with (ROOT / "data/lexicon/drugs.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            names = [row["generic_en"], row["kn_primary"], *row["kn_variants"].split("|")]
            names += row["roman_variants"].split("|")
            names = [n.strip() for n in names if n.strip() and not n.strip().isdigit()]
            drugs.append(
                {
                    "id": row["generic_en"],
                    "antibiotic": row["class"] in ANTIBIOTIC_CLASSES,
                    "names": list(dict.fromkeys(names)),
                }
            )
    sym = yaml.safe_load((ROOT / "m3_extract/data/symptoms.yaml").read_text("utf-8"))["symptoms"]
    neg = yaml.safe_load(
        (ROOT / ".claude/skills/kannada-nlp/negation_table.yaml").read_text("utf-8")
    )["entries"]
    numbers = {}
    for n in [*range(1, 10000), *HALVES]:  # same table as integration/asr_v7.written_form
        try:
            numbers[number_words(str(n))] = str(n)
        except KeyError:
            continue
    return {
        "lang": "kn",
        "name": "ಕನ್ನಡ Kannada",
        "bcp47": "kn-IN",
        "speech": "local",
        "drugs": drugs,
        "symptoms": [{"id": k, "names": v["kn"] + v["latin"]} for k, v in sym.items()],
        "negation_words": [
            e["pattern"].strip("^$") for e in neg if e["type"] == "strong_whole_token"
        ],
        "negation_suffixes": [e["pattern"] for e in neg if e["type"] == "suffix"],
        "not_negation": [e["pattern"].strip("^$") for e in neg if e["type"] == "must_not_trigger"],
        "yes": ["ಹೌದು", "ಹೂಂ", "ಹೂ", "ಸರಿ", "ಓಕೆ", "ok", "yes"],
        "no": ["ಇಲ್ಲ", "ಇಲ್ಲಾ", "ತಪ್ಪು", "no"],
        "units": {
            "mg": ["mg", "ಮಿಲಿಗ್ರಾಂ", "ಮಿಲಿಗ್ರಾಮ್", "ಎಂ ಜಿ", "ಎಂಜಿ"],
            "ml": ["ml", "ಮಿಲಿಲೀಟರ್", "ಎಂ ಎಲ್", "ಎಂಎಲ್"],
            "tablet": ["ಮಾತ್ರೆ", "tablet", "ಟ್ಯಾಬ್ಲೆಟ್"],
            "spoon": ["ಚಮಚ"],
        },
        "loanwords": {
            "ಮಿಲಿಗ್ರಾಂ": "mg",
            "ಮಿಲಿಗ್ರಾಮ್": "mg",
            "ಮಿಲಿಗ್ರಾಮ": "mg",
            "ಮಿಲಿಲೀಟರ್": "ml",
            "ಮಿಲಿಲೀಟರ್‌": "ml",
            "ಟ್ಯಾಬ್ಲೆಟ್": "tablet",
            "ಇಂಜೆಕ್ಷನ್": "injection",
            "ಫೀವರ್": "fever",
            "ಓಕೆ": "ok",
            "ಎಂಜಿ": "ಎಂ ಜಿ",
            "ಎಂಎಲ್": "ಎಂ ಎಲ್",
        },
        "dose_units": ["mg", "ml", "mcg", "ಎಂ"],
        "number_words": numbers,
        "days_words": ["ದಿನ", "ದಿನದಿಂದ", "ದಿನಗಳು", "ದಿವಸ", "ದಿನಕ್ಕೆ"],
        "words": {
            "taken": "ಕೊಟ್ಟಿದೆ ಅಥವಾ ತೆಗೆದುಕೊಂಡಿದ್ದಾರೆ",
            "not_taken": "ತೆಗೆದುಕೊಂಡಿಲ್ಲ",
            "present": "ಇದೆ",
            "absent": "ಇಲ್ಲ",
            "days": "ದಿನ",
        },
        "prompts": {
            "which_patient": "ನಮಸ್ಕಾರ. ರೋಗಿಯ ಹೆಸರು ಹೇಳಿ.",
            "confirm_patient": "{name}, ವಯಸ್ಸು {age}, {village}. ಭೇಟಿ ಶುರು ಮಾಡಲೇ?",
            "patient_not_found": "ಆ ಹೆಸರಿನ ರೋಗಿ ಸಿಗಲಿಲ್ಲ. ಮತ್ತೆ ಹೇಳಿ.",
            "recording": "ರೆಕಾರ್ಡ್ ಆಗುತ್ತಿದೆ. ಸಾಮಾನ್ಯವಾಗಿ ಮಾತನಾಡಿ. ಮುಗಿದಾಗ ನಿಲ್ಲಿಸಿ ಒತ್ತಿ.",
            "didnt_hear": "ಯಾರೂ ಮಾತನಾಡಿದ್ದು ಕೇಳಿಸಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
            "noisy": "ಇಲ್ಲಿ ಗದ್ದಲ ಇದೆ. ಹತ್ತಿರ ಬನ್ನಿ ಅಥವಾ ಶಾಂತ ಸ್ಥಳಕ್ಕೆ ಹೋಗಿ.",
            "confirm_item": "{item}. ಸರಿಯೇ? ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ.",
            "yes_or_no": "ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಮಾತ್ರ ಹೇಳಿ.",
            "say_again": "ದಯವಿಟ್ಟು ಅದನ್ನು ಮತ್ತೆ ಹೇಳಿ.",
            "keypad": "ದಯವಿಟ್ಟು ಕೈಯಿಂದ ಬರೆಯಿರಿ.",
            "nothing_found": "ಔಷಧ ಅಥವಾ ಲಕ್ಷಣ ಸಿಗಲಿಲ್ಲ. ಮತ್ತೆ ರೆಕಾರ್ಡ್ ಮಾಡಿ.",
            "all_confirmed": "ಎಲ್ಲವೂ ದೃಢಪಡಿಸಲಾಗಿದೆ. ವೈದ್ಯರಿಗೆ ಕಳುಹಿಸಿ ಒತ್ತಿ.",
            "sent": "ವೈದ್ಯರಿಗೆ ಕಳುಹಿಸಲಾಗಿದೆ. ವೈದ್ಯರು ಒಪ್ಪುವವರೆಗೆ ಏನೂ ಉಳಿಸಲಾಗಿಲ್ಲ.",
        },
    }


def small_pack(lang: str) -> dict:
    hi = lang == "hi"
    col = 2 if hi else 3
    numbers_hi = {
        "एक": "1", "दो": "2", "तीन": "3", "चार": "4", "पाँच": "5", "पांच": "5", "छह": "6",
        "सात": "7", "आठ": "8", "नौ": "9", "दस": "10", "बीस": "20", "पचास": "50", "सौ": "100",
        "आधा": "0.5", "डेढ़": "1.5", "ढाई": "2.5", "दो सौ": "200", "ढाई सौ": "250",
        "चार सौ": "400", "पाँच सौ": "500", "पांच सौ": "500", "एक हज़ार": "1000", "हज़ार": "1000",
    }  # fmt: skip
    numbers_ta = {
        "ஒன்று": "1", "இரண்டு": "2", "மூன்று": "3", "நான்கு": "4", "ஐந்து": "5", "ஆறு": "6",
        "ஏழு": "7", "எட்டு": "8", "ஒன்பது": "9", "பத்து": "10", "இருபது": "20", "ஐம்பது": "50",
        "நூறு": "100", "இருநூறு": "200", "இருநூற்று ஐம்பது": "250", "நானூறு": "400",
        "ஐநூறு": "500", "ஆயிரம்": "1000", "அரை": "0.5",
    }  # fmt: skip
    return {
        "lang": lang,
        "name": "हिन्दी Hindi" if hi else "தமிழ் Tamil",
        "bcp47": "hi-IN" if hi else "ta-IN",
        "speech": "browser",
        "drugs": [{"id": d[0], "antibiotic": d[1], "names": [d[0], d[col]]} for d in COMMON_DRUGS],
        "symptoms": [
            {"id": "fever", "names": ["बुखार", "fever"] if hi else ["காய்ச்சல்", "fever"]},
            {"id": "cough", "names": ["खांसी", "खाँसी"] if hi else ["இருமல்"]},
            {"id": "cold", "names": ["जुकाम", "सर्दी"] if hi else ["சளி"]},
            {"id": "diarrhoea", "names": ["दस्त"] if hi else ["வயிற்றுப்போக்கு"]},
            {"id": "vomiting", "names": ["उल्टी"] if hi else ["வாந்தி"]},
            {"id": "headache", "names": ["सिरदर्द", "सर दर्द"] if hi else ["தலைவலி"]},
        ],
        "negation_words": ["नहीं", "नही", "ना", "न", "मत"] if hi else ["இல்லை", "இல்ல", "வேண்டாம்"],
        "negation_suffixes": [] if hi else ["வில்லை$", "க்கலை$"],
        "not_negation": [],
        "yes": ["हाँ", "हां", "हा", "जी", "सही", "ठीक", "yes", "ok"]
        if hi
        else ["ஆமா", "ஆமாம்", "சரி", "yes", "ok"],
        "no": ["नहीं", "नही", "ना", "गलत", "no"] if hi else ["இல்லை", "இல்ல", "தவறு", "no"],
        "units": {
            "mg": ["mg", "मिलीग्राम", "एमजी"] if hi else ["mg", "மில்லிகிராம்"],
            "ml": ["ml", "मिलीलीटर", "एमएल"] if hi else ["ml", "மில்லி"],
            "tablet": ["गोली", "tablet", "टैबलेट"] if hi else ["மாத்திரை", "tablet"],
        },
        "loanwords": {"मिलीग्राम": "mg", "एमजी": "mg", "मिलीलीटर": "ml", "एमएल": "ml"}
        if hi
        else {"மில்லிகிராம்": "mg", "மில்லி": "ml"},
        "dose_units": ["mg", "ml", "mcg"],
        "number_words": numbers_hi if hi else numbers_ta,
        "days_words": ["दिन", "दिनों"] if hi else ["நாள்", "நாட்கள்", "நாளாக"],
        "words": {
            "taken": "दी गई या ली",
            "not_taken": "नहीं लिया",
            "present": "है",
            "absent": "नहीं है",
            "days": "दिन",
        }
        if hi
        else {
            "taken": "கொடுக்கப்பட்டது அல்லது எடுத்தார்",
            "not_taken": "எடுக்கவில்லை",
            "present": "உள்ளது",
            "absent": "இல்லை",
            "days": "நாள்",
        },
        "prompts": {
            "which_patient": "नमस्ते। मरीज़ का नाम बोलिए।",
            "confirm_patient": "{name}, उम्र {age}, {village}. विज़िट शुरू करें?",
            "patient_not_found": "इस नाम का मरीज़ नहीं मिला। फिर से बोलिए।",
            "recording": "रिकॉर्ड हो रहा है। सामान्य रूप से बोलिए। खत्म होने पर रोकें दबाइए।",
            "didnt_hear": "कोई बोलता हुआ सुनाई नहीं दिया। फिर से कोशिश कीजिए।",
            "noisy": "यहाँ बहुत शोर है। पास आइए या शांत जगह पर जाइए।",
            "confirm_item": "{item}. सही है? हाँ या नहीं बोलिए।",
            "yes_or_no": "सिर्फ़ हाँ या नहीं बोलिए।",
            "say_again": "कृपया इसे फिर से बोलिए।",
            "keypad": "कृपया हाथ से लिखिए।",
            "nothing_found": "कोई दवा या लक्षण नहीं मिला। फिर से रिकॉर्ड कीजिए।",
            "all_confirmed": "सब पुष्टि हो गई। डॉक्टर को भेजें दबाइए।",
            "sent": "डॉक्टर को भेजा गया। डॉक्टर की मंज़ूरी तक कुछ सेव नहीं हुआ।",
        }
        if hi
        else {
            "which_patient": "வணக்கம். நோயாளியின் பெயரைச் சொல்லுங்கள்.",
            "confirm_patient": "{name}, வயது {age}, {village}. வருகையைத் தொடங்கலாமா?",
            "patient_not_found": "அந்தப் பெயரில் நோயாளி இல்லை. மீண்டும் சொல்லுங்கள்.",
            "recording": "பதிவு நடக்கிறது. இயல்பாகப் பேசுங்கள். முடிந்ததும் நிறுத்து அழுத்துங்கள்.",
            "didnt_hear": "யாரும் பேசியது கேட்கவில்லை. மீண்டும் முயலுங்கள்.",
            "noisy": "இங்கே சத்தம் அதிகம். அருகில் வாருங்கள் அல்லது அமைதியான இடத்துக்குச் செல்லுங்கள்.",
            "confirm_item": "{item}. சரியா? ஆமாம் அல்லது இல்லை என்று சொல்லுங்கள்.",
            "yes_or_no": "ஆமாம் அல்லது இல்லை என்று மட்டும் சொல்லுங்கள்.",
            "say_again": "தயவுசெய்து மீண்டும் சொல்லுங்கள்.",
            "keypad": "தயவுசெய்து கையால் எழுதுங்கள்.",
            "nothing_found": "மருந்து அல்லது அறிகுறி கிடைக்கவில்லை. மீண்டும் பதிவு செய்யுங்கள்.",
            "all_confirmed": "அனைத்தும் உறுதி செய்யப்பட்டது. மருத்துவருக்கு அனுப்பு அழுத்துங்கள்.",
            "sent": "மருத்துவருக்கு அனுப்பப்பட்டது. மருத்துவர் ஒப்புதல் வரை எதுவும் சேமிக்கப்படவில்லை.",
        },
    }


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for lang, pack in (("kn", kannada()), ("hi", small_pack("hi")), ("ta", small_pack("ta"))):
        (OUT / f"{lang}.json").write_text(
            json.dumps(pack, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n"
        )
        print(lang, len(pack["drugs"]), "drugs")
