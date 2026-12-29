#!/usr/bin/env node
/**
 * Serve one HTML deck on 127.0.0.1 so its deck studio can save every
 * change straight into the file and export PPTX or PDF from its Export
 * menu. Opening the file directly (file://) still works; changes then stay
 * in that browser until Export -> HTML downloads a baked copy.
 *
 * Usage:
 *   node serve-deck.mjs deck.html [--open] [--port 5317] [--deps <dir>] [--chrome <path>]
 *
 *   --open    open the deck studio (http://127.0.0.1:<port>/?edit) in the default browser
 *   --port    first port to try; the next free one is used when it is taken
 *
 * Routes (bound to the loopback interface only):
 *   GET  /                          the deck
 *   GET  /<path>                    read-only files next to the deck (no listings, no dotfiles)
 *   GET  /__deck/ping               {"deck": true, "file": "<name>"}
 *   POST /__deck/save               {"edits": {...}} -> rewrites the #deck-edits block, atomically
 *   POST /__deck/export             {"format": "pptx" | "pdf"} -> runs export-pptx.mjs on the saved file
 *   GET  /__deck/download/<file>    an exported file from <deck folder>/exports/
 *
 * POST requests must come from the deck page itself (same-origin Origin or
 * Referer header, loopback Host); anything else is refused.
 */
import { existsSync, mkdirSync, readFileSync, realpathSync, renameSync, statSync, writeFileSync, createReadStream } from 'node:fs';
import { spawn } from 'node:child_process';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { exportDeck } from './export-pptx.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const EDITS_BLOCK = /<script type="application\/json" id="deck-edits">[\s\S]*?<\/script>/;
const MAX_BODY = 80 * 1024 * 1024;
const MIME = {
  '.html': 'text/html; charset=utf-8', '.htm': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp',
  '.gif': 'image/gif', '.avif': 'image/avif', '.woff': 'font/woff', '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.otf': 'font/otf',
  '.mp4': 'video/mp4', '.webm': 'video/webm', '.mp3': 'audio/mpeg', '.pdf': 'application/pdf',
  '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
};

function parseArgs(argv) {
  const opts = { positional: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--port' || a === '--deps' || a === '--chrome') opts[a.slice(2)] = argv[++i];
    else if (a === '--open') opts.open = true;
    else if (a === '-h' || a === '--help') opts.help = true;
    else opts.positional.push(a);
  }
  return opts;
}

const args = parseArgs(process.argv.slice(2));
if (args.help || args.positional.length !== 1) {
  console.error('Usage: node serve-deck.mjs deck.html [--open] [--port 5317] [--deps <dir>] [--chrome <path>]');
  process.exit(args.help ? 0 : 2);
}
const deckFile = realpathSync(path.resolve(args.positional[0]));
const deckDir = path.dirname(deckFile);
const exportDir = path.join(deckDir, 'exports');
if (!EDITS_BLOCK.test(readFileSync(deckFile, 'utf8'))) {
  console.error(`${deckFile} has no <script type="application/json" id="deck-edits"> block, so edits cannot be saved into it.`);
  console.error('Fork the current deck engine (with the deck studio) first.');
  process.exit(1);
}

let port = Number(args.port || 5317);
let exporting = false;

function send(res, status, body, headers = {}) {
  const data = typeof body === 'string' || Buffer.isBuffer(body) ? body : JSON.stringify(body);
  res.writeHead(status, { 'cache-control': 'no-store', 'content-type': typeof body === 'object' && !Buffer.isBuffer(body) ? 'application/json; charset=utf-8' : 'text/plain; charset=utf-8', ...headers });
  res.end(data);
}

function allowedHosts() {
  return new Set([`127.0.0.1:${port}`, `localhost:${port}`]);
}

// Same-origin, loopback-only guard for state-changing requests.
function trusted(req) {
  if (!allowedHosts().has(req.headers.host || '')) return false;
  const origins = new Set([...allowedHosts()].map(h => `http://${h}`));
  const origin = req.headers.origin;
  if (origin) return origins.has(origin);
  try {
    return origins.has(new URL(req.headers.referer || '').origin);
  } catch {
    return false;
  }
}

function readJson(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on('data', chunk => {
      size += chunk.length;
      if (size > MAX_BODY) {
        reject(new Error('Request body too large'));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => {
      try {
        resolve(JSON.parse(Buffer.concat(chunks).toString('utf8') || '{}'));
      } catch {
        reject(new Error('Malformed JSON'));
      }
    });
    req.on('error', reject);
  });
}

const isPlain = v => v && typeof v === 'object' && !Array.isArray(v);

// Only the state shape the deck studio writes is accepted; anything else is
// refused outright rather than half-written into the deck.
const DATA_IMAGE = /^data:image\/(png|jpe?g|webp|gif|avif|svg\+xml);base64,[A-Za-z0-9+/=]+$/;
const isShort = (v, max = 400) => typeof v === 'string' && v.length <= max;
const isScalar = v => typeof v === 'boolean' || (typeof v === 'number' && Number.isFinite(v)) || isShort(v, 200);
const keysOk = (obj, check) => isPlain(obj) && Object.entries(obj).every(([k, v]) => k.length <= 300 && check(v));

function cleanEdits(input) {
  if (!isPlain(input)) return null;
  const out = { v: 2 };
  const known = new Set(['v', 'text', 'img', 'style', 'notes', 'slides', 'deck']);
  if (Object.keys(input).some(k => !known.has(k))) return null;
  const pinned = (group, toOk) => keysOk(group, e => isPlain(e) && typeof e.from === 'string' && typeof e.to === 'string' && toOk(e.to));
  if (input.text !== undefined && !pinned(input.text, () => true)) return null;
  if (input.img !== undefined && !pinned(input.img, to => DATA_IMAGE.test(to))) return null;
  if (input.style !== undefined && !keysOk(input.style, st => keysOk(st, isScalar))) return null;
  if (input.notes !== undefined && !keysOk(input.notes, n => isPlain(n) && (n.title === undefined || isShort(n.title, 2000)) && (n.talk === undefined || (Array.isArray(n.talk) && n.talk.every(x => isShort(x, 4000)))))) return null;
  if (input.deck !== undefined && !keysOk(input.deck, v => isShort(v, 200))) return null;
  if (input.slides !== undefined) {
    const sl = input.slides;
    if (!isPlain(sl)) return null;
    const ids = v => Array.isArray(v) && v.every(x => isShort(x, 300));
    if (sl.order !== undefined && !ids(sl.order)) return null;
    if (sl.deleted !== undefined && !ids(sl.deleted)) return null;
    if (sl.skip !== undefined && !keysOk(sl.skip, v => typeof v === 'boolean')) return null;
    if (sl.variant !== undefined && !keysOk(sl.variant, v => isShort(v, 100))) return null;
    if (sl.props !== undefined && !keysOk(sl.props, pr => keysOk(pr, isScalar))) return null;
    if (sl.dupes !== undefined && !(Array.isArray(sl.dupes) && sl.dupes.every(d => isPlain(d) && isShort(d.key, 300) && isShort(d.of, 300) && (d.variant === undefined || isShort(d.variant, 100))))) return null;
  }
  for (const k of ['text', 'img', 'style', 'notes', 'slides', 'deck']) if (input[k] !== undefined) out[k] = input[k];
  return out;
}

function scriptJson(value) {
  return JSON.stringify(value).replace(/</g, '\\u003c').replace(/\u2028/g, '\\u2028').replace(/\u2029/g, '\\u2029');
}

function atomicWrite(file, content) {
  const tmp = path.join(path.dirname(file), `.${path.basename(file)}.${process.pid}.${Date.now()}.tmp`);
  writeFileSync(tmp, content);
  renameSync(tmp, file);
}

function saveEdits(edits) {
  const html = readFileSync(deckFile, 'utf8');
  if (!EDITS_BLOCK.test(html)) throw new Error('The deck lost its #deck-edits block.');
  const block = `<script type="application/json" id="deck-edits">${scriptJson(edits)}</script>`;
  atomicWrite(deckFile, html.replace(EDITS_BLOCK, () => block));
}

function serveStatic(req, res, pathname) {
  let rel;
  try {
    rel = decodeURIComponent(pathname).replace(/^\/+/, '');
  } catch {
    return send(res, 400, 'Bad path');
  }
  const target = rel ? path.resolve(deckDir, rel) : deckFile;
  if (!target.startsWith(deckDir + path.sep) && target !== deckFile) return send(res, 403, 'Forbidden');
  if (rel.split(/[\\/]/).some(part => part.startsWith('.'))) return send(res, 403, 'Forbidden');
  if (!existsSync(target) || !statSync(target).isFile()) return send(res, 404, 'Not found');
  const real = realpathSync(target);
  if (!real.startsWith(deckDir + path.sep) && real !== deckFile) return send(res, 403, 'Forbidden');
  res.writeHead(200, { 'content-type': MIME[path.extname(real).toLowerCase()] || 'application/octet-stream', 'cache-control': 'no-store' });
  if (req.method === 'HEAD') return res.end();
  createReadStream(real).pipe(res);
}

async function handle(req, res) {
  const url = new URL(req.url, `http://${req.headers.host || '127.0.0.1'}`);
  const route = url.pathname;

  if (route === '/__deck/ping' && req.method === 'GET') {
    return send(res, 200, { deck: true, file: path.basename(deckFile) });
  }

  if (route === '/__deck/save' && req.method === 'POST') {
    if (!trusted(req)) return send(res, 403, { error: 'Forbidden' });
    let body;
    try {
      body = await readJson(req);
    } catch (error) {
      return send(res, 400, { error: error.message });
    }
    const edits = cleanEdits(body && body.edits);
    if (!edits) return send(res, 400, { error: 'Malformed edits' });
    try {
      saveEdits(edits);
      return send(res, 200, { ok: true, text: Object.keys(edits.text).length, img: Object.keys(edits.img).length });
    } catch (error) {
      return send(res, 500, { error: error.message });
    }
  }

  if (route === '/__deck/export' && req.method === 'POST') {
    if (!trusted(req)) return send(res, 403, { error: 'Forbidden' });
    if (exporting) return send(res, 409, { error: 'An export is already running' });
    let format = 'pptx';
    try {
      const body = await readJson(req);
      if (body && body.format === 'pdf') format = 'pdf';
    } catch {
      /* an empty body means pptx */
    }
    exporting = true;
    try {
      const d = new Date();
      const two = n => String(n).padStart(2, '0');
      const stamp = `${d.getFullYear()}${two(d.getMonth() + 1)}${two(d.getDate())}-${two(d.getHours())}${two(d.getMinutes())}${two(d.getSeconds())}`;
      const file = `${path.basename(deckFile).replace(/\.html?$/i, '')}-${stamp}.${format}`;
      mkdirSync(exportDir, { recursive: true });
      const target = path.join(exportDir, file);
      const summary = format === 'pdf'
        ? await exportDeck({ input: deckFile, output: false, pdf: target, deps: args.deps, chrome: args.chrome, log: () => {} })
        : await exportDeck({ input: deckFile, output: target, deps: args.deps, chrome: args.chrome, log: () => {} });
      console.log(format === 'pdf' ? `Exported ${file}` : `Exported ${file}: ${summary.slides.length} slides, ${summary.textBoxes} text boxes, ${summary.pictures} pictures`);
      return send(res, 200, { ok: true, file, download: `/__deck/download/${encodeURIComponent(file)}`, textBoxes: summary.textBoxes, warnings: summary.warnings });
    } catch (error) {
      console.error(`Export failed: ${error.message}`);
      return send(res, 500, { error: error.message.split('\n')[0] });
    } finally {
      exporting = false;
    }
  }

  if (route.startsWith('/__deck/download/') && (req.method === 'GET' || req.method === 'HEAD')) {
    if (!allowedHosts().has(req.headers.host || '')) return send(res, 403, 'Forbidden');
    const name = decodeURIComponent(route.slice('/__deck/download/'.length));
    if (path.basename(name) !== name || !/\.(pptx|pdf)$/i.test(name)) return send(res, 400, 'Bad file name');
    const file = path.join(exportDir, name);
    if (!existsSync(file)) return send(res, 404, 'Not found');
    res.writeHead(200, {
      'content-type': MIME[path.extname(file).toLowerCase()],
      'content-disposition': `attachment; filename="${name.replace(/"/g, '')}"`,
      'cache-control': 'no-store',
    });
    if (req.method === 'HEAD') return res.end();
    return createReadStream(file).pipe(res);
  }

  if (route.startsWith('/__deck/')) return send(res, 404, 'Not found');
  if (req.method !== 'GET' && req.method !== 'HEAD') return send(res, 405, 'Method not allowed');
  if (!allowedHosts().has(req.headers.host || '')) return send(res, 403, 'Forbidden');
  return serveStatic(req, res, route);
}

const server = http.createServer((req, res) => {
  handle(req, res).catch(error => send(res, 500, { error: error.message }));
});

function openInBrowser(url) {
  const [cmd, cmdArgs] = process.platform === 'darwin' ? ['open', [url]]
    : process.platform === 'win32' ? ['cmd', ['/c', 'start', '""', url]]
    : ['xdg-open', [url]];
  try {
    const child = spawn(cmd, cmdArgs, { stdio: 'ignore', detached: true });
    child.on('error', () => console.log(`Could not open a browser; open ${url} yourself.`));
    child.unref();
  } catch {
    console.log(`Could not open a browser; open ${url} yourself.`);
  }
}

function listen(attempt = 0) {
  server.once('error', error => {
    if (error.code === 'EADDRINUSE' && attempt < 20) {
      port += 1;
      listen(attempt + 1);
    } else {
      console.error(error.message);
      process.exit(1);
    }
  });
  server.listen(port, '127.0.0.1', () => {
    const editUrl = `http://127.0.0.1:${port}/?edit`;
    console.log(`Deck: ${deckFile}`);
    console.log(`Studio: ${editUrl}  (edits save into the file; Export -> PPTX/PDF writes to ${path.relative(process.cwd(), exportDir) || exportDir})`);
    console.log(`Presenting: http://127.0.0.1:${port}/`);
    console.log(`Export script: ${path.join(HERE, 'export-pptx.mjs')}`);
    if (args.open) openInBrowser(editUrl);
  });
}
listen();
