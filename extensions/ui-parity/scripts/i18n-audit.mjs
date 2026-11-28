#!/usr/bin/env node
/**
 * 国际化硬编码中文一键扫描器（替代每次手写临时 Python 扫描脚本）。
 * 扫描 src/labs/<labId> 下的 .ts/.tsx 文件，自动排除 i18n/、data/、presets/、__tests__/ 与注释行。
 *
 * 用法：
 *   node scripts/parity/i18n-audit.mjs --lab <labId>
 */

import fs from 'node:fs';
import path from 'node:path';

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

const EXCLUDE_DIRS = new Set(['i18n', 'data', 'presets', '__tests__']);
const HAN_RE = /[\u4e00-\u9fff]/;

function stripComments(source) {
  // 去掉块注释与单行注释（保留字符串字面量）
  return source
    .replace(/\/\*[\s\S]*?\*\//g, (m) => m.replace(/[^\n]/g, ' '))
    .replace(/(^|[^:\\])\/\/.*$/gm, '$1');
}

function walk(dir, includeTs = false, out = []) {
  if (!fs.existsSync(dir)) return out;
  for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
    if (ent.name.startsWith('.')) continue;
    const full = path.join(dir, ent.name);
    if (ent.isDirectory()) {
      if (EXCLUDE_DIRS.has(ent.name)) continue;
      walk(full, includeTs, out);
    } else if ((includeTs ? /\.(ts|tsx)$/ : /\.tsx$/).test(ent.name) && !ent.name.endsWith('.spec.ts')) {
      out.push(full);
    }
  }
  return out;
}

function main() {
  const args = parseArgs(process.argv);
  const labId = args.lab;
  if (!labId) {
    console.error('用法: i18n-audit.mjs --lab <labId> [--all]');
    process.exit(2);
  }
  const rootDir = path.join('src', 'labs', labId);
  if (!fs.existsSync(rootDir)) {
    console.error(`目录不存在: ${rootDir}`);
    process.exit(1);
  }

  const files = walk(rootDir, Boolean(args.all));
  const hits = [];
  for (const fp of files) {
    const raw = fs.readFileSync(fp, 'utf8');
    const clean = stripComments(raw);
    const lines = clean.split('\n');
    lines.forEach((line, idx) => {
      if (!HAN_RE.test(line)) return;
      // 允许双语内联字面量对象（'zh-CN' / labelZh / zh）或显式双语三元分支
      if (/'zh-CN'\s*:|"zh-CN"\s*:|\b(labelZh|titleZh|textZh|nameZh|zh)\s*:|lang\s*===\s*['"]zh-CN['"]\s*\?/.test(line)) return;
      hits.push({ file: fp, line: idx + 1, snippet: line.trim().slice(0, 120) });
    });
  }

  console.log(JSON.stringify({ labId, scope: args.all ? 'all' : 'ui-tsx', scannedFiles: files.length, hardcodedChineseHits: hits.length, hits: hits.slice(0, 50) }, null, 2));
  process.exit(hits.length === 0 ? 0 : 1);
}

main();
