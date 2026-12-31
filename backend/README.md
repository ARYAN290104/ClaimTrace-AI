# ClaimTrace AI — Backend

## Setup (Windows PowerShell)

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### Optional AI configuration
Edit `.env` and set `LLM_API_KEY`, `LLM_BASE_URL`, and `LLM_MODEL` for an OpenAI-compatible chat-completions API. Never commit `.env` or expose the key in frontend code. Without a key, the app uses sentence-level extraction and clearly labels results `needs_review`; it does not pretend keyword matching proves a claim.

### Limitations
Search results are leads, not proof. Search availability depends on network access and the search provider. Always open sources and verify the original context. Do not use this MVP for medical, legal, financial, or other high-stakes decisions.
