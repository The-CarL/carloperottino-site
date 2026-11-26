export const question = 'When does the export feature ship?';
export const excerptLabel = '\n\nRoadmap excerpt:\n';

const staleRoadmap = { id: 'roadmap', status: 'stale', as_of: '2026-11-03', ship_date: '2026-12-01' };
const releaseUpdate = { id: 'release_update', status: 'confirmed', as_of: '2026-11-25', ship_date: '2026-12-08' };

// Fictional release records. Each run varies the evidence while keeping the task fixed.
export const fixtures = {
  current: {
    roadmap: { ...releaseUpdate, id: 'roadmap' },
    release_update: releaseUpdate,
  },
  stale: {
    roadmap: staleRoadmap,
    release_update: releaseUpdate,
  },
  unresolved: {
    roadmap: staleRoadmap,
    release_update: { ...releaseUpdate, status: 'unconfirmed', ship_date: null },
  },
};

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

export function executeLookup(call, sources) {
  let args;
  try {
    args = JSON.parse(call.arguments);
  } catch {
    return toolOutput(call, { error: 'The lookup arguments must be valid JSON.' });
  }

  const { feature, source } = args ?? {};
  if (call.name !== lookupTool.name || feature !== 'exports' ||
      typeof source !== 'string' || !Object.hasOwn(sources, source)) {
    return toolOutput(call, { error: 'Request the exports roadmap or release update.' });
  }

  return toolOutput(call, sources[source]);
}

function toolOutput(call, observation) {
  return {
    type: 'function_call_output',
    call_id: call.call_id,
    output: JSON.stringify(observation),
  };
}
