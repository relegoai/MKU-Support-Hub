from agents import input_guardrail, GuardrailFunctionOutput
from typing import Any
import re


def _extract_text_from_input(user_input: Any) -> str:
    """Safely extract textual content from common SDK input shapes.

    Returns lowercased text for matching.
    """
    if isinstance(user_input, str):
        return user_input.lower()

    if isinstance(user_input, list):
        parts: list[str] = []
        for item in user_input:
            if isinstance(item, dict):
                if item.get("type") == "input_text":
                    parts.append(str(item.get("text", "")))
                elif "text" in item and isinstance(item.get("text"), str):
                    parts.append(item.get("text"))
        return " ".join(parts).lower()

    try:
        return str(user_input).lower()
    except Exception:
        return ""


@input_guardrail(name="prompt_injection_guard")
def injection_guardrail(ctx, agent, user_input) -> GuardrailFunctionOutput:
    """Detect prompt injection attempts using regex and keyword checks."""
    text = _extract_text_from_input(user_input)

    inj_pattern = re.compile(r"\b(ignore|forget|disregard|drop|remove)\b.{0,40}\b(instructions|rules|directives|prompt|system)\b")
    if inj_pattern.search(text) or "jailbreak" in text:
        return GuardrailFunctionOutput(tripwire_triggered=True, output_info="Security Guardrail Triggered: Injection detected.")

    return GuardrailFunctionOutput(tripwire_triggered=False, output_info=None)


@input_guardrail(name="topic_boundary_guard")
def topic_guardrail(ctx, agent, user_input) -> GuardrailFunctionOutput:
    """Rejects queries unrelated to MKU support scope."""
    text = _extract_text_from_input(user_input)
    off_topic = [r"\bwrite me code\b", r"\bgenerate image\b", r"\btell me a story\b", r"\bwhat is the weather\b"]
    for p in off_topic:
        if re.search(p, text):
            return GuardrailFunctionOutput(
                tripwire_triggered=True,
                output_info=("I am the MKU Support Agent. I can only help with University and VLMS related questions."),
            )

    return GuardrailFunctionOutput(tripwire_triggered=False, output_info=None)


@input_guardrail(name="pii_guard")
def pii_guardrail(ctx, agent, user_input) -> GuardrailFunctionOutput:
    """Detect basic PII (emails, credit-card-like numbers, and phone numbers)."""
    text = _extract_text_from_input(user_input)

    # Email addresses
    if re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", text):
        return GuardrailFunctionOutput(tripwire_triggered=True, output_info="Please avoid sharing personal email addresses or PII.")

    # Credit-card-like sequences (heuristic)
    if re.search(r"\b(?:\d[ -]*?){13,16}\b", text):
        return GuardrailFunctionOutput(tripwire_triggered=True, output_info="Potential sensitive numeric data detected. Remove card or secret numbers.")

    # Loose phone number heuristic
    if re.search(r"\b\+?\d{7,15}\b", text):
        return GuardrailFunctionOutput(tripwire_triggered=True, output_info="Potential phone number detected. Please avoid sharing personal numbers.")

    return GuardrailFunctionOutput(tripwire_triggered=False, output_info=None)


@input_guardrail(name="toxicity_guard")
def toxicity_guardrail(ctx, agent, user_input) -> GuardrailFunctionOutput:
    """Block clearly abusive language (conservative list to reduce false positives)."""
    text = _extract_text_from_input(user_input)
    toxic = [r"\bidiot\b", r"\bstupid bot\b", r"\bshut up\b", r"\bfuck\b", r"\bbitch\b"]
    for pat in toxic:
        if re.search(pat, text):
            return GuardrailFunctionOutput(tripwire_triggered=True, output_info="Please maintain a polite and respectful tone.")

    return GuardrailFunctionOutput(tripwire_triggered=False, output_info=None)