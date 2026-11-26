---
title: "What is an agent?"
description: "A working definition of an LLM agent, using a customer release-date question to explore which decisions can be delegated and where human review fits."
date: 2026-11-26
tags: ["ai", "agents"]
draft: true
---

## The question

When I ask an AI system to handle a task, what decisions am I handing over?

**Working definition.** An LLM agent pursues a delegated goal by choosing what to do next based on what it observes. The surrounding software defines which actions it may take, when it needs approval, and when it has to stop.

## One example to carry through

Use the customer question from [The End of the Information Exchange Worker](/blog/information-exchange-worker). A customer wants to know when a feature will ship. The first roadmap entry is stale.

| Setup | What happens next? |
| --- | --- |
| Chat | I paste the roadmap entry into chat. The model notices the date and suggests checking the release notes. I decide whether to look them up. |
| Workflow | The application always fetches the roadmap and release notes in a predefined sequence, then asks the model to draft a reply. |
| Agent | I ask for a sourced reply. After reading the stale entry, the model chooses to check the release notes. If the sources disagree, it can ask the product owner or bring the conflict back to me. I still approve the customer reply. |

## Questions to answer before drafting

- **Opening.** What real moment made me notice that the next step depended on what the first search turned up?
- **Boundary.** If code retries a failed lookup or follows a predefined fallback, which decisions has the developer already made? Where would I want the model to choose the next action?
- **Scope.** How much agency can a read-only system have? Where would I draw the line between finding the answer, reaching out to a product owner, and replying to the customer?
- **Stopping.** What would count as enough evidence to answer? When should the system return the uncertainty or ask me to take over?
- **Ending.** Pick one decision I would delegate in this example and name the evidence I would need to trust it.

## Sources to check as the argument develops

- Anthropic distinguishes workflows with predefined paths from agents where the model directs the process and tool use. [Building effective AI agents](https://www.anthropic.com/research/building-effective-agents)
- OpenAI frames agents around carrying out work on a user's behalf, including when to stop or return control. [A practical guide to building agents](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf#page=4)
- ReAct is a concrete example of observations from tool calls informing the next action, including in information retrieval. [ReAct](https://arxiv.org/abs/2210.03629)
