"""The model's starting context of a call: instructions plus a resumed transcript."""

def build_pipecat_context_messages(
    instructions: str,
    conversation_history: list[dict[str, str]] | None = None,
    resume_session: bool = False,
) -> list[dict[str, str]]:
    """Build a bounded conversation context for a new or recovered socket."""
    continuity = (
        " Only your first assistant turn may contain a greeting or self-introduction. "
        "On every later turn, do not say Hallo, Guten Tag, or introduce yourself again, "
        "even if the learner greets you, repeats an utterance, or asks if you can hear them. "
        "Briefly acknowledge them and continue the existing topic from the conversation history."
    )
    history = [
        {"role": entry["role"], "content": entry["content"][:800]}
        for entry in (conversation_history or [])[-24:]
        if entry.get("role") in {"user", "assistant"}
        and isinstance(entry.get("content"), str)
        and entry["content"].strip()
    ]
    resume_guidance = (
        " The live connection was briefly restored. Continue this same conversation from the "
        "recent dialogue below; do not greet the learner again or repeat a completed answer. "
        "If the last learner sentence was cut off, invite them to continue naturally."
        if resume_session or history
        else ""
    )
    return [
        {"role": "system", "content": instructions + continuity + resume_guidance},
        *history,
    ]
