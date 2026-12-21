# Dog Size & Clothing Estimator

A Flask web app that estimates a dog's body measurements from a single photo and recommends a clothing size from the Mascotas Cloud reference chart. Photo analysis is powered by Google Gemini; when no API key is configured the app still runs in a clearly labelled **offline demo mode** so the whole flow can be explored.

![Python](https://img.shields.io/badge/python-3.12+-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)
![Tests](https://github.com/AI-GSMT/dog-size-recommendation/actions/workflows/tests.yml/badge.svg)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

> **Estimates only.** Measurements come from visual analysis and carry a margin of error. For a guaranteed fit — especially for puppies or unusually proportioned dogs — measure your dog with a tape measure. This project is not affiliated with Mascotas Cloud; sizing can vary between brands.

## Features

- **Photo upload** with drag-and-drop, format validation (JPG, PNG, WEBP) and a size limit.
- **AI photo analysis** (Gemini) for breed, life stage, and estimated weight, chest, neck, and body length, each with an uncertainty range.
- **Deterministic size recommendation** computed in Python against an editable size chart; the AI never picks the size directly.
- **Breed profile page** with temperament, care essentials, fun facts and shopping keywords.
- **Graceful offline demo mode** when `GEMINI_API_KEY` is missing or the API call fails — no crash, just clearly simulated results.
- **Privacy-minded image handling**: uploads are processed in memory, EXIF/GPS metadata is stripped, and images are resized before being sent to the model.
- **Responsive UI** with accessible markup, plus a small automated test suite.

## How it works

1. The uploaded image is validated and re-encoded to JPEG (max 1280 px, metadata removed).
2. `dogsize/estimator.py` sends the image to Gemini with a strict JSON prompt and sanitises the response (confidence levels, plausible measurement bounds, text length limits).
3. `dogsize/sizing.py` scores every size in the reference chart by weighted distance from the estimated measurements and returns the best fit, a fit label (Snug / Regular / Relaxed) and an explanation.
4. `templates/recommend.html` renders the measurements, recommendation, highlighted chart row and a link to the breed profile.

```
Browser ──► Flask routes (dogsize/routes.py)
                │
                ├─ imaging.py      validate, resize, strip metadata
                ├─ estimator.py    Gemini photo analysis  ──► sizing.py (size chart)
                ├─ breed_info.py   Gemini breed profile (or offline fallback)
                └─ gemini_client.py (optional google-genai wrapper)
```

## Project structure

```
dog-size-recommendation/
├── app.py                      # entry point (`python app.py` / WSGI `app:app`)
├── dogsize/
│   ├── __init__.py             # app factory, error handlers
│   ├── routes.py               # pages: home, upload, results, breed details, API check
│   ├── estimator.py            # photo analysis + demo mode
│   ├── gemini_client.py        # optional Gemini SDK wrapper
│   ├── breed_info.py           # breed profiles with offline fallback
│   ├── sizing.py               # reference size chart + recommendation logic
│   └── imaging.py              # upload validation and normalisation
├── templates/                  # Jinja templates (base, index, upload, recommend, …)
├── static/
│   ├── css/style.css
│   ├── js/script.js            # slideshow, drag-and-drop upload
│   └── dog_images/             # placeholder illustrations for the slideshow
├── tests/                      # pytest suite
├── requirements.txt
├── requirements-dev.txt
├── Dockerfile
├── .env.example
└── LICENSE
```

## Quick start

Requires Python 3.12+.

```bash
git clone https://github.com/AI-GSMT/dog-size-recommendation.git
cd dog-size-recommendation

python -m venv .venv
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

Run the app:

```bash
python app.py
# or: flask --app app run --debug
```

Open <http://127.0.0.1:5000>. Without any configuration the app runs in **demo mode** with simulated measurements, so you can try the full flow immediately.

### Enable real AI analysis

1. Get a Google Gemini API key from <https://aistudio.google.com/apikey>.
2. Copy `.env.example` to `.env` and set:

```dotenv
GEMINI_API_KEY=your-key-here
GEMINI_MODEL=gemini-2.5-flash
SECRET_KEY=generate-a-random-value
```

The app loads `.env` automatically via `python-dotenv`. If the API call fails (bad key, quota, network), the app shows the error and falls back to demo results instead of crashing.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `GEMINI_API_KEY` | *(empty → demo mode)* | Google Gemini API key |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Model used for photo analysis and breed profiles |
| `SECRET_KEY` | random per start | Signs Flask session cookies (set a stable value in production) |
| `FLASK_DEBUG` | `0` | Set to `1` for the Werkzeug debugger (development only) |
| `HOST` / `PORT` | `127.0.0.1` / `5000` | Dev server binding used by `python app.py` |

## Routes

| Route | Methods | Description |
| --- | --- | --- |
| `/` | GET | Home page with slideshow and quick-start call to action |
| `/upload` | GET, POST | Upload form; POST analyses the photo and renders results |
| `/dog-details/<breed>` | GET | Breed profile (age defaults to `Unknown`) |
| `/dog-details/<breed>/<age>` | GET | Breed profile for a specific life stage |
| `/api/test` | GET | Reports local configuration status; never reveals the full key and makes no API call |

## Size chart

The reference chart lives in `dogsize/sizing.py` (`SIZE_CHART`) and can be edited without touching any other code. Current ranges (inclusive):

| Size | Weight (kg) | Body length (cm) | Neck (cm) | Chest (cm) |
| --- | --- | --- | --- | --- |
| XS | 2 – 4 | 20 – 26 | 20 – 24 | 28 – 33 |
| S | 4 – 7 | 26 – 31 | 24 – 28 | 33 – 39 |
| M | 7 – 12 | 31 – 37 | 28 – 33 | 39 – 47 |
| L | 12 – 20 | 37 – 44 | 33 – 39 | 47 – 56 |
| XL | 20 – 30 | 44 – 52 | 39 – 46 | 56 – 66 |
| XXL | 30 – 45 | 52 – 60 | 46 – 53 | 66 – 78 |

**Recommendation logic:** each size is scored by the weighted distance of the estimate outside its range (chest 40 %, weight 25 %, body length 25 %, neck 10 %). The lowest score wins; ties go to the smaller size because the ranges are inclusive. The fit label reflects where the estimates sit inside the chosen range (lower third = Snug, middle = Regular, upper third = Relaxed).

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

The suite covers sizing logic and chart integrity, image validation, Gemini response sanitisation and fallbacks, and all routes (including demo mode).

## Docker

```bash
docker build -t dog-size-recommendation .
docker run --rm -p 8000:8000 --env-file .env dog-size-recommendation
```

Then open <http://127.0.0.1:8000>. The container runs the app with Gunicorn.

## Security notes

- `SECRET_KEY` and `GEMINI_API_KEY` are read from environment variables; `.env` is git-ignored.
- Uploads are capped at 8 MB (`MAX_CONTENT_LENGTH` plus an application-level check) and processed strictly in memory — nothing is written to disk.
- Image bytes are decoded with Pillow, resized and re-saved as JPEG, which discards EXIF/GPS metadata.
- The `/api/test` page shows only a short key prefix and length, never the key itself.
- AI output is treated as untrusted text: fields are length-capped, control characters removed, confidence values whitelisted, and measurements rejected if outside plausible ranges.

## Roadmap

- Optional caching of breed profiles to reduce API calls.
- More reference size charts for other retailers.
- User-adjustable measurements before generating a recommendation.
- Optional batch upload for multiple dogs.

## License

Released under the [MIT License](LICENSE).
