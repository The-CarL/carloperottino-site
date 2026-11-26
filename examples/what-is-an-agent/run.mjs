import { parseArgs } from 'node:util';
import { createLiveModel, fixtureModel } from './models.mjs';
import { excerptLabel, fixtures, question } from './releases.mjs';
import { answerOnce, chatTurn, chatWithOneLookup, runAgent, userMessage } from './walkthrough.mjs';

const usage = 'node examples/what-is-an-agent/run.mjs <qa|chat|tool|agent> ' +
  '[--scenario current|stale|unresolved] [--steps 4] [--live]';

async function main() {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      scenario: { type: 'string', default: 'stale' },
      steps: { type: 'string', default: '4' },
      live: { type: 'boolean', default: false },
      help: { type: 'boolean', short: 'h' },
    },
  });
  if (values.help) {
    console.log(usage);
    return;
  }

  const [stage] = positionals;
  if (positionals.length !== 1 || !['qa', 'chat', 'tool', 'agent'].includes(stage)) {
    throw new Error(usage);
  }
  if (!Object.hasOwn(fixtures, values.scenario)) throw new Error(`Unknown scenario: ${values.scenario}`);

  const sources = fixtures[values.scenario];
  const respond = values.live
    ? createLiveModel(process.env.OPENAI_API_KEY, process.env.OPENAI_MODEL)
    : fixtureModel;
  const excerpt = `${question}${excerptLabel}${JSON.stringify(sources.roadmap)}`;
  let result;

  if (stage === 'qa') {
    result = await answerOnce(respond, [userMessage(excerpt)]);
  } else if (stage === 'chat' || stage === 'tool') {
    const history = await chatTurn(respond, [], excerpt);
    result = stage === 'chat'
      ? await chatTurn(respond, history, 'Is that still current?')
      : await chatWithOneLookup(respond, history, 'Check whether the roadmap date is still current.', sources);
  } else {
    result = await runAgent(respond, question, sources, Number(values.steps));
  }

  console.log(JSON.stringify(result, null, 2));
}

main().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
