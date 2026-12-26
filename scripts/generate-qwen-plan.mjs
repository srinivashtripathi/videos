#!/usr/bin/env node
/**
 * Generate an A8 Studio Ghibli script, 4-block scene prompts, and YouTube Viral SEO
 * metadata using Qwen on NVIDIA NIM (QWEN35B_API_KEY / NVIDIA_API_KEY).
 *
 * Outputs:
 *   <episodeDir>/episode_plan.json
 *   <episodeDir>/script.txt
 *   <episodeDir>/seo.json
 */
import fs from 'node:fs';
import path from 'node:path';

const NVIDIA_BASE = 'https://integrate.api.nvidia.com/v1';

const FROZEN_A8_CHARACTER =
  'One original hand-inked stick figure animated within the painted 2D cel scene. ' +
  'The head is a simple pale ivory circle, finely outlined in near-black ink, with two tiny solid black dot eyes, one short expressive black mouth stroke, and plain ivory cheeks (no blush, nose, ears, or face shadows). ' +
  'A slender connected ink-line neck, single-stroke torso, arms branching from the shoulder, legs branching from a visible Y-shaped hip, tiny hands, and narrow shoes, wearing a short sky-blue canvas work vest and small navy scarf so the thin-line torso and Y-shaped hip remain clearly visible.';

const FROZEN_A8_ART =
  'Original full-bleed hand-inked 2D Studio Ghibli adventure animation, warm sunlit gouache scenery with delicate dry-brush grain, ' +
  'soft cobalt sky, warm buttercream walls, leafy greens, vermilion accents, cool blue-violet cast shadows, hard-edged cel shadows on objects, flat unshaded ivory face. ' +
  'Stage action on distinct foreground, midground, and distant planes with gentle breeze and parallax. Edge-to-edge picture, no white margins, borders, panels, captions, or text.';

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    if (argv[i].startsWith('--') && argv[i + 1] && !argv[i + 1].startsWith('--')) {
      args[argv[i].slice(2)] = argv[++i];
    } else if (argv[i].startsWith('--')) {
      args[argv[i].slice(2)] = true;
    }
  }
  return args;
}

async function resolveQwenModel(apiKey) {
  if (process.env.QWEN_MODEL) return process.env.QWEN_MODEL;
  const preferred = [
    'qwen/qwen3.5-35b-a3b',
    'qwen/qwen3-235b-a22b',
    'qwen/qwen2.5-72b-instruct',
    'qwen/qwen2.5-coder-32b-instruct',
  ];
  try {
    const res = await fetch(`${NVIDIA_BASE}/models`, {
      headers: { Authorization: `Bearer ${apiKey}` },
      signal: AbortSignal.timeout(15000),
    });
    if (res.ok) {
      const data = await res.json();
      const ids = (data.data || []).map((m) => m.id);
      for (const p of preferred) {
        if (ids.includes(p)) return p;
      }
      const anyQwen = ids.find((id) => id.toLowerCase().includes('qwen'));
      if (anyQwen) return anyQwen;
    }
  } catch {
    // Fall through to default
  }
  return preferred[0];
}

function buildFallbackPlan(topic, ratio) {
  const cleanTopic = topic.replace(/\s+/g, ' ').trim();
  const isShort = ratio === '9:16';
  const scriptLines = [
    `Most people overlook this truth about ${cleanTopic}.`,
    'Your mind reacts to hidden triggers before you even notice.',
    'Once you spot the pattern, you can flip the outcome in seconds.',
  ];
  const clips = [
    `${FROZEN_A8_CHARACTER} ${FROZEN_A8_ART} POSITION & CONTACT: Medium-wide sunlit timber study with open window and honey-oak desk. SCENE AND ACTION: 0-2s, breeze lifts the curtain as the stick figure stares at a glowing visual clue on the desk. 2-4s, shoulders tense, then the character leans in curiously. 4-6s, reaches out cleanly toward the clue.`,
    `${FROZEN_A8_CHARACTER} ${FROZEN_A8_ART} POSITION & CONTACT: Side medium shot beside the desk with clear open floor path. SCENE AND ACTION: 0-3s, the stick figure walks around the desk corner and lifts a small mechanical prop representing the hidden mechanism. 3-6s, gears or papers shift smoothly into place as sunlight sweeps across the floor.`,
    `${FROZEN_A8_CHARACTER} ${FROZEN_A8_ART} POSITION & CONTACT: Three-quarter medium view at the sunlit desk. SCENE AND ACTION: 0-3s, the stick figure sets everything neatly in order with clear hand contact. 3-6s, steps back calmly and turns toward camera with a tiny satisfied smile as leaves drift outside.`,
  ];
  const hashtags = isShort
    ? ['#Shorts', '#StickmanAnimation', '#StudioGhibliStyle', '#PsychologyFacts', '#ViralExplainer']
    : ['#StickmanAnimation', '#StudioGhibliStyle', '#ExplainerVideo', '#Mindset', '#ViralFacts'];

  return {
    source: 'fallback_template',
    scriptLines,
    clips,
    seo: {
      title: `${cleanTopic.slice(0, 68)} | Animated Story`,
      description: `${cleanTopic}\n\nAnimated in hand-painted Studio Ghibli stickman style.\n\n${hashtags.join(' ')}`,
      tags: ['stickman animation', 'studio ghibli style', 'animated explainer', 'psychology', 'viral facts', ...(isShort ? ['Shorts'] : [])],
      hashtags,
      categoryId: '27',
    },
  };
}

async function generateWithQwen(apiKey, topic, ratio) {
  const model = await resolveQwenModel(apiKey);
  const isShort = ratio === '9:16';

  const systemPrompt =
    'You are an expert viral YouTube producer and Studio Ghibli (A8) stickman animation director. ' +
    'Return ONLY valid JSON (no markdown fences) with keys: scriptLines (array of 3-4 punchy spoken sentences totaling ~45-55 words for an 18-22s voiceover), ' +
    'clips (array of 3 detailed scene descriptions, each 6 seconds, describing POSITION & CONTACT and timed 0-2s/2-4s/4-6s SCENE AND ACTION for our single hand-inked stick figure), ' +
    'and seo (object with: title <= 70 chars high-CTR curiosity gap without clickbait lies, description with strong 2-line hook + summary + 6 hashtags, tags array of 15 SEO keywords, hashtags array of 6 hashtags, categoryId "27" or "24").';

  const userPrompt =
    `Topic: "${topic}"\n` +
    `Format: ${ratio} (${isShort ? 'YouTube Shorts' : 'YouTube 16:9'})` +
    `\nDesign 3 cohesive, visually rich Studio Ghibli scenes where the stick figure physically acts out the concept with clear props, open floor paths, and sunlight/breeze follow-through.`;

  const res = await fetch(`${NVIDIA_BASE}/chat/completions`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${apiKey}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      model,
      messages: [
        { role: 'system', content: systemPrompt },
        { role: 'user', content: userPrompt },
      ],
      temperature: 0.7,
      max_tokens: 1800,
    }),
    signal: AbortSignal.timeout(60000),
  });

  if (!res.ok) {
    const errText = await res.text().catch(() => '');
    throw new Error(`NVIDIA Qwen HTTP ${res.status}: ${errText.slice(0, 200)}`);
  }

  const data = await res.json();
  let raw = data?.choices?.[0]?.message?.content || '';
  raw = raw.replace(/^```json\s*/i, '').replace(/^```\s*/i, '').replace(/```\s*$/i, '').trim();
  const parsed = JSON.parse(raw);

  if (!Array.isArray(parsed.scriptLines) || !Array.isArray(parsed.clips) || !parsed.seo?.title) {
    throw new Error('Incomplete JSON structure from Qwen');
  }

  // Wrap each clip with the frozen A8 CHARACTER and ART DIRECTION anchors
  const fullClips = parsed.clips.slice(0, 3).map((sceneBody) => `${FROZEN_A8_CHARACTER} ${FROZEN_A8_ART} ${sceneBody}`);
  while (fullClips.length < 3) {
    fullClips.push(buildFallbackPlan(topic, ratio).clips[fullClips.length]);
  }

  return {
    source: `nvidia:${model}`,
    scriptLines: parsed.scriptLines,
    clips: fullClips,
    seo: {
      title: String(parsed.seo.title).slice(0, 95),
      description: String(parsed.seo.description || ''),
      tags: Array.isArray(parsed.seo.tags) ? parsed.seo.tags.slice(0, 20) : ['stickman', 'animation', 'studio ghibli'],
      hashtags: Array.isArray(parsed.seo.hashtags) ? parsed.seo.hashtags : ['#StickmanAnimation', '#StudioGhibliStyle'],
      categoryId: String(parsed.seo.categoryId || '27'),
    },
  };
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const epDir = path.resolve(args['episode-dir'] || '.');
  const topic = args.topic || 'Why Your Brain Procrastinates Even When You Care';
  const ratio = args.ratio || '16:9';
  const apiKey = process.env.QWEN35B_API_KEY || process.env.NVIDIA_API_KEY || '';

  let plan;
  if (apiKey) {
    try {
      plan = await generateWithQwen(apiKey, topic, ratio);
    } catch (err) {
      console.error(`Qwen generation warning (${err.message}); using fallback template.`);
      plan = buildFallbackPlan(topic, ratio);
    }
  } else {
    plan = buildFallbackPlan(topic, ratio);
  }

  fs.mkdirSync(epDir, { recursive: true });
  fs.writeFileSync(path.join(epDir, 'episode_plan.json'), JSON.stringify(plan, null, 2) + '\n', 'utf8');
  fs.writeFileSync(path.join(epDir, 'script.txt'), plan.scriptLines.join('\n') + '\n', 'utf8');
  fs.writeFileSync(path.join(epDir, 'seo.json'), JSON.stringify(plan.seo, null, 2) + '\n', 'utf8');

  console.log(JSON.stringify({
    source: plan.source,
    title: plan.seo.title,
    clipCount: plan.clips.length,
    scriptFile: path.join(epDir, 'script.txt'),
    seoFile: path.join(epDir, 'seo.json'),
  }, null, 2));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
