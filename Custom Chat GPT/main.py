from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import StreamingResponse
import pandas as pd
import io
import re
from openai import OpenAI
import os

app = FastAPI(title="NMPH Excel Summarizer API")

# ---------------------------------------------
# SETUP OPENAI CLIENT
# ---------------------------------------------
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# ---------------------------------------------
# CLEAN ILLEGAL CHARACTERS
# ---------------------------------------------
def clean_text(text):
    if isinstance(text, str):
        return re.sub(r'[\x00-\x08\x0B-\x1F\x7F-\x9F]', '', text)
    return text

# ---------------------------------------------
# SUMMARIZE A SINGLE ISSUE
# ---------------------------------------------
def summarize_issue(issue_text: str):

    system_prompt = (
        "You are an AI specialized in analyzing and summarizing log files "
        "and anomaly reports with clarity and precision. "
        "Produce a structured summary using headings and bullet points."
    )

    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": issue_text}
        ],
        temperature=0,
        max_tokens=2000
    )

    return response.choices[0].message.content


# ---------------------------------------------
# API ENDPOINT
# ---------------------------------------------
@app.post("/summarize-excel")
async def summarize_excel(
    file: UploadFile = File(...),
    library_name: str = Form(...),
    version: str = Form(...)
):
    # Read file bytes properly (FIXES SpooledTemporaryFile error)
    file_bytes = await file.read()

    # Load Excel from bytes
    try:
        df = pd.read_excel(io.BytesIO(file_bytes))
    except Exception as e:
        return {"error": f"Could not read Excel file: {e}"}

    # Ensure issue_details exists
    if "issue_details" not in df.columns:
        return {"error": "Excel must contain 'issue_details' column."}

    # Apply summarization
    df["Bug Summary"] = df["issue_details"].apply(
        lambda issue: summarize_issue(str(issue))
    )

    # Clean up text columns
    for col in df.select_dtypes(include=["object"]).columns:
        df[col] = df[col].apply(clean_text)

    # Save output file
    output_stream = io.BytesIO()
    df.to_excel(output_stream, index=False, engine="openpyxl")
    output_stream.seek(0)

    filename = f"NMPH_Report_{library_name}_v{version}.xlsx"

    return StreamingResponse(
        output_stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


# ---------------------------------------------
# HEALTH CHECK
# ---------------------------------------------
@app.get("/health")
async def health():
    return {"status": "ok"}
