# Paper Studio backend (feature 2)

FastAPI backend for `app/paper-studio`. It implements every call in
`app/paper-studio/api.ts`, following `feature2_plan.md` sections 5, 6 and 10.

## Run it (Windows, from the repo root)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        # then edit .env
uvicorn app.main:app --reload --port 8000
```

Check it at http://localhost:8000/api/v1/health and http://localhost:8000/docs.

To point the frontend at it, create `.env.local` in the repo root with
`NEXT_PUBLIC_USE_MOCK=false`, then restart `npm run dev`.

## What needs what

| Part | Needs | Without it |
|---|---|---|
| Papers, coverage, tags, export | nothing | works |
| Saved data | MongoDB (`MONGO_URL`) | in-memory, resets on restart |
| Question options and cards | Ollama with `QUESTION_MODEL` and `CARD_MODEL` pulled | Gemini, if a key is set; otherwise a clear 503 |
| Better CO suggestions | `pip install sentence-transformers` | word-overlap matching |

Use the fine-tuned model by changing only `QUESTION_MODEL` in `.env`
(for example `hf.co/<user>/<repo>:Q4_K_M`). Set `QUESTION_SYSTEM_PROMPT` to
the exact system prompt used in training, or leave it empty if none was used.

## Tests

```powershell
python -m pytest -q
```

- `test_everypath.py`: the every-choice check against trying every combination on 1,000 random papers
- `test_coverage.py`: the worked example in plan section 5, including the fix steps
- `test_api.py`: the whole demo loop through the endpoints, with Ollama faked

## Layout

```text
app/
  main.py                 routes, CORS, readable 422 errors, /health
  core/settings.py        model names, flag limits, keys (from .env)
  db/mongo.py             PyMongo Async store, or in-memory
  data/                   sample course and bank (same as the frontend mock)
  schemas/papers.py       Pydantic models matching types.ts
  routers/papers.py       steps 1, 2, 3, 7, 8
  routers/factory.py      step 5
  parsers/docx_text.py    Word, .txt and pasted questions
  engines/everypath.py    every-choice check
  engines/coverage.py     marks, shares and flags
  ml/tagger.py            CO and Bloom's suggestions
  services/generator.py   fine-tuned Qwen -> normal Qwen -> Gemini
  services/llm.py         Ollama and Gemini clients
  exporters/word.py       the Word paper
```
