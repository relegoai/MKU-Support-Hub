# api/models/schemas.py
from pydantic import BaseModel, Field
from typing import Literal, Optional

OutputFormat = Literal["markdown", "pdf", "doc"]


class PdfMetadata(BaseModel):
    filename: str = Field(..., description="Server-side PDF filename")
    display_name: str = Field(..., description="Original PDF filename for display")
    token_count: Optional[int] = Field(None, description="Approximate tokens in PDF")
    snippet: Optional[str] = Field(None, description="Preview of PDF content")
    uploaded_at: str = Field(..., description="ISO timestamp when PDF was uploaded")


class ChatRequest(BaseModel):
    session_id: str = Field(..., description="Unique identifier for the user's chat session")
    message: str = Field(..., description="The message from the student")
    student_id: Optional[str] = Field(None, description="Optional MKU student ID for context")
    image: Optional[str] = Field(None, description="Optional base64-encoded image for vision analysis")
    pdf_filename: Optional[str] = Field(None, description="Optional uploaded PDF filename for document analysis")
    pdf_metadata: Optional[PdfMetadata] = Field(None, description="Optional PDF attachment metadata")
    output_format: OutputFormat = Field("markdown", description="Response output format")

class ChatResponse(BaseModel):
    session_id: str
    response: str
    escalated: bool = False
    output_format: OutputFormat = "markdown"
    file_name: Optional[str] = None
    file_mime: Optional[str] = None
    file_base64: Optional[str] = None
    pdf_metadata: Optional[PdfMetadata] = None
