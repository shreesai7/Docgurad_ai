# DocGuard AI — Chat with Your PDF

DocGuard AI is a local-first PDF chatbot built with Python, FastAPI, SQLite, PyMuPDF, plain HTML/CSS/JavaScript, and Ollama. Create a local account, upload text-based PDFs into your private library, and ask questions grounded in relevant passages. User records, uploaded files, the session signing secret, and the database stay in the project’s private `data/` folder. No paid API key is used.

## What it does

- Upload PDFs up to 15 MB, extract selectable text, and optionally OCR scanned pages when Tesseract is installed.
- Preview PDFs inside the app, and delete them from the library with a confirmation.
- Store documents in a local SQLite database and private upload directory; each account only previews and deletes its own PDFs.
- The public welcome page shows a **Sign in** button in the top-right corner. Create an account or sign in with a username and password; each account sees only its own documents. Passwords are stored as PBKDF2 hashes and login uses a signed, HTTP-only session cookie. Document and chat APIs remain protected while signed out.
- Sign out from the workspace header. The polished, responsive login and workspace views adapt to desktop and mobile.
- Keep page numbers attached to retrieved passages, use name-focused retrieval for people questions, and ask Ollama to quote names exactly, avoid guessing, and cite pages.
- Re-read existing stored PDFs during chat so documents uploaded before this update also get page-aware retrieval and OCR.
- Offer a responsive chat UI, suggested questions, loading states, and clear model errors.
- Provide an OpenAPI interface at `http://127.0.0.1:8000/docs`.

The project is intended for a local student portfolio/demo. Accounts are local to this app and have no email verification or password reset. It is not production-secure; do not expose it to the public internet without HTTPS, account recovery, abuse controls, and additional security review.

## Hardware and local model

The default is `qwen2.5:3b`. Ollama lists this quantized model at about **1.9 GB**. On an 8 GB RAM, CPU-only Intel i3 laptop it is a reasonable small-model starting point, but generation can be slow and actual memory use varies with context, operating system, and other running apps. Close memory-heavy applications if needed. This is an estimate, not a benchmark on your laptop. The smaller `qwen2.5:1.5b` model is about 986 MB and can be selected if 3B is too slow, with a likely drop in answer quality. See [Ollama's model listing](https://ollama.com/library/qwen2.5) for current sizes.

## Install and run on Linux

Open a terminal in the project folder.

### 1. Install system packages and Python dependencies

On Fedora:

```bash
sudo dnf install -y python3 python3-pip
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

For scanned PDFs, install Tesseract OCR as well:

```bash
sudo dnf install -y tesseract tesseract-langpack-eng
```

On Debian/Ubuntu:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Install and start Ollama

Install Ollama using its official Linux instructions. The current quick install command is:

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

The installer configures the Ollama service. Enable and start it with:

```bash
sudo systemctl enable --now ollama
```

In a terminal, download the default model:

```bash
ollama pull qwen2.5:3b
```

This downloads about 1.9 GB. Also pull the embedding model used for meaning-based search:

```bash
ollama pull nomic-embed-text
```

If the embedding model is missing, DocGuard still works and falls back to keyword search. To use the smaller model instead, pull it with `ollama pull qwen2.5:1.5b`, then start the app with `OLLAMA_MODEL=qwen2.5:1.5b`.

### 3. Start DocGuard AI

Activate the environment if needed, then run:

```bash
source .venv/bin/activate
python -m uvicorn main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Swagger API documentation is at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

Stop the web app with `Ctrl+C`. Stop a manually started Ollama service with `Ctrl+C` in its terminal. If Ollama was started as a system service, it may remain running until stopped through your system’s service manager.

## Configuration

Environment variables are optional:

| Variable | Default | Purpose |
| --- | --- | --- |
| `OLLAMA_URL` | `http://127.0.0.1:11434` | Ollama API base URL |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Model name already pulled in Ollama |
| `OLLAMA_EMBED_MODEL` | `nomic-embed-text` | Embedding model for meaning-based retrieval |
| `DOCGUARD_MAX_UPLOAD_MB` | `15` | Maximum PDF upload size in MB |

Example:

```bash
OLLAMA_MODEL=qwen2.5:1.5b python -m uvicorn main:app --reload
```

Runtime files are created automatically: `data/docguard.sqlite3`, `data/uploads/`, and `data/.session_secret`. They are ignored by Git and are not included in the source ZIP.

When upgrading an older copy that already has documents but no accounts, the first account created adopts those existing documents. Later accounts receive separate libraries. The session secret and local documents are stored with owner-only filesystem permissions on Linux.

## Run tests

With the virtual environment active:

```bash
python -m pytest -q
```

The automated tests cover account registration and login, password validation, logout, session protection, per-account document isolation, the health endpoint, valid and invalid uploads, configured size limits, textless PDFs, listing, selected-document context isolation during chat, missing-document/chat validation, Ollama-unavailable errors, and deletion of the database row and stored PDF.

## Deploy online (Render + Gemini)

Ollama cannot run on free hosting, so hosted mode uses the Gemini API for answers and embeddings. Local mode (Ollama) is unchanged.

1. Create an API key in Google AI Studio and note the current generate model and embedding model names shown there.
2. On Render create a **Web Service** from this repo (Root Directory empty).
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
3. Add environment variables:

| Variable | Value |
|---|---|
| `LLM_PROVIDER` | `gemini` |
| `GEMINI_API_KEY` | your key (keep it secret) |
| `GEMINI_MODEL` | a text model name from AI Studio |
| `GEMINI_EMBED_MODEL` | an embedding model name from AI Studio |
| `DOCGUARD_SESSION_SECRET` | any random string of 32+ characters |

Notes: on free hosting the disk is temporary, so accounts and uploaded PDFs are lost on restart. Free-tier Gemini requests may be used by Google to improve its products, so do not upload private documents. Scanned PDFs need Tesseract, which is not installed on Render.

## How retrieval works

1. The PDF text is split into overlapping chunks, each labelled with its page number.
2. **Hybrid search** ranks chunks by embedding similarity (meaning, so "salary" can match "remuneration") plus a small TF-IDF keyword bonus (so exact names and numbers still count).
3. The opening chunk (title, author, cover details) is always included, then the top-ranked chunks.
4. If the embedding model is unavailable, retrieval falls back to keyword-only TF-IDF search with light plural matching.
5. The local LLM answers only from those chunks, cites pages, and replies "I could not find that in this PDF." when the answer is missing.

Earlier versions used hand-written rules tuned to one college-report format (reading a name next to a student ID, and forcing page 1 for author questions). These were removed because they did not generalize to other kinds of PDFs.

## Measure accuracy

The `eval/` folder contains a small labelled test set and an evaluation script.

```bash
python eval/make_sample_pdfs.py          # creates 3 sample PDFs of different types
python eval/evaluate.py                  # retrieval + LLM answers (Ollama must be running)
python eval/evaluate.py --retrieval-only # fast check without the LLM
python eval/evaluate.py --compare        # keyword-only vs hybrid retrieval
```

The script reports retrieval hit rate, answer accuracy, correct "not found" rate for questions the PDF cannot answer, citation accuracy, overall accuracy, and accuracy by question type (direct, paraphrase, synonym, not_in_pdf).

Answers are marked correct when they contain all the expected words, so the score is an automatic approximation: check `eval/results.json` for borderline cases. The sample PDFs are small and made up. For a meaningful number, add your own varied PDFs to `eval/pdfs/` and write questions for them in `eval/questions.json`. Do not keep adjusting the code until one test set scores well; keep some PDFs aside as a final held-out check.

## Manual verification

1. Start Ollama, pull the configured model, and run the app.
2. Open the site and create an account. Confirm the workspace shows the account name and a logout button.
3. Upload a text PDF under 15 MB. Confirm it appears in the library and is selected.
4. Ask a question whose answer appears in that PDF; confirm the response is relevant. Ask something absent; confirm the model says it could not find the answer.
5. Log out, create a second account, and confirm its library is separate from the first account.
6. Try a `.txt` file, a damaged `.pdf`, a scanned/image-only PDF, and a PDF larger than 15 MB. Confirm each is rejected with a useful explanation.
7. Stop Ollama and ask a question. Confirm the UI displays a readable availability message rather than crashing.
8. Delete a document and accept the confirmation. Confirm it disappears from the sidebar and from `data/uploads/`.

## Troubleshooting

- **Ollama unavailable:** ensure the Ollama service is running and `OLLAMA_URL` points to it. Try `ollama list`.
- **Model missing:** run `ollama pull qwen2.5:3b` (or the name set in `OLLAMA_MODEL`).
- **Slow responses / timeout:** CPU-only generation may take time. Close other applications, try a smaller PDF, or switch to `qwen2.5:1.5b`. The request timeout is 90 seconds.
- **Scanned PDF is not readable:** install Tesseract OCR (`sudo dnf install -y tesseract tesseract-langpack-eng`) and upload the PDF again. OCR is optional; image-only pages cannot be read without it.
- **An answer still seems wrong:** DocGuard asks the local model to answer from cited PDF pages and not guess, but a local language model can still make mistakes. Use Preview PDF to check the cited page. For names, ask for the exact name as printed on the cover page.
- **`python3 -m venv` fails:** install `python3-venv` with your distribution package manager.
- **Port 8000 is busy:** use `python -m uvicorn main:app --reload --port 8001` and open `http://127.0.0.1:8001`.

## Project structure

```text
DocGuard_AI/
├── main.py
├── requirements.txt
├── pytest.ini
├── README.md
├── .gitignore
├── static/
│   ├── index.html
│   ├── login.html
│   ├── auth.css
│   ├── auth.js
│   ├── account.js
│   ├── polish.css
│   ├── style.css
│   └── app.js
├── data/
│   └── .gitkeep
└── tests/
    └── test_api.py
```

## Project abstract

DocGuard AI is a local PDF question-answering web application that helps users explore the contents of text-based documents. It extracts PDF text with PyMuPDF, retrieves relevant passages with a lightweight keyword approach, and uses a locally hosted Ollama language model to produce concise answers. FastAPI provides the API, SQLite stores account and document data, and a responsive browser interface supports sign-up, login, upload, selection, chat, logout, and deletion. Passwords are hashed, and each account has a separate library. The project does not require a paid AI API.

## Resume description

**DocGuard AI — Chat with Your PDF:** Built a local-first PDF chatbot using FastAPI, SQLite, PyMuPDF, and Ollama. Implemented local account registration and login with hashed passwords, signed sessions, per-user document isolation, PDF validation and extraction, overlapping chunk retrieval, grounded local model responses, and a responsive interface.
