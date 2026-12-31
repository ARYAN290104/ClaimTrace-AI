# ClaimTrace AI

**Evidence-powered AI research assistant for analysing factual claims.**

Built by **The AI Syndicate** for the IRYS *Prove & Build* challenge.

ClaimTrace AI helps users break text into factual claims, retrieve relevant public-web evidence, and inspect supporting or potentially contradictory sources. It is a research-assistance tool—not an authoritative fact-checking authority.

## Current version

**Backend:** 1.4.3

### Key capabilities

- Extracts individual factual claims from submitted text.
- Searches the public web for evidence using DDGS, with Brave-first and automatic fallback behaviour.
- Scores source quality using heuristic, domain-based signals.
- Ranks evidence and detects duplicate URLs using normalized URL matching.
- Groups sources by approximate registered domain to help show publisher diversity.
- Scores evidence relevance using lexical coverage and phrase matching.
- Labels evidence relevance as **Strong**, **Partial**, or **Weak**.
- Cleans source metadata and filters irrelevant evidence.
- Adds heuristic hints for potentially contradictory evidence.
- Runs bounded parallel searches for claims.
- Rejects obvious repeated placeholder text.
- Supports transparent demo mode when no LLM API key is configured.

> **Important:** Without an LLM API key, ClaimTrace AI runs in demo mode. Its heuristic evidence and contradiction signals are research aids, not proof that a claim is true or false. Users should open and assess the original sources.

## Technology stack

- **Frontend:** React, Vite
- **Backend:** Python, FastAPI
- **Search:** DDGS public-web search
- **LLM integration:** OpenAI-compatible API (optional)

## Project structure

```text
claimtrace-ai/
├── backend/
│   ├── app/
│   │   └── main.py
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── .env.example
│   └── package.json
├── start-backend.ps1
├── start-frontend.ps1
├── .gitignore
├── LICENSE
└── README.md
```

The exact frontend and backend files may evolve as development continues.

## Requirements

- Python 3.12 recommended
- Node.js 20 or later
- npm (or the package manager specified by the frontend project)

## Run locally on Windows

### 1. Clone the repository

```powershell
git clone https://github.com/YOUR-USERNAME/ClaimTrace-AI.git
cd ClaimTrace-AI
```

Replace `YOUR-USERNAME` with the GitHub account that owns the repository.

### 2. Set up the backend

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks virtual-environment activation, you can run the backend interpreter directly with:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Configure environment variables

Copy the example file:

```powershell
Copy-Item .env.example .env
```

Open `backend\.env` and add your API key only if you want to enable the optional LLM integration:

```env
LLM_API_KEY=
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
SEARCH_MAX_RESULTS=5
```

Keep real `.env` files and API keys private. Do not commit them to GitHub.

### 4. Start the backend

From the `backend` directory, with the virtual environment active:

```powershell
python -m uvicorn app.main:app --reload --port 8000
```

Backend API: `http://127.0.0.1:8000`

Interactive API documentation: `http://127.0.0.1:8000/docs`

Health endpoint: `http://127.0.0.1:8000/api/health`

### 5. Set up and start the frontend

Open a **second PowerShell window** and navigate to the `frontend` directory:

```powershell
cd path\to\ClaimTrace-AI\frontend
npm install
```

If the frontend uses Vite's default environment configuration, create its local environment file:

```powershell
Copy-Item .env.example .env
```

Then start the frontend using the script defined in `package.json`, commonly:

```powershell
npm run dev
```

Use the local URL printed by Vite in the terminal.

## API quick check

Once the backend is running, open:

`http://127.0.0.1:8000/api/health`

The health response reports the backend version, LLM configuration status, search configuration, and evidence/source intelligence capabilities.

You can also explore available endpoints and submit test requests through:

`http://127.0.0.1:8000/docs`

## Evidence and research integrity

ClaimTrace AI is designed to help users investigate claims—not to replace careful research.

- Evidence relevance and source-quality scores are heuristic signals.
- A source being reputable does not automatically mean it supports a particular claim.
- Search results and snippets can be incomplete or out of date.
- A potential contradiction is a prompt for review, not a final verdict.
- Users should inspect the original linked sources and consider publication date, context, methodology, and corroboration.
- The tool may miss relevant sources or retrieve imperfect matches.

## Current limitations

- Demo mode does not provide LLM-based claim verification.
- Public search availability and result quality depend on external search services.
- Domain-based source scoring is approximate and should not be treated as a definitive publisher-quality assessment.
- Automated relevance and contradiction signals can produce false positives or false negatives.
- The project is an MVP and has not been represented as production-audited software.

## Roadmap

Potential next improvements include:

- More robust claim-level evaluation with transparent explanations.
- Better source credibility and freshness signals.
- Expanded automated and manual test coverage.
- Deployment hardening, monitoring, and accessibility improvements.
- Clearer export and evidence-review workflows.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

---

**Created by The AI Syndicate.**
