# ExpenseFlow — Local OCR (No External AI)

Upload receipt PDFs → extracted locally using pdfplumber + Tesseract OCR → filled Excel downloaded.
**No data is sent to any AI service. Everything runs on your own server.**

---

## How it works

| Receipt type | Method | Accuracy |
|---|---|---|
| Digital PDF (e-receipt, hotel folio) | pdfplumber — reads text directly | ~90% |
| Scanned paper receipt (phone photo → PDF) | Tesseract OCR — reads image | ~75–85% |

The web app automatically detects which type each file is and flags scanned receipts with ⚠ so engineers know to check those rows more carefully.

---

## Project Structure

```
expense-app-local/
├── backend/
│   ├── main.py           ← FastAPI server
│   ├── extractor.py      ← PDF + OCR extraction engine
│   ├── requirements.txt
│   ├── template.xlsx     ← Your expense report template
│   └── railway.toml      ← Railway deployment config
└── frontend/
    ├── src/
    │   ├── App.jsx
    │   ├── main.jsx
    │   └── index.css
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── vercel.json
```

---

## Deployment (Railway + Vercel)

### Prerequisites
- Free accounts at: [Railway](https://railway.app), [Vercel](https://vercel.com), [GitHub](https://github.com)

### Step 1 — Upload to GitHub
1. Create a new GitHub repo called `expense-app-local`
2. Install [GitHub Desktop](https://desktop.github.com)
3. File → Add Local Repository → select `expense-app-local` folder
4. Click **Publish repository**

### Step 2 — Deploy Backend on Railway
1. Go to [railway.app](https://railway.app) → Login with GitHub
2. New Project → Deploy from GitHub repo → select `expense-app-local`
3. Set root directory to: `backend`
4. Railway auto-detects Python and installs everything including Tesseract
5. Go to Settings → Networking → **Generate Domain** → copy the URL

### Step 3 — Deploy Frontend on Vercel
1. Go to [vercel.com](https://vercel.com) → Login with GitHub
2. Add New → Project → select `expense-app-local`
3. Set root directory to: `frontend`
4. Add environment variable:
   ```
   VITE_API_URL = https://your-backend.up.railway.app
   ```
5. Click Deploy → get your public URL

---

## Running locally (for testing)

### Backend
```bash
cd backend
pip install -r requirements.txt
# Also install system dependencies:
# Windows: install Tesseract from https://github.com/UB-Mannheim/tesseract/wiki
#          install Poppler from https://github.com/oschwartz10612/poppler-windows
# Mac:     brew install tesseract poppler
# Linux:   sudo apt install tesseract-ocr poppler-utils
uvicorn main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Then open http://localhost:5173

---

## Customising the extraction rules

The extraction logic is in `backend/extractor.py`. The key sections to customise:

- **`DESCRIPTION_KEYWORDS`** — add your company's common vendors (e.g. `"nordborg hotel": "Hotel"`)
- **`EUR_RATES`** — update exchange rates if needed (currently uses approximate fixed rates)
- **`AMOUNT_PATTERNS`** — add patterns if receipts from a specific vendor aren't being read correctly

---

## Updating the Excel Template

Replace `backend/template.xlsx` with the new file, push to GitHub, Railway redeploys automatically.
The expense rows are mapped starting at row 24 (columns B–H). If your template layout changes, update `start_row` in `backend/main.py`.

---

## Costs

| Service | Cost |
|---|---|
| Railway (backend) | Free tier: $5 credit/month |
| Vercel (frontend) | Free |
| AI / external services | **None — zero** |
