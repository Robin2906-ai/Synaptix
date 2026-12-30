
import re
from dataclasses import dataclass
from enum import Enum


class Route(str, Enum):
    QUICK = "quick"
    KNOWLEDGE = "knowledge"
    RESEARCH = "research"
    DEEP = "deep"


@dataclass(frozen=True)
class RouteConfig:
    route: Route
    reason: str
    database_chunks: int
    web_results: int
    context_token_budget: int
    max_completion_tokens: int
    reasoning_effort: str


CONFIGS = {
    Route.QUICK: RouteConfig(
        Route.QUICK,
        "Basic general knowledge",
        0, 0, 0, 800, "low"
    ),
    Route.KNOWLEDGE: RouteConfig(
        Route.KNOWLEDGE,
        "Technical or domain-specific knowledge",
        5, 0, 2000, 1800, "low"
    ),
    Route.RESEARCH: RouteConfig(
        Route.RESEARCH,
        "Current information or external evidence required",
        6, 8, 6000, 3000, "medium"
    ),
    Route.DEEP: RouteConfig(
        Route.DEEP,
        "Complex analysis or hypothetical scenario",
        10, 15, 12000, 5000, "medium"
    ),
}


DEEP_PATTERNS = [
    r"\bwhat if\b",
    r"\bhypothetical\b",
    r"\bpredict\b",
    r"\bforecast\b",
    r"\bscenario\b",
    r"\bstrategic analysis\b",
    r"\blong.term impact\b",
    r"\bin.depth\b",
    r"\bcomprehensive analysis\b",
]

RESEARCH_PATTERNS = [
    r"\bwhat(?:'s| is) new\b",
    r"\b(?:release|released|version|price|pricing|available now)\b",
    r"\b(?:as of|right now|breaking)\b",
    r"\blatest\b",
    r"\btoday\b",
    r"\byesterday\b",
    r"\bcurrent(?:ly)?\b",
    r"\brecent(?:ly)?\b",
    r"\bnews\b",
    r"\bannounced\b",
    r"\bthis (week|month|year)\b",
    r"\b20\d{2}\b",
    r"\bstock price\b",
    r"\bmarket share\b",
    r"\bcompare\b",
    r"\bversus\b",
    r"\bvs\.?\b",
]

KNOWLEDGE_PATTERNS = [
    r"\barchitecture\b",
    r"\bimplementation\b",
    r"\binfrastructure\b",
    r"\btechnical\b",
    r"\binternals\b",
    r"\bmechanism\b",
    r"\balgorithm\b",
    r"\bhow does\b",
    r"\bhow do\b",
    r"\bexplain\b",
]

QUICK_PATTERNS = [
    r"^what is\b",
    r"^what are\b",
    r"^define\b",
    r"^what does .+ stand for",
    r"^meaning of\b",
    r"^who invented\b",
]


def matches(question, patterns):
    return any(
        re.search(pattern, question)
        for pattern in patterns
    )


# Wording that asks for news rather than a settled explanation.
RECENT_PATTERNS = [
    r"\bwhat(?:'s| is) (?:new|happening|going on)\b",
    r"\b(?:latest|newest|today|yesterday|recent|recently|currently|news|headlines|happening|breaking)\b",
    r"\b(?:right now|as of|just announced|any new|this (?:week|month))\b",
]
# If nothing is left after these words, the question names no topic.
GENERAL_NEWS_WORDS = set("""
    a about an and any are be can companies company currently day developments do featured for
    from give going happened happening has headlines i important in industry is it latest
    list major me most month my new newest news now of on please recent recently right s show stories
    story summarize summarise summary tech technology tell the there things this to today top up
    beginner beginners simple simply terms quick quickly short single one
    update updates us week were what whats which who world yesterday briefing big biggest explain
""".split())
NEWS_NOUNS = {"news", "headlines", "stories", "story", "briefing", "developments", "updates", "happening", "happened", "new"}


def reader_question(question: str) -> str:
    """The reader's own words, without the article context the chat adds first."""
    if not question.startswith("Regarding this published article"):
        return question
    return question.split(". Question: ", 1)[-1]


def wants_recent(question: str) -> bool:
    return matches(reader_question(question).lower(), RECENT_PATTERNS)


def wants_general_news(question: str) -> bool:
    if question.startswith(("Regarding this published article", "Selected article excerpt")):
        return False
    words = set(re.findall(r"[a-z0-9]+", question.lower()))
    return bool(words & NEWS_NOUNS) and wants_recent(question) and words <= GENERAL_NEWS_WORDS


# Everyday words mapped to the topic labels that stories carry.
TOPIC_LABELS = {
    **dict.fromkeys(("ai",), r"artificial intelligence|\mai\M"),
    **dict.fromkeys(("chip", "chips", "chipmaker", "chipmakers", "semiconductor", "semiconductors"), r"semiconductor|\mchips?\M"),
    **dict.fromkeys(("security", "cybersecurity", "hacking", "hackers", "hacks", "breaches"), "cybersecurity"),
    **dict.fromkeys(("programmer", "programmers", "programming", "developer", "developers", "coding", "coders"), "programming|software development"),
    **dict.fromkeys(("robot", "robots", "robotics"), "robot"),
    **dict.fromkeys(("space", "astronomy"), r"\mspace\M"),
    **dict.fromkeys(("phone", "phones", "smartphone", "smartphones", "gadget", "gadgets"), "consumer technology|smartphone"),
}
TOPIC_FILLERS = set("""
    announce announced announcement announcements announcing between by coming did does doing explain
    had have he her how its just launch launched launches made make making many much no or our out
    over read release released releases releasing saying see should so some something still than that
    their them they through under use used using want who why will with would yet you your his if but
    been being could may might first last days field area sector
""".split())


def topic_patterns(question: str) -> list[str]:
    """Label patterns for what a news question is about. A story must match all.

    Unknown wording simply matches no label, leaving the ordinary search.
    """
    words = re.findall(r"[a-z0-9]+", reader_question(question).lower().replace("'s", ""))
    names = [word for word in words if word not in GENERAL_NEWS_WORDS | TOPIC_FILLERS]
    return list(dict.fromkeys(
        TOPIC_LABELS.get(word) or r"\m" + (word[:-1] if len(word) > 4 and word.endswith("s") else word) + r"s?\M"
        for word in names
    ))[:6]


def route_query(question: str) -> RouteConfig:
    if not isinstance(question, str):
        raise TypeError("Question must be a string.")

    question = question.strip().lower()

    if not question:
        raise ValueError("Question cannot be empty.")

    # Complex analytical requests take priority.
    if matches(question, DEEP_PATTERNS):
        return CONFIGS[Route.DEEP]

    # Fresh information requires external evidence.
    if matches(question, RESEARCH_PATTERNS):
        return CONFIGS[Route.RESEARCH]

    # Technical explanations require relevant context.
    if matches(question, KNOWLEDGE_PATTERNS):
        return CONFIGS[Route.KNOWLEDGE]

    # Short general knowledge questions.
    if (
        len(question.split()) <= 15
        and matches(question, QUICK_PATTERNS)
    ):
        return CONFIGS[Route.QUICK]

    # Conservative fallback for ambiguous questions.
    return CONFIGS[Route.RESEARCH]
