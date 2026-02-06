
from __future__ import annotations

import json
import pickle
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Tuple

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from app.utils import fix_mojibake


# -----------------------------------------------------------------------------
# Model loading
# -----------------------------------------------------------------------------
PROJECT_DIR = Path(__file__).resolve().parent
MODEL_DIR = PROJECT_DIR / "models"
MODEL_DIR.mkdir(exist_ok=True)

PKL_PATH = MODEL_DIR / "akkadian_model.pkl"
JSON_PATH = MODEL_DIR / "akkadian_model.json"

ModelPackage = Dict[str, Any]
MODEL: ModelPackage | None = None


def _load_model() -> ModelPackage:
    """
    Loads either:
      - app/models/akkadian_model.pkl (preferred), or
      - app/models/akkadian_model.json (fallback)

    Your notebook already exports both formats.
    """
    if PKL_PATH.exists():
        with PKL_PATH.open("rb") as f:
            model_data = pickle.load(f)
            # Fix potential mojibake in the model itself
            for key in ["lexicon", "sentence_dict"]:
                if key in model_data and isinstance(model_data[key], dict):
                    # We create a new dict to avoid modifying in place while iterating or complex key issues
                    fixed_dict = {}
                    for k, v in model_data[key].items():
                        k_fixed = fix_mojibake(k)
                        v_fixed = fix_mojibake(v) if isinstance(v, str) else v
                        fixed_dict[k_fixed] = v_fixed
                    model_data[key] = fixed_dict
            
            # Phrase dict is Dict[str, list]
            if "phrase_dict" in model_data:
                fixed_phrase = {}
                for k, v in model_data["phrase_dict"].items():
                    k_fixed = fix_mojibake(k)
                    v_fixed = [fix_mojibake(x) for x in v] if isinstance(v, list) else v
                    fixed_phrase[k_fixed] = v_fixed
                model_data["phrase_dict"] = fixed_phrase
                
            return model_data

    if JSON_PATH.exists():
        with JSON_PATH.open("r", encoding="utf-8") as f:
            return json.load(f)

    raise FileNotFoundError(
        "No model found. Put akkadian_model.pkl or akkadian_model.json inside app/models/"
    )


# -----------------------------------------------------------------------------
# Translation logic (ported from your notebook)
# -----------------------------------------------------------------------------
def preprocess(text: str) -> str:
    if text is None:
        return ""
    return re.sub(r"\s+", " ", str(text).strip())


def postprocess(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"\s+", " ", text.strip())
    text = text.replace(" ,", ",").replace(" .", ".").replace("( ", "(").replace(" )", ")")
    if text and not text[0].isupper():
        text = text[0].upper() + text[1:]
    return text


def find_best_sentence_match(test_text: str, sentence_dict: Dict[str, str]) -> Tuple[str | None, float]:
    test_clean = re.sub(r"\s+", " ", test_text.lower().strip())

    if test_clean in sentence_dict:
        return sentence_dict[test_clean], 1.0

    test_words = set(test_clean.split())
    best_match = None
    best_score = 0.0

    for akk_sent, eng_sent in sentence_dict.items():
        train_words = set(akk_sent.split())
        if not train_words:
            continue

        overlap = len(test_words & train_words)
        union = len(test_words | train_words)
        score = (overlap / union) if union > 0 else 0.0

        if overlap >= 2:
            score *= 1.3
        if overlap >= 4:
            score *= 1.2
        if test_words.issubset(train_words) or train_words.issubset(test_words):
            score *= 1.5

        if score > best_score:
            best_score = score
            best_match = eng_sent

    if best_score > 0.25:
        return best_match, best_score

    return None, 0.0


def get_phrase_translation(phrase: str, phrase_dict: Dict[str, list]) -> str | None:
    if phrase in phrase_dict:
        translations = phrase_dict[phrase]
        return Counter(translations).most_common(1)[0][0] if translations else None

    phrase_lower = phrase.lower()
    if phrase_lower in phrase_dict:
        translations = phrase_dict[phrase_lower]
        return Counter(translations).most_common(1)[0][0] if translations else None

    return None


def find_word_in_lexicon(word: str, lexicon: Dict[str, str]) -> str | None:
    if word in lexicon:
        return lexicon[word]
    word_lower = word.lower()
    if word_lower in lexicon:
        return lexicon[word_lower]
    word_clean = re.sub(r"[^\w]", "", word)
    if word_clean in lexicon:
        return lexicon[word_clean]
    word_clean_lower = word_clean.lower()
    if word_clean_lower in lexicon:
        return lexicon[word_clean_lower]
    return None


def translate_text_optimized(
    text: str,
    lexicon: Dict[str, str],
    phrase_dict: Dict[str, list],
    sentence_dict: Dict[str, str],
) -> str:
    text = preprocess(text)
    if not text:
        return ""

    if sentence_dict:
        best_match, score = find_best_sentence_match(text, sentence_dict)
        if best_match and score > 0.25:
            return postprocess(best_match)

    words = text.split()
    translations: list[str] = []
    i = 0

    while i < len(words):
        matched = False

        for length in range(min(6, len(words) - i), 0, -1):
            phrase = " ".join(words[i : i + length])
            phrase_trans = get_phrase_translation(phrase, phrase_dict)
            if phrase_trans:
                translations.append(phrase_trans)
                i += length
                matched = True
                break

        if not matched:
            word = words[i]
            word_trans = find_word_in_lexicon(word, lexicon)
            if word_trans:
                translations.append(word_trans)
            else:
                if len(word) > 2 and not word.isdigit():
                    translations.append(word)
            i += 1

    result = " ".join(translations)
    result = re.sub(r"\s+", " ", result)

    words_result = result.split()
    cleaned_words = []
    prev_word = None
    for w in words_result:
        if w != prev_word:
            cleaned_words.append(w)
        prev_word = w

    return postprocess(" ".join(cleaned_words))


# -----------------------------------------------------------------------------
# API + UI
# -----------------------------------------------------------------------------
app = FastAPI(title="Old Assyrian → English Translator", version="1.0.0")

app.mount("/static", StaticFiles(directory=str(PROJECT_DIR / "static")), name="static")


class TranslateRequest(BaseModel):
    text: str


@app.on_event("startup")
def startup() -> None:
    global MODEL
    MODEL = _load_model()


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html_path = PROJECT_DIR / "static" / "index.html"
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


@app.get("/api/metadata")
def metadata() -> Dict[str, Any]:
    if MODEL is None:
        raise HTTPException(status_code=500, detail="Model not loaded")
    return MODEL.get("metadata", {})


@app.post("/api/translate")
def translate(req: TranslateRequest) -> Dict[str, str]:
    if MODEL is None:
        raise HTTPException(status_code=500, detail="Model not loaded")

    text = (req.text or "").strip()
    if not text:
        return {"translation": ""}

    # Fix encoding issues in input text
    original_repr = repr(text)
    text = fix_mojibake(text)
    if repr(text) != original_repr:
        print(f"Fixed mojibake: {original_repr} -> {repr(text)}")

    lexicon = MODEL.get("lexicon", {})
    phrase_dict = MODEL.get("phrase_dict", {})
    sentence_dict = MODEL.get("sentence_dict", {})

    out = translate_text_optimized(text, lexicon, phrase_dict, sentence_dict)
    return {"translation": out}


@app.get("/download/model.pkl")
def download_pkl() -> FileResponse:
    if not PKL_PATH.exists():
        raise HTTPException(status_code=404, detail="akkadian_model.pkl not found")
    return FileResponse(path=str(PKL_PATH), filename="akkadian_model.pkl", media_type="application/octet-stream")


@app.get("/download/model.json")
def download_json() -> FileResponse:
    if not JSON_PATH.exists():
        raise HTTPException(status_code=404, detail="akkadian_model.json not found")
    return FileResponse(path=str(JSON_PATH), filename="akkadian_model.json", media_type="application/json")


@app.get("/about", response_class=HTMLResponse)
def about() -> HTMLResponse:
    return HTMLResponse((PROJECT_DIR / "static" / "about.html").read_text(encoding="utf-8"))


@app.get("/contact", response_class=HTMLResponse)
def contact() -> HTMLResponse:
    return HTMLResponse((PROJECT_DIR / "static" / "contact.html").read_text(encoding="utf-8"))
