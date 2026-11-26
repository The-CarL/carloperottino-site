import json
import os

MODEL = os.getenv("OPENAI_MODEL", "gpt-6-luna")
QUESTION = "Was free-threaded Python experimental in 3.13?"
TASK = (
    "Draft a two-sentence compatibility note about free-threaded Python. "
    "Explain what changed from 3.13 to 3.14 and whether the build is optional in 3.14."
)
SOURCE_RULE = "Read and cite both official release notes by URL. Say if evidence is missing."
GOAL = f"{TASK} {SOURCE_RULE}"

# Short excerpts from the official release notes.
RELEASE_NOTES = {
    "3.13": (
        "https://docs.python.org/3.13/whatsnew/3.13.html#free-threaded-cpython",
        "CPython now has experimental support for running in a free-threaded mode, "
        "with the global interpreter lock (GIL) disabled.",
    ),
    "3.14": (
        "https://docs.python.org/3.14/whatsnew/3.14.html#free-threaded-python-is-officially-supported",
        "free-threaded Python is officially supported but still optional.",
    ),
}

READ_NOTES = {
    "type": "function",
    "name": "read_release_notes",
    "description": "Read the free-threading excerpt from one Python release.",
    "strict": True,
    "parameters": {
        "type": "object",
        "properties": {"version": {"type": "string", "enum": list(RELEASE_NOTES)}},
        "required": ["version"],
        "additionalProperties": False,
    },
}


def respond(client, messages, **options):
    return client.responses.create(model=MODEL, input=messages, store=False, **options)


def inference(client):
    response = respond(client, QUESTION)
    return response.output_text


def chat(client):
    messages = []
    while question := input("You: ").strip():
        messages.append({"role": "user", "content": question})
        print("Input:", json.dumps(messages))
        answer = respond(client, messages).output_text
        print("Assistant:", answer)
        messages.append({"role": "assistant", "content": answer})


def workflow(client):
    notes = [read_release_notes(version) for version in RELEASE_NOTES]
    prompt = GOAL + "\n\n" + json.dumps(notes, indent=2)
    draft = respond(client, prompt).output_text
    return draft, missing_sources(draft, notes)


def one_lookup(client):
    messages = [{"role": "user", "content": GOAL}]
    response = respond(
        client, messages, tools=[READ_NOTES], parallel_tool_calls=False,
        tool_choice={"type": "function", "name": READ_NOTES["name"]},
    )
    call = tool_call(response)
    if call is None:
        raise RuntimeError("Expected a release-notes lookup.")

    messages.extend(output_items(response))
    messages.append(run_lookup(call))
    draft = respond(client, messages).output_text
    return draft, missing_sources(draft, observations(messages))


def run_agent(client, state, checkpoint=None):
    messages = state["messages"]
    while state["steps_left"] and state["draft"] is None:
        response = respond(client, messages, tools=[READ_NOTES], parallel_tool_calls=False)
        state["steps_left"] -= 1
        messages.extend(output_items(response))

        call = tool_call(response)
        if call is not None:
            messages.append(run_lookup(call))
        else:
            draft = response.output_text
            missing = missing_sources(draft, observations(messages))
            if missing:
                feedback = f"Read and cite the missing release notes: {', '.join(missing)}."
                print("Check:", feedback)
                messages.append({"role": "developer", "content": feedback})
            else:
                state["draft"] = draft

        if checkpoint is not None and checkpoint(state):
            break
    return state


def resume_run(client, path, pause=False, task=None):
    initial = new_run(task)
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else initial
    if state["model"] != MODEL:
        raise ValueError("Resume the run with the model recorded in the checkpoint.")
    if task is not None and state["messages"][0] != initial["messages"][0]:
        raise ValueError("This checkpoint already has a different task.")

    def checkpoint(current):
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(current, indent=2), encoding="utf-8")
        temporary.replace(path)
        return pause

    return run_agent(client, state, checkpoint)


def new_run(task=None):
    prompt = f"{task} {SOURCE_RULE}" if task is not None else GOAL
    return {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "steps_left": 6,
        "draft": None,
    }


def read_release_notes(version):
    url, excerpt = RELEASE_NOTES[version]
    return {"version": version, "url": url, "excerpt": excerpt}


def missing_sources(draft, notes):
    cited = {note["version"] for note in notes if "url" in note and note["url"] in draft}
    return [version for version in RELEASE_NOTES if version not in cited]


def observations(messages):
    return [
        json.loads(item["output"]) for item in messages
        if item.get("type") == "function_call_output"
    ]


def output_items(response):
    return [item.to_dict(mode="json", exclude_none=True) for item in response.output]


def tool_call(response):
    calls = [item for item in response.output if item.type == "function_call"]
    if len(calls) > 1:
        raise RuntimeError("Expected at most one tool call.")
    return calls[0] if calls else None


def run_lookup(call):
    print("Tool call:", call.name, call.arguments, call.call_id)
    try:
        arguments = json.loads(call.arguments)
        if (
            call.name != READ_NOTES["name"]
            or not isinstance(arguments, dict)
            or arguments.keys() != {"version"}
        ):
            raise ValueError("Invalid lookup request.")
        note = read_release_notes(arguments["version"])
    except (KeyError, TypeError, ValueError):
        note = {"error": "Choose release 3.13 or 3.14."}

    result = {
        "type": "function_call_output",
        "call_id": call.call_id,
        "output": json.dumps(note),
    }
    print("Tool result:", json.dumps(result))
    return result
