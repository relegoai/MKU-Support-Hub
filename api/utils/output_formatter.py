import base64
import os
import re
import tempfile
from datetime import datetime
import unicodedata

from fpdf import FPDF


def markdown_to_plain_text(markdown_text: str) -> str:
    """Convert markdown-ish text to plain text for simple document exports."""
    text = markdown_text
    text = re.sub(r"```[\s\S]*?```", "", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text)
    text = re.sub(r"^\s*[-*+]\s+", "- ", text, flags=re.MULTILINE)
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    return ascii_text.strip()


def markdown_to_pdf_bytes(markdown_text: str) -> bytes:
    """Render markdown text into a simple readable PDF."""
    plain_text = markdown_to_plain_text(markdown_text)

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)

    title = "MKU Study Guide"
    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(0, 8, title)
    pdf.ln(1)

    pdf.set_font("Helvetica", size=10)
    pdf.multi_cell(0, 6, f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
    pdf.ln(3)

    pdf.set_font("Helvetica", size=12)
    for line in plain_text.splitlines() or [plain_text]:
        safe_line = line.strip() if line else ""
        if not safe_line:
            pdf.ln(4)
            continue
        pdf.multi_cell(0, 7, safe_line)

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_file:
        temp_path = temp_file.name

    try:
        pdf.output(temp_path)
        with open(temp_path, "rb") as f:
            return f.read()
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


def markdown_to_doc_bytes(markdown_text: str) -> bytes:
    """Create a basic .doc-compatible byte payload from markdown text."""
    plain_text = markdown_to_plain_text(markdown_text)
    header = "MKU Study Guide\n\n"
    return (header + plain_text).encode("utf-8")


def build_formatted_output(markdown_text: str, output_format: str, session_id: str) -> tuple[str, str, str]:
    """Return (file_name, mime_type, file_base64) for a requested output format."""
    normalized = (output_format or "markdown").strip().lower()

    if normalized == "pdf":
        payload = markdown_to_pdf_bytes(markdown_text)
        return (
            f"mku-study-guide-{session_id}.pdf",
            "application/pdf",
            base64.b64encode(payload).decode("utf-8"),
        )

    if normalized == "doc":
        payload = markdown_to_doc_bytes(markdown_text)
        return (
            f"mku-study-guide-{session_id}.doc",
            "application/msword",
            base64.b64encode(payload).decode("utf-8"),
        )

    return ("", "", "")
