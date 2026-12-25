#!/usr/bin/env node
/**
 * Generate an A8 Studio Ghibli video clip via APIMart's async video API (gemini-omni-1.2-flash).
 * Reads APIMART_API_KEY or API_MART_KEY from environment.
 * Writes <output>.request.json receipt and performs one submission with zero automatic retries.
 */
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const API_BASE = 'https://api.apimart.ai/v1';

function parseArgs(argv) {
  const args = { references: [] };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--reference' && argv[i + 1]) {
      args.references.push(argv[++i]);
    } else if (k.startsWith('--') && argv[i + 1] && !argv[i + 1].startsWith('--')) {
      args[k.slice(2)] = argv[++i];
    } else if (k.startsWith('--')) {
      args[k.slice(2)] = true;
    }
  }
  return args;
}

function encodeDataUri(filePath) {
  const abs = path.resolve(filePath);
  const ext = path.extname(abs).toLowerCase();
  const mime = ext === '.png' ? 'image/png' : ext === '.webp' ? 'image/webp' : 'image/jpeg';
  const b64 = fs.readFileSync(abs).toString('base64');
  return `data:${mime};base64,${b64}`;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const apiKey = process.env.APIMART_API_KEY || process.env.API_MART_KEY;
  if (!apiKey) {
    throw new Error('Missing APIMART_API_KEY or API_MART_KEY in environment');
  }

  const prompt = args.prompt || (args['prompt-file'] ? fs.readFileSync(args['prompt-file'], 'utf8').trim() : '');
  if (!prompt) throw new Error('Provide --prompt or --prompt-file');
  if (!args.output) throw new Error('Provide --output path (.mp4)');

  const output = path.resolve(args.output);
  const receipt = `${output}.request.json`;
  if (fs.existsSync(output) || fs.existsSync(receipt)) {
    throw new Error(`Output or receipt already exists: ${output}`);
  }

  const model = args.model || 'gemini-omni-1.2-flash';
  const aspect = args.aspect || '16:9';
  const resolution = args.resolution || '720p';
  const duration = Number(args.duration || 6);

  fs.mkdirSync(path.dirname(output), { recursive: true });
  const record = {
    provider: 'apimart',
    model,
    aspect,
    resolution,
    duration,
    reference_count: args.references.length,
    requested_at: new Date().toISOString(),
    request_id: crypto.randomUUID(),
    status: 'submitted',
  };
  fs.writeFileSync(receipt, JSON.stringify(record, null, 2) + '\n');

  const payload = {
    model,
    prompt,
    aspect_ratio: aspect,
    resolution,
    duration,
  };
  if (args.references.length > 0) {
    payload.image_urls = args.references.map(encodeDataUri);
  }

  const headers = {
    Authorization: `Bearer ${apiKey}`,
    'Content-Type': 'application/json',
  };

  const sub = await fetch(`${API_BASE}/videos/generations`, {
    method: 'POST',
    headers,
    body: JSON.stringify(payload),
    signal: AbortSignal.timeout(60000),
  });
  if (!sub.ok) {
    const errText = await sub.text().catch(() => '');
    throw new Error(`APIMart video submit HTTP ${sub.status}: ${errText.slice(0, 300)}`);
  }

  const subJson = await sub.json();
  const dataNode = Array.isArray(subJson?.data) ? subJson.data[0] : subJson?.data;
  const taskId = dataNode?.task_id || dataNode?.id;
  if (!taskId) throw new Error('No task_id returned from APIMart');

  record.task_id = String(taskId);
  fs.writeFileSync(receipt, JSON.stringify(record, null, 2) + '\n');

  let outUrl = null;
  for (let poll = 0; poll < 150; poll++) {
    await new Promise((r) => setTimeout(r, 4000));
    const pr = await fetch(`${API_BASE}/tasks/${encodeURIComponent(taskId)}?language=en`, {
      headers: { Authorization: `Bearer ${apiKey}` },
      signal: AbortSignal.timeout(30000),
    });
    if (!pr.ok) continue;
    const pj = await pr.json();
    const task = pj?.data && !Array.isArray(pj.data) ? pj.data : pj;
    if (task?.status === 'completed') {
      const rawUrl =
        task?.result?.videos?.[0]?.url ||
        task?.result?.video?.[0]?.url ||
        task?.result?.video_url ||
        task?.result?.url;
      outUrl = Array.isArray(rawUrl) ? rawUrl[0] : rawUrl;
      if (typeof task?.cost === 'number') record.cost_usd = task.cost;
      if (outUrl) break;
    }
    if (task?.status === 'failed' || task?.status === 'cancelled') {
      record.status = task.status;
      fs.writeFileSync(receipt, JSON.stringify(record, null, 2) + '\n');
      throw new Error(`APIMart video task ${task.status}`);
    }
  }

  if (!outUrl) throw new Error('APIMart video task timed out');

  const dl = await fetch(outUrl, { signal: AbortSignal.timeout(120000) });
  if (!dl.ok) throw new Error(`Video download HTTP ${dl.status}`);
  const buf = Buffer.from(await dl.arrayBuffer());
  fs.writeFileSync(output, buf);

  record.status = 'completed';
  record.completed_at = new Date().toISOString();
  record.bytes = buf.length;
  fs.writeFileSync(receipt, JSON.stringify(record, null, 2) + '\n');

  console.log(JSON.stringify({ output, task_id: record.task_id, cost_usd: record.cost_usd ?? null, bytes: buf.length }, null, 2));
}

main().catch((err) => {
  console.error(err.message);
  process.exit(1);
});
