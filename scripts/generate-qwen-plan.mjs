#!/usr/bin/env node
/**
 * Generate a 5+ minute (16-chapter, ~800-950 word) Cartoon & Marvel Anime Fight
 * breakdown script, high-detail anime battle scene prompts, and YouTube Viral SEO
 * metadata using Qwen on NVIDIA NIM.
 */
import fs from 'node:fs';
import path from 'node:path';

const NVIDIA_BASE = 'https://integrate.api.nvidia.com/v1';

const BATTLE_ARENAS = [
  'rain-soaked neon Shibuya skyscraper rooftop at midnight with glowing billboards and lightning',
  'stormy Asgardian mountain temple with shattered stone pillars and crackling thunderclouds',
  'burning cybernetic Tokyo intersection with flying sparks, holograms, and cracked asphalt',
  'shattered astral mirror dimension floating with fractured cityscapes and cosmic nebula light',
  'moonlit bamboo forest dojo engulfed in crimson embers and swirling mist',
  'volcanic canyon arena at twilight with glowing magma fissures and shockwave dust',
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
      title: 'The Matchup Nobody Expected',
      narration: `Imagine ${cleanTopic} animated with full-budget Japanese anime choreography, dynamic sakuga lighting, and zero holding back. Fans have debated this clash for years, comparing raw strength, combat speed, and signature abilities. Today we break down every single phase of this battle from the opening stare-down to the final devastating finisher.`,
      environment: BATTLE_ARENAS[0],
      action: 'Two rival anime-styled fighters face off across a rain-drenched neon rooftop as lightning flashes.',
    },
    {
      title: 'The Opening Stance and Aura',
      narration: `As the rain hits the cracked concrete, neither fighter wastes a single breath. In classic anime fashion, the air pressure drops before the first strike even lands. One relies on blinding reflex speed and acrobatic counter-attacks, while the other radiates overwhelming brute force that shakes the skyline beneath their feet.`,
      environment: BATTLE_ARENAS[0],
      action: 'Camera pushes in as glowing cyan and crimson energy auras flare around both combatants.',
    },
    {
      title: 'First Clash: Testing Speed vs Power',
      narration: `The opening exchange erupts in a blur of afterimages. A sudden dash closes the gap in a fraction of a second, forcing an instinctive parry that sends a ring of rainwater exploding outward. Even at ten percent output, the shockwave shatters nearby glass windows and reveals just how dangerous a single clean hit will be.`,
      environment: BATTLE_ARENAS[2],
      action: 'Fighters collide mid-air in a burst of sparks and radial speed lines.',
    },
    {
      title: 'The Tactical Counter-Attack',
      narration: `Instead of trading heavy blows head-on, the faster combatant uses the vertical terrain to their advantage. Wall-jumping off shattered steel beams and weaving through debris, they land a rapid three-hit combo aimed straight at the blind spot. For a split second, it looks like speed alone might decide the entire fight.`,
      environment: BATTLE_ARENAS[2],
      action: 'Hero launches off a crumbling pillar with glowing energy trails, striking from above.',
    },
    {
      title: 'The Villain Adapts Mid-Battle',
      narration: `But top-tier Marvel and cartoon legends never stay on the back foot for long. Shrugging off the combo, the powerhouse reads the rhythm of the movement, catches a mid-air strike, and slams their opponent straight through three floors of reinforced concrete. The battleground instantly shifts from a rooftop duel to an all-out city-block warzone.`,
      environment: BATTLE_ARENAS[5],
      action: 'Massive impact crater erupts with glowing magma cracks and flying stone debris.',
    },
    {
      title: 'Power Scaling: Raw Durability',
      narration: `To understand who actually survives this exchange, we have to look at their peak feats. One fighter has tanked orbital impacts and planetary-level blasts without flinching, while the other relies on danger-sense precognition and split-second regeneration. One mistake in spacing means instant defeat.`,
      environment: BATTLE_ARENAS[1],
      action: 'Two fighters stand silhouetted against storm clouds and jagged lightning bolts.',
    },
    {
      title: 'Phase Two: Signature Abilities Unleashed',
      narration: `Now both combatants stop holding back and unlock their signature forms. Crimson lightning arcs across the sky as a massive energy construct forms overhead. Every frame of animation slows down for a heartbeat before erupting into a blinding beam clash that lights up the entire horizon.`,
      environment: BATTLE_ARENAS[3],
      action: 'Cyan and crimson energy beams collide in the center of a fractured astral dimension.',
    },
    {
      title: 'The Battle Inside the Mirror Dimension',
      narration: `Reality itself begins to fracture under the sheer output of their clash. Gravity tilts sideways, buildings fold like origami, and both fighters are forced to battle across shifting walls and floating rubble. Here, raw muscle is useless without razor-sharp battle IQ and spatial awareness.`,
      environment: BATTLE_ARENAS[3],
      action: 'Fighters sprint across floating shattered platforms surrounded by glowing cosmic shards.',
    },
    {
      title: 'The Psychological Mind Game',
      narration: `What makes the best anime fights unforgettable isn't just explosions—it's the mind games mid-combat. One fighter deliberately leaves an opening, baiting an overcommitted heavy swing. By reading the muscle tension a millisecond early, they turn their opponent's own momentum into a devastating counter-throw.`,
      environment: BATTLE_ARENAS[4],
      action: 'In a moonlit bamboo forest, one fighter sidesteps a blazing slash with razor-thin precision.',
    },
    {
      title: 'Running on Empty: Stamina Check',
      narration: `At this point in the fight, both warriors are bruised, breathing hard, and pushing past their physical limits. Armor plates are cracked, suits are torn, and every dodge costs precious stamina. In an extended anime battle, endurance and willpower often matter more than peak burst damage.`,
      environment: BATTLE_ARENAS[4],
      action: 'Both fighters pant heavily amidst drifting embers and sliced bamboo stalks.',
    },
    {
      title: 'The Turning Point',
      narration: `Just when defeat looks certain, a subtle shift changes everything. Spotting a hairline fracture in the enemy's defense, the underdog channels every ounce of remaining energy into one focused technique. Instead of scattering power everywhere, they compress it into a single blinding point of impact.`,
      environment: BATTLE_ARENAS[1],
      action: 'Hero gathers a swirling golden energy sphere in one hand as storm winds howl.',
    },
    {
      title: 'Final Clash: All-Out Sakuga Sequence',
      narration: `Both fighters charge forward at maximum velocity as the soundtrack drops to silence for half a second. Dust clouds erupt behind their boots, the ground splits apart, and their strongest attacks collide dead-center in a blinding flash of white and gold light that echoes across the entire valley.`,
      environment: BATTLE_ARENAS[5],
      action: 'Blinding central shockwave explosion with flying debris and intense anime speed lines.',
    },
    {
      title: 'Who Actually Wins and Why',
      narration: `When the smoke finally clears, the verdict comes down to three decisive factors: reaction speed, battle intelligence, and win-condition versatility. While raw destructive power makes the fight razor-close early on, superior adaptability and counter-hax secure the narrow victory in a ten-round simulation.`,
      environment: BATTLE_ARENAS[0],
      action: 'Smoke clears on the rooftop as the victorious fighter stands silhouetted against dawn light.',
    },
    {
      title: 'Could a Rematch Go Differently?',
      narration: `Of course, in any crossover between Marvel and iconic cartoon universes, prep time and environment change the odds dramatically. With full knowledge of each other's weaknesses or a different battlefield, this matchup could easily swing the other way in a best-of-three series.`,
      environment: BATTLE_ARENAS[2],
      action: 'Both rivals exchange a silent nod across the quiet glowing skyline.',
    },
    {
      title: 'How This Scales Across the Multiverse',
      narration: `Zooming out even further, this fight reveals why crossover battles between Marvel icons and classic anime-style cartoon legends are so endlessly compelling. Different power systems collide—cosmic energy, symbiote biology, martial arts mastery, and reality-warping tech—forcing every character to evolve mid-fight or get left behind in the dust.`,
      environment: BATTLE_ARENAS[3],
      action: 'Multiverse portals crackle behind both combatants as cosmic energy swirls.',
    },
    {
      title: 'Fan Debate & Next Matchup',
      narration: `Do you agree with this breakdown, or would your favorite character pull off an upset? Drop your next dream Marvel or cartoon anime fight in the comments below, hit subscribe for two brand-new animated battles every single day, and we will see you in the next arena.`,
      environment: BATTLE_ARENAS[1],
      action: 'Hero turns toward the camera with glowing aura fading under a dramatic sunrise.',
    },
  ];

  const hashtags = isShort
    ? ['#Shorts', '#MarvelAnime', '#AnimeFight', '#CartoonBattle', '#AnimeBattle', '#Marvel']
    : ['#MarvelAnime', '#AnimeFight', '#CartoonCrossover', '#PowerScaling', '#AnimeBattle', '#Marvel'];

  return {
    source: 'fallback_anime_battle_5min',
    chapters,
    seo: {
      title: `${cleanTopic.slice(0, 68)} | Epic Anime Fight`,
      description: `${cleanTopic}\n\nFull 5+ minute anime-style battle breakdown with power scaling, choreography, and final verdict!\n\n${hashtags.join(' ')}`,
      tags: ['marvel anime fight', 'cartoon anime battle', 'anime fight animation', 'marvel vs', 'power scaling', 'sakuga', 'epic battle', 'anime crossover', ...(isShort ? ['Shorts'] : [])],
      hashtags,
      categoryId: '24',
    },
  };
}

async function generateWithQwen(apiKey, topic, ratio) {
  const model = await resolveQwenModel(apiKey);
  const isShort = ratio === '9:16';

  const systemPrompt =
    'You are an expert anime fight choreographer, Marvel & cartoon lore analyst, and viral YouTube producer. ' +
    'Return ONLY valid JSON (no markdown, no <think> tags) for a 5.5 to 6.5 minute anime-style battle video. ' +
    'JSON keys required: ' +
    'chapters (array of 15 objects, each with: title, narration [55-70 exciting spoken words per chapter, ~850 words total across all 15 chapters], ' +
    'environment [high-detail realistic anime battle arena with dramatic lighting, weather, and debris], ' +
    'action [two detailed realistic anime-styled Marvel/cartoon combatants in dynamic mid-combat poses, glowing energy auras, and camera angles]), ' +
    'and seo (object with: title <= 70 chars high-CTR viral fight title, description with 2-line hook + battle breakdown summary + 6 viral hashtags, tags array of 18 SEO keywords, hashtags array of 6 hashtags, categoryId "24").';

  const userPrompt =
    `Matchup Topic: "${topic}"\n` +
    `Format: ${ratio} (${isShort ? 'YouTube Shorts' : 'YouTube Long-Form >5 min'})\n` +
    `Write all 15 chapters (~850 words total so the final narrated video is 5.5+ minutes) with cinematic ufotable/MAPPA-style battle choreography, power scaling, and high-CTR YouTube SEO.`;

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
      temperature: 0.75,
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

  if (!Array.isArray(parsed.chapters) || parsed.chapters.length < 10 || !parsed.seo?.title) {
    throw new Error('Incomplete chapters/SEO JSON from Qwen');
  }

  const totalWords = parsed.chapters.reduce((acc, c) => acc + String(c.narration || '').split(/\s+/).length, 0);
  if (totalWords < 700) {
    throw new Error(`Qwen script too short (${totalWords} words < 700 words needed for >5 min)`);
  }

  return {
    source: `nvidia:${model}`,
    chapters: parsed.chapters,
    seo: {
      title: String(parsed.seo.title).slice(0, 95),
      description: String(parsed.seo.description || ''),
      tags: Array.isArray(parsed.seo.tags) ? parsed.seo.tags.slice(0, 22) : ['marvel anime', 'anime fight', 'cartoon battle'],
      hashtags: Array.isArray(parsed.seo.hashtags) ? parsed.seo.hashtags : ['#MarvelAnime', '#AnimeFight'],
      categoryId: String(parsed.seo.categoryId || '24'),
    },
  };
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const epDir = path.resolve(args['episode-dir'] || '.');
  const topic = args.topic || 'Spider-Man vs Venom: Rainy Neon Shibuya Rooftop Anime Battle';
  const ratio = args.ratio || '16:9';
  const apiKey = process.env.QWEN35B_API_KEY || process.env.NVIDIA_API_KEY || '';

  let plan;
  if (apiKey) {
    try {
      plan = await generateWithQwen(apiKey, topic, ratio);
    } catch (err) {
      console.error(`Qwen generation warning (${err.message}); using 5+ min anime battle fallback.`);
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
