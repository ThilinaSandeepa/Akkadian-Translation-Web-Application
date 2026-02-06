# Akkadian → English Translation Web App

A web application for translating Old Assyrian/Akkadian transliterations to English using a statistical translation model.

## Features

- **Translation API**: Translate Akkadian text via REST API
- **Web Interface**: User-friendly interface with translation form
- **Encoding Fix**: Automatic mojibake/encoding error correction
- **Model Download**: Export trained model in PKL/JSON formats

## Installation

```bash
# Create virtual environment
python -m venv .venv

# Activate (Windows)
.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Running the App

```bash
uvicorn app.main:app --reload
```

Open http://localhost:8000 in your browser.

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Web interface |
| `/api/translate` | POST | Translate text (JSON: `{"text": "akkadian text"}`) |
| `/api/metadata` | GET | Model metadata |
| `/about` | GET | About page |
| `/contact` | GET | Contact page |
| `/download/model.pkl` | GET | Download model (pickle) |
| `/download/model.json` | GET | Download model (JSON) |

## Project Structure

```
akkadian_translation_webapp/
├── app/
│   ├── main.py          # FastAPI application
│   ├── utils.py         # Encoding utilities
│   ├── models/          # Translation model files
│   └── static/          # HTML templates
├── requirements.txt
└── README.md
```

## Technology Stack

- **Backend**: FastAPI + Uvicorn
- **Model**: Statistical phrase-based translation
- **Encoding**: ftfy for mojibake repair
