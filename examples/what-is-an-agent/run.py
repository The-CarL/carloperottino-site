import argparse
import json
import os

from walkthrough import LOOKUP, ask, chat_turn, one_lookup, run_agent

QUESTION = "When does the export feature ship?"
EXCERPT = "\n\nRoadmap excerpt:\n"
OLD = {"id": "roadmap", "status": "stale", "ship_date": "2026-12-01"}
UPDATE = {"id": "release_update", "status": "confirmed", "ship_date": "2026-12-08"}
FIXTURES = {
    "current": {"roadmap": {**UPDATE, "id": "roadmap"}, "release_update": UPDATE},
    "stale": {"roadmap": OLD, "release_update": UPDATE},
    "unresolved": {
        "roadmap": OLD,
        "release_update": {**UPDATE, "status": "unconfirmed", "ship_date": None},
    },
}


def live_responder():
    if not os.getenv("OPENAI_API_KEY"):
        raise RuntimeError("Set OPENAI_API_KEY to run with --live.")
    try:
        from openai import OpenAI, OpenAIError
    except ModuleNotFoundError as error:
        if error.name != "openai":
            raise
        raise RuntimeError("Install the OpenAI SDK with python3 -m pip install openai.") from error

    client = OpenAI(timeout=30)
    model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

    def respond(messages, **options):
        try:
            response = client.responses.create(model=model, input=messages, store=False, **options)
        except OpenAIError as error:
            raise RuntimeError(f"OpenAI request failed: {error}") from error
        if response.status != "completed":
            raise RuntimeError(f"Model response ended with status {response.status}.")
        return [item.to_dict(mode="json", exclude_none=True) for item in response.output]

    return respond


def fixture_response(messages, tools=(), text=None, **_):
    """Scripted model responses for repeatable runs over fictional records."""
    checked = [
        json.loads(item["output"]) for item in messages
        if item.get("type") == "function_call_output"
    ]
    confirmed = next((record for record in checked if record.get("status") == "confirmed"), None)

    if tools and not confirmed and len(checked) < 2:
        source = "roadmap" if not checked else "release_update"
        return [{
            "type": "function_call",
            "name": LOOKUP["name"],
            "call_id": f"call_{len(checked) + 1}",
            "arguments": json.dumps({"source": source}),
        }]

    if text is not None:
        reply = json.dumps({"source_id": confirmed["id"] if confirmed else None})
    else:
        record = checked[-1] if checked else json.loads(messages[0]["content"].split(EXCERPT, 1)[1])
        if record.get("status") == "confirmed":
            reply = f"The export feature ships on {record['ship_date']}. [{record['id']}]"
        elif record.get("status") == "stale":
            reply = f"The old roadmap lists {record['ship_date']}. I can't confirm it. [roadmap]"
        else:
            reply = "I could not confirm a ship date."

    return [{"type": "message", "content": [{"type": "output_text", "text": reply}]}]


def main():
    parser = argparse.ArgumentParser(description="Build a small release-date agent in four steps.")
    parser.add_argument("stage", choices=["qa", "chat", "tool", "agent"])
    parser.add_argument("--scenario", choices=FIXTURES, default="stale")
    parser.add_argument("--steps", type=int, default=4)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.steps < 1:
        parser.error("--steps must be a positive integer")

    records = FIXTURES[args.scenario]
    respond = live_responder() if args.live else fixture_response
    excerpt = QUESTION + EXCERPT + json.dumps(records["roadmap"])
    follow_up = "Is that still current?"

    if args.stage == "qa":
        result = ask(respond, [{"role": "user", "content": excerpt}])
    elif args.stage == "chat":
        history = chat_turn(respond, [], excerpt)
        result = chat_turn(respond, history, follow_up)
    elif args.stage == "tool":
        history = chat_turn(respond, [], excerpt)
        result = one_lookup(respond, history, f"{follow_up} Check the roadmap.", records)
    else:
        result = run_agent(respond, QUESTION, records, args.steps)

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError) as error:
        raise SystemExit(str(error)) from None
