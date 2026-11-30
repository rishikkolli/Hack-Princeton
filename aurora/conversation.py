"""The Aurora conversation: ask how the user feels, collect symptoms, return articles."""

from __future__ import annotations

from typing import Optional, Protocol

from .matcher import Assessment, assess, detect_status

GREETING = "Hello, I am Aurora, your personal health assistant. How are you feeling today: healthy or sick?"
CLARIFY = "Sorry, I didn't catch that. Are you feeling healthy or sick?"
SYMPTOM_PROMPT = "I'm sorry to hear that. Tell me your main symptoms, for example fever, sore throat or fatigue."
HABIT_PROMPT = "Great to hear! What do you do to stay healthy, for example jogging, yoga or biking?"
HABIT_REPLY = "Keep it up. Regular activity, sleep and good food go a long way."
NO_MATCH = ("I couldn't match those symptoms to an article. If you're worried or they get worse, "
            "please contact a doctor or nurse.")
DISCLAIMER = ("Aurora shares general health information and is not a diagnosis. "
              "If symptoms are severe, getting worse or you're unsure, contact a healthcare professional.")
MAX_RETRIES = 2


class IO(Protocol):
    def say(self, text: str) -> None: ...
    def show(self, text: str) -> None: ...  # printed only, never spoken (e.g. URLs)
    def listen(self) -> Optional[str]: ...


def report_lines(result: Assessment) -> list[tuple[str, bool]]:
    """Lines to present for an assessment, as (text, spoken) pairs."""
    lines: list[tuple[str, bool]] = []
    for flag in result.red_flags:
        lines.append((f"IMPORTANT: {flag.message}", True))
    if result.conditions:
        names = ", ".join(c.name.lower() for c in result.conditions)
        lead = ("Once you've gotten help, these articles about {} may be useful." if result.red_flags
                else "Based on what you told me, these articles about {} may help.")
        lines.append((lead.format(names), True))
        for c in result.conditions:
            lines.append((f"  - {c.article.title}\n    {c.article.url}", False))
    elif not result.red_flags:
        lines.append((NO_MATCH, True))
    lines.append((DISCLAIMER, True))
    return lines


def _ask(io: IO, prompt: str, retry_prompt: Optional[str] = None) -> Optional[str]:
    io.say(prompt)
    for attempt in range(MAX_RETRIES + 1):
        reply = io.listen()
        if reply and reply.strip():
            return reply.strip()
        if attempt < MAX_RETRIES:
            io.say(retry_prompt or "Sorry, I didn't catch that. Could you repeat it?")
    return None


def run_conversation(io: IO) -> dict:
    """Run one session and return its transcript and result."""
    transcript: list[str] = []

    first = _ask(io, GREETING, CLARIFY)
    if first is None:
        io.say("I didn't hear anything, so let's try again later. Take care!")
        return {"transcript": transcript, "status": None, "result": None}
    transcript.append(first)

    status = assess(first).status
    if status is None:
        second = _ask(io, CLARIFY)
        if second:
            transcript.append(second)
            status = detect_status(second) or assess(second).status

    if status == "healthy":
        habits = _ask(io, HABIT_PROMPT)
        if habits:
            transcript.append(habits)
        io.say(HABIT_REPLY)
        return {"transcript": transcript, "status": "healthy", "result": None}

    # Sick, or still unclear: collect symptoms unless the first answer already had them.
    result = assess(". ".join(transcript))
    if not result.conditions:
        symptoms = _ask(io, SYMPTOM_PROMPT)
        if symptoms:
            transcript.append(symptoms)
        result = assess(". ".join(transcript))

    for text, spoken in report_lines(result):
        (io.say if spoken else io.show)(text)
    return {"transcript": transcript, "status": result.status, "result": result}
