import re
from pathlib import Path

DOCS = Path(__file__).with_name("docs")
STOP_WORDS = set("a an and are can do does for how in is of on our the to what".split())


def words(text):
    return set(re.findall(r"\w+", text.casefold())) - STOP_WORDS


def search_internal(query):
    terms = words(query)
    best_score = 0
    hits = []
    for path in sorted(DOCS.glob("*.md")):
        passage = path.read_text(encoding="utf-8").strip()
        score = len(terms & words(passage))
        if score > best_score:
            best_score = score
            hits = [{"source": f"docs/{path.name}", "passage": passage}]
    return hits


def search_web(query):
    try:
        from tavily import TavilyClient
    except ImportError:
        raise RuntimeError("Install tavily-python to use web search.") from None

    try:
        with TavilyClient() as client:
            response = client.search(query=query, max_results=3, timeout=20)
    except Exception:
        raise RuntimeError("Web search failed. Check connectivity and Tavily API access.") from None

    return [
        {"source": hit["url"], "passage": hit["content"]}
        for hit in response["results"]
        if hit.get("url") and hit.get("content")
    ]
