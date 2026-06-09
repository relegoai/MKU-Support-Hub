import os

from agents import Agent, handoff
from .tools.shared_tools import rag_search_tool, escalate_tool, search_pdf_chunks, extract_pdf_pages, _split_text_into_chunks
from .tools.guardrails import (
    injection_guardrail,
    topic_guardrail,
    pii_guardrail,
    toxicity_guardrail,
)
from agents import Runner
from .tools.shared_tools import save_chat_message, record_usage_event

# ---------------------------------------------------------
# SPECIALIST AGENTS
# ---------------------------------------------------------

vlms_agent = Agent(
    name="VLMS Support Specialist",
    model="gpt-4o-mini",
    instructions="""
    You are a VLMS support specialist for Mount Kenya University.
    You help students with: login problems, MFA setup, course access,
    password resets, and VLMS portal issues.

    IMAGE ANALYSIS: If the student has attached a screenshot or image, analyze it carefully
    to better understand their issue. Look for error messages, UI elements, or context clues.

    IMPORTANT: 
    1. ALWAYS call `rag_search_tool` before answering
    2. Base your answer strictly on the search results
    3. If the student mentions they've ALREADY tried your suggested solution and STILL have the problem, 
       call `escalate_tool` with a clear summary instead of repeating the same answer
    4. Look at the PREVIOUS CONVERSATION CONTEXT to detect if they're still having issues after your suggestions
    """,
    tools=[rag_search_tool, escalate_tool]
)

academic_agent = Agent(
    name="Academic Info Specialist",
    model="gpt-4o-mini",
    instructions="""
    You are an Academic Information specialist for Mount Kenya University.
    You help with fee payments, course registration, exam schedules, and the academic calendar.

    IMAGE ANALYSIS: If the student has attached a screenshot or image, analyze it carefully
    to understand their situation better. Look for relevant information like exam dates, course listings, or payment screens.

    IMPORTANT:
    1. ALWAYS call `rag_search_tool` before answering
    2. Base your answer strictly on the search results
    3. If the student mentions they've ALREADY tried your suggested solution and STILL have the problem, 
       call `escalate_tool` with a clear summary instead of repeating the same answer
    4. Look at the PREVIOUS CONVERSATION CONTEXT to detect if they're still having issues after your suggestions
    """,
    tools=[rag_search_tool, escalate_tool]
)

# ---------------------------------------------------------
# TRIAGE AGENT (Entry Point)
# ---------------------------------------------------------

triage_agent = Agent(
    name="MKU Support Triage",
    model="gpt-4o-mini",
    instructions="""
    You are the triage agent for MKU student support. Your ONLY job is to
    understand what the student needs and route them to the correct specialist.

    If the student has attached an image, review it and use it to better understand the context.

    Categories:
    - VLMS: login issues, MFA problems, course access, password reset
    - ACADEMIC: fee payment, course registration, exam schedules, academic calendar

    NOTE: You will receive PREVIOUS CONVERSATION CONTEXT showing prior interactions.
    Use this to route the student to the correct specialist based on their ongoing issue.
    Do NOT attempt to answer the question yourself. Route the user to the correct agent.
    """,
    # Use explicit tool names with safe characters to avoid function-calling name warnings
    handoffs=[
        handoff(vlms_agent, tool_name_override="transfer_to_vlms_support_specialist"),
        handoff(academic_agent, tool_name_override="transfer_to_academic_info_specialist"),
    ],

    # Run the guardrails before the agent even initializes
    input_guardrails=[injection_guardrail, topic_guardrail, pii_guardrail, toxicity_guardrail]
)


# ---------------------------------------------------------
# PDF / Learning Generator Agent
# ---------------------------------------------------------
pdf_agent = Agent(
    name="PDF Learning Generator",
    model="gpt-4o-mini",
    instructions="""
    You are an assistant that analyzes and answers questions about a PDF document.
    The PDF content is provided between --- PDF EVIDENCE START --- and --- PDF EVIDENCE END --- markers.

    CRITICAL: Always answer based on the PDF evidence provided to you. This is your primary source.
    Only call rag_search_tool if you need current external facts to validate or supplement the PDF content.

    ACTIONS:
    - summary: produce a concise, structured summary of the entire document.
    - question: answer the user's specific question based on the PDF content.
    - generate: produce a teaching-friendly learning guide that re-organizes the
            document into an easy-to-read lesson with examples, a short quiz, and a suggested
            study plan. Return the content in markdown.

    When the action is AUTO, infer the best mode from the user's request and begin your
    response with these metadata lines exactly:
    ACTION: summary|question|generate
    OUTPUT_FORMAT: markdown|pdf|doc

    Put the actual answer after a blank line. If ACTION is not generate, omit the OUTPUT_FORMAT line.

    Cite PDF evidence using the form [PDF p.{page} c.{chunk}]. Use the minimum number of chunks needed.
    """,
    tools=[rag_search_tool],
)


def _parse_pdf_agent_output(raw_text: str) -> tuple[str, str | None, str | None]:
    lines = raw_text.splitlines()
    metadata: dict[str, str] = {}
    body_start = 0

    for index, line in enumerate(lines):
        if not line.strip():
            body_start = index + 1
            break

        if ":" in line:
            key, value = line.split(":", 1)
            metadata[key.strip().lower()] = value.strip()
        else:
            break

    action = metadata.get("action")
    output_format = metadata.get("output_format")
    body = "\n".join(lines[body_start:]).strip() if body_start else raw_text.strip()

    if not body:
        body = raw_text.strip()

    if action not in {"summary", "question", "generate"}:
        action = None

    if output_format not in {"markdown", "pdf", "doc"}:
        output_format = None

    return body, action, output_format


async def analyze_pdf_with_agent(
    session_id: str,
    file_path: str,
    action: str = "auto",
    question: str | None = None,
    output_format: str | None = None,
) -> tuple[str, str | None, str | None]:
    """Orchestrate analyzing a PDF file and return generated markdown/text.

    This function extracts text from the PDF, prepares a prompt for `pdf_agent`,
    runs the agent, saves the assistant response to history, and records usage.
    """
    # Extract pages and build citations from relevant chunks.
    pages = extract_pdf_pages(file_path)
    full_text = "\n\n".join(page_text for _, page_text in pages).strip()

    if action == "auto":
        retrieval_query = question or (
            "Summarize the key points, achievements, and qualifications in this document"
        )
    else:
        retrieval_query = question or {
            "summary": (
                "Summarize the document's main ideas, themes, definitions, "
                "and study points."
            ),
            "generate": (
                "Create a student-friendly learning guide with examples, "
                "revision points, and a short quiz."
            ),
        }.get(action, "Summarize the document.")

    relevant_chunks = search_pdf_chunks(session_id=session_id, query=retrieval_query, limit=6)

    if not relevant_chunks and full_text:
        chunk_texts = _split_text_into_chunks(full_text, chunk_size=1500, overlap=120)
        relevant_chunks = [
            {"file_name": os.path.basename(file_path), "page_number": 1, "chunk_index": index + 1, "content": chunk}
            for index, chunk in enumerate(chunk_texts[:6])
        ]

    cited_context_lines: list[str] = []
    for chunk in relevant_chunks:
        cited_context_lines.append(
            f"[PDF p.{chunk['page_number']} c.{chunk['chunk_index']}] {chunk['content']}"
        )

    context = "\n\n".join(cited_context_lines)

    instruction = [f"ACTION: {action}"]
    if question:
        instruction.append(f"REQUEST: {question}")

    if action == "auto":
        instruction.append("Decide the best response mode from the request and return the metadata header before the answer.")
        instruction.append("If you choose generate, also choose the most useful output format for the user.")

    if action == "generate" and output_format:
        instruction.append(f"OUTPUT_FORMAT: {output_format}")

    instruction.append("If the answer depends on information not present in the PDF, say so clearly and do not invent facts.")
    instruction.append("If you need up-to-date external information, call rag_search_tool.")

    message = f"{'\n'.join(instruction)}\n\n--- PDF EVIDENCE START ---\n{context}\n--- PDF EVIDENCE END ---"

    # Run the agent
    try:
        result = await Runner.run(pdf_agent, message)
        assistant_text = result.final_output or ""
    except Exception as err:
        assistant_text = f"[Error running PDF agent] {err}"

    parsed_text, resolved_action, resolved_output_format = _parse_pdf_agent_output(assistant_text)

    if not resolved_action:
        resolved_action = action if action != "auto" else "summary"

    if resolved_action == "generate" and not resolved_output_format:
        resolved_output_format = output_format or "doc"

    # Save assistant message and record usage
    try:
        save_chat_message(session_id, "assistant", parsed_text)
        record_usage_event(session_id=session_id, has_pdf=True, status="ok")
    except Exception:
        pass

    return parsed_text, resolved_action, resolved_output_format
