import { excerptLabel, lookupTool } from './releases.mjs';

export function createLiveModel(apiKey, model = 'gpt-4.1-mini') {
  if (!apiKey) throw new Error('Set OPENAI_API_KEY to run with --live.');

  return async (request) => {
    const response = await fetch('https://api.openai.com/v1/responses', {
      method: 'POST',
      headers: { Authorization: `Bearer ${apiKey}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...request, model, store: false }),
      signal: AbortSignal.timeout(30_000),
    });
    if (!response.ok) throw new Error(`Responses API returned HTTP ${response.status}.`);

    const result = await response.json();
    if (result.status !== 'completed') {
      throw new Error(`Model response ${result.status}: ${result.incomplete_details?.reason ?? 'no detail'}`);
    }
    return result.output;
  };
}

// A scripted model for repeatable local runs through the same request and response protocol.
export async function fixtureModel({ input, tools = [], text }) {
  const lookups = input.filter((item) => item.type === 'function_call_output')
    .map((item) => JSON.parse(item.output));
  const confirmed = lookups.find((record) => record.status === 'confirmed');

  if (tools.length && !confirmed && lookups.length < 2) {
    const number = lookups.length + 1;
    const source = number === 1 ? 'roadmap' : 'release_update';
    return [{
      type: 'function_call',
      id: `fc_${number}`,
      call_id: `call_${number}`,
      name: lookupTool.name,
      arguments: JSON.stringify({ feature: 'exports', source }),
    }];
  }

  if (text?.format.name === 'release_decision') {
    return assistantOutput(JSON.stringify({ source_id: confirmed?.id ?? null }));
  }

  const firstMessage = input.find((item) => item.role === 'user');
  const excerpt = firstMessage?.content.split(excerptLabel)[1];
  const record = lookups.at(-1) ?? (excerpt && JSON.parse(excerpt));
  if (record?.status === 'confirmed') {
    return assistantOutput(`The export feature is scheduled to ship on ${record.ship_date}. [${record.id}]`);
  }
  if (record?.status === 'stale') {
    return assistantOutput(`The old roadmap lists ${record.ship_date}. I can't confirm that date. [${record.id}]`);
  }
  return assistantOutput('I could not confirm the ship date from the available sources.');
}

function assistantOutput(text) {
  return [{ type: 'message', role: 'assistant', content: [{ type: 'output_text', text }] }];
}
