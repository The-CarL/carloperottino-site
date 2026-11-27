#!/usr/bin/env python3
import argparse
import json
import math
import operator
import os
from pathlib import Path

from openai import OpenAI, OpenAIError

MODEL = os.getenv("OPENAI_MODEL", "gpt-6-luna")
TOOL_LIMITS = {"off": 0, "once": 1, "loop": 4}
OPERATIONS = {
    "add": operator.add,
    "subtract": operator.sub,
    "multiply": operator.mul,
    "divide": operator.truediv,
}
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


def respond(client, messages, **options):
    response = client.responses.create(model=MODEL, input=messages, store=False, **options)
    if response.status != "completed":
        raise RuntimeError(f"The model call ended with status {response.status}.")
    messages.extend(item.to_dict(mode="json", exclude_none=True) for item in response.output)
    return response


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


def turn(client, messages, question, tool_limit, history_path):
    messages.append({"role": "user", "content": question})
    answer = reply(client, messages, tool_limit)
    if history_path is not None:
        save_history(history_path, messages)
    return answer


def chat(client, messages, tool_limit, history_path):
    while question := input("You: ").strip():
        answer = turn(client, messages, question, tool_limit, history_path)
        print("Assistant:", answer)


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


def main():
    parser = argparse.ArgumentParser(description="Talk to a model from the terminal.")
    parser.add_argument("prompt", nargs="?", help="Ask one question and exit.")
    parser.add_argument("--tools", choices=TOOL_LIMITS, default="off")
    parser.add_argument("--history", type=Path, help="Save and reopen a conversation.")
    args = parser.parse_args()

    client = OpenAI(timeout=30)
    messages = load_history(args.history)
    tool_limit = TOOL_LIMITS[args.tools]
    if args.prompt is None:
        chat(client, messages, tool_limit, args.history)
    else:
        print(turn(client, messages, args.prompt, tool_limit, args.history))


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        raise SystemExit(0) from None
    except (OpenAIError, OSError, RuntimeError, ValueError) as error:
        raise SystemExit(str(error)) from None
