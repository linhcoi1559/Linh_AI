#!/usr/bin/env node
/**
 * Export an HTML deck built on the paging engine to an editable PowerPoint
 * file (.pptx), and optionally to a PDF through the deck's print stylesheet.
 *
 * Independent implementation. Every slide is rebuilt from three layers:
 *
 *   1. Background plate: one image of the slide captured with the exported
 *      text made transparent and the lifted pictures hidden. Gradients,
 *      shapes, textures, blurs and anything the probe below cannot prove safe
 *      to lift stay here, so the slide never loses its look.
 *   2. Pictures: an <img>, <svg>, <canvas> or url() background together with
 *      its text-free clip/border wrapper, captured alone on a transparent
 *      background and placed as a separate, movable picture. A picture is only
 *      lifted when a paint-order probe (elementsFromPoint plus a check of what
 *      each covering element actually paints) shows nothing non-text is drawn
 *      above it, so moving it above the plate never changes what you see.
 *   3. Text: the same leaf text blocks the in-browser deck studio treats as
 *      editable, rebuilt as native text boxes with the rendered runs, font,
 *      size, weight, color, opacity, letter spacing, line height, alignment,
 *      rotation and line breaks. Text that cannot be native (gradient-clipped,
 *      stroked, vertical, filtered, skewed or covered by other paint) stays in
 *      the plate and is listed in the report.
 *
 * Speaker notes from window.__SLIDE_NOTES__ become PowerPoint notes.
 *
 * Web fonts embedded in the HTML are not available where the PPTX is opened,
 * so by default each one is swapped for a close font that ships with
 * both Windows and macOS (Inter -> Arial, Anton -> Impact, Cormorant ->
 * Times New Roman, script faces -> Brush Script MT...). When the stand-in renders
 * wider, the text is sized down (to 80% at most) so lines keep their length.
 * The report lists every swap; --fonts keep writes the original names instead.
 *
 * Usage:
 *   node export-pptx.mjs deck.html [out.pptx] [options]
 *
 * Options:
 *   --pdf <file>                 also write a PDF through the print stylesheet
 *   --report <file>              write a JSON report (counts and warnings)
 *   --width <px>                 render width, default 1920 (height = width * 9 / 16)
 *   --scale <n>                  device pixel ratio for captures, default 2
 *   --pictures auto|all|none     lift pictures out of the plate, default auto
 *                                (auto keeps near-full-bleed art in the plate)
 *   --line-breaks auto|keep|reflow
 *                                keep the browser's line breaks, default auto:
 *                                display text keeps them, body copy reflows
 *   --fonts substitute|keep      swap web fonts for close system fonts (default)
 *                                or keep their names for machines that have them
 *   --deps <dir>                 folder whose node_modules holds the dependencies
 *   --chrome <path>              Chrome, Chromium or Edge executable
 *
 * Dependencies, installed once outside the skill folder:
 *   npm install --prefix ~/.cache/skillry-deck-export pptxgenjs@4 playwright-core@1
 * The script also resolves them from DECK_EXPORT_DEPS, the working directory
 * and its own folder. playwright-core drives the Chrome already on the machine.
 */
import { existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DEFAULT_DEPS = path.join(os.homedir(), '.cache', 'skillry-deck-export');
const SLIDE_W_IN = 13.333;
const SLIDE_H_IN = 7.5;
const INSTALL_HINT = `npm install --prefix ${DEFAULT_DEPS} pptxgenjs@4 playwright-core@1`;

const EXPORT_CSS = `
#nav,#controls,#page-counter,.arrow-btn,#overview,#notes-panel,#deck-edit-bar,#deck-export-dialog,#studio-topbar,#studio-rail,#studio-panel,#deck-transition-layer{display:none!important}
[data-export="hide"],[data-export="hide"] *{visibility:hidden!important}
#deck{transition:none!important}
*,*::before,*::after{caret-color:transparent!important}
html.x-hit *{pointer-events:auto!important}
html.x-plate [data-x-t],html.x-plate [data-x-t] *{color:transparent!important;-webkit-text-fill-color:transparent!important;text-shadow:none!important;text-decoration-color:transparent!important}
html.x-plate [data-x-u],html.x-plate [data-x-u] *{visibility:hidden!important}
html.x-iso,html.x-iso body{background:transparent!important}
html.x-iso body *{visibility:hidden!important}
html.x-iso [data-x-iso],html.x-iso [data-x-iso] *{visibility:visible!important}
`;

/* ------------------------------------------------------------------ */
/* Page-side runtime. Serialized with toString(), so it must stay      */
/* self-contained: no references to anything outside this function.   */
/* ------------------------------------------------------------------ */
function pageRuntime() {
  const INLINE = new Set(['A', 'ABBR', 'B', 'BDI', 'BDO', 'BR', 'CITE', 'CODE', 'DFN', 'EM', 'I', 'KBD', 'MARK', 'Q', 'S', 'SAMP', 'SMALL', 'SPAN', 'STRONG', 'SUB', 'SUP', 'TIME', 'U', 'VAR', 'WBR']);
  const NON_TEXT = new Set(['SCRIPT', 'STYLE', 'TEMPLATE', 'NOSCRIPT', 'SVG', 'CANVAS', 'VIDEO', 'AUDIO', 'IMG', 'PICTURE', 'IFRAME', 'OBJECT', 'EMBED', 'BUTTON', 'INPUT', 'SELECT', 'TEXTAREA', 'OPTION']);
  const PLATFORM_ALIAS = /^(-apple-system|system-ui|blinkmacsystemfont|ui-(sans-serif|serif|monospace|rounded)|sf pro.*|sf mono|segoe ui variable.*)$/i;
  const GENERIC = { 'sans-serif': 'Arial', serif: 'Georgia', monospace: 'Courier New', cursive: 'Comic Sans MS', fantasy: 'Impact' };
  const MARKS = ['data-x-t', 'data-x-u', 'data-x-iso', 'data-x-font', 'data-x-chip'];
  const tag = el => String(el.tagName || '').toUpperCase();
  const px = v => parseFloat(v) || 0;
  const paint = document.createElement('canvas').getContext('2d');
  let slides = [];
  let fontSeq = 0;

  function rgba(css) {
    if (!css || css === 'transparent') return { r: 0, g: 0, b: 0, a: 0 };
    let m = /^rgba?\(([^)]+)\)$/.exec(css);
    if (!m) {
      paint.fillStyle = '#000';
      paint.fillStyle = css;
      const norm = paint.fillStyle;
      if (norm[0] === '#') {
        const n = parseInt(norm.slice(1), 16);
        return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255, a: 1 };
      }
      m = /^rgba?\(([^)]+)\)$/.exec(norm);
      if (!m) return { r: 0, g: 0, b: 0, a: 1 };
    }
    const p = m[1].split(/[\s,/]+/).filter(Boolean).map(Number);
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  }
  const hex = c => [c.r, c.g, c.b].map(v => Math.round(v).toString(16).padStart(2, '0')).join('').toUpperCase();

  function opacityChain(el, stop) {
    let o = 1;
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      o *= parseFloat(getComputedStyle(n).opacity);
      if (n === stop) break;
    }
    return o;
  }

  function shown(el) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility !== 'visible') return false;
    const r = el.getBoundingClientRect();
    return r.width > 0.5 && r.height > 0.5;
  }

  const intersects = (a, b) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top;

  // Same rule as the studio: a row of chips (inline-block or inline-flex
  // spans with no text of their own between them) is one text box per chip;
  // inside running text such spans are words and stay in the block.
  const ownText = el => [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
  function allInline(el) {
    const loose = !ownText(el);
    for (const c of el.children) {
      if (!INLINE.has(tag(c))) return false;
      if (loose) {
        const d = getComputedStyle(c).display;
        if (d !== 'inline' && d !== 'contents' && d !== 'none') return false;
      }
      if (!allInline(c)) return false;
    }
    return true;
  }

  function isTextBlock(el) {
    if (el.dataset && el.dataset.edit === 'text') return true;
    if (el instanceof SVGElement || NON_TEXT.has(tag(el))) return false;
    if (!el.textContent.trim()) return false;
    return allInline(el);
  }

  // A chip inside running text (an inline-block or inline-flex span with its
  // own background, border or padding) cannot be a run: PowerPoint would drop
  // its padding and the words after it would slide under its box. The chip
  // becomes its own text box and the block keeps the rest of its text.
  function boxedChips(block) {
    if (!ownText(block)) return [];
    const chips = [...block.querySelectorAll('*')].filter(el => {
      const cs = getComputedStyle(el);
      if (cs.display === 'inline' || cs.display === 'contents' || cs.display === 'none') return false;
      if (!el.textContent.trim()) return false;
      const border = px(cs.borderTopWidth) + px(cs.borderLeftWidth);
      return rgba(cs.backgroundColor).a > 0.02 || border > 0 || px(cs.paddingLeft) + px(cs.paddingRight) > 0;
    });
    return chips.filter(el => !chips.some(o => o !== el && o.contains(el)));
  }

  // Line boxes of a block's text, leaving out chips exported on their own.
  function textRects(block) {
    const range = document.createRange();
    if (!block.querySelector('[data-x-chip]')) {
      range.selectNodeContents(block);
      return [...range.getClientRects()];
    }
    const out = [];
    const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      const chip = n.parentElement && n.parentElement.closest('[data-x-chip]');
      if (!n.data.trim() || (chip && chip !== block && block.contains(chip))) continue;
      range.selectNodeContents(n);
      out.push(...range.getClientRects());
    }
    return out;
  }

  function isPictureCandidate(el) {
    const t = tag(el);
    if (t === 'IMG') return el.complete && el.naturalWidth > 0;
    if (t === 'SVG' || t === 'CANVAS' || t === 'VIDEO') return true;
    if (el instanceof SVGElement) return false;
    const bg = getComputedStyle(el).backgroundImage;
    return Boolean(bg && bg.includes('url('));
  }

  function collect(slide) {
    const texts = [];
    const cands = [];
    const walk = el => {
      for (const c of el.children) {
        const mode = c.getAttribute('data-export');
        if (mode === 'hide' || mode === 'raster') continue;
        if (!(c instanceof SVGElement) && isTextBlock(c)) {
          for (const chip of boxedChips(c)) {
            chip.setAttribute('data-x-chip', '');
            texts.push(chip);
          }
          texts.push(c);
          continue;
        }
        if (isPictureCandidate(c)) cands.push(c);
        if (c instanceof SVGElement) continue;
        walk(c);
      }
    };
    walk(slide);
    return { texts, cands };
  }

  function matrixOf(el, slide) {
    const chain = [];
    for (let n = el; n && n !== slide; n = n.parentElement) chain.push(n);
    let m = new DOMMatrix();
    for (let i = chain.length - 1; i >= 0; i--) {
      const t = getComputedStyle(chain[i]).transform;
      if (t && t !== 'none') m = m.multiply(new DOMMatrix(t));
    }
    return m;
  }

  function rasterReason(block) {
    for (const n of [block, ...block.querySelectorAll('*')]) {
      const cs = getComputedStyle(n);
      if ((cs.webkitBackgroundClip || cs.backgroundClip) === 'text') return 'background-clipped text';
      if (px(cs.webkitTextStrokeWidth) > 0) return 'stroked text';
      if (cs.webkitTextFillColor && rgba(cs.webkitTextFillColor).a === 0 && rgba(cs.color).a > 0) return 'transparent text fill';
      if (cs.writingMode && !cs.writingMode.startsWith('horizontal')) return 'vertical writing mode';
      if (cs.filter && cs.filter !== 'none') return 'filtered text';
      if (cs.mixBlendMode && cs.mixBlendMode !== 'normal') return 'blended text';
    }
    return '';
  }

  // Does `el` draw anything at (x, y)? Only called for elements that sit
  // above a candidate in the hit-test stack, so a false "yes" merely keeps
  // that candidate in the plate (safe); a false "no" would reorder paint.
  function paintsAt(el, x, y) {
    const cs = getComputedStyle(el);
    if (cs.visibility !== 'visible' || parseFloat(cs.opacity) === 0) return false;
    const t = tag(el);
    if (t === 'IMG' || t === 'CANVAS' || t === 'VIDEO' || el instanceof SVGElement) return true;
    if (rgba(cs.backgroundColor).a > 0.02 || (cs.backgroundImage && cs.backgroundImage !== 'none')) return true;
    if (cs.backdropFilter && cs.backdropFilter !== 'none') return true;
    const r = el.getBoundingClientRect();
    const band = (w, c) => px(w) > 0 && rgba(c).a > 0.02;
    if (band(cs.borderLeftWidth, cs.borderLeftColor) && x <= r.left + px(cs.borderLeftWidth) + 1) return true;
    if (band(cs.borderRightWidth, cs.borderRightColor) && x >= r.right - px(cs.borderRightWidth) - 1) return true;
    if (band(cs.borderTopWidth, cs.borderTopColor) && y <= r.top + px(cs.borderTopWidth) + 1) return true;
    if (band(cs.borderBottomWidth, cs.borderBottomColor) && y >= r.bottom - px(cs.borderBottomWidth) - 1) return true;
    for (const pseudo of ['::before', '::after']) {
      const ps = getComputedStyle(el, pseudo);
      if (!ps.content || ps.content === 'none' || ps.content === 'normal' || ps.display === 'none') continue;
      const border = px(ps.borderTopWidth) + px(ps.borderRightWidth) + px(ps.borderBottomWidth) + px(ps.borderLeftWidth);
      if (rgba(ps.backgroundColor).a > 0.02 || ps.backgroundImage !== 'none' || border > 0 || !/^["']{2}$/.test(ps.content)) return true;
    }
    return false;
  }

  // Probe what paints above `target` at the sample points. Returns how many
  // points are covered, the first covering element, and whether any cover is
  // pictorial (an image, canvas, video or SVG) rather than a flat shape.
  // A translucent, gradient-only layer (a dot grid, a soft glow) that text
  // may sit on top of without visibly changing the slide.
  function lightDecoration(el) {
    if (tag(el) === 'IMG' || tag(el) === 'CANVAS' || tag(el) === 'VIDEO' || el instanceof SVGElement) return false;
    const cs = getComputedStyle(el);
    if (el.textContent.trim()) return false;
    if (cs.backgroundImage.includes('url(')) return false;
    if (cs.backdropFilter && cs.backdropFilter !== 'none') return false;
    return rgba(cs.backgroundColor).a * parseFloat(cs.opacity) < 0.35;
  }

  function coverAbove(target, points, ignoreLight) {
    const result = { hits: 0, total: 0, first: null, pictorial: false };
    document.documentElement.classList.add('x-hit');
    try {
      for (const [x, y] of points) {
        if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) continue;
        const stack = document.elementsFromPoint(x, y);
        const at = stack.findIndex(n => n === target || target.contains(n));
        if (at < 0) continue;
        result.total++;
        for (let k = 0; k < at; k++) {
          const n = stack[k];
          if (n.contains(target) || !paintsAt(n, x, y)) continue;
          if (ignoreLight && lightDecoration(n)) continue;
          result.hits++;
          result.first = result.first || n;
          const t = tag(n);
          if (t === 'IMG' || t === 'CANVAS' || t === 'VIDEO' || n instanceof SVGElement) result.pictorial = true;
          break;
        }
      }
      return result;
    } finally {
      document.documentElement.classList.remove('x-hit');
    }
  }

  function gridPoints(rect, n) {
    const pts = [];
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
      pts.push([rect.left + (i + 0.5) * rect.width / n, rect.top + (j + 0.5) * rect.height / n]);
    }
    return pts;
  }

  // Sample points on the border lines of other elements that cross `rect`,
  // so a thin outline drawn over a picture is not missed by the grid.
  function borderPoints(rect, slide, unit) {
    const pts = [];
    const inside = (x, y) => x > rect.left && x < rect.right && y > rect.top && y < rect.bottom;
    for (const el of slide.querySelectorAll('*')) {
      if (el === unit || unit.contains(el) || el.contains(unit) || el instanceof SVGElement) continue;
      const cs = getComputedStyle(el);
      const w = [px(cs.borderTopWidth), px(cs.borderRightWidth), px(cs.borderBottomWidth), px(cs.borderLeftWidth)];
      if (!w.some(Boolean)) continue;
      const r = el.getBoundingClientRect();
      if (!intersects(r, rect)) continue;
      const lines = [
        [r.left, r.top + w[0] / 2, r.right, r.top + w[0] / 2, w[0]],
        [r.right - w[1] / 2, r.top, r.right - w[1] / 2, r.bottom, w[1]],
        [r.left, r.bottom - w[2] / 2, r.right, r.bottom - w[2] / 2, w[2]],
        [r.left + w[3] / 2, r.top, r.left + w[3] / 2, r.bottom, w[3]],
      ];
      for (const [x1, y1, x2, y2, lw] of lines) {
        if (!lw) continue;
        for (let k = 1; k < 12; k++) {
          const x = x1 + (x2 - x1) * k / 12;
          const y = y1 + (y2 - y1) * k / 12;
          if (inside(x, y)) pts.push([x, y]);
        }
      }
    }
    return pts;
  }

  function shadowExtent(boxShadow) {
    const out = { l: 0, t: 0, r: 0, b: 0 };
    if (!boxShadow || boxShadow === 'none') return out;
    const parts = [];
    let depth = 0;
    let cur = '';
    for (const ch of boxShadow) {
      if (ch === '(') depth++;
      if (ch === ')') depth--;
      if (ch === ',' && depth === 0) { parts.push(cur); cur = ''; } else cur += ch;
    }
    parts.push(cur);
    for (const part of parts) {
      if (/\binset\b/.test(part)) continue;
      const nums = [...part.replace(/\([^)]*\)/g, '').matchAll(/(-?[\d.]+)px/g)].map(m => parseFloat(m[1]));
      const [ox = 0, oy = 0, blur = 0, spread = 0] = nums;
      const reach = blur + spread;
      out.l = Math.max(out.l, reach - ox);
      out.r = Math.max(out.r, reach + ox);
      out.t = Math.max(out.t, reach - oy);
      out.b = Math.max(out.b, reach + oy);
    }
    return out;
  }

  function unitOf(el, slide, texts, cands) {
    let unit = el;
    for (;;) {
      const p = unit.parentElement;
      if (!p || p === slide || p.hasAttribute('data-export')) break;
      if (texts.some(t => p.contains(t))) break;
      if (cands.some(c => p.contains(c) && !unit.contains(c))) break;
      const pr = p.getBoundingClientRect();
      const ur = unit.getBoundingClientRect();
      if (pr.width * pr.height > Math.max(1, ur.width * ur.height) * 1.8) break;
      unit = p;
    }
    return unit;
  }

  function captureRect(unit, slide, sr) {
    const r = unit.getBoundingClientRect();
    const sh = shadowExtent(getComputedStyle(unit).boxShadow);
    let left = r.left - sh.l;
    let top = r.top - sh.t;
    let right = r.right + sh.r;
    let bottom = r.bottom + sh.b;
    for (let p = unit.parentElement; p; p = p.parentElement) {
      const cs = getComputedStyle(p);
      if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
        const pr = p.getBoundingClientRect();
        left = Math.max(left, pr.left);
        top = Math.max(top, pr.top);
        right = Math.min(right, pr.right);
        bottom = Math.min(bottom, pr.bottom);
      }
      if (p === slide) break;
    }
    left = Math.max(left, sr.left);
    top = Math.max(top, sr.top);
    right = Math.min(right, sr.right);
    bottom = Math.min(bottom, sr.bottom);
    if (right - left < 1 || bottom - top < 1) return null;
    const x = Math.floor(left);
    const y = Math.floor(top);
    return { left: x, top: y, width: Math.ceil(right) - x, height: Math.ceil(bottom) - y, right: Math.ceil(right), bottom: Math.ceil(bottom) };
  }

  function hasBlend(unit) {
    for (const n of [unit, ...unit.querySelectorAll('*')]) {
      const cs = getComputedStyle(n);
      if (cs.mixBlendMode && cs.mixBlendMode !== 'normal') return true;
      if (cs.backdropFilter && cs.backdropFilter !== 'none') return true;
    }
    return false;
  }

  function altOf(unit) {
    const labelled = unit.matches('[aria-label]') ? unit : unit.querySelector('[aria-label]');
    if (labelled) return labelled.getAttribute('aria-label');
    const img = tag(unit) === 'IMG' ? unit : unit.querySelector('img[alt]');
    return img ? img.getAttribute('alt') || '' : '';
  }

  function cssFace(ff) {
    for (const raw of ff.split(',')) {
      const f = raw.trim().replace(/^["']|["']$/g, '');
      if (!f || PLATFORM_ALIAS.test(f)) continue;
      return GENERIC[f.toLowerCase()] || f;
    }
    return 'Arial';
  }

  // Does the requested weight actually render heavier than 400 here? Chrome
  // may use a real bold face or synthesize one; either way PowerPoint needs
  // the bold flag. A single-weight face (e.g. a "Black" family) renders the
  // same at both weights and must not get it, or PowerPoint would thicken it.
  const inkCache = new Map();
  function rendersBolder(cs) {
    const weight = parseInt(cs.fontWeight, 10) || 400;
    if (weight < 600) return false;
    const key = cs.fontStyle + '|' + weight + '|' + cs.fontFamily;
    if (inkCache.has(key)) return inkCache.get(key);
    const canvas = document.createElement('canvas');
    canvas.width = 640;
    canvas.height = 80;
    const g = canvas.getContext('2d', { willReadFrequently: true });
    const ink = w => {
      g.clearRect(0, 0, canvas.width, canvas.height);
      g.font = `${cs.fontStyle} ${w} 48px ${cs.fontFamily}`;
      g.fillText('Hamburgefonstiv 0123', 4, 60);
      const d = g.getImageData(0, 0, canvas.width, canvas.height).data;
      let sum = 0;
      for (let i = 3; i < d.length; i += 4) sum += d[i];
      return sum;
    };
    const regular = ink(400);
    const result = Math.abs(ink(weight) - regular) > regular * 0.03;
    inkCache.set(key, result);
    return result;
  }

  function runStyle(el, slide) {
    const cs = getComputedStyle(el);
    const fill = cs.webkitTextFillColor && rgba(cs.webkitTextFillColor).a > 0 ? cs.webkitTextFillColor : cs.color;
    const col = rgba(fill);
    const deco = cs.textDecorationLine || '';
    const link = el.closest('a[href]');
    if (!el.hasAttribute('data-x-font')) el.setAttribute('data-x-font', String(fontSeq++));
    return {
      face: cssFace(cs.fontFamily),
      stack: cs.fontFamily,
      fontRef: el.getAttribute('data-x-font'),
      sizePx: px(cs.fontSize),
      weight: parseInt(cs.fontWeight, 10) || 400,
      bold: rendersBolder(cs),
      italic: /italic|oblique/.test(cs.fontStyle),
      color: hex(col),
      alpha: col.a * opacityChain(el, slide),
      underline: deco.includes('underline'),
      strike: deco.includes('line-through'),
      sup: cs.verticalAlign === 'super',
      sub: cs.verticalAlign === 'sub',
      letterPx: cs.letterSpacing === 'normal' ? 0 : px(cs.letterSpacing),
      transform: cs.textTransform,
      lineHeightPx: cs.lineHeight === 'normal' ? px(cs.fontSize) * 1.2 : px(cs.lineHeight),
      href: link && /^(https?:|mailto:)/i.test(link.getAttribute('href') || '') ? link.href : '',
    };
  }

  // Walk the block in document order and return text runs and line breaks.
  // With keepBreaks, a break is also inserted wherever the browser wrapped.
  function extractRuns(block, slide, keepBreaks) {
    const out = [];
    const styles = new Map();
    const styleFor = el => {
      if (!styles.has(el)) styles.set(el, runStyle(el, slide));
      return styles.get(el);
    };
    let lastTop = null;
    let lastRight = 0;
    const WS = /[\t\n\f\r ]/;
    const TOKEN = /[^\t\n\f\r ]+/g;
    const visit = node => {
      for (const c of node.childNodes) {
        if (c.nodeType === Node.ELEMENT_NODE) {
          if (tag(c) === 'BR') { out.push({ br: true }); lastTop = null; continue; }
          if (c.hasAttribute('data-x-chip')) continue;
          if (getComputedStyle(c).display === 'none') continue;
          visit(c);
          continue;
        }
        if (c.nodeType !== Node.TEXT_NODE || !c.data) continue;
        const parent = c.parentElement;
        const st = styleFor(parent);
        const raw = c.data;
        if (/^(pre|pre-wrap|break-spaces)$/.test(getComputedStyle(parent).whiteSpace)) {
          raw.split('\n').forEach((line, i) => {
            if (i) { out.push({ br: true }); lastTop = null; }
            if (line) out.push({ text: line, style: st, pre: true });
          });
          continue;
        }
        let piece = WS.test(raw[0]) ? ' ' : '';
        let prevEnd = 0;
        let m;
        TOKEN.lastIndex = 0;
        while ((m = TOKEN.exec(raw))) {
          if (m.index > prevEnd && prevEnd > 0) piece += ' ';
          if (keepBreaks) {
            const rg = document.createRange();
            rg.setStart(c, m.index);
            rg.setEnd(c, m.index + m[0].length);
            const rects = rg.getClientRects();
            if (rects.length) {
              // A wrap moves down and back to the left; a smaller word set
              // beside a big one in a flex row only moves down.
              const top = rects[0].top;
              if (lastTop !== null && top > lastTop + st.lineHeightPx * 0.5 && rects[0].left < lastRight - 1) {
                if (piece) out.push({ text: piece, style: st });
                out.push({ br: true, wrap: true });
                piece = '';
              }
              lastTop = rects[rects.length - 1].top;
              lastRight = rects[rects.length - 1].right;
            }
          }
          piece += m[0];
          prevEnd = m.index + m[0].length;
        }
        if (prevEnd < raw.length && prevEnd > 0) piece += ' ';
        if (piece) out.push({ text: piece, style: st });
      }
    };
    visit(block);

    // Collapse whitespace the way the browser rendered it.
    let afterBreak = true;
    for (const it of out) {
      if (it.br) { afterBreak = true; continue; }
      if (it.pre) { afterBreak = false; continue; }
      if (afterBreak) it.text = it.text.replace(/^ +/, '');
      if (it.text) afterBreak = / $/.test(it.text);
    }
    for (let i = 0; i < out.length; i++) {
      if (out[i].br || out[i].pre) continue;
      let next = null;
      for (let j = i + 1; j < out.length; j++) if (out[j].br || out[j].text) { next = out[j]; break; }
      if (!next || next.br) out[i].text = out[i].text.replace(/ +$/, '');
    }
    const cleaned = out.filter(it => it.br || it.text);
    while (cleaned.length && cleaned[cleaned.length - 1].br) cleaned.pop();
    while (cleaned.length && cleaned[0].br) cleaned.shift();
    return cleaned;
  }

  function applyTransform(text, mode) {
    if (mode === 'uppercase') return text.toUpperCase();
    if (mode === 'lowercase') return text.toLowerCase();
    if (mode === 'capitalize') return text.replace(/(^|\s)(\p{L})/gu, (_, s, ch) => s + ch.toUpperCase());
    return text;
  }

  function alignOf(cs) {
    const a = cs.textAlign;
    const rtl = cs.direction === 'rtl';
    if (a === 'center' || a === '-webkit-center') return 'center';
    if (a === 'justify') return 'justify';
    if (a === 'right' || a === '-webkit-right' || (a === 'end' && !rtl) || (a === 'start' && rtl)) return 'right';
    return 'left';
  }

  function blockGeometry(block, slide, sr, opts) {
    const cs = getComputedStyle(block);
    const m = matrixOf(block, slide);
    const sx = Math.hypot(m.a, m.b);
    const sy = Math.hypot(m.c, m.d);
    if (sx && sy && Math.abs(m.a * m.c + m.b * m.d) > 0.01 * sx * sy) return { raster: 'skewed text' };
    const angle = Math.round(Math.atan2(m.b, m.a) * 18000 / Math.PI) / 100;
    const r = block.getBoundingClientRect();
    const pad = {
      l: px(cs.paddingLeft) + px(cs.borderLeftWidth),
      r: px(cs.paddingRight) + px(cs.borderRightWidth),
      t: px(cs.paddingTop) + px(cs.borderTopWidth),
      b: px(cs.paddingBottom) + px(cs.borderBottomWidth),
    };
    const sizePx = px(cs.fontSize);
    const lineHeightPx = cs.lineHeight === 'normal' ? sizePx * 1.2 : px(cs.lineHeight);
    const keep = opts.lineBreaks === 'keep' || (opts.lineBreaks === 'auto' && sizePx >= 28 * sr.width / 1920);
    let box;
    if (Math.abs(angle) < 0.2) {
      const chips = Boolean(block.querySelector('[data-x-chip]'));
      const rects = textRects(block).filter(q => q.width > 0 && q.height > 0);
      const first = rects[0];
      const last = rects.reduce((a, q) => (q.bottom > a.bottom ? q : a), first);
      const lead = first ? (lineHeightPx - first.height) / 2 : 0;
      const top = first ? first.top - lead : r.top + pad.t;
      const bottom = last ? last.bottom + (lineHeightPx - last.height) / 2 : r.bottom - pad.b;
      const tr = rects.length
        ? { left: Math.min(...rects.map(q => q.left)), right: Math.max(...rects.map(q => q.right)) }
        : { left: r.left + pad.l, right: r.right - pad.r };
      const left = chips ? tr.left : Math.min(r.left + pad.l, tr.left);
      const right = Math.max(r.right - pad.r, tr.right);
      box = { x: left, y: top, w: right - left, h: Math.max(bottom - top, lineHeightPx) };
    } else {
      const w = (block.offsetWidth - pad.l - pad.r) * sx;
      const h = (block.offsetHeight - pad.t - pad.b) * sx;
      box = { x: r.left + r.width / 2 - w / 2, y: r.top + r.height / 2 - h / 2, w, h };
    }
    let bullet = '';
    if (cs.display === 'list-item' && cs.listStyleType !== 'none') {
      bullet = /decimal|alpha|roman|latin|greek/.test(cs.listStyleType) ? 'number' : 'bullet';
    }
    return { box, angle, align: alignOf(cs), lineHeightPx, sizePx, keep, bullet };
  }

  function snippet(el) {
    const t = el.textContent.replace(/\s+/g, ' ').trim();
    return t.length > 48 ? t.slice(0, 45) + '...' : t;
  }

  function describe(el) {
    const cls = typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/).join('.') : '';
    return tag(el).toLowerCase() + cls;
  }

  function reset() {
    document.documentElement.classList.remove('x-plate', 'x-iso', 'x-hit');
    for (const name of MARKS) document.querySelectorAll('[' + name + ']').forEach(n => n.removeAttribute(name));
    fontSeq = 0;
  }

  function finishAnimations() {
    for (const a of document.getAnimations()) {
      try { a.finish(); } catch { try { a.cancel(); } catch { /* ignore */ } }
    }
  }

  window.__deckExport = {
    prepare() {
      if (window.__deckEdit && typeof window.__deckEdit.setEditing === 'function') window.__deckEdit.setEditing(false);
      document.body.classList.remove('editing', 'studio');
      document.body.classList.add('exporting');
      // The engine's live page list already leaves out skipped slides, deleted
      // slides and inactive layout variants; older decks fall back to the DOM.
      if (window.__deck && typeof window.__deck.includeSkipped === 'function') {
        window.__deck.includeSkipped(false);
        window.__deck.setTransition('none');
        slides = window.__deck.slides();
      } else {
        slides = [...document.querySelectorAll('#deck > .slide')].filter(s => !s.hidden && !s.hasAttribute('data-skip'));
        if (!slides.length) slides = [...document.querySelectorAll('.slide')];
      }
      if (typeof window.__deckExportPrepare === 'function') window.__deckExportPrepare();
      finishAnimations();
      const notes = window.__SLIDE_NOTES__ || {};
      return {
        count: slides.length,
        title: document.title || 'Presentation',
        ids: slides.map(s => s.dataset.slideId || ''),
        notes: slides.map(s => notes[(s.dataset.slideId || '').replace(/~\d+$/, '')] || null),
      };
    },

    async show(i) {
      reset();
      if (window.__deck && typeof window.__deck.go === 'function') window.__deck.go(i, { instant: true });
      else if (typeof window.__deckGo === 'function') window.__deckGo(i);
      else slides.forEach((s, j) => s.classList.toggle('active', j === i));
      finishAnimations();
      const slide = slides[i];
      await Promise.all([...slide.querySelectorAll('img')].map(img => (img.decode ? img.decode().catch(() => {}) : null)));
      if (document.fonts && document.fonts.ready) await document.fonts.ready;
      await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
      finishAnimations();
    },

    analyze(i, opts) {
      const slide = slides[i];
      const sr = slide.getBoundingClientRect();
      const { texts, cands } = collect(slide);
      const warnings = [];
      const textOut = [];
      let rasterText = 0;
      for (const block of texts) {
        if (!shown(block) || !intersects(block.getBoundingClientRect(), sr)) continue;
        let why = rasterReason(block);
        const geo = why ? null : blockGeometry(block, slide, sr, opts);
        if (geo && geo.raster) why = geo.raster;
        if (!why) {
          const range = document.createRange();
          range.selectNodeContents(block);
          const pts = [];
          // Nine points per line, ends included, so a picture that tucks
          // over only the first or last letters is still found.
          for (const q of range.getClientRects()) {
            if (q.width < 1) continue;
            for (const f of [0.04, 0.15, 0.27, 0.39, 0.5, 0.61, 0.73, 0.85, 0.96]) pts.push([q.left + q.width * f, q.top + q.height / 2]);
          }
          // Native text always sits on top. Light decoration over the text
          // (a dot grid, a hairline) is acceptable; a picture over more than a
          // tenth of it (letters tucked behind a photo) or a solid shape over
          // a fifth is not. A petal grazing one letter, or the transparent
          // margin of a cut-out image, stays below native text.
          const cover = coverAbove(block, pts, true);
          if (cover.hits && cover.hits > cover.total * (cover.pictorial ? 0.1 : 0.2)) why = `covered by ${describe(cover.first)}, ${cover.hits}/${cover.total} points`;
        }
        if (why) {
          rasterText++;
          warnings.push(`Text kept in the background image (${why}): "${snippet(block)}"`);
          continue;
        }
        const items = extractRuns(block, slide, geo.keep);
        if (!items.some(it => it.text && it.text.trim())) continue;
        block.setAttribute('data-x-t', String(textOut.length));
        let breakNext = false;
        const runs = [];
        for (const it of items) {
          if (it.br) {
            // Two breaks in a row mean an empty line: keep it with a blank run.
            if (breakNext && runs.length) runs.push({ ...runs[runs.length - 1], text: ' ', breakBefore: true });
            breakNext = true;
            continue;
          }
          const s = it.style;
          runs.push({
            text: applyTransform(it.text, s.transform),
            breakBefore: breakNext,
            face: s.face,
            fontRef: s.fontRef,
            sizePx: s.sizePx,
            weight: s.weight,
            bold: s.bold,
            italic: s.italic,
            color: s.color,
            alpha: s.alpha,
            underline: s.underline,
            strike: s.strike,
            sup: s.sup,
            sub: s.sub,
            letterPx: s.letterPx,
            href: s.href,
          });
          breakNext = false;
        }
        textOut.push({ ...geo, runs, label: snippet(block) });
      }

      const pictures = [];
      let keptInPlate = 0;
      if (opts.pictures !== 'none') {
        const visible = cands.filter(c => shown(c) && intersects(c.getBoundingClientRect(), sr));
        const unitSet = new Set(visible.map(c => unitOf(c, slide, texts, visible)));
        const units = [...unitSet].filter(u => ![...unitSet].some(o => o !== u && o.contains(u)));
        const slideArea = sr.width * sr.height;
        for (const u of units) {
          const clip = captureRect(u, slide, sr);
          if (!clip) continue;
          const share = clip.width * clip.height / slideArea;
          if (opts.pictures === 'auto' && share > 0.45) { keptInPlate++; continue; }
          if (hasBlend(u)) { keptInPlate++; continue; }
          const rect = { left: clip.left, top: clip.top, right: clip.right, bottom: clip.bottom, width: clip.width, height: clip.height };
          const cover = coverAbove(u, [...gridPoints(rect, 9), ...borderPoints(rect, slide, u)], false);
          if (cover.hits) { keptInPlate++; continue; }
          u.setAttribute('data-x-u', String(pictures.length));
          pictures.push({ key: pictures.length, clip: { x: clip.left, y: clip.top, width: clip.width, height: clip.height }, alt: altOf(u) });
        }
      }

      const bg = rgba(getComputedStyle(slide).backgroundColor);
      return {
        slideRect: { x: sr.left, y: sr.top, width: sr.width, height: sr.height },
        background: bg.a > 0 ? hex(bg) : 'FFFFFF',
        texts: textOut,
        pictures,
        rasterText,
        keptInPlate,
        warnings,
      };
    },

    isolate(key) {
      document.querySelectorAll('[data-x-iso]').forEach(n => n.removeAttribute('data-x-iso'));
      const unit = document.querySelector('[data-x-u="' + key + '"]');
      if (unit) unit.setAttribute('data-x-iso', '');
      document.documentElement.classList.remove('x-plate');
      document.documentElement.classList.add('x-iso');
    },

    plate() {
      document.querySelectorAll('[data-x-iso]').forEach(n => n.removeAttribute('data-x-iso'));
      document.documentElement.classList.remove('x-iso');
      document.documentElement.classList.add('x-plate');
    },

    reset,
  };
}

/* ------------------------------------------------------------------ */
/* Node side                                                           */
/* ------------------------------------------------------------------ */

async function loadModule(name, depsDir) {
  const bases = [depsDir, process.env.DECK_EXPORT_DEPS, DEFAULT_DEPS, process.cwd(), HERE].filter(Boolean);
  for (const base of bases) {
    try {
      const req = createRequire(path.join(path.resolve(base), 'package.json'));
      return await import(pathToFileURL(req.resolve(name)).href);
    } catch {
      /* try the next base */
    }
  }
  return null;
}

function chromeCandidates(explicit) {
  const list = [explicit, process.env.CHROME_PATH];
  if (process.platform === 'darwin') {
    list.push(
      '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
      path.join(os.homedir(), 'Applications/Google Chrome.app/Contents/MacOS/Google Chrome'),
      '/Applications/Chromium.app/Contents/MacOS/Chromium',
      '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    );
  } else if (process.platform === 'win32') {
    for (const root of [process.env.PROGRAMFILES, process.env['PROGRAMFILES(X86)'], process.env.LOCALAPPDATA]) {
      if (!root) continue;
      list.push(path.join(root, 'Google/Chrome/Application/chrome.exe'), path.join(root, 'Microsoft/Edge/Application/msedge.exe'));
    }
  } else {
    list.push('/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/snap/bin/chromium', '/usr/bin/microsoft-edge');
  }
  return [...new Set(list.filter(p => p && existsSync(p)))];
}

async function launchBrowser(chromium, explicit) {
  const errors = [];
  for (const executablePath of chromeCandidates(explicit)) {
    try {
      return await chromium.launch({ executablePath, headless: true });
    } catch (error) {
      errors.push(`${executablePath}: ${String(error.message).split('\n')[0]}`);
    }
  }
  try {
    return await chromium.launch({ headless: true });
  } catch (error) {
    errors.push(String(error.message).split('\n')[0]);
  }
  throw new Error(`No usable Chrome, Chromium or Edge found. Pass --chrome <path> or set CHROME_PATH.\n${errors.join('\n')}`);
}

// Map the face Chrome actually used to a name PowerPoint can find.
function portableFace(family, fallback) {
  if (!family) return fallback;
  if (family.startsWith('.') || /^system font$/i.test(family) || /^SF (Pro|Compact|NS)/i.test(family)) return 'Helvetica Neue';
  return family;
}

// Fonts that ship with both macOS and Windows (Arial Narrow and Brush Script MT
// come with Office on Windows), so a PPTX opened in PowerPoint, Keynote or WPS
// shows them as written and their width can be checked on the exporting machine.
const PORTABLE_FONTS = ['Arial', 'Arial Black', 'Arial Narrow', 'Brush Script MT', 'Comic Sans MS', 'Courier New',
  'Georgia', 'Impact', 'Tahoma', 'Times New Roman', 'Trebuchet MS', 'Verdana'];
const STACK_ALIASES = { helvetica: 'Arial', 'helvetica neue': 'Arial', futura: 'Arial', avenir: 'Arial', 'avenir next': 'Arial',
  'century gothic': 'Arial', calibri: 'Arial', 'gill sans': 'Trebuchet MS', 'gill sans mt': 'Trebuchet MS', times: 'Times New Roman',
  garamond: 'Times New Roman', palatino: 'Georgia', 'palatino linotype': 'Georgia', baskerville: 'Georgia', cambria: 'Georgia',
  'american typewriter': 'Courier New', menlo: 'Courier New', monaco: 'Courier New' };
const GENERIC_FACES = { 'sans-serif': 'Arial', serif: 'Georgia', monospace: 'Courier New', cursive: 'Comic Sans MS', fantasy: 'Impact' };
// Common web fonts and the closest portable stand-in. First match wins.
const WEB_FONT_SUBSTITUTES = [
  [/mono\b|\bcode\b|courier|inconsolata/i, 'Courier New'],
  [/condensed|narrow|^fjalla|^pathway gothic/i, 'Arial Narrow'],
  [/^(anton|bebas|league gothic|six caps|oswald|big shoulders|teko|antonio)/i, 'Impact'],
  [/^(archivo black|rubik mono|black ops|bowlby|titan one|fugaz|passion one|lilita|bungee|alfa slab|ultra\b|dela gothic|unbounded)/i, 'Arial Black'],
  [/^(michroma|orbitron|audiowide|syncopate|krona|unica one|exo\b|zen dots|tomorrow)/i, 'Verdana'],
  [/^(allura|great vibes|dancing script|kaushan|pacifico|satisfy|sacramento|parisienne|pinyon|alex brush|tangerine|yellowtail|cookie|lobster|marck script|italianno|mr dafoe|herr von|mrs saint)/i, 'Brush Script MT'],
  [/^(permanent marker|caveat|patrick hand|indie flower|shadows into light|gochi|kalam|architects daughter|reenie|gaegu|rock salt|covered by|just another hand|amatic|handlee|schoolbell|coming soon|walter turncoat|sue ellen|delius|mali\b|itim|chewy|nanum pen|sriracha)/i, 'Comic Sans MS'],
  [/^(cormorant|eb garamond|garamond|cardo|crimson|libre caslon|spectral|sorts mill)/i, 'Times New Roman'],
  [/^(playfair|dm serif|libre baskerville|lora|merriweather|fraunces|newsreader|source serif|noto serif|pt serif|literata|instrument serif|abril|bodoni|prata|gloock|young serif|zilla|roboto serif|bitter|domine|vollkorn|alegreya\b|old standard|cinzel|marcellus|tenor)/i, 'Georgia'],
  [/^(montserrat|poppins|nunito|quicksand|raleway|urbanist|josefin sans|lexend|outfit|sora|red hat display|comfortaa|varela round|questrial|didact|kumbh|league spartan|syne|jost|spartan|mulish|fredoka|baloo|dm sans|plus jakarta|manrope|gantari|inter|roboto|open sans|lato|source sans|noto sans|work sans|ibm plex sans|figtree|geist|public sans|karla|archivo|barlow|heebo|assistant|rubik|hind|pt sans|ubuntu|cabin|overpass|space grotesk|be vietnam|onest|instrument sans|schibsted|hanken|albert sans|golos|epilogue|chivo|libre franklin|mona sans|hubot)/i, 'Arial'],
];

// Faces whose letters are slanted by design (not by font-style): the
// stand-in gets PowerPoint italic so headings keep their lean.
const SLANTED_FACES = /^(fugaz|kaushan|yellowtail|pacifico|lobster|sedgwick|racing sans)|\bitalic\b|\boblique\b/i;

function substituteFace(family, stack) {
  for (const [pattern, face] of WEB_FONT_SUBSTITUTES) if (pattern.test(family)) return face;
  const portable = new Map(PORTABLE_FONTS.map(f => [f.toLowerCase(), f]));
  for (const raw of String(stack || '').split(',')) {
    const f = raw.trim().replace(/^["']|["']$/g, '').toLowerCase();
    if (!f || f === family.toLowerCase()) continue;
    if (portable.has(f)) return portable.get(f);
    if (STACK_ALIASES[f]) return STACK_ALIASES[f];
    if (GENERIC_FACES[f]) return GENERIC_FACES[f];
  }
  return 'Arial';
}

// Width of the stand-in relative to the original, measured in the page that
// has the web font loaded; null when the stand-in is not installed here.
async function measureSubstitutes(page, pairs) {
  return page.evaluate(list => {
    const g = document.createElement('canvas').getContext('2d');
    const SAMPLE = 'The quick brown fox jumps over the lazy dog. 0123456789 ABCDEFGHIJKLM';
    const width = font => { g.font = font; return g.measureText(SAMPLE).width; };
    return list.map(({ stack, sub, weight, italic }) => {
      const head = `${italic ? 'italic' : 'normal'} ${weight} 40px`;
      const installed = width(`${head} "${sub}", monospace`) !== width(`${head} monospace`)
        || width(`${head} "${sub}", serif`) !== width(`${head} serif`);
      if (!installed) return null;
      const original = width(`${head} ${stack}`);
      return original > 0 ? width(`${head} "${sub}"`) / original : null;
    });
  }, pairs);
}

async function resolveFonts(cdp, page, texts, fontState) {
  const { root } = await cdp.send('DOM.getDocument', { depth: 0 });
  const cache = new Map();
  const webFonts = new Map();
  const swapped = [];
  for (const t of texts) {
    for (const r of t.runs) {
      if (r.fontRef == null) continue;
      if (!cache.has(r.fontRef)) {
        let used = null;
        try {
          const { nodeId } = await cdp.send('DOM.querySelector', { nodeId: root.nodeId, selector: `[data-x-font="${r.fontRef}"]` });
          if (nodeId) {
            const { fonts } = await cdp.send('CSS.getPlatformFontsForNode', { nodeId });
            used = fonts.sort((a, b) => b.glyphCount - a.glyphCount)[0] || null;
          }
        } catch {
          used = null;
        }
        cache.set(r.fontRef, used);
      }
      const used = cache.get(r.fontRef);
      if (!used) continue;
      r.face = portableFace(used.familyName, r.face);
      if (!used.isCustomFont) continue;
      if (fontState.mode === 'keep') {
        webFonts.set(used.familyName, null);
        continue;
      }
      r.face = substituteFace(used.familyName, r.stack);
      if (SLANTED_FACES.test(used.familyName) && !/^Brush Script/.test(r.face)) r.italic = true;
      r.ratioKey = [r.stack, r.face, r.weight, r.italic].join('|');
      webFonts.set(used.familyName, r.face);
      swapped.push({ r, web: used.familyName });
    }
  }

  const missing = [...new Map(swapped.filter(x => !fontState.ratios.has(x.r.ratioKey))
    .map(({ r }) => [r.ratioKey, { stack: r.stack, sub: r.face, weight: r.weight, italic: r.italic }])).entries()];
  if (missing.length) {
    const ratios = await measureSubstitutes(page, missing.map(([, pair]) => pair));
    missing.forEach(([key], i) => fontState.ratios.set(key, ratios[i]));
  }

  const scales = new Map();
  for (const { r, web } of swapped) {
    const ratio = fontState.ratios.get(r.ratioKey);
    const scale = ratio && ratio > 1.02 ? Math.max(0.8, 1 / ratio) : 1;
    r.sizePx *= scale;
    scales.set(web, Math.min(scales.get(web) ?? 1, scale));
    if (ratio == null) scales.set(web, null);
  }

  for (const [name, face] of webFonts) {
    if (face == null) {
      fontState.kept.add(name);
      continue;
    }
    const scale = scales.get(name);
    const known = fontState.swaps[name];
    fontState.swaps[name] = { substitute: face, scale: known && known.scale != null && scale != null ? Math.min(known.scale, scale) : scale };
  }
}

// One deck-level line per web font (they apply to every slide that uses it).
function fontWarnings(fontState) {
  const lines = [];
  for (const name of fontState.kept) {
    lines.push(`Web font "${name}" is embedded in the HTML only; install it where the PPTX is opened or PowerPoint will substitute a system font.`);
  }
  for (const [name, { substitute, scale }] of Object.entries(fontState.swaps)) {
    const sized = scale == null ? ' (width not checked: the stand-in is not installed on this machine)'
      : scale < 0.995 ? ` (text sized to ${Math.round(scale * 100)}% at most so lines keep their length)` : '';
    lines.push(`Web font "${name}" is set as "${substitute}" in the PPTX${sized}; install ${name} and export with --fonts keep for the original look.`);
  }
  return lines;
}

function buildTextRuns(t, ptPerPx) {
  const lineSpacing = round2(t.lineHeightPx * ptPerPx);
  return t.runs.map(r => {
    const options = {
      fontFace: r.face,
      fontSize: round2(r.sizePx * ptPerPx),
      bold: r.bold || undefined,
      italic: r.italic || undefined,
      color: r.color,
      transparency: r.alpha < 0.995 ? Math.round((1 - r.alpha) * 100) : undefined,
      underline: r.underline ? { style: 'sng' } : undefined,
      strike: r.strike ? 'sngStrike' : undefined,
      superscript: r.sup || undefined,
      subscript: r.sub || undefined,
      charSpacing: r.letterPx ? round2(r.letterPx * ptPerPx) : undefined,
      hyperlink: r.href ? { url: r.href } : undefined,
      softBreakBefore: r.breakBefore || undefined,
      align: t.align,
      lineSpacing,
      paraSpaceBefore: 0,
      paraSpaceAfter: 0,
    };
    if (t.bullet) options.bullet = t.bullet === 'number' ? { type: 'number' } : true;
    for (const key of Object.keys(options)) if (options[key] === undefined) delete options[key];
    return { text: r.text, options };
  });
}

const round2 = n => Math.round(n * 100) / 100;

function notesText(note) {
  if (!note) return '';
  const lines = [];
  if (note.title) lines.push(note.title);
  for (const point of note.talk || []) lines.push(`- ${point}`);
  return lines.join('\n');
}

export async function exportDeck(options) {
  const {
    input,
    output,
    pdf = null,
    report = null,
    width = 1920,
    scale = 2,
    pictures = 'auto',
    lineBreaks = 'auto',
    fonts = 'substitute',
    deps = null,
    chrome = null,
    log = message => console.log(message),
  } = options;
  const inputPath = path.resolve(input);
  if (!existsSync(inputPath)) throw new Error(`Deck not found: ${inputPath}`);
  const pptxWanted = output !== false;
  const outPath = pptxWanted ? path.resolve(output || inputPath.replace(/\.html?$/i, '') + '.pptx') : null;

  const pptxModule = await loadModule('pptxgenjs', deps);
  const pwModule = await loadModule('playwright-core', deps);
  if (!pptxModule || !pwModule) {
    throw new Error(`Missing export dependencies (pptxgenjs, playwright-core). Install them once with:\n  ${INSTALL_HINT}`);
  }
  const PptxGenJS = pptxModule.default?.default || pptxModule.default || pptxModule;
  const chromium = pwModule.chromium || pwModule.default?.chromium;

  const height = Math.round(width * 9 / 16);
  const browser = await launchBrowser(chromium, chrome);
  const summary = { input: inputPath, output: outPath, slides: [], textBoxes: 0, pictures: 0, rasterText: 0, keptInPlate: 0, fonts: {}, warnings: [] };
  const fontState = { mode: fonts, ratios: new Map(), swaps: summary.fonts, kept: new Set() };
  try {
    const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: scale });
    const page = await context.newPage();
    await page.goto(pathToFileURL(inputPath).href, { waitUntil: 'load' });
    await page.addStyleTag({ content: EXPORT_CSS });
    await page.addScriptTag({ content: `(${pageRuntime.toString()})();` });
    const info = await page.evaluate(() => window.__deckExport.prepare());
    if (!info.count) throw new Error('No slides found (expected #deck > .slide).');

    const cdp = await context.newCDPSession(page);
    await cdp.send('DOM.enable');
    await cdp.send('CSS.enable');

    const pptx = new PptxGenJS();
    pptx.layout = 'LAYOUT_WIDE';
    pptx.title = info.title;

    for (let i = 0; pptxWanted && i < info.count; i++) {
      await page.evaluate(index => window.__deckExport.show(index), i);
      const data = await page.evaluate(([index, opts]) => window.__deckExport.analyze(index, opts), [i, { pictures, lineBreaks }]);
      await resolveFonts(cdp, page, data.texts, fontState);

      for (const pic of data.pictures) {
        await page.evaluate(key => window.__deckExport.isolate(key), pic.key);
        const buf = await page.screenshot({ clip: pic.clip, omitBackground: true, type: 'png', animations: 'disabled' });
        pic.data = `data:image/png;base64,${buf.toString('base64')}`;
      }
      await page.evaluate(() => window.__deckExport.plate());
      const sr = data.slideRect;
      const plate = await page.screenshot({ clip: { x: sr.x, y: sr.y, width: sr.width, height: sr.height }, type: 'jpeg', quality: 88, animations: 'disabled' });
      await page.evaluate(() => window.__deckExport.reset());

      const inPerPx = SLIDE_W_IN / sr.width;
      const ptPerPx = inPerPx * 72;
      const slide = pptx.addSlide();
      slide.background = { color: data.background };
      slide.addImage({ data: `data:image/jpeg;base64,${plate.toString('base64')}`, x: 0, y: 0, w: SLIDE_W_IN, h: SLIDE_H_IN, altText: 'Slide background' });
      for (const pic of data.pictures) {
        slide.addImage({
          data: pic.data,
          x: (pic.clip.x - sr.x) * inPerPx,
          y: (pic.clip.y - sr.y) * inPerPx,
          w: pic.clip.width * inPerPx,
          h: pic.clip.height * inPerPx,
          altText: pic.alt || 'Picture',
        });
      }
      for (const t of data.texts) {
        const slack = t.box.w * (t.keep ? 0.12 : 0.04) + 2;
        let x = t.box.x - sr.x;
        if (t.align === 'center') x -= slack / 2;
        else if (t.align === 'right') x -= slack;
        slide.addText(buildTextRuns(t, ptPerPx), {
          x: x * inPerPx,
          y: (t.box.y - sr.y) * inPerPx,
          w: (t.box.w + slack) * inPerPx,
          h: t.box.h * 1.15 * inPerPx,
          margin: 0,
          valign: 'top',
          align: t.align,
          fit: 'none',
          wrap: true,
          rotate: t.angle ? t.angle : undefined,
          isTextBox: true,
        });
      }
      const note = notesText(info.notes[i]);
      if (note) slide.addNotes(note);

      const entry = {
        index: i + 1,
        id: info.ids[i],
        textBoxes: data.texts.length,
        pictures: data.pictures.length,
        rasterText: data.rasterText,
        keptInPlate: data.keptInPlate,
        warnings: data.warnings,
      };
      summary.slides.push(entry);
      summary.textBoxes += entry.textBoxes;
      summary.pictures += entry.pictures;
      summary.rasterText += entry.rasterText;
      summary.keptInPlate += entry.keptInPlate;
      for (const w of data.warnings) summary.warnings.push(`slide ${i + 1}${entry.id ? ` (${entry.id})` : ''}: ${w}`);
      log(`  slide ${String(i + 1).padStart(2, '0')}/${info.count} ${entry.id || ''}: ${entry.textBoxes} text boxes, ${entry.pictures} pictures`);
    }

    summary.warnings.push(...fontWarnings(fontState));
    if (pptxWanted) {
      mkdirSync(path.dirname(outPath), { recursive: true });
      await pptx.writeFile({ fileName: outPath });
    }

    if (pdf) {
      const pdfPath = path.resolve(pdf);
      const printPage = await context.newPage();
      await printPage.goto(pathToFileURL(inputPath).href, { waitUntil: 'load' });
      await printPage.emulateMedia({ media: 'print' });
      await printPage.evaluate(() => (document.fonts ? document.fonts.ready : null));
      mkdirSync(path.dirname(pdfPath), { recursive: true });
      await printPage.pdf({ path: pdfPath, printBackground: true, preferCSSPageSize: true, width: '1920px', height: '1080px' });
      summary.pdf = pdfPath;
    }
  } finally {
    await browser.close();
  }

  if (report) {
    const reportPath = path.resolve(report);
    mkdirSync(path.dirname(reportPath), { recursive: true });
    writeFileSync(reportPath, JSON.stringify(summary, null, 2));
  }
  return summary;
}

function parseArgs(argv) {
  const opts = { positional: [] };
  const valued = new Set(['--pdf', '--report', '--width', '--scale', '--pictures', '--line-breaks', '--fonts', '--deps', '--chrome']);
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === '-h' || arg === '--help') opts.help = true;
    else if (valued.has(arg)) {
      const value = argv[++i];
      if (value === undefined) throw new Error(`${arg} needs a value`);
      opts[arg.slice(2)] = value;
    } else if (arg.startsWith('--')) throw new Error(`Unknown option ${arg}`);
    else opts.positional.push(arg);
  }
  return opts;
}

function usage() {
  console.error('Usage: node export-pptx.mjs deck.html [out.pptx] [--pdf out.pdf] [--report report.json]');
  console.error('       [--width 1920] [--scale 2] [--pictures auto|all|none] [--line-breaks auto|keep|reflow]');
  console.error('       [--fonts substitute|keep] [--deps <dir>] [--chrome <path>]');
  console.error(`Dependencies: ${INSTALL_HINT}`);
}

async function main() {
  let args;
  try {
    args = parseArgs(process.argv.slice(2));
  } catch (error) {
    console.error(error.message);
    usage();
    process.exit(2);
  }
  if (args.help || !args.positional.length) {
    usage();
    process.exit(args.help ? 0 : 2);
  }
  const pick = (value, allowed, name) => {
    if (value === undefined) return undefined;
    if (!allowed.includes(value)) throw new Error(`${name} must be one of ${allowed.join(', ')}`);
    return value;
  };
  const [input, output] = args.positional;
  const summary = await exportDeck({
    input,
    output,
    pdf: args.pdf,
    report: args.report,
    width: args.width ? Number(args.width) : undefined,
    scale: args.scale ? Number(args.scale) : undefined,
    pictures: pick(args.pictures, ['auto', 'all', 'none'], '--pictures'),
    lineBreaks: pick(args['line-breaks'], ['auto', 'keep', 'reflow'], '--line-breaks'),
    fonts: pick(args.fonts, ['substitute', 'keep'], '--fonts'),
    deps: args.deps,
    chrome: args.chrome,
  });
  console.log(`PPTX exported: ${summary.output}`);
  console.log(`  ${summary.slides.length} slides, ${summary.textBoxes} editable text boxes, ${summary.pictures} separate pictures`);
  if (summary.rasterText) console.log(`  ${summary.rasterText} text block(s) kept in background images (see warnings)`);
  for (const [name, swap] of Object.entries(summary.fonts)) {
    console.log(`  font ${name} -> ${swap.substitute}${swap.scale != null && swap.scale < 0.995 ? ` (sized ${Math.round(swap.scale * 100)}%)` : ''}`);
  }
  if (summary.pdf) console.log(`PDF exported: ${summary.pdf}`);
  for (const w of summary.warnings) console.warn(`WARN  ${w}`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch(error => {
    console.error(`Export failed: ${error.message}`);
    process.exit(1);
  });
}
