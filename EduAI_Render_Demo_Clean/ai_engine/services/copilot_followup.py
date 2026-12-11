"""
Safe follow-up question resolution for the AI School Copilot.

Only explicit references in the user's own conversation history are resolved.
Assistant answers are never treated as school facts, and prior result values
are never carried into a new query. Expanded questions return through the
normal tenant-, role- and student-scope-checked database pipeline.
"""
import re


_PERIOD_PATTERNS = (
    (r"\b(this|current)\s+academic\s+year\b", "this academic year"),
    (r"\b(last|previous|preceding)\s+academic\s+year\b", "last academic year"),
    (r"\b(this|current)\s+(term|semester)\b", "this term"),
    (r"\b(last|previous|preceding)\s+(term|semester)\b", "last term"),
    (r"\b(first|1st)\s+term\b", "first term"),
    (r"\b(second|2nd)\s+term\b", "second term"),
    (r"\b(third|3rd)\s+term\b", "third term"),
    (r"\b(today|this day)\b", "today"),
    (r"\byesterday\b", "yesterday"),
    (r"\bthis week\b", "this week"),
    (r"\blast week\b", "last week"),
    (r"\bthis month\b", "this month"),
    (r"\blast month\b", "last month"),
)

_FOLLOW_UP_STARTS = (
    "compare that", "compare this", "what about", "and what about",
    "which classes", "which students", "which subjects", "which staff",
    "break that down", "break it down", "show that by", "show those by",
    "list those", "and by ", "same period", "same class",
    "same for ", "the same for ", "show the same for ",
    "and last ", "and this ",
)

_PERIOD_ONLY_RE = re.compile(
    r"^(?:(?:and|what about|how about|same for)\s+)?(?:in\s+)?"
    r"(this|last|previous|preceding|current|first|second|third|1st|2nd|3rd)"
    r"\s+(?:academic\s+year|term|semester|week|month)\??$",
    re.I,
)


def _clean(text):
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _period(text):
    lowered = _clean(text).lower()
    for pattern, label in _PERIOD_PATTERNS:
        if re.search(pattern, lowered):
            return label
    return ""


def _topic_from_question(text):
    """Return a prior substantive question without its reporting period."""
    value = _clean(text)
    value = re.sub(
        r"^(please\s+)?(tell me|show me|give me|can you|could you)\s+",
        "", value, flags=re.I,
    )
    for pattern, _label in _PERIOD_PATTERNS:
        value = re.sub(pattern, "", value, flags=re.I)
    value = re.sub(r"\s+", " ", value).strip(" ?.,")
    return value


def _is_explicit_follow_up(text):
    lowered = _clean(text).lower()
    return (
        any(lowered.startswith(prefix) for prefix in _FOLLOW_UP_STARTS)
        or bool(_PERIOD_ONLY_RE.match(_clean(text)))
        or bool(re.match(r"^(and|also)\s+(compare|show|list|which|what|how)\b", lowered))
    )


def _history_context(history, current_question):
    """Return the stable topic anchor and latest user-stated reporting period."""
    user_questions = []
    current_lower = _clean(current_question).lower()

    for item in (history or []):
        if not isinstance(item, dict) or item.get("role") != "user":
            continue
        candidate = _clean(item.get("content"))
        if candidate and candidate.lower() != current_lower:
            user_questions.append(candidate)

    if not user_questions:
        return "", ""

    latest_period = ""
    for candidate in reversed(user_questions):
        latest_period = _period(candidate)
        if latest_period:
            break

    # A follow-up may refine the request, but it cannot replace the original
    # substantive topic anchor. Assistant messages are intentionally ignored.
    anchor = user_questions[-1]
    if _is_explicit_follow_up(anchor):
        for candidate in reversed(user_questions[:-1]):
            if not _is_explicit_follow_up(candidate):
                anchor = candidate
                break

    return _topic_from_question(anchor), latest_period


def _same_for_target(question):
    """Extract a short, explicit comparison target from 'same for X' phrasing."""
    value = _clean(question)
    match = re.match(
        r"^(?:(?:show|do)\s+)?(?:the\s+)?same\s+for\s+(.+?)\??$",
        value, flags=re.I,
    )
    if not match:
        match = re.match(r"^show\s+the\s+same\s+for\s+(.+?)\??$", value, flags=re.I)
    if not match:
        return ""
    target = _clean(match.group(1)).strip(" ?.,")
    if not target or len(target) > 80 or _period(target):
        return ""
    return target


def resolve_follow_up_question(question, history=None):
    """Expand explicit follow-ups without reusing prior answers or result values.

    Period-only follow-ups replace the prior period while preserving the topic.
    Explicit 'same for X' follow-ups reuse the topic for the named comparison
    target. Other supported follow-ups retain their wording and inherit the
    most recent user-stated period when they do not specify one.
    """
    current = _clean(question)
    if not current or not history or not _is_explicit_follow_up(current):
        return current

    topic, inherited_period = _history_context(history, current)
    if not topic:
        return current

    lowered = current.lower()

    if lowered.startswith(("compare that", "compare this")):
        comparison_period = _period(current)
        if comparison_period:
            return "Compare " + topic + " with " + comparison_period

    # "What about last term?" and "And last term?" are complete contextual
    # requests, not standalone queries. The explicit period overrides history.
    if _PERIOD_ONLY_RE.match(current):
        requested_period = _period(current)
        if requested_period:
            return topic + " " + requested_period

    target = _same_for_target(current)
    if target:
        return topic + " for " + target + (
            " " + inherited_period if inherited_period else ""
        )

    if inherited_period and not _period(current):
        return current.rstrip(" ?") + " " + inherited_period

    if lowered in ("what about that?", "what about this?", "and that?", "and this?"):
        return topic + (" " + inherited_period if inherited_period else "")

    return current
