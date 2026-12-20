# ScholarAI

ScholarAI is an AI-powered research investigation platform that evaluates
students' research ideas against scientific publications, claim by claim.

## Project objectives

- Break research ideas into verifiable claims.
- Retrieve relevant scientific publications.
- Compare each claim with supporting evidence.
- Present clear results for student researchers.

## Technology stack

- Frontend: HTML5, CSS3, and vanilla JavaScript
- Backend: Python Flask
- Database: SQLite
- Research retrieval: ScholarXIV API (future integration)
- AI analysis: Google Gemini API (future integration)
- Version control: Git and GitHub

## Project structure

```text
scholarai/
├── app/
│   ├── routes/
│   ├── services/
│   ├── models/
│   ├── utils/
│   ├── templates/
│   └── static/
├── tests/
├── instance/
├── config.py
├── run.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Installation

From the repository root:

```bash
cd scholarai
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Environment configuration

Copy the example environment file:

```bash
cp .env.example .env
```

The API keys are placeholders for future integrations. Do not commit real
credentials.

## Run the application

```bash
export FLASK_APP=run.py
export FLASK_DEBUG=True
flask run
```

The application is normally available at `http://127.0.0.1:5000`.

## Run tests

```bash
pytest
```

## Current development status

Phase 1 is complete: the Flask application factory, modular package structure,
homepage, configuration loading, test setup, and project documentation are
initialized.

ScholarXIV retrieval and Gemini analysis are not implemented yet. The Analyze
button currently provides a clear placeholder status and does not submit or
analyze a research idea.
