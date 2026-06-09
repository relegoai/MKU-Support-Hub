# agents/team.py
from agents import Agent
from .tools.shared_tools import rag_search_tool, escalate_tool
from .tools.guardrails import injection_guardrail, topic_guardrail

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

    ALWAYS call `rag_search_tool` before answering. Base your answer strictly on the search results.
    If you cannot find a confident answer after searching, call `escalate_tool` with a clear summary.
    """,
    tools=[rag_search_tool, escalate_tool]
)

academic_agent = Agent(
    name="Academic Info Specialist",
    model="gpt-4o-mini",
    instructions="""
    You are an Academic Information specialist for Mount Kenya University.
    You help with fee payments, course registration, exam schedules, and the academic calendar.

    ALWAYS call `rag_search_tool` before answering. Base your answer strictly on the search results.
    If you cannot find a confident answer after searching, call `escalate_tool` with a clear summary.
    """,
    tools=[rag_search_tool, escalate_tool]
)

# ---------------------------------------------------------
# TRIAGE AGENT (Entry Point)
# ---------------------------------------------------------

triage_agent = Agent(
    name="MKU Support Triage",
    model="gpt-4o",
    instructions="""
    You are the triage agent for MKU student support. Your ONLY job is to
    understand what the student needs and route them to the correct specialist.

    Categories:
    - VLMS: login issues, MFA problems, course access, password reset
    - ACADEMIC: fee payment, course registration, exam schedules, academic calendar

    Do NOT attempt to answer the question yourself. Route the user to the correct agent.
    """,
    # Native SDK Handoffs array allows the model to select which agent to transfer to
    handoffs=[vlms_agent, academic_agent],
    
    # Run the guardrails before the agent even initializes
    input_guardrails=[injection_guardrail, topic_guardrail]
)