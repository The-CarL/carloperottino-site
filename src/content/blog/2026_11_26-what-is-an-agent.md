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

Start with one model call. The runner puts the question and a fictional roadmap excerpt into the user message. This is the same question I'll keep asking as the application changes. [GPT-3 paper](https://arxiv.org/abs/2005.14165)

```js
export async function answerOnce(respond, input) {
  const output = await respond({ input, instructions: answerInstructions });
  return readText(output);
}
```

```bash
node examples/what-is-an-agent/run.mjs qa
```

Run the examples with Node.js 20 or newer. The default is a scripted fixture model, so the same records produce the same trace. To use a live model, set `OPENAI_API_KEY` and add `--live`. Set `OPENAI_MODEL` to select a model. [Source files](https://github.com/The-CarL/carloperottino-site/tree/post/what-is-an-agent/examples/what-is-an-agent)

## 2. Keep the conversation

A follow-up like “Is that still current?” needs the earlier question and answer. Keep both messages in the transcript and pass them into the next call. In this version the transcript lives in memory. [Conversation state](https://developers.openai.com/api/docs/guides/conversation-state)

```js
export async function chatTurn(respond, history, content) {
  const input = [...history, userMessage(content)];
  const reply = await answerOnce(respond, input);
  return [...input, { role: 'assistant', content: reply }];
}
```

```bash
node examples/what-is-an-agent/run.mjs chat
```

## 3. Give it one lookup per turn

Give the model a read-only lookup with a JSON Schema for its arguments. The application validates the request, looks up a local record, and returns a `function_call_output` with the original `call_id`. [Function calling](https://developers.openai.com/api/docs/guides/function-calling)

```js
export const lookupTool = {
  type: 'function',
  name: 'lookup_release_source',
  description: 'Read a release record for the export feature.',
  strict: true,
  parameters: {
    type: 'object',
    properties: {
      feature: { type: 'string', enum: ['exports'] },
      source: { type: 'string', enum: ['roadmap', 'release_update'] },
    },
    required: ['feature', 'source'],
    additionalProperties: false,
  },
};
```

This version forces one lookup, then sends the result into a final model call. `answerOnce` leaves tools out of that request.

```js
export async function chatWithOneLookup(respond, history, content, sources) {
  const input = [...history, userMessage(content)];
  const output = await respond({
    input,
    instructions: answerInstructions,
    ...toolOptions,
    tool_choice: { type: 'function', name: lookupTool.name },
  });
  const call = readToolCall(output);
  if (!call) throw new Error('The model did not return the requested lookup.');

  const result = executeLookup(call, sources);
  const transcript = [...input, ...output, result];
  const reply = await answerOnce(respond, transcript);
  return [...transcript, { role: 'assistant', content: reply }];
}
```

```bash
node examples/what-is-an-agent/run.mjs tool --scenario stale
```

Try the stale roadmap here. The tool returns the old record and the turn ends with an unconfirmed date. Some APIs also offer tools that run on the provider's side, such as web search. [Web search](https://developers.openai.com/api/docs/guides/tools-web-search)

## 4. Keep working toward a goal

Give the model a goal for the turn. Find a confirmed release date and identify the source. The application replays each tool request and result, gives the model a chance to choose the next action, and caps the number of model calls.

```js
export async function runAgent(respond, content, sources, maxSteps = 4) {
  if (!Number.isSafeInteger(maxSteps) || maxSteps < 1) {
    throw new Error('The step limit must be a positive integer.');
  }

  const input = [userMessage(content)];
  const checked = [];

  for (let step = 0; step < maxSteps; step += 1) {
    const output = await respond({
      input,
      instructions: agentInstructions,
      ...toolOptions,
      tool_choice: 'auto',
      text: { format: decisionFormat },
    });
    const call = readToolCall(output);
    if (!call) return finish(readText(output), checked);

    const result = executeLookup(call, sources);
    checked.push(JSON.parse(result.output));
    input.push(...output, result);
  }

  return { status: 'needs_review', reason: 'step_limit', checked };
}
```

The model returns a source ID or `null`. The application checks that the model actually retrieved a confirmed record before using its date in the reply. Without confirmed evidence, the result goes back for review.

```js
function finish(decision, checked) {
  const { source_id: sourceId } = JSON.parse(decision);
  const source = checked.find((record) => (
    record.id === sourceId && record.status === 'confirmed'
  ));
  if (!source) {
    const reason = sourceId ? 'unverified_source' : 'no_confirmed_date';
    return { status: 'needs_review', reason, checked };
  }

  return {
    status: 'draft',
    reply: `The export feature is scheduled to ship on ${source.ship_date}. [${source.id}]`,
    checked,
  };
}
```

```bash
node examples/what-is-an-agent/run.mjs agent --scenario current
node examples/what-is-an-agent/run.mjs agent --scenario stale
node examples/what-is-an-agent/run.mjs agent --scenario unresolved
node examples/what-is-an-agent/run.mjs agent --scenario stale --steps 1
```

| Fixture | Records checked, in order | Result |
| --- | --- | --- |
| Current | Roadmap | Draft cites the roadmap. |
| Stale | Roadmap, release update | Draft cites the release update. |
| Unresolved | Roadmap, release update | Handoff with `no_confirmed_date`. |
| Stale with one step | Roadmap | Handoff with `step_limit`. |

I use **self-reflection** to mean checking the result against the goal and adjusting the next action. In the stale case, that means deciding to look at another source within the same user turn. [ReAct](https://arxiv.org/abs/2210.03629)

## Compare the primitive with open-source agents

*Author notes to add here. Use the finished loop as the baseline for your design choices. Compare what each system lets the model decide, what the runtime enforces, and what happens when a run stops or resumes.*

- **Pi.** Start with the TypeScript loop, then follow how extensions and branching sessions change the design. [Agent loop](https://github.com/earendil-works/pi/blob/main/packages/agent/src/agent-loop.ts) · [Coding agent README](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/README.md)
- **Codex CLI.** Trace where the sandbox and the approval policy constrain what a model-requested command can do. [Source repository](https://github.com/openai/codex) · [Approvals and security](https://learn.chatgpt.com/docs/agent-approvals-security)
- **OpenHands Software Agent SDK.** Trace where tools execute and what the runtime records for cancellation, recovery, and context management. [SDK architecture](https://docs.openhands.dev/sdk/arch/overview) · [Conversation implementation](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py)

The in-memory transcript is also the starting point for the design questions that matter more to me as runs get longer. What stays in the model's context, what gets compacted, and what state needs to persist so an interrupted session can resume? [Compaction guide](https://developers.openai.com/api/docs/guides/compaction)
