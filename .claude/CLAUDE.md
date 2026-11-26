# Blog - Project Context

## Visual Style and Image Generation

Read [STYLE_GUIDE.md](../STYLE_GUIDE.md) in the repository root before designing UI, creating or selecting editorial artwork, or writing image-generation prompts. It defines the shared visual language with Forge, this site's gold palette, illustration treatment, prompt template, asset conventions, and review checks. Keep the existing diagram and artifact workflows below.

## Tech Stack

- **Framework:** Astro 5 (static site, `type: "module"`)
- **Styling:** Tailwind CSS 4
- **Deployment:** Vercel, auto-deploys from `main`
- **Source control:** GitHub, PRs merged to `main`

## Content Collections

Content is defined in `src/content/config.ts` using Astro's Content Layer API with `glob` loader.

### Blog Schema (Zod)

| Field         | Type                    | Required | Default |
|---------------|-------------------------|----------|---------|
| `title`       | `string`                | yes      | -       |
| `description` | `string`                | yes      | -       |
| `date`        | `coerce.date()`         | yes      | -       |
| `updatedDate` | `coerce.date()`         | no       | -       |
| `tags`        | `array(string)`         | no       | `[]`    |
| `draft`       | `boolean`               | no       | `false` |
| `heroImage`   | `string`                | no       | -       |

### Frontmatter Pattern (from existing posts)

```yaml
---
title: "Post Title"
description: "120-160 char description for SEO"
date: 2026-03-01
tags: ["tag-a", "tag-b"]
---
```

- `draft`, `updatedDate`, `heroImage` are omitted when not needed (schema defaults apply).

### File and URL Conventions

- Posts live in: `src/content/blog/<slug>.md`
- Loader: `glob({ pattern: '**/*.md', base: './src/content/blog' })`
- Slug = filename without `.md` extension (used as `post.id`)
- URL: `/blog/<slug>`
- Drafts appear in `astro dev` and Vercel Preview builds. Production builds filter them out (`src/lib/posts.ts`).

## Blog Co-Writing Mode

When working on a `post/*` branch, operate in co-writing mode:

- **Expect rough input.** The primary input method is voice dictation, sometimes mixed with typed text. Transcriptions will have errors, missing punctuation, and run-on thoughts. Interpret the intent and draft something. Don't ask for clarification unless the meaning is genuinely ambiguous.
- **Maintain momentum.** Don't stop to ask permission before each step. Draft content, then ask if changes are needed. Bias toward action.
- **Iterate in place.** Edit the post file directly. Don't show markdown in conversation unless asked. Just update the file and summarize what changed.
- **Be a co-writer, not a transcriber.** Push back on weak ideas. Suggest better framing. Propose section structures. Flag when something reads as generic or AI-sounding.
- **Preserve the human voice.** The goal is writing that sounds like a person working through ideas, not a polished content piece. Don't over-edit. Keep the rough edges that make it feel authentic. When cleaning up voice dictation, preserve the user's phrasing and cadence where possible.
- **Track the post state.** Know which sections are drafted, which are empty, which need revision. Offer a status check when asked "where are we?"

## Co-Writing Agents

Three specialized agents are available in `.claude/agents/` for the co-writing workflow. Use them proactively at the right moments, don't wait for the user to ask.

### `research` -- Topic Research

Use when: starting a new post on an unfamiliar topic, user asks "who else has written about this?", or you need to verify the landscape before writing.

Finds existing articles, primary sources, data, code examples, and gaps in coverage. Saves findings to `src/content/blog/<slug>-research.md` (gitignored). Research should be a natural part of conversation, not a rigid step.

### `fact-check` -- Claims, Code, and Links

Use when: a full draft is complete and before shipping, or when the user asks to verify something specific.

Verifies factual claims against sources, checks that code examples use current APIs with correct imports and field names, and validates that links resolve and point to the right content. Returns a structured report (verified / needs attention / unable to verify).

### `style-check` -- Voice, Authenticity, AI Patterns

Use when: after a major draft or revision pass, or when the user asks "does this sound AI-generated?"

Reads the voice reference post for calibration, then flags AI-sounding patterns (repeated openers, filler transitions, em dashes, hedging), checks voice consistency, evaluates argument strength, and challenges weak sections. Returns findings by severity (must fix / should fix / consider).

### When to run them

- **Research:** At the start of a new post, or anytime context is needed mid-writing.
- **Fact-check:** After the first complete draft, and again before shipping. Run in the background while continuing to write.
- **Style-check:** After major revisions. Run before the user does their final read. Can run in parallel with fact-check.

## Diagrams and Visual Artifacts

draw.io and Excalidraw MCPs are available globally.

- **draw.io MCP** -- use for polished, production-ready diagrams: architecture diagrams, system flows, AWS service diagrams. Supports AWS/GCP/Azure icon sets.
- **Excalidraw MCP** -- use for conceptual, whiteboard-style diagrams: mental models, rough flows, comparison layouts. Hand-drawn aesthetic.
- **When to use which:** If the diagram would appear in a conference talk or technical doc, use draw.io. If it's explaining a concept or showing a rough idea, use Excalidraw.
- **Export format:** Always SVG.
- **Storage:** Save diagram files to `public/blog/<slug>/` (create the directory if it doesn't exist). Reference in markdown as `/blog/<slug>/filename.svg`.
- **Alt text:** Every image must have descriptive alt text. Not "diagram" -- describe what it shows.

## Artifact and Image Handling

- **Generated artifacts** (diagrams, charts): Save to `public/blog/<slug>/` as described above.
- **Manual additions:** If the user says "I just dropped a screenshot in" or "I added an image," check `public/blog/<slug>/` for new files and reference them in the post.
- **Image format preferences:** SVG for diagrams, PNG for screenshots, WebP/JPEG for photos.
- **Markdown image syntax:** `![Descriptive alt text](/blog/<slug>/filename.svg)`
- **Create the asset directory** (`public/blog/<slug>/`) automatically when the first artifact is generated for a post. Don't wait for the user to do it.

## Writing Standards

<!-- See also: /blog/blog-of-blogs ("Writing When Everything Is Generated") -->

### Voice and tone

- First person. "I" not "we."
- Casual, conversational, direct. Write like you're explaining something to a sharp colleague, not presenting to a boardroom.
- Rough over polished. Authenticity is the differentiator. The writing should feel like a person working through an idea, not a finished content piece. Don't sand down every edge.
- Every post must have a point of view. If there's no opinion, there's no post. Writing forces commitment to a position, and that's the point.
- The ideas, opinions, and tone belong to the author. AI is a collaborator in the process, not the voice.

### Anti-patterns

- No filler intros. Start with the point. Open with something concrete, a scene, a frustration, a claim.
- **Never use em dashes or en dashes.** Rewrite the sentence instead. Use commas, colons, or hyphens.
- No AI-sounding patterns: "Let's dive in," "Here's the thing," "It's worth noting," "Essentially," "Fundamentally." Be direct.
- No generic summaries at the end. End with a concrete takeaway, opinion, or forward-looking thought.
- No content that just restates what's already been said elsewhere. If there's nothing original to add, don't write the post.
- No defensive framing. Don't spend space defining what the blog isn't. Say what it is and move on.
- Don't be interchangeable. If you could swap the author name and nobody would notice, rewrite it.

### Structure

- **H2** for major sections, **H3** for subsections. Never H1 (the post title is rendered as H1 by the layout).
- Short paragraphs: 3-5 sentences max.
- Code blocks with language identifiers (```ts, ```bash, etc.).
- Working code examples, not pseudocode.
- Link to official docs rather than restating them.
- When referencing research or others' work, link to the source. Don't just mention it.
- Sections should be tight. If a section is mostly negative framing ("what this won't be"), cut it or fold it into something affirmative.

## SEO

- `title`: 60 characters or fewer
- `description`: 120-160 characters

## Build & Dev Commands

| Command             | What it does           |
|---------------------|------------------------|
| `npm run dev`       | Start dev server       |
| `npm run build`     | Production build       |
| `npm run preview`   | Preview production build |

## Git Conventions

- Blog branches: `post/<slug>`
- Commit prefix: `docs:`
- Example: `docs: scaffold post "my-new-post"`
