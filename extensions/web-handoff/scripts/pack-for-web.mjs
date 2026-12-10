#!/usr/bin/env node
/**
 * 将指定模块的规格文档、源码、错误输出与对比截图打包到 tmp/handoff/<scope>/
 * 供网页端长上下文大模型快速生成首版实现或批量修复。
 *
 * 用法：
 *   node pack-for-web.mjs --scope <id> --src <dir1,dir2> --doc <docDir> [--allow "<p1,p2>"] [--check-cmd "<cmd>"] [--mode auto|init|fix] [--run-check]
 *   node pack-for-web.mjs --lab <id> [--mode auto|init|fix] [--run-check]   # 兼容模式
 */

import fs from 'node:fs';
import path from 'node:path';
import { execSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = process.cwd();
const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));

async function loadOptionalParityHelpers() {
  const candidates = [
    SCRIPT_DIR,
    path.resolve(SCRIPT_DIR, '../../ui-parity/scripts'),
    path.join(ROOT, 'scripts/parity'),
    path.join(ROOT, '.agents/kit/extensions/ui-parity/scripts'),
  ];
  let compactStylesAudit = null;
  let buildContactSheets = null;
  for (const dir of candidates) {
    if (!compactStylesAudit && fs.existsSync(path.join(dir, 'compact-styles.mjs'))) {
      try {
        const mod = await import(pathToFileURL(path.join(dir, 'compact-styles.mjs')).href);
        if (typeof mod.compactStylesAudit === 'function') compactStylesAudit = mod.compactStylesAudit;
      } catch {
        // 可选依赖，忽略
      }
    }
    if (!buildContactSheets && fs.existsSync(path.join(dir, 'make-contact-sheet.mjs'))) {
      try {
        const mod = await import(pathToFileURL(path.join(dir, 'make-contact-sheet.mjs')).href);
        if (typeof mod.buildContactSheets === 'function') buildContactSheets = mod.buildContactSheets;
      } catch {
        // 可选依赖，忽略
      }
    }
  }
  return { compactStylesAudit, buildContactSheets };
}

function parseArgs(argv) {
  const args = {
    scope: '',
    lab: '',
    src: '',
    doc: '',
    out: '',
    allow: '',
    checkCmd: '',
    shotsRef: '',
    shotsLocal: '',
    shotsDiff: '',
    mode: 'auto',
    runCheck: false,
    maxShots: 12,
    includeStylesJson: true,
  };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--scope' && argv[i + 1]) args.scope = argv[++i];
    else if (k === '--lab' && argv[i + 1]) args.lab = argv[++i];
    else if (k === '--src' && argv[i + 1]) args.src = argv[++i];
    else if (k === '--doc' && argv[i + 1]) args.doc = argv[++i];
    else if (k === '--out' && argv[i + 1]) args.out = argv[++i];
    else if (k === '--allow' && argv[i + 1]) args.allow = argv[++i];
    else if (k === '--check-cmd' && argv[i + 1]) args.checkCmd = argv[++i];
    else if (k === '--shots-ref' && argv[i + 1]) args.shotsRef = argv[++i];
    else if (k === '--shots-local' && argv[i + 1]) args.shotsLocal = argv[++i];
    else if (k === '--shots-diff' && argv[i + 1]) args.shotsDiff = argv[++i];
    else if (k === '--mode' && argv[i + 1]) args.mode = argv[++i];
    else if (k === '--run-check') args.runCheck = true;
    else if (k === '--max-shots' && argv[i + 1]) args.maxShots = Number(argv[++i]) || 12;
    else if (k === '--no-styles-json') args.includeStylesJson = false;
    else if (!k.startsWith('--') && !args.scope) args.scope = k;
  }
  return args;
}

function readJsonSafe(filePath) {
  try {
    return JSON.parse(fs.readFileSync(filePath, 'utf8'));
  } catch {
    return null;
  }
}

function readTextSafe(filePath, maxChars = 120000) {
  if (!filePath || !fs.existsSync(filePath)) return null;
  const content = fs.readFileSync(filePath, 'utf8');
  if (content.length <= maxChars) return content;
  return `${content.slice(0, maxChars)}\n\n... [已截断，原文件共 ${content.length} 字符，完整版见仓库路径 ${path.relative(ROOT, filePath)}]`;
}

function walkFiles(dir, exts = null) {
  const out = [];
  if (!dir || !fs.existsSync(dir)) return out;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.name.startsWith('.') || entry.name === 'node_modules' || entry.name === '__pycache__') continue;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      out.push(...walkFiles(full, exts));
    } else if (!exts || exts.includes(path.extname(entry.name).toLowerCase())) {
      out.push(full);
    }
  }
  return out.sort();
}

function ensureCleanDir(dir) {
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
}

function inferCheckCommand(explicitCmd) {
  if (explicitCmd) return explicitCmd;
  const pkgPath = path.join(ROOT, 'package.json');
  if (fs.existsSync(pkgPath)) {
    try {
      const pkg = JSON.parse(fs.readFileSync(pkgPath, 'utf8'));
      const scripts = pkg.scripts || {};
      const mgr = fs.existsSync(path.join(ROOT, 'pnpm-lock.yaml'))
        ? 'pnpm'
        : fs.existsSync(path.join(ROOT, 'yarn.lock'))
          ? 'yarn'
          : 'npm';
      const run = (name) => (mgr === 'npm' && name !== 'test' ? `npm run ${name}` : `${mgr} ${name}`);
      const cmds = [];
      if (scripts.test) cmds.push(run('test'));
      if (scripts.build) cmds.push(run('build'));
      if (cmds.length > 0) return cmds.join(' && ');
    } catch {
      // 忽略
    }
  }
  if (fs.existsSync(path.join(ROOT, 'pyproject.toml'))) return 'python3 -m pytest';
  return '';
}

function runLocalCheck(checkCmd) {
  if (!checkCmd) return '';
  try {
    const output = execSync(checkCmd, {
      cwd: ROOT,
      encoding: 'utf8',
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    return `### ${checkCmd} (PASS)\n\`\`\`\n${output.trim().slice(-4000)}\n\`\`\``;
  } catch (err) {
    const stdout = err.stdout ? String(err.stdout) : '';
    const stderr = err.stderr ? String(err.stderr) : '';
    return `### ${checkCmd} (FAILED, exit=${err.status ?? 1})\n\`\`\`\n${(stdout + '\n' + stderr).trim().slice(-8000)}\n\`\`\``;
  }
}

function summarizeStyleDiff(diffPath) {
  const data = readJsonSafe(diffPath);
  if (!data) return null;
  const items = Array.isArray(data)
    ? data
    : data.failures || data.diffs || data.items || data.mismatches || [];
  const total = Array.isArray(items) ? items.length : 0;
  const top = Array.isArray(items) ? items.slice(0, 60) : data;
  return JSON.stringify(
    {
      summary: data.summary ?? { totalDiffItems: total, shown: Array.isArray(top) ? top.length : 'all' },
      topRootCauses: data.topRootCauses || undefined,
      topDiffs: top,
    },
    null,
    2,
  );
}

function copyScreenshots({ refDir, exactDir, diffDir, mode, outDir, maxShots, buildContactSheets }) {
  const shotsDir = path.join(outDir, '02_screenshots');
  fs.mkdirSync(shotsDir, { recursive: true });
  const copied = [];

  if (mode === 'init') {
    const origFiles = walkFiles(refDir, ['.png']).filter((f) => path.basename(f).startsWith('orig_'));
    for (const f of origFiles.slice(0, maxShots)) {
      fs.copyFileSync(f, path.join(shotsDir, path.basename(f)));
      copied.push(path.basename(f));
    }
    return copied;
  }

  const summaryPath = diffDir ? path.join(diffDir, 'pixel_diff_summary.json') : '';
  const summary = readJsonSafe(summaryPath);
  let scenes = [];
  if (summary && Array.isArray(summary.results)) {
    const scoreScene = (r) =>
      (r.pass === false ? 100 : 0) +
      (r.canvasPass === false ? 50 : 0) +
      (1 - (r.canvasMetrics?.structuralSSIM ?? 1)) * 20 +
      Math.min(10, (r.canvasMetrics?.nonBlackLumDelta ?? 0) / 10) +
      (r.diffRatio ?? 0) * 100;
    scenes = [...summary.results]
      .filter((r) => r.pass === false || r.passed === false || r.canvasPass === false || (typeof r.diffRatio === 'number' && r.diffRatio > 0))
      .sort((a, b) => scoreScene(b) - scoreScene(a))
      .map((r) => r.scene)
      .filter(Boolean);
  }
  if (scenes.length === 0 && diffDir) {
    const diffPngs = walkFiles(diffDir, ['.png']).filter((f) => path.basename(f).startsWith('diff_'));
    scenes = diffPngs.map((f) => path.basename(f).replace(/^diff_/, '').replace(/\.png$/, ''));
  }

  const maxScenes = Math.max(1, Math.floor(maxShots / 3));
  for (const scene of scenes.slice(0, maxScenes)) {
    for (const [dir, prefix] of [
      [refDir, 'orig_'],
      [exactDir, 'exact_'],
      [diffDir, 'diff_'],
    ]) {
      if (!dir) continue;
      const src = path.join(dir, `${prefix}${scene}.png`);
      if (fs.existsSync(src)) {
        fs.copyFileSync(src, path.join(shotsDir, `${prefix}${scene}.png`));
        copied.push(`${prefix}${scene}.png`);
      }
    }
  }

  if (copied.length === 0 && refDir) {
    const origFiles = walkFiles(refDir, ['.png']).filter((f) => path.basename(f).startsWith('orig_'));
    for (const f of origFiles.slice(0, maxShots)) {
      fs.copyFileSync(f, path.join(shotsDir, path.basename(f)));
      copied.push(path.basename(f));
    }
  }

  if (mode === 'fix' && copied.length > 0 && typeof buildContactSheets === 'function' && refDir && exactDir && diffDir) {
    try {
      const sheets = buildContactSheets({
        refDir,
        localDir: exactDir,
        diffDir,
        outDir: shotsDir,
        scenes: scenes.slice(0, Math.min(8, scenes.length)),
        perSheet: 4,
        thumbW: 480,
      });
      for (const s of sheets) copied.push(path.basename(s.file));
    } catch {
      // 忽略拼图异常
    }
  }

  return copied;
}

function buildPrompt({ scopeId, allowList, mode, hasGitHub, checkReport, copiedShots, srcDirs, docDir }) {
  const allowDesc = allowList.join('`、`');
  const firstAllow = allowList[0] || `src/${scopeId}/`;
  const taskDesc =
    mode === 'init'
      ? `请基于本次附带的上下文包（\`01_context_bundle.md\`）与截图（\`02_screenshots/\`），为模块 **${scopeId}** 生成完整的首版源码、规格说明与单元测试：
- 目标源码目录：\`${srcDirs.join('`、`')}\`
- 目标文档目录：\`${docDir || `docs/${scopeId}`}\``
      : `请基于 \`01_context_bundle.md\` 中的当前源码、构建/测试报错、差异摘要以及 \`02_screenshots/\` 对比图，**本轮一次性批量修复所有构建报错、契约偏差与视觉问题**。
要求：
- 严格遵循上下文中的规格与接口契约，不破坏无关模块；
- 只输出**有改动的新建或完整替换文件**，禁止省略文件内容（严禁写 \`// ... 其余代码省略\`）。`;

  return `# Web Handoff 网页大模型交接指令（${scopeId} / ${mode === 'init' ? '首轮实现' : '批量修复'}）

> 仓库地址：${hasGitHub ? `\`${hasGitHub}\`` : '本地上下文包'}。请结合 \`01_context_bundle.md\` 与附带截图执行。

## 一、本次任务
${taskDesc}

## 二、硬性约束
1. **以实测与契约为准**：禁止凭猜测编造样式、接口字段或测试结果。
2. **目录隔离**：仅修改允许范围内的文件，不擅自改动全局入口或无关共享文件。
3. **零省略完整输出**：每个修改/新建文件必须输出**完整代码**，以便本地脚本一键落盘。

## 三、强制输出格式（供本地 \`apply-handoff.mjs\` 一键落盘）
请把所有要写入仓库的文件严格包裹在以下分隔标记中（相对仓库根目录正斜杠路径）：

\`\`\`text
=== FILE: ${firstAllow.replace(/\/$/, '')}/example.ts ===
(完整文件内容)
=== END FILE ===
\`\`\`

> 允许写入前缀：\`${allowDesc}\`
> 不要把多个 \`=== FILE: ... ===\` 块嵌套在同一个外层 markdown 代码块里。

${copiedShots.length > 0 ? `## 四、本次附带截图（共 ${copiedShots.length} 张）\n${copiedShots.map((s) => `- \`${s}\``).join('\n')}\n` : ''}
${checkReport ? `## 五、本地最近一次检查输出\n${checkReport}\n` : ''}`;
}

async function main() {
  const args = parseArgs(process.argv);
  const scopeId = (args.scope || args.lab || '').trim();
  if (!scopeId) {
    console.error('用法: node pack-for-web.mjs --scope <id> --src <dir1,dir2> --doc <docDir> [--allow "<p1,p2>"] [--check-cmd "<cmd>"] [--mode auto|init|fix] [--run-check]');
    console.error('兼容模式: --lab <id>');
    process.exit(1);
  }

  const isLegacyLab = Boolean(args.lab && !args.src && !args.doc);
  const srcRels = args.src
    ? args.src.split(',').map((s) => s.trim()).filter(Boolean)
    : isLegacyLab
      ? [`src/labs/${scopeId}`]
      : [`src/${scopeId}`];
  const docRel = args.doc || (isLegacyLab ? `doc/${scopeId}` : `docs/${scopeId}`);
  const allowList = args.allow
    ? args.allow.split(',').map((s) => s.trim()).filter(Boolean)
    : args.lab
      ? [`src/labs/${scopeId}/`, `doc/${scopeId}/`, `public/labs/${scopeId}/`, 'src/labs/registry/']
      : [...srcRels.map((s) => (s.endsWith('/') ? s : `${s}/`)), docRel.endsWith('/') ? docRel : `${docRel}/`];

  const srcFiles = srcRels.flatMap((rel) => walkFiles(path.join(ROOT, rel), ['.ts', '.tsx', '.js', '.jsx', '.py', '.dart', '.css', '.json']));
  const docFiles = walkFiles(path.join(ROOT, docRel), ['.md', '.json', '.yaml', '.yml']);
  const mode = args.mode === 'auto' ? (srcFiles.length === 0 ? 'init' : 'fix') : args.mode;

  const refDir = args.shotsRef ? path.resolve(ROOT, args.shotsRef) : path.join(ROOT, docRel, 'assets', 'ref_detail');
  const exactDir = args.shotsLocal ? path.resolve(ROOT, args.shotsLocal) : path.join(ROOT, docRel, 'assets', 'exact_ui');
  const diffDir = args.shotsDiff ? path.resolve(ROOT, args.shotsDiff) : path.join(ROOT, docRel, 'assets', 'diff');

  let gitRemote = '';
  try {
    gitRemote = execSync('git remote get-url origin', { cwd: ROOT, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
  } catch {
    gitRemote = '';
  }

  const outDir = args.out ? path.resolve(ROOT, args.out) : path.join(ROOT, 'tmp', 'handoff', scopeId);
  ensureCleanDir(outDir);

  const checkCmd = inferCheckCommand(args.checkCmd);
  let checkReport = '';
  if (args.runCheck && checkCmd) {
    console.log(`[pack-for-web] 正在运行检查：${checkCmd} ...`);
    checkReport = runLocalCheck(checkCmd);
  }

  const { compactStylesAudit, buildContactSheets } = await loadOptionalParityHelpers();
  const copiedShots = copyScreenshots({
    refDir,
    exactDir,
    diffDir,
    mode,
    outDir,
    maxShots: args.maxShots,
    buildContactSheets,
  });

  const bundleParts = [];
  bundleParts.push(`# Context Bundle: ${scopeId} (${mode})\n`);

  if (args.includeStylesJson && fs.existsSync(refDir)) {
    const compactPath = path.join(refDir, 'exact_styles_compact.json');
    const rawAuditPath = path.join(refDir, 'exact_styles_audit.json');
    if (!fs.existsSync(compactPath) && fs.existsSync(rawAuditPath) && typeof compactStylesAudit === 'function') {
      const rawAudit = readJsonSafe(rawAuditPath);
      if (rawAudit) {
        const compactObj = compactStylesAudit(rawAudit);
        bundleParts.push(
          `## FILE: ${path.relative(ROOT, compactPath)} (auto-compacted)\n\`\`\`json\n${JSON.stringify(compactObj, null, 2)}\n\`\`\`\n`,
        );
      }
    }
  }

  for (const fp of docFiles) {
    const base = path.basename(fp);
    if (base === 'exact_styles_audit.json' || base === 'style_diff.json' || base === 'pixel_diff_summary.json') continue;
    const content = readTextSafe(fp, 100000);
    if (content) {
      const rel = path.relative(ROOT, fp);
      const ext = path.extname(fp).slice(1) || 'txt';
      bundleParts.push(`## FILE: ${rel}\n\`\`\`${ext}\n${content}\n\`\`\`\n`);
    }
  }

  if (mode === 'fix') {
    const styleDiffSummary = summarizeStyleDiff(path.join(diffDir, 'style_diff.json'));
    if (styleDiffSummary) {
      bundleParts.push(`## 样式差分摘要 (style_diff.json)\n\`\`\`json\n${styleDiffSummary}\n\`\`\`\n`);
    }
    const pixelSummary = readTextSafe(path.join(diffDir, 'pixel_diff_summary.json'), 30000);
    if (pixelSummary) {
      bundleParts.push(`## 像素差分摘要 (pixel_diff_summary.json)\n\`\`\`json\n${pixelSummary}\n\`\`\`\n`);
    }
    for (const fp of srcFiles) {
      const content = readTextSafe(fp, 60000);
      if (content) {
        const rel = path.relative(ROOT, fp);
        const ext = path.extname(fp).slice(1) || 'txt';
        bundleParts.push(`## FILE: ${rel}\n\`\`\`${ext}\n${content}\n\`\`\`\n`);
      }
    }
  }

  if (checkReport) {
    bundleParts.push(`## 本地构建与测试输出\n${checkReport}\n`);
  }

  const promptText = buildPrompt({
    scopeId,
    allowList,
    mode,
    hasGitHub: gitRemote,
    checkReport,
    copiedShots,
    srcDirs: srcRels,
    docDir: docRel,
  });

  fs.writeFileSync(path.join(outDir, '00_prompt.md'), promptText, 'utf8');
  fs.writeFileSync(path.join(outDir, '01_context_bundle.md'), bundleParts.join('\n'), 'utf8');

  const bundleSizeKB = (fs.statSync(path.join(outDir, '01_context_bundle.md')).size / 1024).toFixed(1);
  console.log(`\n[pack-for-web] 打包完成！`);
  console.log(`  作用域  : ${scopeId}`);
  console.log(`  模式    : ${mode}`);
  console.log(`  输出目录: ${path.relative(ROOT, outDir)}`);
  console.log(`  Prompt  : ${path.relative(ROOT, path.join(outDir, '00_prompt.md'))}`);
  console.log(`  上下文包: ${path.relative(ROOT, path.join(outDir, '01_context_bundle.md'))} (${bundleSizeKB} KB)`);
  console.log(`  截图数  : ${copiedShots.length} 张`);
  console.log(`\n下一步落盘：`);
  console.log(`  pbpaste | node apply-handoff.mjs --allow "${allowList.join(',')}"${checkCmd ? ` --check-cmd "${checkCmd}"` : ''} --verify\n`);
}

main().catch((err) => {
  console.error('[pack-for-web] 执行异常:', err);
  process.exit(1);
});
