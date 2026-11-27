---
title: "What is an agent?"
description: "Build a Python chatbot into an agent that checks a sales claim against internal docs and the public web, follows up on weak evidence, and resumes a search."
date: 2026-11-26
updatedDate: 2026-11-27
tags: ["ai", "agents"]
draft: true
---

I'm late to the “what is an agent?” discussion. I still hear customers and users call everything from a single model call to an afternoon of autonomous work an agent. The place I'd draw the line is easiest to see in a terminal. I'd give it a question I could imagine getting from sales.

> Can we say we offer twice as much searchable message history as Slack?

Imagine I'm a sales engineer at a fictional chat company. I need a sentence I can use with a customer and enough evidence to stand behind it. Our sample plan sheet says **180 days**. Slack's free plan gives customers access to **90 days** of history. I'd be tempted to put “twice as much” on the slide. The rest of the example is about the lookup that catches my mistake. [Slack's free-plan limits](https://slack.com/help/articles/27204752526611-Feature-limitations-on-the-free-version-of-Slack)

## Start with one model call

A language model learns from examples during training. At inference time I can give it a new question as text and get an answer back. That was already a useful interface before chat APIs. For the walk I'll use a current, low-cost model, GPT-6 Luna, through the OpenAI Python SDK. [Original OpenAI API announcement](https://openai.com/index/openai-api/) · [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna)

```python
#!/usr/bin/env python3
import sys
from openai import OpenAI

client = OpenAI()
response = client.responses.create(
    model="gpt-6-luna", input=sys.argv[1], store=False
)
print(response.output_text)
```

That first file takes the question as its only argument. In the finished script, `--tools off` takes me back to this stage. I'm running the examples from a Python virtual environment in a macOS or Linux shell. Set `OPENAI_API_KEY` in your shell. The public search step also reads `TAVILY_API_KEY`. The internal product docs are two small Markdown files included with the example. The terminal sessions below are illustrative. Wording, search order, and live web results can vary. [Example files](https://github.com/The-CarL/carloperottino-site/tree/post/what-is-an-agent/examples/what-is-an-agent)

```bash
cd examples/what-is-an-agent
pip install openai tavily-python
./run.py --tools off "Can we say we offer twice as much searchable message history as Slack?"
```

```text
Which plans are you comparing?
```

That answer is a reasonable start. Try answering “the free plans” in a fresh invocation. The only thing the new request contains is those three words.

## Give the chatbot a second turn

In early 2023, the Chat Completions API gave developers a convenient way to send a sequence of messages with roles. Today I can use the Responses API to do the same thing. In the text-only version, the change fits inside one loop. [March 2023 API announcement](https://openai.com/index/introducing-chatgpt-and-whisper-apis/) · [Conversation state](https://developers.openai.com/api/docs/guides/conversation-state)

```python
messages = []
while question := input("You: ").strip():
    messages.append({"role": "user", "content": question})
    response = client.responses.create(
        model="gpt-6-luna", input=messages, store=False
    )
    print("Assistant:", response.output_text)
    messages.append({"role": "assistant", "content": response.output_text})
```

```text
$ ./run.py --tools off
You: Can we say we offer twice as much searchable message history as Slack?
Assistant: Which plans are you comparing?
You: The free plans. Give me a sentence I can use with a customer.
Assistant: How far back can customers search on your free plan?
```

Python sends my original claim, the assistant's question, and my clarification together in the second request. The chatbot knows what “the free plans” refers to. I'm still the person opening the plan sheet and looking up the competitor.

## Give it an internal search tool

The first job I can take off my plate is opening the plan sheet. I give the model a function name and an argument schema. My Python process runs the search. The June 2023 function-calling release made that handoff explicit in the API. [Function calling announcement](https://openai.com/index/function-calling-and-other-api-updates/)

There are two files in `docs/`, each containing one passage. I count the distinct query words it shares with each passage and return the best positive match. With two files it's easy to see how changing the query changes the evidence. [Sample product documents](https://github.com/The-CarL/carloperottino-site/tree/post/what-is-an-agent/examples/what-is-an-agent/docs)

```python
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
```

Register the Python function under the name the model can request. Both searches take one string, so I can reuse this schema when I add the public one.

```python
def search_schema(name, description):
    return {
        "type": "function", "name": name, "description": description, "strict": True,
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
            "additionalProperties": False,
        },
    }


INTERNAL = search_schema("search_internal", "Find a passage in our product documents.")
```

```text
$ ./run.py --tools once "Look up our free plan message history. Can I cite that figure as the search window?"
  search_internal("free plan message history")
    docs/plans.md: The free plan retains message history for 180 days.
Our plan sheet gives a retention period. I still need the search limit.
```

The SDK's `response.output_text` is handy for the terminal. The application needs `response.output` here. It contains a `function_call` item with a name, JSON arguments, and a `call_id`. Python runs the lookup and returns a `function_call_output` with that same ID. In `once` mode the application then requests a final answer with the tools turned off. That choice puts the next lookup back on me. [Responses function calling](https://developers.openai.com/api/docs/guides/function-calling)

## Let the model choose what to look up next

The second tool searches the public web. The model supplies a query such as `Slack free plan searchable message history site:slack.com`. The search service receives that query. Both tools return a passage alongside a source, a file path for an internal match or a URL for a public one. [Tavily search](https://docs.tavily.com/sdk/python/reference#tavily-search)

```python
from tavily import TavilyClient

def search_web(query):
    with TavilyClient() as client:
        response = client.search(query=query, max_results=3, timeout=20)
    return [
        {"source": hit["url"], "passage": hit["content"]}
        for hit in response["results"]
        if hit.get("url") and hit.get("content")
    ]
```

Now change what happens after a tool returns. The outer loop still waits for me to type. **Inside one user turn**, Python can hand the observation back to the model with both tools still available.

In the chat loop, keep the line that appends the user message. Replace the rest of the loop body with `print("Assistant:", reply(messages))`. This version appends every output item, including the function call. It allows one tool per model response and four lookups in a turn. The fifth request has to answer from the available evidence.

```python
import json

WEB = search_schema("search_web", "Search the public web for passages and their URLs.")
searches = {"search_internal": search_internal, "search_web": search_web}

def reply(messages):
    for step in range(5):
        options = {"tools": [INTERNAL, WEB], "parallel_tool_calls": False} if step < 4 else {}
        response = client.responses.create(
            model="gpt-6-luna", input=messages, store=False,
            instructions="Check the claim. Cite your sources and identify missing evidence.",
            **options,
        )
        messages.extend(item.to_dict(mode="json", exclude_none=True) for item in response.output)
        call = next((item for item in response.output if item.type == "function_call"), None)
        if call is None:
            return response.output_text

        query = json.loads(call.arguments)["query"]
        hits = searches[call.name](query)
        messages.append({
            "type": "function_call_output", "call_id": call.call_id,
            "output": json.dumps(hits),
        })
```

```text
$ ./run.py
You: Can we say we offer twice as much searchable message history as Slack?
Assistant: Which plans are you comparing?
You: The free plans. Give me a sentence I can use with a customer.
  search_internal("free plan message history")
    docs/plans.md: The free plan retains message history for 180 days.
  search_web("Slack free plan searchable message history site:slack.com")
    https://slack.com/help/articles/27204752526611-Feature-limitations-on-the-free-version-of-Slack: Free workspaces can access the last 90 days of message and file history.
  search_internal("how far back can free users search messages")
    docs/search.md: Free users can search messages from the last 90 days. This searchable message history window applies across channels.
Assistant: Customers on either free plan can search the past 90 days of messages.
           I’d drop the “twice as much” claim.
           Sources: docs/search.md and
           https://slack.com/help/articles/27204752526611-Feature-limitations-on-the-free-version-of-Slack
```

In that second user turn there are three lookups and four calls to the model. Look at the input to the third lookup. The plan sheet answered a question about **storage**. Slack answered a question about **access**. The model can choose to search our docs again for the missing comparison. If the first passage already supplies a searchable window, it can finish earlier. If neither source gives one, the honest answer is that the claim is unverified. [Slack's policy](https://slack.com/help/articles/27204752526611-Feature-limitations-on-the-free-version-of-Slack)

That's the part I'd call an agent. I give it a goal, it takes an action, and **what comes back can change what it does next**. This is what I mean by self-reflection here. I can see the revised query in the trace. Python decides which tools exist and how many lookups the turn can spend. The model decides whether another lookup is worth one of them.

ReAct had already demonstrated action-and-observation loops in 2022, before the chat and function-calling APIs in this walk. Structured function calls made these loops easier to wire up in 2023. In 2025 the Responses API also offered hosted tools such as web search, where the provider executes the lookup. With a Python callback I can see the handoff and put a checkpoint exactly where the tool returns. [ReAct](https://arxiv.org/abs/2210.03629) · [Responses API launch](https://openai.com/index/new-tools-for-building-agents/)

## Stop the process halfway through the claim

Start that same chat with `./run.py --history claim.json`. Suppose I close it after the Slack result appears, while I'm still waiting for the model to decide whether the claim holds. At this point sales has asked one question, the application has found two pieces of evidence, and nobody has produced a customer-ready answer.

The script writes the transcript when a user turn begins, after each call and its result have been paired, and when the answer completes. A small `pending` field records the active tool mode. This write finishes before the CLI prints a search trace.

```python
def checkpoint(path, history):
    if path is not None:
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(history, indent=2), encoding="utf-8")
        temporary.replace(path)
```

Press Ctrl-C after the public result in the trace above, then reopen the same file. In this example the next lookup addresses the gap in the internal evidence.

```text
$ ./run.py --history claim.json
Resuming unfinished turn.
  search_internal("how far back can free users search messages")
    docs/search.md: Free users can search messages from the last 90 days. This searchable message history window applies across channels.
Assistant: Both free plans offer 90 days of searchable history.
           Sources: docs/search.md and
           https://slack.com/help/articles/27204752526611-Feature-limitations-on-the-free-version-of-Slack
You:
```

Press Enter at the empty `You:` prompt to close the session. Even an ordinary chatbot benefits from opening an old conversation. Persistent threads were part of the Assistants API in late 2023. With the inner loop I can also recover *inside* a turn. The checkpoint needs the user request, the model's tool calls, the paired observations, and the remaining budget. This example's searches are read-only. A crash during an unsaved lookup can repeat the lookup and incur its cost again. [Assistants API announcement](https://openai.com/index/new-models-and-developer-products-announced-at-devday/)

## Keep the evidence when the conversation grows

A session file and a context window serve different jobs. I want a full record of what each search returned. I also want to avoid paying to send the same passage to the model for the third time. The `--compact` switch changes the input to the next inference. The original transcript stays on disk.

```python
start = max(i for i, item in enumerate(messages) if item.get("role") == "user")
previous = compact_history(messages[:start]) if compact else messages[:start]
model_input = previous + messages[start:]
```

Here `start` points to the question currently being answered. Everything from there forward goes back verbatim, so an unfinished tool exchange keeps its arguments, result, and call ID. For **completed turns**, I can drop a whole search step when it returns only source-and-passage pairs I've already seen. One new source or new passage is enough to keep the step. User and assistant dialogue stays in order, and each surviving tool result stays paired with its call and reasoning items. For a successful search, the decision comes down to three lines.

```python
passages = {(hit["source"], hit["passage"]) for hit in hits}
repeated = passages <= seen
seen.update(passages)
```

Suppose I pull the plan sheet a second time to check the wording, then sales asks where I got the 180-day number.

```text
$ ./run.py --history claim.json --tools once "Search for free plan message history again to verify the wording."
  search_internal("free plan message history")
    docs/plans.md: The free plan retains message history for 180 days.
The plan sheet still says 180 days of retention (docs/plans.md).

$ ./run.py --history claim.json --tools off --compact "Where did the 180-day number come from?"
Our plan sheet says the free plan retains messages for 180 days (docs/plans.md).
The customer-facing search window is 90 days (docs/search.md).
```

On that last request Python can leave out the repeated lookup. The first result still says exactly what the 180 days describe and where the number came from. A session full of unique passages can still fill the window. A more aggressive summary has to preserve the qualifiers, the source for each number, and any question that remains open. The API also exposes a compaction operation for longer conversations. [Responses compaction](https://developers.openai.com/api/docs/guides/compaction)

## Where to look in open-source agents

I'd start the comparison by putting a breakpoint just after the Slack result. In Hugging Face's `smolagents`, `MultiStepAgent` records the action in memory and runs another step until the agent produces a final answer or reaches its step limit. I'd inspect the next model input to see what survived from the plan sheet. [MultiStepAgent loop](https://github.com/huggingface/smolagents/blob/474bb3314bb6b6e18d8a743f5f6582c06dd3b6e2/src/smolagents/agents.py#L542-L607)

In LangGraph, a checkpointer saves a thread's state at graph step boundaries. I'd stop after the search node's checkpoint is written, reopen the same thread, and see whether the next node has the Slack result and the unresolved internal search limit. If I close the laptop when the evidence says “180 days retained,” what keeps “180 days searchable” from showing up on the slide? [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
