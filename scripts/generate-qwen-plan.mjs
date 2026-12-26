#!/usr/bin/env node
/**
 * Generate a 5+ minute (12-chapter, ~800-950 word) A8 Studio Ghibli script,
 * detailed scene prompts, and YouTube Viral SEO metadata using Qwen on NVIDIA NIM.
 *
 * Outputs:
 *   <episodeDir>/episode_plan.json
 *   <episodeDir>/script.txt
 *   <episodeDir>/seo.json
 */
import fs from 'node:fs';
import path from 'node:path';

const NVIDIA_BASE = 'https://integrate.api.nvidia.com/v1';

const SCENE_ENVIRONMENTS = [
  'sunlit timber study with tall bookshelves and warm morning light',
  'misty green hillside overlooking a quiet coastal town at dawn',
  'cozy lantern-lit library with floating dust motes and wooden ladders',
  'rain-kissed cobblestone street with glowing shop windows at dusk',
  'quiet lakeside dock with reflections of drifting clouds and pine trees',
  'hilltop observatory under a twilight sky with brass telescopes',
];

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
    'qwen/qwen2.5-72b-instruct',
    'qwen/qwen3-235b-a22b',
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
    // Fall through
  }
  return preferred[0];
}

function stripThinkAndFence(raw) {
  return raw
    .replace(/<think>[\s\S]*?<\/think>/gi, '')
    .replace(/^```json\s*/i, '')
    .replace(/^```\s*/i, '')
    .replace(/```\s*$/i, '')
    .trim();
}

function buildFallbackPlan(topic, ratio) {
  const cleanTopic = topic.replace(/\s+/g, ' ').trim();
  const isShort = ratio === '9:16';

  const chapters = [
    {
      title: 'The Hidden Hook',
      narration: `Most people go through their entire day without noticing how ${cleanTopic} quietly shapes their decisions. At first glance, it looks like a small habit or a random coincidence. Yet psychologists and researchers have found that this exact mechanism runs in the background of almost every choice we make, steering our attention, our energy, and our long-term results.`,
      environment: SCENE_ENVIRONMENTS[0],
      action: 'Protagonist pauses at a sunlit wooden desk, noticing a glowing notebook and leaning in with curiosity.',
    },
    {
      title: 'Why Our Instincts Mislead Us',
      narration: `To understand why this happens, imagine your brain as an ancient survival engine trying to navigate a modern world. When you face uncertainty or an open loop, your nervous system treats ambiguity as a threat. Instead of calmly analyzing the problem, it nudges you toward immediate comfort, quick distractions, or familiar routines that feel safe in the short term.`,
      environment: SCENE_ENVIRONMENTS[1],
      action: 'Character walks along a misty hillside path as wind sweeps across tall grass and distant town lights.',
    },
    {
      title: 'The Science Beneath the Surface',
      narration: `Studies in behavioral science show that unresolved tension consumes working memory even when you think you have moved on. Every unfinished thought leaves a subtle mental tab open. Over hours and days, those open tabs pile up, draining focus and making simple tasks feel strangely heavy before you even begin them.`,
      environment: SCENE_ENVIRONMENTS[2],
      action: 'Character climbs a wooden ladder in a warm lantern-lit library, examining stacked journals.',
    },
    {
      title: 'The Real-World Trap',
      narration: `Look at how this plays out in everyday life. You sit down to work on something meaningful, and within minutes your mind drifts toward checking messages, reorganizing your workspace, or chasing low-stakes tasks. You are not actually avoiding effort; your brain is trying to resolve the discomfort of not knowing how the big task will turn out.`,
      environment: SCENE_ENVIRONMENTS[3],
      action: 'Character walks down a rain-kissed cobblestone street past glowing café windows, pausing thoughtfully.',
    },
    {
      title: 'How High Performers Flip the Pattern',
      narration: `People who consistently break through this barrier do not rely on superhuman willpower. Instead, they change the shape of the first step. By shrinking a vague, intimidating goal into a concrete two-minute action, they give the brain a clear path forward. Once the brain sees a defined starting line, resistance drops dramatically.`,
      environment: SCENE_ENVIRONMENTS[4],
      action: 'Character stands on a quiet wooden dock beside a calm lake, sketching a simple plan in a notebook.',
    },
    {
      title: 'The Environment Reset',
      narration: `Your surroundings also act as silent cues. Cluttered spaces, constant notifications, and half-finished projects keep your attention fragmented. When you clear a single surface and place only the tool you need in front of you, you remove dozens of micro-decisions that would otherwise drain your mental battery.`,
      environment: SCENE_ENVIRONMENTS[0],
      action: 'Character tidies the oak desk, leaving a single crisp page and pen in warm afternoon sunlight.',
    },
    {
      title: 'The Momentum Loop',
      narration: `What happens next is fascinating. Completing even one tiny step triggers a measurable shift in motivation. Action creates clarity, and clarity fuels the next action. Instead of waiting to feel inspired before you start, starting is the exact spark that generates inspiration.`,
      environment: SCENE_ENVIRONMENTS[5],
      action: 'Character adjusts a brass telescope at a twilight hilltop observatory as stars emerge.',
    },
    {
      title: 'The Compounding Effect Over Time',
      narration: `When you repeat this simple reset every day, the results compound quietly. Tasks that used to stall for weeks begin moving forward in focused twenty-minute bursts. Your stress drops because your brain trusts that open loops will be captured, scheduled, and closed cleanly.`,
      environment: SCENE_ENVIRONMENTS[1],
      action: 'Character strides confidently up the sunlit ridge with breeze catching their coat and scarf.',
    },
    {
      title: 'Three Practical Rules to Apply Today',
      narration: `First, write down the exact next physical action rather than a vague outcome. Second, set a timer for ten minutes with zero expectation of finishing everything. Third, close the loop at the end of the session by writing tomorrow's starting line before you step away.`,
      environment: SCENE_ENVIRONMENTS[2],
      action: 'Character writes three clear bullet points at the library table under a warm reading lamp.',
    },
    {
      title: 'The Hidden Cost of Waiting',
      narration: `Every day you postpone a meaningful goal, you pay a quiet tax in background stress. It is rarely the work itself that exhausts you; it is the constant mental friction of carrying an undecided intention from morning until night. When you finally convert a lingering wish into a scheduled ten-minute block, that invisible weight lifts almost immediately.`,
      environment: SCENE_ENVIRONMENTS[3],
      action: 'Character pauses under a warm streetlamp as evening mist clears into golden twilight.',
    },
    {
      title: 'Why Tiny Wins Beat Massive Sprints',
      narration: `Most people overestimate what they can force themselves to do in a single dramatic weekend and underestimate what steady twenty-minute sessions build over ninety days. Your brain adapts to whatever feels repeatable. By making progress small, predictable, and calm, you turn consistency from a battle of willpower into an automatic daily rhythm.`,
      environment: SCENE_ENVIRONMENTS[0],
      action: 'Character stacks completed notebooks neatly on the oak desk as warm sunlight fills the study.',
    },
    {
      title: 'Protecting Your Attention',
      narration: `Attention is your rarest resource, and modern environments are engineered to fracture it every few seconds. Treat the first thirty minutes of your work block as sacred ground. Silence non-urgent alerts, close extra tabs, and let your mind settle into one single problem until the natural curiosity kicks in.`,
      environment: SCENE_ENVIRONMENTS[2],
      action: 'Character closes a heavy wooden door quietly and sits at the lantern-lit reading table.',
    },
    {
      title: 'What Changes When You Master This',
      narration: `Once you understand ${cleanTopic}, you stop blaming your character for what was really a design flaw in your workflow. You gain calm focus, cleaner evenings without lingering guilt, and steady progress on the projects that actually matter to you.`,
      environment: SCENE_ENVIRONMENTS[4],
      action: 'Character gazes calmly across the golden-hour lake as gentle ripples reflect the sky.',
    },
    {
      title: 'The Power of Mental Closure',
      narration: `Before you finish any work block, spend sixty seconds writing down where you stopped and what the very next micro-step is. That simple closing ritual signals to your brain that the task is safely stored outside your working memory. Instead of nagging you all evening, your mind can genuinely rest and recover.`,
      environment: SCENE_ENVIRONMENTS[0],
      action: 'Character closes a leather-bound notebook calmly as golden afternoon light dims.',
    },
    {
      title: 'Building a System You Actually Trust',
      narration: `Over weeks, this habit transforms how you feel about big, ambitious goals. You no longer wait for a sudden burst of courage or a perfectly clear calendar. You know how to enter any project calmly, take the first small step, and let momentum carry you forward.`,
      environment: SCENE_ENVIRONMENTS[1],
      action: 'Character walks along the breezy hillside overlook with a steady, relaxed stride.',
    },
    {
      title: 'Your Next Step',
      narration: `Pick one thing you have been putting off this week and shrink its opening step until it feels almost effortless. Start there today, watch how quickly the mental noise fades, and subscribe for more deep-dive animated stories every day.`,
      environment: SCENE_ENVIRONMENTS[5],
      action: 'Character turns toward the viewer with a warm confident smile under the golden twilight sky.',
    },
  ];

  const hashtags = isShort
    ? ['#Shorts', '#Animation', '#StudioGhibliStyle', '#PsychologyFacts', '#SelfImprovement', '#ViralExplainer']
    : ['#Animation', '#StudioGhibliStyle', '#Psychology', '#SelfImprovement', '#DeepDive', '#Storytelling'];

  return {
    source: 'fallback_5min_template',
    chapters,
    seo: {
      title: `${cleanTopic.slice(0, 68)} (Full Animated Deep Dive)`,
      description: `${cleanTopic}\n\nA full animated deep-dive exploring the psychology, real-world examples, and practical steps you can use today.\n\n${hashtags.join(' ')}`,
      tags: ['animated explainer', 'studio ghibli style', 'psychology', 'self improvement', 'deep dive', 'storytelling', 'habits', 'focus', ...(isShort ? ['Shorts'] : [])],
      hashtags,
      categoryId: '27',
    },
  };
}

async function generateWithQwen(apiKey, topic, ratio) {
  const model = await resolveQwenModel(apiKey);
  const isShort = ratio === '9:16';

  const systemPrompt =
    'You are an expert YouTube documentary producer and Studio Ghibli animation director. ' +
    'Return ONLY valid JSON (no markdown, no <think> tags) for a 5.5 to 6.5 minute YouTube video. ' +
    'JSON keys required: ' +
    'chapters (array of 12 objects, each with: title, narration [65-80 spoken words per chapter, ~800-900 words total across all 12 chapters], ' +
    'environment [rich realistic Studio Ghibli painted location with lighting & depth], ' +
    'action [detailed character pose, expression, clothing, and movement in that scene]), ' +
    'and seo (object with: title <= 70 chars high-CTR curiosity gap, description with 2-line hook + chapter summary + 6 hashtags, tags array of 18 SEO keywords, hashtags array of 6 hashtags, categoryId "27" or "24").';

  const userPrompt =
    `Topic: "${topic}"\n` +
    `Format: ${ratio} (${isShort ? 'YouTube Shorts' : 'YouTube Long-Form >5 min'})\n` +
    `Write all 12 chapters with natural, engaging, conversational storytelling (~800-900 words total so the final narrated video is 5.5+ minutes long) and vivid, realistic Studio Ghibli scenes.`;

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
      max_tokens: 4096,
    }),
    signal: AbortSignal.timeout(90000),
  });

  if (!res.ok) {
    const errText = await res.text().catch(() => '');
    throw new Error(`NVIDIA Qwen HTTP ${res.status}: ${errText.slice(0, 200)}`);
  }

  const data = await res.json();
  const raw = stripThinkAndFence(data?.choices?.[0]?.message?.content || '');
  const parsed = JSON.parse(raw);

  if (!Array.isArray(parsed.chapters) || parsed.chapters.length < 8 || !parsed.seo?.title) {
    throw new Error('Incomplete chapters/SEO JSON from Qwen');
  }

  const totalWords = parsed.chapters.reduce((acc, c) => acc + String(c.narration || '').split(/\s+/).length, 0);
  if (totalWords < 650) {
    throw new Error(`Qwen script too short (${totalWords} words < 650 words needed for >5 min)`);
  }

  return {
    source: `nvidia:${model}`,
    chapters: parsed.chapters,
    seo: {
      title: String(parsed.seo.title).slice(0, 95),
      description: String(parsed.seo.description || ''),
      tags: Array.isArray(parsed.seo.tags) ? parsed.seo.tags.slice(0, 22) : ['animation', 'studio ghibli', 'explainer'],
      hashtags: Array.isArray(parsed.seo.hashtags) ? parsed.seo.hashtags : ['#Animation', '#StudioGhibliStyle'],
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
      console.error(`Qwen generation warning (${err.message}); using 5+ min fallback template.`);
      plan = buildFallbackPlan(topic, ratio);
    }
  } else {
    plan = buildFallbackPlan(topic, ratio);
  }

  fs.mkdirSync(epDir, { recursive: true });
  fs.writeFileSync(path.join(epDir, 'episode_plan.json'), JSON.stringify(plan, null, 2) + '\n', 'utf8');
  fs.writeFileSync(
    path.join(epDir, 'script.txt'),
    plan.chapters.map((c) => c.narration.trim()).join('\n\n') + '\n',
    'utf8',
  );
  fs.writeFileSync(path.join(epDir, 'seo.json'), JSON.stringify(plan.seo, null, 2) + '\n', 'utf8');

  const wordCount = plan.chapters.reduce((acc, c) => acc + c.narration.split(/\s+/).length, 0);
  console.log(JSON.stringify({
    source: plan.source,
    title: plan.seo.title,
    chapterCount: plan.chapters.length,
    wordCount,
    estimatedMinutes: Math.round((wordCount / 145) * 10) / 10,
  }, null, 2));
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
