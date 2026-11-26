import json

LOOKUP = {
    "type": "function",
    "name": "lookup_release_source",
    "description": "Read a release record for the export feature.",
    "strict": True,
    "parameters": {
        "type": "object",
        "properties": {"source": {"type": "string", "enum": ["roadmap", "release_update"]}},
        "required": ["source"],
        "additionalProperties": False,
    },
}

ANSWER = (
    "Answer using the supplied release records. Cite the record ID. "
    "Use a confirmed record to establish the date. Say when you cannot confirm it."
)
GOAL = (
    "Find the export release date. Start with the roadmap and look again "
    "if the date is not confirmed. Return the ID of a confirmed record you read, "
    "or null if you cannot confirm a date."
)
DECISION = {
    "format": {
        "type": "json_schema",
        "name": "release_decision",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {"source_id": {"type": ["string", "null"]}},
            "required": ["source_id"],
            "additionalProperties": False,
        },
    },
}


def ask(respond, messages):
    output = respond(messages, instructions=ANSWER)
    return response_text(output)


def chat_turn(respond, history, question):
    messages = history + [{"role": "user", "content": question}]
    reply = ask(respond, messages)
    return messages + [{"role": "assistant", "content": reply}]


def one_lookup(respond, history, question, records):
    messages = history + [{"role": "user", "content": question}]
    choice = {"type": "function", "name": LOOKUP["name"]}
    output = respond(messages, tools=[LOOKUP], tool_choice=choice, parallel_tool_calls=False)
    call = tool_call(output)
    if call is None:
        raise RuntimeError("The model did not request the lookup.")

    messages.extend(output)
    messages.append(lookup_result(call, records))
    reply = ask(respond, messages)
    return messages + [{"role": "assistant", "content": reply}]


def run_agent(respond, question, records, steps=4):
    messages = [{"role": "user", "content": question}]
    checked = []
    for _ in range(steps):
        output = respond(
            messages, instructions=GOAL, tools=[LOOKUP],
            parallel_tool_calls=False, text=DECISION,
        )
        call = tool_call(output)
        if call is None:
            return finish(response_text(output), checked)

        result = lookup_result(call, records)
        messages.extend(output)
        messages.append(result)
        checked.append(json.loads(result["output"]))

    return {"status": "needs_review", "reason": "step_limit", "checked": checked}


def finish(decision, checked):
    source_id = json.loads(decision)["source_id"]
    for record in checked:
        if record.get("id") == source_id and record.get("status") == "confirmed":
            reply = f"The export feature ships on {record['ship_date']}. [{source_id}]"
            return {"status": "draft", "reply": reply, "checked": checked}

    reason = "unverified_source" if source_id else "no_confirmed_date"
    return {"status": "needs_review", "reason": reason, "checked": checked}


def lookup_result(call, records):
    try:
        args = json.loads(call["arguments"])
        if (
            call["name"] != LOOKUP["name"]
            or not isinstance(args, dict)
            or args.keys() != {"source"}
        ):
            raise ValueError("Invalid lookup request.")
        record = records[args["source"]]
    except (KeyError, TypeError, ValueError):
        record = {"error": "Request the roadmap or release update."}

    return {
        "type": "function_call_output",
        "call_id": call["call_id"],
        "output": json.dumps(record),
    }


def tool_call(output):
    calls = [item for item in output if item["type"] == "function_call"]
    if len(calls) > 1:
        raise RuntimeError("Expected at most one tool call per model response.")
    return calls[0] if calls else None


def response_text(output):
    parts = [part for item in output if item["type"] == "message" for part in item["content"]]
    text = "".join(part["text"] for part in parts if part["type"] == "output_text")
    if not text:
        raise RuntimeError("The model returned no answer.")
    return text
