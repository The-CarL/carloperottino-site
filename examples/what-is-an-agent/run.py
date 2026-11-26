import argparse
from pathlib import Path

from openai import OpenAI, OpenAIError

from walkthrough import chat, inference, new_run, one_lookup, resume_run, run_agent, workflow


def main():
    parser = argparse.ArgumentParser(description="Build a Python agent in six steps.")
    parser.add_argument("step", choices=["inference", "chat", "workflow", "tool", "agent", "resume"])
    parser.add_argument("--state", type=Path, default=Path("compatibility-run.json"))
    parser.add_argument("--pause", action="store_true", help="Save and stop after one model step.")
    args = parser.parse_args()

    client = OpenAI(timeout=30)
    if args.step == "inference":
        print(inference(client))
    elif args.step == "chat":
        chat(client)
    elif args.step in {"workflow", "tool"}:
        draft, missing = (workflow if args.step == "workflow" else one_lookup)(client)
        print(draft)
        if missing:
            print("Missing sources:", ", ".join(missing))
    else:
        state = (
            resume_run(client, args.state, args.pause)
            if args.step == "resume"
            else run_agent(client, new_run())
        )
        if state["draft"] is not None:
            print(state["draft"])
        elif state["steps_left"]:
            print(f"Paused. Checkpoint saved to {args.state}.")
        else:
            print("Stopped at the step limit.")


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        raise SystemExit(0) from None
    except (OpenAIError, OSError, RuntimeError, ValueError) as error:
        raise SystemExit(str(error)) from None
