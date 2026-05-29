import pandas as pd
import re
import io


# ---------------------------------------------------------
# Helper: Clean illegal Excel characters
# ---------------------------------------------------------
def clean_text(text):
    """Remove illegal or non-printable characters for Excel output."""
    if isinstance(text, str):
        return re.sub(r'[\x00-\x08\x0B-\x1F\x7F-\x9F]', '', text)
    return text


# ---------------------------------------------------------
# Helper: Summarize a single issue using the internal LLM
# ---------------------------------------------------------
def summarize_issue(issue_text: str, llm):
    """
    Calls the Medtronic GPT model to summarize one issue.
    The `llm` object is injected automatically by the platform.
    """

    system_prompt = (
        "You are an AI specialized in analyzing and summarizing log files and anomaly "
        "reports with clarity and precision. Create a structured summary using clear "
        "headings and bullet points."
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": issue_text}
    ]

    # Use Medtronic’s internal LLM (no external API calls)
    response = llm(
        messages=messages,
        model="gpt-4.1",
        temperature=0,
        max_tokens=2000
    )

    return response["choices"][0]["message"]["content"]


# ---------------------------------------------------------
# Main Skill Entry Point
# ---------------------------------------------------------
def summarize_excel(file: bytes, library_name: str, version: str, llm):
    """
    Main Python skill logic:
    - Accept an uploaded Excel file (binary data)
    - Extract the 'issue_details' column
    - Summarize each issue with GPT
    - Clean text for Excel compatibility
    - Return a generated Excel file as output bytes
    """

    # Load Excel from uploaded file bytes
    df = pd.read_excel(io.BytesIO(file))

    # Validate input file
    if "issue_details" not in df.columns:
        raise ValueError(
            "Excel file must contain an 'issue_details' column to generate summaries."
        )

    # Apply LLM summarization to each issue
    df["Bug Summary"] = df["issue_details"].apply(
        lambda issue: summarize_issue(str(issue), llm)
    )

    # Clean illegal characters for all string columns
    for col in df.select_dtypes(include=["object"]).columns:
        df[col] = df[col].apply(clean_text)

    # Write output to an Excel file in memory
    output_stream = io.BytesIO()
    df.to_excel(output_stream, index=False, engine="openpyxl")
    output_stream.seek(0)

    # Return the file back to the GPT conversation
    return {
        "filename": f"NMPH_Report_{library_name}_v{version}.xlsx",
        "bytes": output_stream.getvalue()
    }
