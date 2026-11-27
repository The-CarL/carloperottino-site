---
title: "What is an agent?"
description: "Build a terminal chatbot in Python, then add a calculator, a loop for multi-step tool use, and a conversation you can save and reopen."
date: 2026-11-26
tags: ["ai", "agents"]
draft: true
---

A single model call gives me a sentence. To keep a conversation going or let the model use a tool, I have to build something around that call. In this terminal chatbot, Python starts by holding the transcript. Then it takes on tool execution, decides when a turn has to stop, and saves the conversation for next time.

The script uses GPT-6 Luna and OpenAI's Python SDK. Set `OPENAI_API_KEY` in your shell and use the checked-in `run.py` for the CLI examples. [Source code](https://github.com/The-CarL/carloperottino-site/blob/post/what-is-an-agent/examples/what-is-an-agent/run.py)

The terminal transcripts show example model replies and tool traces.

```bash
cd examples/what-is-an-agent
pip install openai
```

## 1. Get one reply

Give the model the text from the command line and print its answer. This is the text-in, text-out interface developers already had before chat APIs. [Original OpenAI API announcement](https://openai.com/index/openai-api/)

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

```bash
./run.py "What does a DNS resolver do?"
```

```text
A DNS resolver looks up the IP address for a domain name.
```

`responses.create()` returns a response object. `output_text` is an SDK shortcut that gathers the text from its output message items. Later in the script I read `response.output` itself, because a response can also contain a request to call a tool. I use `store=False` and supply the input for every request explicitly. [Python SDK implementation](https://github.com/openai/openai-python/blob/main/src/openai/types/responses/response.py) · [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create)

## 2. Build the whole chatbot

Keep a message list and put the call inside a loop that waits for input. Each request includes the conversation so far. The 2023 Chat Completions API introduced a message format with roles. [GPT-3.5 Turbo API launch](https://openai.com/index/introducing-chatgpt-and-whisper-apis/)

```python
#!/usr/bin/env python3
from openai import OpenAI

client = OpenAI()
messages = []

while question := input("You: ").strip():
    messages.append({"role": "user", "content": question})
    response = client.responses.create(
        model="gpt-6-luna", input=messages, store=False
    )
    print("Assistant:", response.output_text)
    messages.append({"role": "assistant", "content": response.output_text})
```

Start the chat, then type a question and a follow-up. A blank line exits.

```bash
./run.py
```

```text
You: What does a DNS resolver do?
Assistant: A DNS resolver looks up the IP address for a domain name.
You: Give me an everyday analogy.
Assistant: It's like looking up a person's name in your contacts to find their phone number.
You:
```

In the small version above, the second call gets this `input`. Python has appended the previous answer in the assistant role and the new question in the user role.

```json
[
  {"role": "user", "content": "What does a DNS resolver do?"},
  {"role": "assistant", "content": "A DNS resolver looks up the IP address for a domain name."},
  {"role": "user", "content": "Give me an everyday analogy."}
]
```

The earlier exchange gives “an everyday analogy” its subject. The same list can carry application instructions in a `developer` message, such as asking for one concise paragraph on every turn. The roles tell the API where each instruction or piece of conversation came from. [Message roles](https://developers.openai.com/api/docs/guides/text#message-roles-and-instruction-following)

Every new request sends a longer history. Earlier turns take up context again on later requests. The next version of this chatbot needs a decision about which parts of the transcript to carry forward once it grows. [Conversation state](https://developers.openai.com/api/docs/guides/conversation-state)

## 3. Let the chatbot use a tool

Expose a calculator as a function with a name and argument schema. The model can request a calculation. Python runs it and sends back a result with the same `call_id`. In June 2023, API function calling gave developers a structured way to do that exchange. [Function calling launch](https://openai.com/index/function-calling-and-other-api-updates/)

```python
CALCULATOR = {
    "type": "function",
    "name": "calculate",
    "description": "Calculate one arithmetic operation on two numbers.",
    "strict": True,
    "parameters": {
        "type": "object",
        "properties": {
            "operation": {"type": "string", "enum": list(OPERATIONS)},
            "left": {"type": "number"},
            "right": {"type": "number"},
        },
        "required": ["operation", "left", "right"],
        "additionalProperties": False,
    },
}


def calculate(call):
    try:
        args = json.loads(call.arguments)
        left, right = args["left"], args["right"]
        if call.name != CALCULATOR["name"] or not all(type(n) in (int, float) for n in (left, right)):
            raise ValueError
        value = OPERATIONS[args["operation"]](left, right)
        if not math.isfinite(value):
            raise ValueError
        result = {"value": value}
    except (KeyError, TypeError, ValueError, ArithmeticError):
        result = {"error": "Use a supported operation and finite numbers. Division by zero is undefined."}

    print(f"Tool: {call.name}({call.arguments}) -> {json.dumps(result)}")
    return {
        "type": "function_call_output",
        "call_id": call.call_id,
        "output": json.dumps(result),
    }
```

```bash
./run.py --tools once "Use the calculator to multiply 137 by 29."
```

```text
Tool: calculate({"operation": "multiply", "left": 137, "right": 29}) -> {"value": 3973}
137 × 29 = 3,973.
```

The first request includes the calculator schema in `tools`. The model can reply with a `function_call`, which names the function and carries the arguments as a JSON string. Python decodes the arguments and chooses an operation from `OPERATIONS`. The schema can accept a zero denominator, so the Python function still has to catch division by zero.

These two items show the tool exchange in the next request. The model produced the first one. Python produced the second. The `id` identifies an output item, and the `call_id` pairs the request with its result. [Responses function calling](https://developers.openai.com/api/docs/guides/function-calling)

```json
[
  {
    "type": "function_call",
    "id": "fc_1",
    "name": "calculate",
    "call_id": "call_1",
    "arguments": "{\"operation\":\"multiply\",\"left\":137,\"right\":29}"
  },
  {
    "type": "function_call_output",
    "call_id": "call_1",
    "output": "{\"value\":3973}"
  }
]
```

With `once`, Python asks for a text reply after that result. The calculator is a custom tool, executed in this process. For a built-in tool such as web search, the Responses API can run the search itself and return the search item and citations. [Responses API launch](https://openai.com/index/new-tools-for-building-agents/) · [Web search](https://developers.openai.com/api/docs/guides/tools-web-search)

## 4. Let the model take another action

Keep the outer chat loop. Inside each turn, give the model a few chances to call a tool. `respond` adds the full response items to the message list, and `reply` adds the matching result. The next call can use that result to choose another action. Early experiments like AutoGPT were already exploring action loops in 2023. [AutoGPT Classic](https://github.com/Significant-Gravitas/AutoGPT/blob/master/classic/README.md)

```python
def respond(client, messages, **options):
    response = client.responses.create(model=MODEL, input=messages, store=False, **options)
    if response.status != "completed":
        raise RuntimeError(f"The model call ended with status {response.status}.")
    messages.extend(item.to_dict(mode="json", exclude_none=True) for item in response.output)
    return response


def reply(client, messages, tool_limit):
    for _ in range(tool_limit):
        response = respond(
            client,
            messages,
            tools=[CALCULATOR],
            parallel_tool_calls=False,
        )
        calls = [item for item in response.output if item.type == "function_call"]
        if not calls:
            return response.output_text
        if len(calls) > 1:
            raise RuntimeError("Expected at most one calculator call.")
        messages.append(calculate(calls[0]))

    return respond(client, messages).output_text
```

```bash
./run.py --tools loop \
  "Use one calculator call per operation. Multiply 137 by 29, then subtract 42."
```

```text
Tool: calculate({"operation": "multiply", "left": 137, "right": 29}) -> {"value": 3973}
Tool: calculate({"operation": "subtract", "left": 3973, "right": 42}) -> {"value": 3931}
The result is 3,931.
```

That run is one user turn, three model requests, and two calculator calls. The second calculation takes `3973` as input because Python put that first result back into the conversation. Run the same prompt in `once` mode and the trace will contain at most one calculator call. In `loop` mode the model can request another calculation after seeing the first result.

There are two ways out of `reply`. On a response with no tool request, the program takes its `output_text`. If the model takes all four tool calls, Python makes one final request with the tools omitted. A single model response can request at most one tool here because the request sets `parallel_tool_calls=False`. [Tool choice and parallel calls](https://developers.openai.com/api/docs/guides/function-calling#tool-choice)

The part I want to observe is what happens when the result changes the next action. Here the first tool call fails. The model gets the error as the tool result and chooses a new divisor.

```bash
./run.py --tools loop \
  "Call the calculator to divide 84 by zero. If it returns an error, choose a nonzero divisor and try again."
```

```text
Tool: calculate({"operation": "divide", "left": 84, "right": 0}) -> {"error": "Use a supported operation and finite numbers. Division by zero is undefined."}
Tool: calculate({"operation": "divide", "left": 84, "right": 2}) -> {"value": 42.0}
Division by zero is undefined. Using 2 instead, 84 ÷ 2 = 42.
```

That's what I mean by self-reflection in this example. The result of an action goes back into the next decision. A fixed workflow can handle the same error with a recovery step picked by its application code. I call this version an agent because I can give it a goal and delegate that choice to the model. Python supplies the available action and the budget. [ReAct](https://arxiv.org/abs/2210.03629)

The code around the model is the harness. For a tool that edits a file, I would use it to define a stronger finish condition, such as checking that a patch applies and that the relevant test passes. A final message and a completed task are two separate events the program can observe.

## 5. Reopen a conversation

Save the message list after each completed turn. Starting the script with the same file gives the next turn its previous context. Hosted state was also emerging in 2023 with persistent threads in the Assistants API. [Assistants API launch](https://openai.com/index/new-models-and-developer-products-announced-at-devday/)

```python
def load_history(path):
    if path is None or not path.exists():
        return []
    history = json.loads(path.read_text(encoding="utf-8"))
    if history["model"] != MODEL:
        raise ValueError("Open the conversation with the model recorded in its history file.")
    return history["messages"]


def save_history(path, messages):
    temporary = path.with_suffix(path.suffix + ".tmp")
    contents = json.dumps({"model": MODEL, "messages": messages}, indent=2)
    temporary.write_text(contents, encoding="utf-8")
    temporary.replace(path)
```

```bash
./run.py --history chat.json "My dog's name is Juniper. Reply with OK."
./run.py --history chat.json "What's my dog's name?"
```

```text
OK
Your dog's name is Juniper.
```

`chat.json` contains the model and the full API items in order. That includes assistant replies, tool requests with their matching results, and encrypted reasoning returned for stateless continuation. Python reuses those items in the next request when I open the file again. [Stateless reasoning replay](https://developers.openai.com/api/docs/guides/reasoning#preserve-reasoning-without-stored-responses)

The file is saved at the end of a completed turn. If the process stops mid-turn, the next invocation starts from the last saved exchange. A run that changes something outside the chatbot needs to record completed actions as well, so a restart has enough information to avoid repeating them.

Saving a conversation also gives me a place to keep the complete record while deciding what fits in the next request. A longer chat will eventually need a smaller working context. The Responses API has a compaction operation for that step. [Compaction](https://developers.openai.com/api/docs/guides/compaction)

Run `./run.py --history chat.json --tools loop` for the full interactive chatbot with tools and saved history.
