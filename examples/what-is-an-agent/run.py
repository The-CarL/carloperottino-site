import argparse
from pathlib import Path

from openai import OpenAI, OpenAIError

from walkthrough import chat, inference, new_run, one_lookup, resume_run, run_agent, workflow


def main():
    parser = argparse.ArgumentParser(description="Build a Python agent in six steps.")
    parser.add_argument("step", choices=["inference", "chat", "workflow", "tool", "agent", "resume"])
    parser.add_argument("--state", type=Path, default=Path("compatibility-run.json"))
    parser.add_argument("--pause", action="store_true", help="Save and stop after one model step.")
    parser.add_argument("--task", help="A task about free-threading in Python 3.13 and 3.14.")
    parser.add_argument("--output", type=Path, help="Write the checked note to a new Markdown file.")
    args = parser.parse_args()
    if (args.task is not None or args.output is not None) and args.step not in {"agent", "resume"}:
        parser.error("--task and --output are available for agent and resume.")
    if args.task is not None and not args.task.strip():
        parser.error("--task must include a question or request.")
    if args.output is not None:
        if args.step == "resume" and args.output.resolve() == args.state.resolve():
            parser.error("Use different paths for the checkpoint and the note.")
        if args.output.exists():
            parser.error(f"Output file already exists: {args.output}")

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
            resume_run(client, args.state, args.pause, args.task)
            if args.step == "resume"
            else run_agent(client, new_run(args.task))
        )
        if state["draft"] is not None:
            print(state["draft"])
            if args.output is not None:
                with args.output.open("x", encoding="utf-8") as note:
                    note.write(state["draft"].rstrip() + "\n")
                print("Wrote:", args.output)
        elif state["steps_left"]:
            print(f"Paused. Checkpoint saved to {args.state}.")
        elif args.output is not None:
            raise RuntimeError("The step limit was reached before a note passed the citation check.")
        else:
            print("Stopped at the step limit.")


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        raise SystemExit(0) from None
    except (OpenAIError, OSError, RuntimeError, ValueError) as error:
        raise SystemExit(str(error)) from None
