---
title: "What is an agent?"
description: "Build a terminal chatbot in Python, then add a calculator, a loop for multi-step tool use, and a conversation you can save and reopen."
date: 2026-11-26
tags: ["ai", "agents"]
draft: true
---

Start with a terminal chatbot. Ask it a question, follow up, and keep talking. Then give it one tool and see what changes inside a turn.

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

The second request contains the first question, its answer, and the follow-up. That gives the model the reference for “an everyday analogy.”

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

The script prints the tool request and its result. With `once`, it gives the model one chance to call the tool, then asks for the text reply if it made a call.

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

Both calculations can happen inside one turn. The script allows up to four tool calls for that turn. It then asks for a reply with the results it has.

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

Run `./run.py --history chat.json --tools loop` for the full interactive chatbot with tools and saved history.
