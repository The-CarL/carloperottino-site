import { executeLookup, lookupTool } from './releases.mjs';

export const userMessage = (content) => ({ role: 'user', content });

const answerInstructions = 'Answer using the supplied release records. Cite the record ID. ' +
  'Only a confirmed record establishes a date. Say when you cannot confirm it.';

const toolOptions = { tools: [lookupTool], parallel_tool_calls: false };

const decisionFormat = {
  type: 'json_schema',
  name: 'release_decision',
  strict: true,
  schema: {
    type: 'object',
    properties: { source_id: { type: ['string', 'null'] } },
    required: ['source_id'],
    additionalProperties: false,
  },
};

const agentInstructions = 'Find a confirmed release date for exports. Start with the roadmap. ' +
  'Use the lookup again if you still need evidence. Cite a confirmed source you have read ' +
  'by returning its ID as source_id. Return null when you cannot confirm the date.';

export async function answerOnce(respond, input) {
  const output = await respond({ input, instructions: answerInstructions });
  return readText(output);
}

export async function chatTurn(respond, history, content) {
  const input = [...history, userMessage(content)];
  const reply = await answerOnce(respond, input);
  return [...input, { role: 'assistant', content: reply }];
}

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

function readToolCall(output) {
  const calls = output.filter((item) => item.type === 'function_call');
  if (calls.length > 1) throw new Error('This walkthrough handles one lookup per model response.');
  return calls[0];
}

function readText(output) {
  const fragments = output.filter((item) => item.type === 'message').flatMap((item) => item.content);
  const refusal = fragments.find((fragment) => fragment.type === 'refusal');
  if (refusal) throw new Error(`Model refused: ${refusal.refusal}`);

  const text = fragments.filter((fragment) => fragment.type === 'output_text')
    .map((fragment) => fragment.text).join('');
  if (!text) throw new Error('The model response contained no text.');
  return text;
}
