---
title: "What is an agent?"
description: "Build a Python agent one step at a time, from a single model call and chat history to tool use, a checked draft, and a resumable run."
date: 2026-11-26
tags: ["ai", "agents"]
draft: true
---

Start with a question about free-threaded Python. By the end, the program can read the official release notes, draft a compatibility note with citations, and finish the job after a restart.

The examples use GPT-6 Luna and the OpenAI Python SDK. Install the SDK and set `OPENAI_API_KEY` in your shell. Each command runs a stage from the same Python source. [Source code](https://github.com/The-CarL/carloperottino-site/tree/post/what-is-an-agent/examples/what-is-an-agent)

```bash
python3 -m pip install openai
```

## Run the finished agent

Give it the compatibility question and a path for the finished note.

```bash
python3 examples/what-is-an-agent/run.py agent \
  --task "Write two sentences for my library's compatibility docs. How did free-threading change from Python 3.13 to 3.14, and is it the default in 3.14?" \
  --output compatibility-note.md
```

The command prints each model-requested lookup, its result, and any feedback from the citation check. Once the agent has read and cited both notes, the program writes `compatibility-note.md`.

The finished note should say that free-threading was experimental in Python 3.13 and became officially supported as an optional build in Python 3.14. [Python 3.13 notes](https://docs.python.org/3.13/whatsnew/3.13.html#free-threaded-cpython) · [Python 3.14 notes](https://docs.python.org/3.14/whatsnew/3.14.html#free-threaded-python-is-officially-supported)

## 1. Call the model

Send a question and print the reply. This is the text-in, text-out interface developers had before chat APIs. [Original OpenAI API announcement](https://openai.com/index/openai-api/)

```python
from openai import OpenAI

client = OpenAI()
response = client.responses.create(
    model="gpt-6-luna",
    input="Was free-threaded Python experimental in 3.13?",
    store=False,
)
print(response.output_text)
```

```bash
python3 examples/what-is-an-agent/run.py inference
```

## 2. Keep the conversation

Put the call behind `input()` and add a list of messages. The March 2023 Chat Completions API gave developers a message format with roles. The program sends its history with each request through `respond`, a wrapper around the same SDK call. [GPT-3.5 Turbo API launch](https://openai.com/index/introducing-chatgpt-and-whisper-apis/)

```python
def respond(client, messages, **options):
    return client.responses.create(model=MODEL, input=messages, store=False, **options)


def chat(client):
    messages = []
    while question := input("You: ").strip():
        messages.append({"role": "user", "content": question})
        print("Input:", json.dumps(messages))
        answer = respond(client, messages).output_text
        print("Assistant:", answer)
        messages.append({"role": "assistant", "content": answer})
```

```bash
python3 examples/what-is-an-agent/run.py chat
```

Ask about Python 3.13, then ask “What about 3.14?” The runner prints the list sent on each call. A blank line exits.

## 3. Build a fixed workflow

The task is now a two-sentence compatibility note. It should explain what changed from 3.13 to 3.14, whether the free-threaded build is optional, and cite both release notes. Python reads the two excerpts in a fixed sequence, puts them in the prompt, and checks for their URLs in the draft. [Python 3.13 notes](https://docs.python.org/3.13/whatsnew/3.13.html#free-threaded-cpython) · [Python 3.14 notes](https://docs.python.org/3.14/whatsnew/3.14.html#free-threaded-python-is-officially-supported)

```python
def read_release_notes(version):
    url, excerpt = RELEASE_NOTES[version]
    return {"version": version, "url": url, "excerpt": excerpt}


def workflow(client):
    notes = [read_release_notes(version) for version in RELEASE_NOTES]
    prompt = GOAL + "\n\n" + json.dumps(notes, indent=2)
    draft = respond(client, prompt).output_text
    return draft, missing_sources(draft, notes)


def missing_sources(draft, notes):
    cited = {note["version"] for note in notes if "url" in note and note["url"] in draft}
    return [version for version in RELEASE_NOTES if version not in cited]
```

```bash
python3 examples/what-is-an-agent/run.py workflow
```

## 4. Let the model request a lookup

Turn the local reader into a tool with one argument. In June 2023, OpenAI added an API for describing functions with a schema and getting structured arguments back. Python still runs the function. [Function calling launch](https://openai.com/index/function-calling-and-other-api-updates/)

```python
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
```

The runner prints the request and the result. The `call_id` in the result tells the Responses API which request it answers. This version makes one lookup and then asks for a draft.

```python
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
```

```bash
python3 examples/what-is-an-agent/run.py tool
```

Run it beside the fixed workflow. The draft check counts a citation when the program has actually read the note and the draft includes its URL.

## 5. Keep working toward the goal

Leave the lookup available after each result. The model can ask for another source or submit a draft. When the draft is missing evidence or a citation, feed the check back into the same run. Early projects like AutoGPT explored this kind of loop in 2023. [AutoGPT Classic](https://github.com/Significant-Gravitas/AutoGPT/blob/master/classic/README.md)

```python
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
```

```bash
python3 examples/what-is-an-agent/run.py agent
```

The same prompt now has room for both lookups within one user turn. Watch which source the model requests, what the check reports, and when the program stops. The run has a budget of six model calls.

## 6. Stop and resume

Save the run after each step. The file holds the accumulated messages and tool results, the remaining budget, and the draft if it passed the check. Starting the program again loads those values. Hosted state was also emerging in 2023, when the Assistants API introduced persistent threads. [Assistants API launch](https://openai.com/index/new-models-and-developer-products-announced-at-devday/)

```python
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
```

```bash
run_dir=$(mktemp -d)
python3 examples/what-is-an-agent/run.py resume --state "$run_dir/run.json" --pause
python3 examples/what-is-an-agent/run.py resume --state "$run_dir/run.json" \
  --output "$run_dir/compatibility-note.md"
```

The first Python command saves progress after one step. The second resumes the saved task and writes the note after the check passes. With longer runs, compaction is the next question over this same state. Which earlier details need to go back into the model's context? [Compaction guide](https://developers.openai.com/api/docs/guides/compaction)
