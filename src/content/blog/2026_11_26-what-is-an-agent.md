---
title: "What is an agent?"
description: "Build a small LLM agent one step at a time, then use it to examine the design choices behind modern open-source coding agents."
date: 2026-11-26
tags: ["ai", "agents"]
draft: true
---

I'm a little late to the “What is an agent?” post. I still hear users and customers use the word for everything from a chatbot that suggests what to look up to a system that can work through a task on its own. The question I care about is which decisions I can actually hand over.

I want to start with a model call and build the smallest agent I can explain. I'll give it one job. A customer asks when a feature will ship, and I want a draft reply backed by a source. I wrote about this kind of question in [The End of the Information Exchange Worker](/blog/information-exchange-worker).

## Start with a question and an answer

Many earlier machine learning applications were built around a particular task with a fixed output, like a label or a score. As language models scaled, the same model could take on different tasks described in text. A prompt could include examples or source material, and the model could use them to generate an answer. Question answering was an early use and a straightforward place to start. [GPT-3 paper](https://arxiv.org/abs/2005.14165)

**First build.** Send one request containing a roadmap excerpt and the question “When does the export feature ship?” Show the answer and the date on the excerpt. Keep the question and the example documents fixed through the walkthrough so each version changes one part of the application.

## Give the chat a history

The follow-up is “Is that still current?” Keep an in-memory list with the first user message, including the roadmap excerpt, and the model's answer. Append the follow-up, send the list with the next request, then append the new answer. This gives the model enough context to resolve what “that” refers to. The evidence about the release date still comes from the original excerpt. [Introducing ChatGPT](https://openai.com/index/chatgpt/)

The application holds the message list in this version. An API can also store conversation items or let the application continue from a response ID. In each case, the relevant earlier messages are part of what the model sees on the follow-up. [Conversation state](https://developers.openai.com/api/docs/guides/conversation-state)

This is the first place I have to decide what history to keep and what to include in the next request. In my view, compaction, durable session data, and restarting an interrupted session became more pressing once agents started running longer tasks. I'll come back to those after the loop.

## Let the model request a tool

Give the application a read-only lookup over two local documents, a roadmap entry and a release update. Expose it to the model with a name, a description, and JSON Schema for the arguments. When the model asks to use it, the application validates the arguments, dispatches the request to its registered handler, and feeds the result into the next model call.

**Show the handoff using the Responses API.** Modern inference APIs like this one represent the request to run a tool and the result as separate structured items. [Function calling guide](https://developers.openai.com/api/docs/guides/function-calling)

| Direction | What gets passed |
| --- | --- |
| Application to model | A tool definition for `lookup_release_source` with `feature` and `source` parameters. |
| Model to application | A `function_call` item with the tool name, JSON arguments such as `{"feature":"exports","source":"roadmap"}`, and a `call_id`. |
| Application back to model | A `function_call_output` item with the same `call_id`. Its `output` carries the source ID, date, and text from the lookup. |

If the application replays the conversation itself, keep the tool request with its matching result in the message history.

Some inference APIs also offer built-in tools. With provider-hosted web search, the application enables the tool, the provider runs the search, and the response can include the answer with citations. I control the lookup handler in the example above, which makes it easy to change what comes back and see how the application responds. [Web search guide](https://developers.openai.com/api/docs/guides/tools-web-search)

**Checkpoint.** The chatbot carries history across turns and the application allows one lookup per turn. It sends the result to a final model call with lookup disabled, shows the reply, and waits for the next user message. Give it the stale roadmap and show where it stops.

## Let it pursue a goal within one turn

Here's where I'd put the next shift. Ask the application to find a current source for the release date and draft a reply citing it. After each tool result, the model decides whether it has enough evidence to finish or wants another lookup within the same user turn. The application runs the requested lookup, adds the result to the context, and repeats within a step budget.

This is what I mean by **self-reflection** here. The model checks the evidence it just got against what it needs to draft the answer and decides whether to look again. I want to show it by changing the evidence returned from the same first lookup and watching what the system does with it.

| Evidence in the run | What to show in the trace |
| --- | --- |
| A current entry confirms the date. | The model returns a sourced draft. |
| The entry is stale. | The model asks for the release update. If it confirms a date, the draft cites that update. |
| The available sources leave the date unresolved. | The run hands back what it checked and what still needs a human answer. If it reaches the step limit, the application stops it and reports the open question. |

**Working definition to test.** An LLM agent takes a delegated goal, chooses an action, and uses the result to decide what to do next. The application runs those actions and controls the limits of the loop. [ReAct](https://arxiv.org/abs/2210.03629)

## From the loop to a modern agent

Use the same example to introduce the harness, the code around the model that runs the tools, manages state, and enforces boundaries. For each addition, show the problem that warrants it and which part of the system owns the decision.

| Pressure on the small example | What to explain in the modern system |
| --- | --- |
| A lookup can turn into an action that reaches someone else. | Tool permissions, where actions run, and when a person approves them. |
| A longer task accumulates more material than fits in the model's context. | What to retain in active context and what to compact. [Compaction guide](https://developers.openai.com/api/docs/guides/compaction) |
| The process stops before the run finishes. | Which session state to save, where to checkpoint progress, and how to resume without repeating completed actions. |
| A task grows into several related questions. | When to track a plan in the same session and when to delegate work to a separate session or agent. |
| A tool can fail halfway through the work. | Which failures the model can work around, which the program retries, and when the run hands back control. |
| The draft can sound confident with thin evidence. | How to inspect the run, verify the sources behind the result, and test the cases that matter. |

## My design choices alongside open-source agents

*Author notes to add here. State the defaults you'd choose before comparing implementations. Use one concrete case where you would give the model more latitude and one where you would keep the decision in code or ask the user.*

### Three implementations to read

- **Pi.** Start with the TypeScript agent loop. Follow how extensions can change behavior and how the session can branch from an earlier point. [Agent loop](https://github.com/earendil-works/pi/blob/main/packages/agent/src/agent-loop.ts) · [Coding agent README](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/README.md)
- **Codex CLI.** Trace the decision to run a command. Compare what the sandbox allows the command to access with when the approval policy asks the user to intervene. [Source repository](https://github.com/openai/codex) · [Approvals and security](https://learn.chatgpt.com/docs/agent-approvals-security)
- **OpenHands Software Agent SDK.** Follow where tool execution happens in a local or remote workspace. Read the local conversation implementation for examples of event logging, cancellation, and stuck detection. [SDK architecture](https://docs.openhands.dev/sdk/arch/overview) · [Conversation implementation](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py)

### Questions to ask of each implementation

- Where does the model choose the next action, and where does the harness enforce a decision?
- Which tools are available by default? How does approval or isolation work when an action has consequences?
- What does the agent carry forward across turns or sessions? What can I inspect after a run?

Use the same small coding task for any runtime comparison. For example, ask each agent to fix a broken documentation link and run the repo's link check. Record the version, default settings, and observed steps so the comparison can distinguish what the code supports from what the run actually did.

## Ending to write

Return to the stale roadmap. Which part of that task would I hand over today, and what would I need to see before handing over the next one?

## References for the draft

- Anthropic distinguishes workflows with predefined paths from agents where the model directs the process and tool use. [Building effective AI agents](https://www.anthropic.com/research/building-effective-agents)
- OpenAI frames agents around carrying out work on a user's behalf, including when to stop or return control. [A practical guide to building agents](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf#page=4)
