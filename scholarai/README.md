# ScholarAI

ScholarAI is a medical and biomedical research investigation platform. It retrieves scientific literature and abstracts from ScholarXIV, then uses Google Gemini to assess supporting, opposing, mixed, and inconclusive evidence. The investigation API rejects questions without an explicit medical or biomedical focus. It is a research-support tool, not a diagnostic or treatment system.

## Stack

- Frontend: HTML, CSS, vanilla JavaScript
- Backend: Python Flask
- Literature retrieval: ScholarXIV Papers API
- Evidence analysis: Google Gemini API

## Setup (Windows PowerShell)

Run these commands from the \`scholarai\` directory:

\`\`\`powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
\`\`\`

Add your own API keys to \`.env\`:

- \`SCHOLARXIV_API_KEY\`: create a key in the ScholarXIV developer dashboard.
- \`GEMINI_API_KEY\`: create a key in Google AI Studio.
- \`GEMINI_MODEL\`: defaults to \`gemini-3.8-flash\`. Set this to a model enabled for your key if necessary.

Never commit \`.env\` or expose keys in frontend JavaScript.

## Run

\`\`\`powershell
python run.py
\`\`\`

Open \`http://127.0.0.1:5000\`.

## API

- \`GET /api/health\`: reports whether the two API keys are configured (never returns their values).
- \`POST /api/investigate\`: accepts JSON \`{"research_idea":"your hypothesis"}\`, retrieves papers from ScholarXIV, and sends their abstracts to Gemini for analysis.
- \`GET /api/investigate/<investigation_id>\`: retrieves a completed investigation saved in SQLite.
- \`GET /api/providers\`: reports the configured server-side AI provider and model without exposing keys.

The investigation response includes a verdict, summary, supporting evidence, opposing evidence, mixed evidence, limitations, and references.

## Diagnostics

The backend reports separate error codes for ScholarXIV DNS, connection, timeout, authentication, and rate-limit failures, and for corresponding Gemini failures. A DNS error means the server cannot resolve the configured hostname; it is not an API-key error.

Test the backend environment itself. A successful DNS lookup on your laptop does not prove that a remote hosting environment can resolve the same hostname.

## Vercel

The repository root contains one Python serverless function entry point.

```bash
npx vercel@latest login
npx vercel@latest --prod
```

Set \`SCHOLARXIV_API_KEY\`, \`GEMINI_API_KEY\`, \`GEMINI_MODEL\`, and \`SECRET_KEY\` in the Vercel project environment.
Optional direct public-source retrieval is enabled with \`DIRECT_SCIENTIFIC_SOURCES=true\`.
The SQLite \`DATABASE_PATH\` is suitable for local/long-lived deployments; Vercel serverless filesystem storage is ephemeral. Use a persistent database provider for durable retrieval in production.

## Tests

\`\`\`powershell
pytest
\`\`\`

Tests mock external API calls and do not require real API keys or internet access.
