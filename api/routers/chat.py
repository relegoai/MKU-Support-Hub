# api/routers/chat.py
import base64
import json
import logging
import os
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from api.models.schemas import ChatRequest, ChatResponse
from api.utils.output_formatter import build_formatted_output
from api.middleware.auth import verify_api_key
from agents import Runner
from mku_agents.team import triage_agent
from mku_agents.tools.shared_tools import (
    extract_text_from_image,
    extract_pdf_pages,
    get_chat_history,
    is_rate_limited,
    record_usage_event,
    save_chat_message,
    should_escalate,
)

router = APIRouter(prefix="/chat", tags=["Web Chat"])
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PreparedChatSession:
    message_with_context: str
    image_url: str | None
    should_escalate_now: bool
    pdf_attachments: dict | None


def is_valid_base64(s: str) -> bool:
    """Validate if a string is valid base64."""
    try:
        if not s or not isinstance(s, str):
            return False
        # Remove any whitespace
        s = s.replace('\n', '').replace(' ', '')
        # Check length is divisible by 4 (base64 requirement)
        if len(s) % 4 != 0:
            return False
        # Try to decode it
        decoded = base64.b64decode(s, validate=True)
        # Re-encode and compare
        return base64.b64encode(decoded).decode('utf-8') == s
    except Exception as error:
        logger.warning("Base64 validation failed: %s", error)
        return False


def normalize_image_url(image_value: str | None) -> str | None:
    """Return a valid image data URL or None if the payload is invalid."""
    if not image_value:
        return None

    if image_value.startswith("data:"):
        if "base64," not in image_value:
            return None
        base64_part = image_value.split("base64,", 1)[1].strip()
        return image_value if is_valid_base64(base64_part) else None

    if "base64," in image_value:
        base64_part = image_value.split("base64,", 1)[1].strip()
    else:
        base64_part = image_value.strip()

    if not is_valid_base64(base64_part):
        return None

    return f"data:image/jpeg;base64,{base64_part}"


def _build_pdf_attachments(request: ChatRequest) -> dict | None:
    if not request.pdf_metadata:
        return None

    return {
        "pdf": {
            "filename": request.pdf_metadata.filename,
            "display_name": request.pdf_metadata.display_name,
            "token_count": request.pdf_metadata.token_count,
            "snippet": request.pdf_metadata.snippet,
            "uploaded_at": request.pdf_metadata.uploaded_at,
        }
    }


def _resolve_pdf_path(pdf_dir: Path, pdf_filename: str) -> Path | None:
    resolved_dir = pdf_dir.resolve()
    resolved_path = (resolved_dir / pdf_filename).resolve()

    try:
        resolved_path.relative_to(resolved_dir)
    except ValueError:
        return None

    return resolved_path


def build_message_with_context(request: ChatRequest) -> tuple[str, str, bool]:
    history = get_chat_history(request.session_id)

    conversation_context = ""
    if history:
        conversation_context = "\n\n--- PREVIOUS CONVERSATION CONTEXT ---\n"
        for row in history:
            role = row[0]
            content = row[1]
            conversation_context += f"{role.upper()}: {content}\n"
        conversation_context += "--- END CONTEXT ---\n\n"

    should_escalate_now = should_escalate(request.session_id)
    message_with_context = f"{conversation_context}NEW USER MESSAGE: {request.message}"
    image_url = normalize_image_url(request.image)

    if request.image:
        message_with_context += "\n\n[Image attached - please analyze and help the student]\n"
        try:
            if image_url:
                ocr_text = extract_text_from_image(image_url)
                if ocr_text:
                    message_with_context += f"\nOCR EXTRACTED TEXT:\n{ocr_text}\n"
            else:
                logger.warning("Invalid image payload detected, skipping OCR")
        except Exception as ocr_error:
            logger.warning("OCR extraction failed: %s", ocr_error)

    if request.pdf_filename:
        message_with_context += "\n\n[PDF document attached - please analyze and help the student]\n"
        try:
            pdf_dir = Path(os.getcwd()) / "knowledge_base" / "pdfs"
            pdf_path = _resolve_pdf_path(pdf_dir, request.pdf_filename)
            if pdf_path is None:
                logger.warning("Rejected PDF path outside allowed directory: %s", request.pdf_filename)
            elif pdf_path.exists():
                pages = extract_pdf_pages(str(pdf_path))
                pdf_text = "\n\n".join(
                    page_text for _, page_text in pages
                ).strip()
                if pdf_text:
                    preview = pdf_text[:500]
                    message_with_context += (
                        f"\nPDF PREVIEW:\n{preview}...\n"
                        if len(pdf_text) > 500
                        else f"\nPDF CONTENT:\n{pdf_text}\n"
                    )
        except Exception as pdf_error:
            logger.warning("PDF extraction failed: %s", pdf_error)

    return message_with_context, image_url, should_escalate_now


def prepare_chat_session(request: ChatRequest) -> PreparedChatSession:
    message_with_context, image_url, should_escalate_now = (
        build_message_with_context(request)
    )
    return PreparedChatSession(
        message_with_context=message_with_context,
        image_url=image_url,
        should_escalate_now=should_escalate_now,
        pdf_attachments=_build_pdf_attachments(request),
    )


def _save_user_chat_message(
    request: ChatRequest,
    pdf_attachments: dict | None,
) -> None:
    save_chat_message(
        request.session_id,
        "user",
        request.message,
        request.student_id,
        escalated=False,
        attachments_metadata=pdf_attachments,
    )


def _record_usage_event(
    request: ChatRequest,
    *,
    streamed: bool,
    status: str,
) -> None:
    record_usage_event(
        session_id=request.session_id,
        student_id=request.student_id,
        has_image=bool(request.image),
        has_pdf=bool(request.pdf_filename),
        streamed=streamed,
        status=status,
    )


@router.get("/{session_id}/history")
async def get_history(session_id: str, api_key: str = Depends(verify_api_key)):
    """Retrieve conversation history for a session with attachments."""
    try:
        history = get_chat_history(session_id, limit=50)
        messages = []
        for row in history:
            role = row[0]
            content = row[1]
            attachments_json = row[2] if len(row) > 2 else None
            msg = {"role": role, "content": content}
            if attachments_json:
                try:
                    msg["attachments"] = json.loads(attachments_json)
                except json.JSONDecodeError:
                    pass
            messages.append(msg)
        return {"session_id": session_id, "messages": messages}
    except Exception:
        logger.error("Failed to retrieve chat history", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to retrieve chat history.")

@router.post("/", response_model=ChatResponse)
async def web_chat(request: ChatRequest, api_key: str = Depends(verify_api_key)):
    try:
        limited, reason = is_rate_limited(request.session_id, bool(request.image))
        if limited:
            raise HTTPException(status_code=429, detail=reason or "Rate limit exceeded.")

        session = prepare_chat_session(request)
        message_with_context = session.message_with_context
        image_url = session.image_url
        should_escalate_now = session.should_escalate_now
        
        # Validate and prepare message content
        use_vision = image_url is not None
        if request.image and not use_vision:
            logger.warning("Invalid image payload detected, using text-only mode.")
        
        # Send to agents
        if use_vision and image_url:
            try:
                result = await Runner.run(
                    triage_agent,
                    [
                        {
                            "type": "message",
                            "role": "user",
                            "content": [
                                {"type": "input_text", "text": message_with_context},
                                {"type": "input_image", "image_url": image_url},
                            ],
                        }
                    ],
                )
            except Exception as vision_error:
                # If vision fails, fall back to text-only
                logger.warning("Vision request failed: %s. Falling back to text-only mode.", vision_error)
                result = await Runner.run(triage_agent, message_with_context)
        else:
            logger.debug("Using text-only mode (no valid image)")
            result = await Runner.run(triage_agent, message_with_context)
        
        # Determine escalation status
        escalated = should_escalate_now or "escalate_tool" in str(result)
        
        _save_user_chat_message(request, session.pdf_attachments)
        
        # Save assistant response to history
        save_chat_message(request.session_id, "assistant", result.final_output, request.student_id, escalated=escalated)
        _record_usage_event(request, streamed=False, status="ok")
        
        output_format = (request.output_format or "markdown").lower()
        file_name = None
        file_mime = None
        file_base64 = None

        if output_format in {"pdf", "doc"}:
            generated_name, generated_mime, generated_b64 = build_formatted_output(
                markdown_text=result.final_output,
                output_format=output_format,
                session_id=request.session_id,
            )
            file_name = generated_name
            file_mime = generated_mime
            file_base64 = generated_b64

        return ChatResponse(
            session_id=request.session_id,
            response=result.final_output,
            escalated=escalated,
            output_format=output_format,
            file_name=file_name,
            file_mime=file_mime,
            file_base64=file_base64,
        )
        
    except Exception as e:
        if not isinstance(e, HTTPException):
            _record_usage_event(request, streamed=False, status="error")

        # Catch guardrail tripwires securely without exposing internal logic
        if "guardrail" in str(e).lower() or "tripwire" in str(e).lower():
            raise HTTPException(status_code=400, detail="Message blocked by security guardrails.")
        
        # Log the actual error internally, but return a safe generic message to the frontend
        logger.error("Internal Error occurred", exc_info=True)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.post("/stream")
async def web_chat_stream(request: ChatRequest, api_key: str = Depends(verify_api_key)):
    if (request.output_format or "markdown").lower() != "markdown":
        raise HTTPException(status_code=400, detail="Streaming is available only for markdown output.")

    limited, reason = is_rate_limited(request.session_id, bool(request.image))
    if limited:
        raise HTTPException(status_code=429, detail=reason or "Rate limit exceeded.")

    session = prepare_chat_session(request)
    message_with_context = session.message_with_context
    image_url = session.image_url
    should_escalate_now = session.should_escalate_now

    _save_user_chat_message(request, session.pdf_attachments)

    async def stream_response() -> AsyncIterator[str]:
        assistant_text_parts: list[str] = []

        try:
            image_url = normalize_image_url(request.image)
            if image_url:
                run_result = Runner.run_streamed(
                    triage_agent,
                    [
                        {
                            "type": "message",
                            "role": "user",
                            "content": [
                                {"type": "input_text", "text": message_with_context},
                                {"type": "input_image", "image_url": image_url},
                            ],
                        }
                    ],
                )
            else:
                run_result = Runner.run_streamed(triage_agent, message_with_context)

            async for event in run_result.stream_events():
                if event.type == "raw_response_event" and event.data.type == "response.output_text.delta":
                    assistant_text_parts.append(event.data.delta)
                    yield event.data.delta

            if run_result.run_loop_exception:
                raise run_result.run_loop_exception

            final_output = "".join(assistant_text_parts) or run_result.final_output or ""
            escalated = should_escalate_now or "escalate_tool" in final_output.lower()

            save_chat_message(request.session_id, "assistant", final_output, request.student_id, escalated=escalated)
            record_usage_event(
                session_id=request.session_id,
                student_id=request.student_id,
                has_image=bool(request.image),
                streamed=True,
                status="ok",
            )
        except Exception:
            _record_usage_event(request, streamed=True, status="error")
            logger.error("Internal Error during streamed chat request", exc_info=True)
            raise

    return StreamingResponse(stream_response(), media_type="text/plain; charset=utf-8")
