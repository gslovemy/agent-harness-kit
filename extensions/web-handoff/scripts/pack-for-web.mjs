#!/usr/bin/env node
/**
 * 将指定实验的采集数据、源码、报错与差异图打包到 tmp/handoff/<labId>/
 * 供 Gemini 网页版（搭配 GitHub 导入或直接拖拽上传）快速开发与批量修复。
 *
 * 用法：
 *   node scripts/parity/pack-for-web.mjs --lab <labId> [--mode auto|init|fix] [--run-check] [--max-shots 12]
 */

import fs from 'node:fs';
import path from 'node:path';
import { execSync } from 'node:child_process';
import { compactStylesAudit } from './compact-styles.mjs';
import { buildContactSheets } from './make-contact-sheet.mjs';

const ROOT = process.cwd();

function parseArgs(argv) {
  const args = {
    lab: '',
    mode: 'auto',
    runCheck: false,
    maxShots: 12,
    includeStylesJson: true,
  };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--lab' && argv[i + 1]) args.lab = argv[++i];
    else if (k === '--mode' && argv[i + 1]) args.mode = argv[++i];
    else if (k === '--run-check') args.runCheck = true;
    else if (k === '--max-shots' && argv[i + 1]) args.maxShots = Number(argv[++i]) || 12;
    else if (k === '--no-styles-json') args.includeStylesJson = false;
    else if (!k.startsWith('--') && !args.lab) args.lab = k;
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
  if (!fs.existsSync(filePath)) return null;
  const content = fs.readFileSync(filePath, 'utf8');
  if (content.length <= maxChars) return content;
  return `${content.slice(0, maxChars)}\n\n... [已截断，原文件共 ${content.length} 字符，完整版见仓库路径 ${path.relative(ROOT, filePath)}]`;
}

function walkFiles(dir, exts = null) {
  const out = [];
  if (!fs.existsSync(dir)) return out;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.name.startsWith('.') || entry.name === 'node_modules') continue;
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

function runLocalCheck() {
  const sections = [];
  for (const cmd of ['pnpm test', 'pnpm build']) {
    try {
      const output = execSync(cmd, {
        cwd: ROOT,
        encoding: 'utf8',
        stdio: ['ignore', 'pipe', 'pipe'],
      });
      sections.push(`### ${cmd} (PASS)\n\`\`\`\n${output.trim().slice(-4000)}\n\`\`\``);
    } catch (err) {
      const stdout = err.stdout ? String(err.stdout) : '';
      const stderr = err.stderr ? String(err.stderr) : '';
      sections.push(
        `### ${cmd} (FAILED, exit=${err.status ?? 1})\n\`\`\`\n${(stdout + '\n' + stderr).trim().slice(-8000)}\n\`\`\``
      );
    }
  }
  return sections.join('\n\n');
}

function summarizeStyleDiff(diffPath) {
  const data = readJsonSafe(diffPath);
  if (!data) return null;
  // 兼容数组或含 failures/diffs 字段的对象
  const items = Array.isArray(data)
    ? data
    : data.failures || data.diffs || data.items || data.mismatches || [];
  const total = Array.isArray(items) ? items.length : 0;
  const top = Array.isArray(items) ? items.slice(0, 60) : data;
  return JSON.stringify(
    {
      summary: data.summary ?? { totalDiffItems: total, shown: Array.isArray(top) ? top.length : 'all' },
      topDiffs: top,
    },
    null,
    2
  );
}

function copyScreenshots(labId, mode, outDir, maxShots) {
  const shotsDir = path.join(outDir, '02_screenshots');
  fs.mkdirSync(shotsDir, { recursive: true });

  const refDir = path.join(ROOT, 'doc', labId, 'assets', 'ref_detail');
  const exactDir = path.join(ROOT, 'doc', labId, 'assets', 'exact_ui');
  const diffDir = path.join(ROOT, 'doc', labId, 'assets', 'diff');

  const copied = [];

  if (mode === 'init') {
    const origFiles = walkFiles(refDir, ['.png']).filter((f) => path.basename(f).startsWith('orig_'));
    for (const f of origFiles.slice(0, maxShots)) {
      const dest = path.join(shotsDir, path.basename(f));
      fs.copyFileSync(f, dest);
      copied.push(path.basename(f));
    }
    return copied;
  }

  // fix 模式：优先根据 pixel_diff_summary.json 挑选差异最大的场景，同时拷 orig / exact / diff
  const summaryPath = path.join(diffDir, 'pixel_diff_summary.json');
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

  if (scenes.length === 0) {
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
      const src = path.join(dir, `${prefix}${scene}.png`);
      if (fs.existsSync(src)) {
        fs.copyFileSync(src, path.join(shotsDir, `${prefix}${scene}.png`));
        copied.push(`${prefix}${scene}.png`);
      }
    }
  }

  // 如果还没有 diff 图，退回拷贝 orig 图
  if (copied.length === 0) {
    const origFiles = walkFiles(refDir, ['.png']).filter((f) => path.basename(f).startsWith('orig_'));
    for (const f of origFiles.slice(0, maxShots)) {
      fs.copyFileSync(f, path.join(shotsDir, path.basename(f)));
      copied.push(path.basename(f));
    }
  }

  if (mode === 'fix' && copied.length > 0) {
    // 额外生成横排三联拼图（orig | exact | diff），便于网页版单图浏览多场景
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
      for (const s of sheets) {
        copied.push(path.basename(s.file));
      }
    } catch {
      // 忽略拼图异常，不影响基础单图打包
    }
  }

  return copied;
}

function buildPrompt({ labId, toolInfo, mode, hasGitHub, checkReport, copiedShots }) {
  const subject = toolInfo?.subject || '<subject>';
  const title = toolInfo?.title || toolInfo?.shortTitle || labId;
  const routePath = toolInfo?.path || `/labs/${labId}`;

  const taskDesc =
    mode === 'init'
      ? `请基于本次附带的采集数据（\`01_context_bundle.md\`）与参考截图（\`02_screenshots/\`），为实验 **${title}（\`${labId}\`，学科 \`${subject}\`，路由 \`${routePath}\`）** 一次性完成：
1. 生成唯一细节基准文档 \`doc/${labId}/${labId}_detail_spec.md\` 与学科规格文档 \`doc/${labId}/01_${subject}_spec.md\`；
2. 生成完整可编译、可运行的首版源码（目录 \`src/labs/${labId}/\`）：
   - \`types.ts\`、\`presets/\`、\`solver/\`（零 DOM/React 依赖）、\`store/\`、\`i18n/dict.ts\`
   - \`${labId}.css\`（根容器 \`.lab-${labId}-root\`，所有 class 与 \`@keyframes\` 带 \`${labId}-\` 前缀，禁止裸写全局标签选择器）
   - 2D/3D 场景与 UI 组件（关键元素标注 \`data-parity-id\`）
   - 单元测试 \`solver/__tests__/*.spec.ts\` 与 \`store/__tests__/*.spec.ts\`
3. 在所属学科路由注册表 \`src/labs/registry/${subject}.ts\` 中注册懒加载路由（严禁修改 \`src/App.tsx\`、\`src/index.css\`、\`src/data/tools.json\`）。`
      : `请基于 \`01_context_bundle.md\` 中的当前源码、编译/测试报错、样式差异摘要（\`style_diff.json\`）以及 \`02_screenshots/\` 中的 \`orig / exact / diff\` 对比截图，**本轮一次性批量修复所有构建报错、样式偏差与视觉问题**。
要求：
- 严格遵守 \`lab-detail-parity\` 容差，不“加戏”、不删减参考站原有效果；
- 只输出**有改动的新建或完整替换文件**，不要省略文件内容（禁止写 \`// ... 其余代码省略\`）。`;

  return `# WebULab → Gemini 网页版交接指令（${labId} / ${mode === 'init' ? '首轮建档与编码' : '批量修复'}）

> 仓库已同步至 GitHub${hasGitHub ? `（\`${hasGitHub}\`）` : ''}。你可以直接导入 GitHub 仓库读取工程背景，或直接阅读本次上传的 \`01_context_bundle.md\` 与截图。

## 一、本次任务
${taskDesc}

## 二、铁律红线
1. **严格按实测数据写样式与交互**：禁止凭截图猜测字号/色值，禁止按按钮名猜交互。
2. **样式与状态隔离**：所有自定义样式写在 \`src/labs/${labId}/${labId}.css\` 且限定在 \`.lab-${labId}-root\` 内，不修改全局 \`src/index.css\` / \`index.html\` / \`src/App.tsx\` / \`src/data/tools.json\`。
3. **文案与双语**：中英文原文以采集数据为准，写入 \`src/labs/${labId}/i18n/dict.ts\`。
4. **零省略完整输出**：每个修改/新建的文件必须输出**完整代码**，禁止使用省略号占位，以便本地一键落盘。

## 三、强制输出格式（供本地 \`apply-handoff.mjs\` 一键落盘）
请把所有要写入仓库的文件严格包裹在以下分隔标记中（路径使用相对仓库根目录的正斜杠路径）：

\`\`\`text
=== FILE: doc/${labId}/${labId}_detail_spec.md ===
(完整文件内容)
=== END FILE ===

=== FILE: src/labs/${labId}/types.ts ===
(完整文件内容)
=== END FILE ===
\`\`\`

> 注意：
> - 只允许输出 \`src/labs/${labId}/**\`、\`doc/${labId}/**\`、\`public/labs/${labId}/**\`、\`src/labs/registry/*.ts\` 路径下的文件；
> - 不要把多个 \`=== FILE: ... ===\` 嵌套在同一个大代码块里，直接按上面的块逐个输出即可。

${copiedShots.length > 0 ? `## 四、本次附带截图（共 ${copiedShots.length} 张）\n${copiedShots.map((s) => `- \`${s}\``).join('\n')}\n` : ''}
${checkReport ? `## 五、本地最近一次构建与测试输出\n${checkReport}\n` : ''}`;
}

function main() {
  const args = parseArgs(process.argv);
  if (!args.lab) {
    console.error('用法: node scripts/parity/pack-for-web.mjs --lab <labId> [--mode auto|init|fix] [--run-check]');
    process.exit(1);
  }

  const labId = args.lab.trim();
  const labSrcDir = path.join(ROOT, 'src', 'labs', labId);
  const labDocDir = path.join(ROOT, 'doc', labId);

  const srcFiles = walkFiles(labSrcDir, ['.ts', '.tsx', '.css', '.json']);
  const mode = args.mode === 'auto' ? (srcFiles.length === 0 ? 'init' : 'fix') : args.mode;

  const toolsJson = readJsonSafe(path.join(ROOT, 'src', 'data', 'tools.json')) || [];
  const toolInfo = Array.isArray(toolsJson) ? toolsJson.find((t) => t.id === labId) : null;

  let gitRemote = '';
  try {
    gitRemote = execSync('git remote get-url origin', { cwd: ROOT, encoding: 'utf8' }).trim();
  } catch {
    gitRemote = '';
  }

  const outDir = path.join(ROOT, 'tmp', 'handoff', labId);
  ensureCleanDir(outDir);

  let checkReport = '';
  if (args.runCheck) {
    console.log('[pack-for-web] 正在运行 pnpm test && pnpm build 采集最新报错...');
    checkReport = runLocalCheck();
  }

  const copiedShots = copyScreenshots(labId, mode, outDir, args.maxShots);

  // 组装单个合并上下文文件 01_context_bundle.md
  const bundleParts = [];
  bundleParts.push(`# Context Bundle: ${labId} (${mode})\n`);
  if (toolInfo) {
    bundleParts.push(`## tools.json 元信息\n\`\`\`json\n${JSON.stringify(toolInfo, null, 2)}\n\`\`\`\n`);
  }

  // 1. 文档与采集数据
  const docCandidates = [
    path.join(labDocDir, 'progress.md'),
    path.join(labDocDir, `${labId}_detail_spec.md`),
    path.join(labDocDir, 'assets_manifest.md'),
    path.join(labDocDir, 'assets', 'ref_detail', 'ref_meta.json'),
    path.join(labDocDir, 'assets', 'ref_detail', 'coverage_report.md'),
    path.join(labDocDir, 'assets', 'ref_detail', 'interaction_inventory.json'),
    path.join(labDocDir, 'assets', 'ref_detail', 'states_dump.json'),
    path.join(labDocDir, 'assets', 'parity_matrix.json'),
  ];

  // 自动包含 01_*_spec.md
  if (fs.existsSync(labDocDir)) {
    for (const name of fs.readdirSync(labDocDir)) {
      if (/^01_.*_spec\.md$/.test(name)) {
        docCandidates.push(path.join(labDocDir, name));
      }
    }
  }

  if (args.includeStylesJson) {
    const compactPath = path.join(labDocDir, 'assets', 'ref_detail', 'exact_styles_compact.json');
    const rawAuditPath = path.join(labDocDir, 'assets', 'ref_detail', 'exact_styles_audit.json');
    if (fs.existsSync(compactPath)) {
      docCandidates.push(compactPath);
    } else if (fs.existsSync(rawAuditPath)) {
      // 现场自动去噪压缩（从 1~2 MB 压至 ~30 KB），避免 100 KB 暴力截断丢失样式信息
      const rawAudit = readJsonSafe(rawAuditPath);
      if (rawAudit) {
        const compactObj = compactStylesAudit(rawAudit);
        bundleParts.push(
          `## FILE: doc/${labId}/assets/ref_detail/exact_styles_compact.json (auto-compacted)\n\`\`\`json\n${JSON.stringify(compactObj, null, 2)}\n\`\`\`\n`,
        );
      }
    }
  }

  // 自动附带 3D LookDev 采集数据（若存在）
  const lookdevPath = path.join(labDocDir, 'assets', 'ref_detail', 'scene3d_lookdev.json');
  if (fs.existsSync(lookdevPath)) {
    docCandidates.push(lookdevPath);
  }

  for (const fp of docCandidates) {
    const content = readTextSafe(fp, 100000);
    if (content) {
      const rel = path.relative(ROOT, fp);
      const ext = path.extname(fp).slice(1) || 'txt';
      bundleParts.push(`## FILE: ${rel}\n\`\`\`${ext}\n${content}\n\`\`\`\n`);
    }
  }

  // 2. 路由注册表示例（让网页版知道准确注册写法）
  const subject = toolInfo?.subject;
  const regFile = subject
    ? path.join(ROOT, 'src', 'labs', 'registry', `${['physics', 'chemistry', 'biology'].includes(subject) ? subject : 'other'}.ts`)
    : null;
  if (regFile && fs.existsSync(regFile)) {
    bundleParts.push(
      `## FILE: ${path.relative(ROOT, regFile)}\n\`\`\`ts\n${readTextSafe(regFile, 20000)}\n\`\`\`\n`
    );
  }

  // 3. fix 模式：附带当前实验源码与 diff 摘要
  if (mode === 'fix') {
    const styleDiffSummary = summarizeStyleDiff(path.join(labDocDir, 'assets', 'diff', 'style_diff.json'));
    if (styleDiffSummary) {
      bundleParts.push(`## 样式对拍超容差摘要 (style_diff.json)\n\`\`\`json\n${styleDiffSummary}\n\`\`\`\n`);
    }

    const pixelSummary = readTextSafe(path.join(labDocDir, 'assets', 'diff', 'pixel_diff_summary.json'), 30000);
    if (pixelSummary) {
      bundleParts.push(`## 像素差分摘要 (pixel_diff_summary.json)\n\`\`\`json\n${pixelSummary}\n\`\`\`\n`);
    }

    for (const fp of srcFiles) {
      const content = readTextSafe(fp, 60000);
      if (content) {
        const rel = path.relative(ROOT, fp);
        const ext = path.extname(fp).slice(1) || 'ts';
        bundleParts.push(`## FILE: ${rel}\n\`\`\`${ext}\n${content}\n\`\`\`\n`);
      }
    }
  }

  if (checkReport) {
    bundleParts.push(`## 本地构建与测试输出\n${checkReport}\n`);
  }

  const promptText = buildPrompt({
    labId,
    toolInfo,
    mode,
    hasGitHub: gitRemote,
    checkReport,
    copiedShots,
  });

  fs.writeFileSync(path.join(outDir, '00_prompt.md'), promptText, 'utf8');
  fs.writeFileSync(path.join(outDir, '01_context_bundle.md'), bundleParts.join('\n'), 'utf8');

  const bundleSizeKB = (fs.statSync(path.join(outDir, '01_context_bundle.md')).size / 1024).toFixed(1);
  console.log(`\n[pack-for-web] 打包完成！`);
  console.log(`  实验 ID : ${labId}`);
  console.log(`  模式    : ${mode}`);
  console.log(`  输出目录: ${path.relative(ROOT, outDir)}`);
  console.log(`  Prompt  : ${path.relative(ROOT, path.join(outDir, '00_prompt.md'))}`);
  console.log(`  上下文包: ${path.relative(ROOT, path.join(outDir, '01_context_bundle.md'))} (${bundleSizeKB} KB)`);
  console.log(`  截图数  : ${copiedShots.length} 张 (位于 02_screenshots/)`);
  console.log(`\n下一步：`);
  console.log(`  1. 打开 Gemini 网页版（推荐已导入 GitHub 仓库或打开专属 Gem）`);
  console.log(`  2. 上传 01_context_bundle.md 与 02_screenshots/ 里的截图，粘贴 00_prompt.md 内容发送`);
  console.log(`  3. 复制 Gemini 回复后，在本地执行：`);
  console.log(`     pbpaste | node scripts/parity/apply-handoff.mjs --lab ${labId} --verify\n`);
}

main();
