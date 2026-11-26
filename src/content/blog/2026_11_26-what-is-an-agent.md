---
title: "What is an agent?"
description: "Build a small LLM agent one step at a time, then use it to examine the design choices behind modern open-source coding agents."
date: 2026-11-26
tags: ["ai", "agents"]
draft: true
---

I'm a little late to the “What is an agent?” post. I still hear users and customers use the word for everything from a chatbot that suggests what to look up to a system that can work through a task on its own. The question I care about is which decisions I can actually hand over.

I want to start with a model call and build the smallest agent I can explain. I'll give it one job. A customer asks when a feature will ship, and I want a draft reply backed by a source. I wrote about this kind of question in [The End of the Information Exchange Worker](/blog/information-exchange-worker).

## 1. Ask a question

Start with one inference call to GPT-6.2 Sol through OpenAI's Python SDK. Give it a roadmap excerpt and ask the release-date question. [OpenAI Python SDK](https://github.com/openai/openai-python#usage) · [GPT-6.2 Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol)

```python
from openai import OpenAI

client = OpenAI()
response = client.responses.create(
    model="gpt-6.2-sol",
    input=(
        "[roadmap] The export feature is scheduled to ship on December 8, 2026.\n"
        "When does the export feature ship? Cite the source."
    ),
    store=False,
)
print(response.output_text)
```

Set `OPENAI_API_KEY` in your environment. Install the SDK and run the same question from the repo with `--live`. The model call is real and the roadmap data is fictional. [Runnable Python source](https://github.com/The-CarL/carloperottino-site/tree/post/what-is-an-agent/examples/what-is-an-agent)

```bash
python3 -m pip install openai
python3 examples/what-is-an-agent/run.py qa --scenario current --live
```

The runner wraps the SDK call in `respond` so the later steps can reuse the same model call and handle tool requests as well. `ask` reads the text for turns that only need a reply.

```python
def ask(respond, messages):
    output = respond(messages, instructions=ANSWER)
    return response_text(output)
```

## 2. Keep the conversation

“Is that still current?” needs the earlier question and answer. Pass the whole conversation into the same `ask` function, then save the new reply. [Conversation state](https://developers.openai.com/api/docs/guides/conversation-state)

```python
def chat_turn(respond, history, question):
    messages = history + [{"role": "user", "content": question}]
    reply = ask(respond, messages)
    return messages + [{"role": "assistant", "content": reply}]
```

```bash
python3 examples/what-is-an-agent/run.py chat --scenario current --live
```

## 3. Give it one lookup per turn

Add a read-only tool that takes one argument, the source to read. The model requests a lookup, and `lookup_result` runs it and returns the result with the original `call_id`. The final call goes through `ask`, which has zero tools available. [Function calling](https://developers.openai.com/api/docs/guides/function-calling)

```python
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
```

```bash
python3 examples/what-is-an-agent/run.py tool --scenario stale --live
```

The roadmap comes back stale. The reply has only that lookup to work from. Some APIs also offer tools that run on the provider's side, such as web search. [Web search](https://developers.openai.com/api/docs/guides/tools-web-search)

## 4. Keep working toward a goal

Keep the lookup available after each result. The model can request another lookup or finish. The application saves what came back and stops after a fixed number of model calls.

```python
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
```

The model names a source or returns `null`. The application drafts the reply only when that source is among the confirmed records it retrieved.

```python
def finish(decision, checked):
    source_id = json.loads(decision)["source_id"]
    for record in checked:
        if record.get("id") == source_id and record.get("status") == "confirmed":
            reply = f"The export feature ships on {record['ship_date']}. [{source_id}]"
            return {"status": "draft", "reply": reply, "checked": checked}

    reason = "unverified_source" if source_id else "no_confirmed_date"
    return {"status": "needs_review", "reason": reason, "checked": checked}
```

```bash
python3 examples/what-is-an-agent/run.py agent --scenario stale --live
```

Omit `--live` to see the scripted model's repeatable traces over the same records.

```bash
python3 examples/what-is-an-agent/run.py agent --scenario current
python3 examples/what-is-an-agent/run.py agent --scenario stale
python3 examples/what-is-an-agent/run.py agent --scenario unresolved
python3 examples/what-is-an-agent/run.py agent --scenario stale --steps 1
```

| Fixture | Records checked, in order | Result |
| --- | --- | --- |
| Current | Roadmap | Draft cites the roadmap. |
| Stale | Roadmap, release update | Draft cites the release update. |
| Unresolved | Roadmap, release update | Handoff with `no_confirmed_date`. |
| Stale with one step | Roadmap | Handoff with `step_limit`. |

I use **self-reflection** to mean checking the result against the goal and adjusting the next action. In the stale case, the model decides to look at another source within the same user turn. [ReAct](https://arxiv.org/abs/2210.03629)

## Compare the primitive with open-source agents

*Author notes to add here. Use the finished loop as the baseline for your design choices. Compare what each system lets the model decide, what the runtime enforces, and what happens when a run stops or resumes.*

- **Pi.** Start with the TypeScript loop, then follow how extensions and branching sessions change the design. [Agent loop](https://github.com/earendil-works/pi/blob/main/packages/agent/src/agent-loop.ts) · [Coding agent README](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/README.md)
- **Codex CLI.** Trace where the sandbox and the approval policy constrain what a model-requested command can do. [Source repository](https://github.com/openai/codex) · [Approvals and security](https://learn.chatgpt.com/docs/agent-approvals-security)
- **OpenHands Software Agent SDK.** Trace where tools execute and what the runtime records for cancellation, recovery, and context management. [SDK architecture](https://docs.openhands.dev/sdk/arch/overview) · [Conversation implementation](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py)

The in-memory transcript is also the starting point for the design questions that matter more to me as runs get longer. What stays in the model's context, what gets compacted, and what state needs to persist so an interrupted session can resume? [Compaction guide](https://developers.openai.com/api/docs/guides/compaction)
