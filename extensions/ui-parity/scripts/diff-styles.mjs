#!/usr/bin/env node
/**
 * 全量样式机器对拍脚本：按 data-parity-id（或映射表）逐元素逐属性比对参考与本地的 exact_styles_audit.json。
 *
 * 用法：
 *   node scripts/parity/diff-styles.mjs --ref <ref_styles.json> --local <local_styles.json> --out <style_diff.json> [--layout-tol 0]
 */

import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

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

const STRICT_PROPS = [
  'fontFamily', 'fontSize', 'fontWeight', 'lineHeight', 'letterSpacing',
  'color', 'backgroundColor', 'backgroundImage',
  'borderTop', 'borderRight', 'borderBottom', 'borderLeft', 'borderRadius',
  'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft',
  'boxShadow', 'opacity', 'backdropFilter', 'cursor',
];

export function diffStyles(refData, localData, { layoutTol = 0 } = {}) {
  const refById = new Map();
  const localById = new Map();

  for (const el of refData.elements || []) {
    const key = el.parityId || el.path;
    refById.set(key, el);
  }
  for (const el of localData.elements || []) {
    const key = el.parityId || el.path;
    localById.set(key, el);
  }

  const missingInLocal = [];
  const extraInLocal = [];
  const mismatches = [];
  let checkedProps = 0;
  let passedProps = 0;

  for (const [key, refEl] of refById.entries()) {
    const locEl = localById.get(key);
    if (!locEl) {
      missingInLocal.push({ key, tag: refEl.tag, text: refEl.text });
      continue;
    }
    for (const dim of ['x', 'y', 'width', 'height']) {
      checkedProps++;
      const d = Math.abs((refEl.rect?.[dim] ?? 0) - (locEl.rect?.[dim] ?? 0));
      if (d <= layoutTol) passedProps++;
      else mismatches.push({ key, prop: `rect.${dim}`, ref: refEl.rect?.[dim], local: locEl.rect?.[dim], delta: d });
    }
    for (const prop of STRICT_PROPS) {
      checkedProps++;
      const rv = refEl.style?.[prop] ?? '';
      const lv = locEl.style?.[prop] ?? '';
      if (rv === lv) passedProps++;
      else mismatches.push({ key, prop, ref: rv, local: lv });
    }
    if (refEl.text) {
      checkedProps++;
      if (refEl.text === locEl.text) passedProps++;
      else mismatches.push({ key, prop: 'text', ref: refEl.text, local: locEl.text });
    }
  }

  for (const [key, locEl] of localById.entries()) {
    if (!refById.has(key)) extraInLocal.push({ key, tag: locEl.tag, text: locEl.text });
  }

  // 按属性聚类差异并提炼高频根因提示，避免 Agent 通读巨型扁平 mismatches 逐条治标
  const propMap = new Map();
  for (const m of mismatches) {
    const cur = propMap.get(m.prop) || { prop: m.prop, count: 0, samples: [] };
    cur.count++;
    if (cur.samples.length < 5) {
      cur.samples.push({ key: m.key, ref: m.ref, local: m.local, ...(m.delta !== undefined ? { delta: m.delta } : {}) });
    }
    propMap.set(m.prop, cur);
  }
  const groupedByProp = [...propMap.values()].sort((a, b) => b.count - a.count);

  const topRootCauses = [];
  const countOf = (p) => propMap.get(p)?.count || 0;
  if (countOf('fontFamily') + countOf('fontWeight') + countOf('fontSize') >= 5) {
    topRootCauses.push('高频字体/字重/字号差异：优先核查模块根容器字体栈声明、自托管字体加载状态与全局样式污染');
  }
  if (countOf('lineHeight') >= 3 || countOf('rect.y') >= 8) {
    topRootCauses.push('高频纵向位移/行高差异：优先核查模块根容器是否显式重置 line-height 及顶栏/容器高度');
  }
  if (countOf('rect.x') + countOf('rect.width') >= 8) {
    topRootCauses.push('高频横向布局/宽度差异：优先核查侧栏固定宽度、padding/gap 与响应式 @media 断点');
  }
  if (countOf('color') + countOf('backgroundColor') + countOf('backgroundImage') >= 6) {
    topRootCauses.push('高频配色/背景差异：优先核查根容器 CSS 变量主题 Token 与按钮激活态选择器权重');
  }

  const pass = missingInLocal.length === 0 && extraInLocal.length === 0 && mismatches.length === 0;
  return {
    generatedAt: new Date().toISOString(),
    pass,
    summary: {
      refElements: refById.size,
      localElements: localById.size,
      missingInLocal: missingInLocal.length,
      extraInLocal: extraInLocal.length,
      checkedProps,
      passedProps,
      failedProps: checkedProps - passedProps,
    },
    topRootCauses,
    groupedByProp,
    missingInLocal,
    extraInLocal,
    mismatches,
  };
}

function main() {
  const args = parseArgs(process.argv);
  if (!args.ref || !args.local || !args.out) {
    console.error('用法: diff-styles.mjs --ref <ref_styles.json> --local <local_styles.json> --out <style_diff.json> [--layout-tol 0]');
    process.exit(2);
  }
  const refData = JSON.parse(fs.readFileSync(args.ref, 'utf8'));
  const localData = JSON.parse(fs.readFileSync(args.local, 'utf8'));
  const result = diffStyles(refData, localData, { layoutTol: Number(args['layout-tol'] ?? 0) });

  fs.mkdirSync(path.dirname(args.out), { recursive: true });
  fs.writeFileSync(args.out, JSON.stringify(result, null, 2));
  console.log(
    JSON.stringify(
      {
        ...result.summary,
        topRootCauses: result.topRootCauses,
        topProps: result.groupedByProp.slice(0, 8).map((g) => ({ prop: g.prop, count: g.count })),
        ...(result.missingInLocal.length > 0 ? { missingSample: result.missingInLocal.slice(0, 3) } : {}),
        ...(result.extraInLocal.length > 0 ? { extraSample: result.extraInLocal.slice(0, 3) } : {}),
      },
      null,
      2,
    ),
  );
  process.exit(result.pass ? 0 : 1);
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  main();
}
