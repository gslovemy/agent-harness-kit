#!/usr/bin/env node
/**
 * 省 Token 样式离线压缩 & CSS Token 骨架生成器。
 * 将动辄 1~2 MB 的 exact_styles_audit.json 压缩 95%+ 至 30~50 KB 的 exact_styles_compact.json，
 * 并可选直接生成初版 .lab-<labId>-root CSS 变量与基础样式骨架。
 *
 * 用法：
 *   node scripts/parity/compact-styles.mjs --input doc/<labId>/assets/ref_detail/exact_styles_audit.json [--out <compact.json>] [--emit-css <skeleton.css>] [--lab <labId>]
 */

import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const DEFAULT_VALUES = {
  position: 'static',
  zIndex: 'auto',
  overflow: 'visible',
  visibility: 'visible',
  opacity: '1',
  fontStyle: 'normal',
  letterSpacing: 'normal',
  textTransform: 'none',
  whiteSpace: 'normal',
  fontVariantNumeric: 'normal',
  fontFeatureSettings: 'normal',
  webkitFontSmoothing: 'auto',
  textShadow: 'none',
  paddingTop: '0px',
  paddingRight: '0px',
  paddingBottom: '0px',
  paddingLeft: '0px',
  marginTop: '0px',
  marginRight: '0px',
  marginBottom: '0px',
  marginLeft: '0px',
  gap: 'normal',
  borderRadius: '0px',
  outline: 'rgb(0, 0, 0) none 0px',
  boxShadow: 'none',
  transform: 'none',
  filter: 'none',
  backdropFilter: 'none',
  mixBlendMode: 'normal',
  clipPath: 'none',
  maskImage: 'none',
  cursor: 'auto',
  backgroundColor: 'rgba(0, 0, 0, 0)',
  backgroundImage: 'none',
  backgroundSize: 'auto',
  backgroundPosition: '0% 0%',
  backgroundRepeat: 'repeat',
  transitionDuration: '0s',
  transitionDelay: '0s',
};

function parseArgs(argv) {
  const args = {};
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    if (k.startsWith('--')) {
      const key = k.slice(2);
      const val = argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : true;
      args[key] = val;
    }
  }
  return args;
}

export function stripDefaultStyles(style = {}) {
  const out = {};
  const noTrans = !style.transitionDuration || style.transitionDuration === '0s';
  for (const [k, v] of Object.entries(style)) {
    if (v === '' || v === null || v === undefined) continue;
    if (DEFAULT_VALUES[k] !== undefined && v === DEFAULT_VALUES[k]) continue;
    if (/^border(Top|Right|Bottom|Left)$/.test(k) && String(v).startsWith('0px none')) continue;
    if (k === 'outline' && String(v).includes('none 0px')) continue;
    if (noTrans && (k === 'transitionProperty' || k === 'transitionTimingFunction')) continue;
    out[k] = v;
  }
  return out;
}

export function compactStylesAudit(raw) {
  const grouped = new Map();
  for (const el of raw.elements || []) {
    const cls = typeof el.className === 'string'
      ? el.className.trim().split(/\s+/).filter(Boolean).slice(0, 3).join('.')
      : '';
    const key = el.parityId
      ? `[data-parity-id="${el.parityId}"]`
      : el.id
        ? `${el.tag}#${el.id}`
        : cls
          ? `${el.tag}.${cls}`
          : el.tag || 'div';

    if (!grouped.has(key)) {
      grouped.set(key, {
        key,
        count: 1,
        rect: el.rect,
        texts: el.text ? [el.text.slice(0, 120)] : [],
        style: stripDefaultStyles(el.style),
        ...(el.before ? { before: { content: el.before.content, style: stripDefaultStyles(el.before.style) } } : {}),
        ...(el.after ? { after: { content: el.after.content, style: stripDefaultStyles(el.after.style) } } : {}),
      });
    } else {
      const entry = grouped.get(key);
      entry.count++;
      if (el.text && entry.texts.length < 4 && !entry.texts.includes(el.text.slice(0, 120))) {
        entry.texts.push(el.text.slice(0, 120));
      }
    }
  }

  const loadedFonts = [...new Set(
    (raw.fonts || [])
      .filter((f) => f.status === 'loaded')
      .map((f) => `${f.family} | ${f.weight} | ${f.style}`),
  )];

  const mediaQueries = [...new Set(raw.cssom?.media || [])];
  const keyframeNames = [...new Set(
    (raw.cssom?.keyframes || []).map((k) => {
      const m = String(k).match(/@keyframes\s+([^\s{]+)/);
      return m ? m[1] : String(k).slice(0, 40);
    }),
  )];

  return {
    capturedAt: raw.capturedAt || new Date().toISOString(),
    url: raw.url || '',
    visibleElementCount: raw.visibleElementCount ?? (raw.elements?.length || 0),
    uniqueStyleGroups: grouped.size,
    katexCount: raw.katexCount || 0,
    canvasCount: raw.canvasCount || 0,
    cssVars: raw.cssVars || {},
    loadedFonts,
    mediaQueries,
    keyframeNames,
    specialRulesCount: raw.cssom?.specialRules?.length || 0,
    groups: [...grouped.values()],
  };
}

export function emitCssSkeleton(compact, labId = 'demo') {
  const varsLines = Object.entries(compact.cssVars || {})
    .map(([k, v]) => `  ${k}: ${v};`)
    .join('\n');

  const lines = [
    `/* 自动生成的 ${labId} 初始样式骨架（源自 exact_styles_compact.json） */`,
    `@import "../shared/styles/lab-fonts.css";`,
    `@import "../shared/styles/lab-reset.css";`,
    '',
    `.lab-${labId}-root {`,
    varsLines || '  /* 暂无全局 CSS 变量 */',
    `  width: 100vw;`,
    `  height: 100vh;`,
    `  overflow: hidden;`,
    `}`,
    '',
    `/* 已检测到的关键样式组（共 ${compact.groups.length} 组，按需微调状态规则） */`,
  ];

  for (const g of compact.groups.slice(0, 40)) {
    const sel = g.key.startsWith('[') ? `.lab-${labId}-root ${g.key}` : `.lab-${labId}-root ${g.key}`;
    const props = Object.entries(g.style || {})
      .slice(0, 14)
      .map(([k, v]) => `  ${k.replace(/[A-Z]/g, (m) => `-${m.toLowerCase()}`)}: ${v};`)
      .join('\n');
    if (props) {
      lines.push(`${sel} {\n${props}\n}`);
    }
  }
  return `${lines.join('\n\n')}\n`;
}

function main() {
  const args = parseArgs(process.argv);
  const inputPath = args.input || (args.lab ? path.join('doc', args.lab, 'assets', 'ref_detail', 'exact_styles_audit.json') : '');
  if (!inputPath || !fs.existsSync(inputPath)) {
    console.error('用法: compact-styles.mjs --input <exact_styles_audit.json> [--out <compact.json>] [--emit-css <skeleton.css>] [--lab <labId>]');
    process.exit(2);
  }

  const rawText = fs.readFileSync(inputPath, 'utf8');
  const raw = JSON.parse(rawText);
  const compact = compactStylesAudit(raw);
  const compactText = JSON.stringify(compact, null, 2);

  const outPath = args.out || path.join(path.dirname(inputPath), 'exact_styles_compact.json');
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.writeFileSync(outPath, compactText, 'utf8');

  if (args['emit-css']) {
    const cssText = emitCssSkeleton(compact, args.lab || 'lab');
    fs.mkdirSync(path.dirname(args['emit-css']), { recursive: true });
    fs.writeFileSync(args['emit-css'], cssText, 'utf8');
  }

  const ratio = ((1 - compactText.length / Math.max(1, rawText.length)) * 100).toFixed(1);
  console.log(
    JSON.stringify(
      {
        inputBytes: rawText.length,
        outputBytes: compactText.length,
        savedPercent: `${ratio}%`,
        visibleElements: compact.visibleElementCount,
        uniqueGroups: compact.uniqueStyleGroups,
        outPath,
      },
      null,
      2,
    ),
  );
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  main();
}
