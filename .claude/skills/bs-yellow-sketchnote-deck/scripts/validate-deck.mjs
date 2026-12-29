#!/usr/bin/env node
/**
 * Generic structural validator for decks built on ppt-base-engine.html.
 *
 * Checks the invariants every deck on this engine must satisfy, regardless
 * of visual style: no leftover placeholders, unique slide ids, notes/slide
 * consistency, and — if the layout library uses a hardcoded "NN / total"
 * page-number convention in its chrome/foot markup — that those numbers
 * are sequential and the denominator matches the actual slide count. It
 * also checks the deck studio: a valid #deck-edits state block (no unbaked
 * text or picture edits when shipped), no runtime-only editing attributes in
 * the markup, unique data-edit-id keys per slide, and layout variants
 * (sections sharing a data-slide-id) with distinct data-variant values.
 * The studio is required: a deck without it fails. Export quality (which
 * text became native PowerPoint text) is reported by export-pptx.mjs, not here.
 *
 * A style-specific PPT skill should copy this file into its own scripts/
 * and extend it with rules specific to that style (e.g. a theme-rhythm
 * check), rather than replacing it outright.
 *
 * Usage: node validate-deck.mjs path/to/index.html [--expected-slides N]
 */
import { readFileSync } from 'node:fs';

const args = process.argv.slice(2);
const target = args[0];
const expectedFlag = args.indexOf('--expected-slides');
const expectedText = expectedFlag >= 0 ? args[expectedFlag + 1] : undefined;
const expectedSlides = expectedText === undefined ? undefined : Number(expectedText);
if (expectedFlag >= 0 && (!/^[1-9]\d*$/.test(expectedText ?? '') || !Number.isSafeInteger(expectedSlides))) {
  console.error('--expected-slides requires the positive whole-number count agreed with the user. There is no default count.');
  process.exit(1);
}
if ((args.length > 1 && (expectedFlag !== 1 || args.length !== 3)) || target?.startsWith('--')) {
  console.error('Usage: node validate-deck.mjs path/to/index.html [--expected-slides N]');
  process.exit(1);
}
if (!target) {
  console.error('Usage: node validate-deck.mjs path/to/index.html [--expected-slides N]');
  process.exit(1);
}

const html = readFileSync(target, 'utf8');
const errors = [];
const warnings = [];

// ---- leftover placeholders ----
if (/\[REQUIRED\]/.test(html)) {
  errors.push('Title (or another) placeholder still contains "[REQUIRED]" — replace it before shipping.');
}
if (html.includes('<!-- SLIDES_HERE -->')) {
  errors.push('The SLIDES_HERE marker is still present — no slide content was inserted.');
}

// ---- slide ids ----
const slideBlocks = [...html.matchAll(/<section\b[^>]*class="[^"]*\bslide\b[^"]*"[^>]*>/g)].map(m => m[0]);
// Layout variants share a data-slide-id (each with its own data-variant) and
// count as one slide; the deck studio shows one of them at a time.
const slideInfo = slideBlocks.map(tag => ({
  id: (tag.match(/data-slide-id="([^"]*)"/) || [])[1] || null,
  variant: (tag.match(/data-variant="([^"]*)"/) || [])[1] || null,
}));
const slideCount = new Set(slideInfo.map((s, i) => s.id || '#' + i)).size;
if (expectedSlides !== undefined && slideCount !== expectedSlides) {
  errors.push(`User requested ${expectedSlides} slides, but the deck contains ${slideCount}.`);
}
if (slideCount === 0) {
  errors.push('No <section class="slide ..."> elements found.');
}

const ids = slideBlocks.map(tag => {
  const m = tag.match(/data-slide-id="([^"]*)"/);
  return m ? m[1] : null;
});
const missingIds = ids.filter(id => !id).length;
if (missingIds > 0) {
  warnings.push(`${missingIds} of ${slideCount} slides have no data-slide-id — they can't be targeted by the notes panel or ESC overview label.`);
}
const seen = new Map();
slideInfo.forEach((s, i) => {
  if (!s.id) return;
  const prev = seen.get(s.id);
  if (!prev) { seen.set(s.id, { first: i, variants: new Set([s.variant]) }); return; }
  if (!s.variant || prev.variants.has(s.variant) || prev.variants.has(null)) {
    errors.push(`Duplicate data-slide-id "${s.id}" (sections ${prev.first + 1} and ${i + 1}). Layout variants of one slide need distinct data-variant values.`);
  }
  prev.variants.add(s.variant);
});

// ---- speaker notes consistency ----
const notesMatch = html.match(/window\.__SLIDE_NOTES__\s*=\s*(\{[\s\S]*?\n\});/);
if (notesMatch) {
  const notesKeys = [...notesMatch[1].matchAll(/^\s*['"]?([a-zA-Z0-9_-]+)['"]?\s*:\s*\{/gm)].map(m => m[1]);
  const idSet = new Set(ids.filter(Boolean).map(id => id.replace(/~\d+$/, '')));
  const orphanNotes = notesKeys.filter(k => !idSet.has(k));
  if (orphanNotes.length) {
    errors.push(`SLIDE_NOTES has entries with no matching slide: ${orphanNotes.join(', ')}`);
  }
  const notesSet = new Set(notesKeys);
  const uncoveredSlides = [...idSet].filter(id => !notesSet.has(id));
  if (uncoveredSlides.length) {
    warnings.push(`${uncoveredSlides.length} slide(s) have no speaker notes entry (fine if notes weren't requested): ${uncoveredSlides.join(', ')}`);
  }
}

// ---- hardcoded "NN / total" page-number convention, if the layout library uses one ----
// Folios live in slide markup; embedded media, scripts and styles are full of digit/slash runs.
const pageNumberMarkup = html.replace(/data:[a-z]+\/[a-zA-Z0-9.+-]+;base64,[a-zA-Z0-9+/=]+/g, '').replace(/<script[\s\S]*?<\/script>/g, '').replace(/<style[\s\S]*?<\/style>/g, '');
const pageNumMatches = [...pageNumberMarkup.matchAll(/(\d{1,3})\s*\/\s*(\d{1,3})/g)]
  .map(m => ({ num: parseInt(m[1], 10), den: parseInt(m[2], 10) }))
  .filter(p => p.den === Math.max(p.den, p.num) && p.den >= slideCount - 1 && p.den <= slideCount + 1);
// only treat this as "the deck's page-number system" if most hits agree on one denominator
if (pageNumMatches.length >= 2) {
  const denominators = {};
  pageNumMatches.forEach(p => { denominators[p.den] = (denominators[p.den] || 0) + 1; });
  const [mainDen] = Object.entries(denominators).sort((a, b) => b[1] - a[1])[0];
  const mainDenNum = parseInt(mainDen, 10);
  if (mainDenNum !== slideCount) {
    warnings.push(`Page-number denominator "${mainDenNum}" doesn't match the actual slide count (${slideCount}) — check for an off-by-one.`);
  }
  const numerators = pageNumMatches.filter(p => p.den === mainDenNum).map(p => p.num).sort((a, b) => a - b);
  const uniqueNums = [...new Set(numerators)];
  const gaps = [];
  for (let n = 1; n <= mainDenNum; n++) if (!uniqueNums.includes(n)) gaps.push(n);
  if (gaps.length && gaps.length < mainDenNum) {
    warnings.push(`Page numbers skip: ${gaps.join(', ')} never appear as a numerator against denominator ${mainDenNum} — likely a numbering bug (this exact class of bug has shipped before: a chrome numerator drifting one behind the footer label).`);
  }
}

// ---- engine sanity ----
if (!html.includes('id="deck"')) errors.push('No #deck element — this file may not be forked from base-engine.html.');
if (!html.includes('@media print')) warnings.push('No @media print block found — PDF export via browser print will not paginate correctly.');

// ---- deck studio: state block, runtime-only attributes, stable keys ----
const editsBlock = html.match(/<script type="application\/json" id="deck-edits">([\s\S]*?)<\/script>/);
if (!editsBlock) {
  errors.push('No <script type="application/json" id="deck-edits"> block — the deck studio is missing. Fork the current ppt-base-engine.html.');
} else {
  let overlay = null;
  try {
    overlay = JSON.parse(editsBlock[1] || '{}');
  } catch {
    errors.push('#deck-edits is not valid JSON.');
  }
  if (overlay && (typeof overlay !== 'object' || Array.isArray(overlay))) {
    errors.push('#deck-edits must hold a JSON object ({} or {"v":1,"text":{},"img":{}}).');
  } else if (overlay) {
    const pending = Object.keys(overlay.text || {}).length + Object.keys(overlay.img || {}).length;
    if (pending) warnings.push(`#deck-edits still carries ${pending} unbaked text or picture edit(s). Open the deck, press E, then Export -> HTML to bake them into the slides before shipping.`);
  }
  if (!html.includes('id="edit-btn"')) warnings.push('No #edit-btn control — users cannot discover edit mode without it (the E key still works).');
  if (!html.includes('id="deck-stage"')) errors.push('No #deck-stage wrapper — this deck uses an engine older than the deck studio. Fork the current ppt-base-engine.html.');
  if (!html.includes('id="studio-panel"') || !html.includes('id="studio-rail"') || !html.includes('id="studio-topbar"')) {
    errors.push('Deck studio markup (#studio-topbar, #studio-rail, #studio-panel) is missing — every deck ships the editing workspace. Fork the current ppt-base-engine.html.');
  }
  if (!/DECK STUDIO —/.test(html)) errors.push('The deck studio script is missing. Fork the current ppt-base-engine.html.');
  const studioConfig = html.match(/<script type="application\/json" id="deck-studio-config">([\s\S]*?)<\/script>/);
  if (studioConfig) {
    try {
      const cfg = JSON.parse(studioConfig[1]);
      if (!cfg || typeof cfg !== 'object' || Array.isArray(cfg)) errors.push('#deck-studio-config must hold a JSON object.');
    } catch {
      errors.push('#deck-studio-config is not valid JSON.');
    }
  }
  if (!/<div id="nav" data-runtime="clear">/.test(html)) warnings.push('#nav is not marked data-runtime="clear" — Export -> HTML would keep generated dots and duplicate them on reload.');
}
const markup = html.replace(/<style[\s\S]*?<\/style>/g, '').replace(/<script[\s\S]*?<\/script>/g, '');
if (/<[a-z][^>]*\s(contenteditable|data-edit-live)[\s=>]/i.test(markup)) {
  errors.push('Authored markup contains contenteditable/data-edit-live. Edit mode adds these at runtime; ship slides without them.');
}
for (const block of markup.split(/<section\b/).slice(1)) {
  const slideId = (block.match(/^[^>]*data-slide-id="([^"]*)"/) || [])[1] || '?';
  const keys = [...block.matchAll(/data-edit-id="([^"]*)"/g)].map(m => m[1]);
  const dupes = [...new Set(keys.filter((k, i) => keys.indexOf(k) !== i))];
  if (dupes.length) warnings.push(`Slide "${slideId}" repeats data-edit-id ${dupes.join(', ')} — edits to one would also match the other.`);
}

// ---- Style and packaging checks ----
if (/[\u{1F300}-\u{1FAFF}\u2700-\u27BF\u2190-\u21FF]/u.test(html)) errors.push('Use inline SVG instead of emoji or dingbat icons.');
if (/<(?:img|script)[^>]+src=["']https?:/i.test(html)) errors.push('Embed artwork and scripts; remote dependencies are not allowed.');
const remoteLinks = [...html.matchAll(/<link[^>]+href=["'](https?:[^"']+)["']/gi)].map(m => m[1]);
if (remoteLinks.some(u => !/^https:\/\/fonts\.(googleapis|gstatic)\.com(\/|$)/.test(u))) errors.push('Do not load remote fonts or styles.');
else if (remoteLinks.length) warnings.push('Google Fonts load from the network; offline the deck falls back to the system fonts in its font stacks, and the PPTX export swaps them for system fonts.');
if (!html.includes('window.__SLIDE_NOTES__')) errors.push('Speaker notes are required.');
if (!/<button\b[^>]*\bid="prev-btn"/.test(html) || !/<button\b[^>]*\bid="next-btn"/.test(html)) errors.push('Retain navigation controls (#prev-btn and #next-btn).');
// ---- Independent artwork requirement ----
// Layout variants of one slide may reuse that slide's artwork; different slides may not.
const artOwners = new Map();
for (const block of html.split(/<section\b/).slice(1)) {
  const owner = (block.match(/^[^>]*data-slide-id="([^"]*)"/) || [])[1] || block.slice(0, 40);
  for (const m of block.matchAll(/<img[^>]+src=["'](data:image\/[^"']+)["']/g)) {
    if (!artOwners.has(m[1])) artOwners.set(m[1], new Set());
    artOwners.get(m[1]).add(owner);
  }
}
if ([...artOwners.values()].some(owners => owners.size > 1)) errors.push('Each artwork must be used on one slide only; the same embedded image appears on different slides.');
// ---- report ----
for (const e of errors) console.error('ERROR ' + e);
for (const w of warnings) console.warn('WARN  ' + w);
console.log(`Deck validation: ${slideCount} slides, ${errors.length} errors, ${warnings.length} warnings.`);
process.exit(errors.length > 0 ? 1 : 0);
