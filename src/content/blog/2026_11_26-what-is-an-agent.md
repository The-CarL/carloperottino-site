---
title: "What is an agent?"
description: "Build a small LLM agent one step at a time, then use it to examine the design choices behind modern open-source coding agents."
date: 2026-11-26
tags: ["ai", "agents"]
draft: true
---

I'm a little late to the “What is an agent?” post. I still hear users and customers use the word for everything from a chatbot that suggests what to look up to a system that can work through a task on its own. The question I care about is which decisions I can actually hand over.

I want to start with a model call and build the smallest agent I can explain. I'll give it one job. A customer asks when a feature will ship, and I want a draft reply backed by a source. I wrote about this kind of question in [The End of the Information Exchange Worker](/blog/information-exchange-worker).

## Build the smallest agent

**Setup for the walkthrough.** Use a small set of local documents with visible dates and source IDs. Start with a roadmap entry and a release update. Prepare three fixture states for the same customer question. One gives a clear date, one has a stale roadmap and a newer update, and one leaves the date unresolved. Each step should show the code that changed and the actions the reader would see on a run.

### 1. Start with one model call

Give the model the question and the roadmap text. Show the draft it returns and what happens when the text is stale. This sets up the handoff from me supplying the sources to the program retrieving them.

### 2. Give it a way to look something up

Add one read-only lookup function over the fixtures. Show its inputs and results, including the source ID and date. Have the application call it in a fixed sequence and pass the retrieved text to the model. Use that workflow as the baseline for the next step.

### 3. Let the last result change the next action

Expose the same lookup as a tool the model can request. When a request comes in, the application validates it, runs the lookup, and adds the result to the conversation before calling the model again. The model can request another lookup or return a result. Show two short traces. With a current roadmap entry, it can draft an answer. With a stale one, the result gives it a reason to look for the release update.

**Working definition to test.** An LLM agent can take a delegated goal, choose an action, and use the result to decide what to do next. The application runs those actions within the limits it sets.

### 4. Decide when the program hands control back

Run the unresolved case. Give the loop a step limit and show what the program returns when the evidence stays inconclusive, a lookup fails, or the limit is reached. A successful run returns a draft for review. An unresolved run returns what it checked and what still needs a human answer.

*Author notes to add here. Which pieces belong in your own minimal definition? Where would you say this first becomes an agent?*

## From the loop to a modern agent

Use the same example to introduce the harness, the code around the model that runs the tools, manages state, and enforces boundaries. For each addition, show the problem that warrants it and which part of the system owns the decision.

| Pressure on the small example | What to explain in the modern system |
| --- | --- |
| A lookup can turn into an action that reaches someone else. | Tool permissions, where actions run, and when a person approves them. |
| A longer task accumulates more source material than fits comfortably in one turn. | What goes into the model's context, what lives outside it, and what a resumed session can recover. |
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
- ReAct is a concrete example of observations from tool calls informing the next action, including in information retrieval. [ReAct](https://arxiv.org/abs/2210.03629)
