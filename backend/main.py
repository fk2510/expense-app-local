import os
import io
from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openpyxl import load_workbook
from extractor import extract_from_pdf

app = FastAPI(title="ExpenseFlow — local OCR")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

TEMPLATE_PATH = os.path.join(os.path.dirname(__file__), "template.xlsx")


@app.post("/extract")
async def extract_receipts(files: list[UploadFile] = File(...)):
    results = []
    for file in files:
        content = await file.read()
        try:
            item = extract_from_pdf(content, file.filename)
            results.append(item)
        except Exception as e:
            results.append({
                "date": "", "description": f"[Error: {file.filename}]",
                "currency": "EUR", "value_in_currency": 0, "value_in_eur": 0,
                "receipt_no": "", "source_file": file.filename, "scanned": False,
                "error": str(e),
            })
    return results


@app.post("/generate")
async def generate_excel(payload: dict):
    items = payload.get("items", [])
    employee = payload.get("employee", "")
    personnel_no = payload.get("personnel_no", "")
    start_date = payload.get("start_date", "")

    wb = load_workbook(TEMPLATE_PATH)
    ws = wb.active

    if employee:    ws["C5"] = employee
    if personnel_no: ws["C6"] = personnel_no
    if start_date:  ws["C3"] = start_date

    # Clear existing expense rows B24:H40
    for row in range(24, 41):
        for col in ["B","C","D","E","F","G","H"]:
            ws[f"{col}{row}"] = None

    total_eur = 0.0
    for i, item in enumerate(items[:17]):   # max 17 rows in template
        r = 24 + i
        ws[f"B{r}"] = item.get("date", "")
        ws[f"C{r}"] = item.get("description", "")
        ws[f"D{r}"] = employee or ""
        ws[f"E{r}"] = item.get("receipt_no") or (i + 1)
        ws[f"F{r}"] = item.get("currency", "EUR")
        ws[f"G{r}"] = float(item.get("value_in_currency", 0) or 0)
        ws[f"H{r}"] = float(item.get("value_in_eur", 0) or 0)
        total_eur += float(item.get("value_in_eur", 0) or 0)

    ws["H42"] = round(total_eur, 2)
    ws["H53"] = round(total_eur, 2)

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=expense_report.xlsx"}
    )
