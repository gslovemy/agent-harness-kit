#!/usr/bin/env node
/**
 * 采集完整性自检脚本（Gate A 辅助）：扫描 doc/<labId>/assets/ref_detail/，生成 coverage_report.md。
 *
 * 用法：
 *   node scripts/parity/coverage-report.mjs --lab <labId>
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

function readJsonIfExists(p) {
  if (!fs.existsSync(p)) return null;
  try { return JSON.parse(fs.readFileSync(p, 'utf8')); } catch { return null; }
}

function main() {
  const args = parseArgs(process.argv);
  const labId = args.lab;
  if (!labId) {
    console.error('用法: coverage-report.mjs --lab <labId>');
    process.exit(2);
  }

  const refDir = path.join('doc', labId, 'assets', 'ref_detail');
  if (!fs.existsSync(refDir)) {
    console.error(`目录不存在: ${refDir}`);
    process.exit(1);
  }

  const meta = readJsonIfExists(path.join(refDir, 'ref_meta.json'));
  const styles = readJsonIfExists(path.join(refDir, 'exact_styles_audit.json'));
  const interactions = readJsonIfExists(path.join(refDir, 'interaction_inventory.json'));
  const origShots = fs.readdirSync(refDir).filter((f) => f.startsWith('orig_') && f.endsWith('.png')).sort();
  const motionDirs = fs
    .readdirSync(refDir)
    .filter((f) => f.startsWith('motion_') && fs.statSync(path.join(refDir, f)).isDirectory())
    .sort();
  const extraMeta = readJsonIfExists(path.join(refDir, 'coverage_meta.json')) || {};
  const lookdev3d = readJsonIfExists(path.join(refDir, 'scene3d_lookdev.json'));

  const visibleCount = styles?.visibleElementCount ?? (styles?.elements?.length ?? 0);
  const interactionCount = interactions?.count ?? (interactions?.items?.length ?? 0);
  const loadedFonts = (styles?.fonts || []).filter((f) => f.status === 'loaded').length;
  const statesCount = extraMeta.statesCount ?? (interactions?.statesCount ?? 0);
  const animationsCount = extraMeta.animationsCount ?? motionDirs.length;
  const assetsCount = extraMeta.assetsCount ?? 0;
  const languagesCount = extraMeta.languagesCount ?? 0;
  const viewportsCount = extraMeta.viewportsCount ?? 0;
  const is3dScene =
    Boolean(lookdev3d) ||
    (styles?.webglCanvasCount ?? 0) > 0 ||
    extraMeta.is3d === true ||
    Boolean(meta?.assets?.some((a) => /three|OrbitControls|EffectComposer/i.test(String(a))));
  const hasOrbitShots = origShots.some((f) => /_orbit[LR]|_angle/i.test(f));
  const hasOpticsBaseline = Boolean(
    lookdev3d?.canvases?.some((c) => c.optics) ||
      (Array.isArray(lookdev3d?.scenes) && lookdev3d.scenes.some((s) => s.optics)),
  );
  const hasMotionProbe = Boolean(lookdev3d?.motionProbe || lookdev3d?.scenes?.some((s) => s.motionProbe));

  const warnings = [];
  if (!meta) warnings.push('缺少 ref_meta.json（基线元信息）');
  if (!styles) warnings.push('缺少 exact_styles_audit.json（全量样式导出）');
  if (!interactions) warnings.push('缺少 interaction_inventory.json（交互元素清点）');
  if (origShots.length === 0) warnings.push('未采集任何 orig_<scene>.png 参考截图');
  if (visibleCount === 0) warnings.push('可见元素数为 0');
  if (interactionCount === 0) warnings.push('交互元素数为 0');
  if (statesCount === 0) warnings.push('状态总数为 0');
  if (animationsCount === 0) warnings.push('动效条目数为 0');
  if (loadedFonts === 0) warnings.push('已加载字体条目数为 0');
  if (assetsCount === 0) warnings.push('素材条目数为 0');
  if (languagesCount === 0) warnings.push('语言数为 0');
  if (viewportsCount === 0) warnings.push('视口数为 0');
  if (is3dScene && !lookdev3d) warnings.push('检测到 Canvas/3D 场景但缺少 scene3d_lookdev.json（光学亮度/主色调色板/动效探针基线）');
  if (is3dScene && lookdev3d && !hasOpticsBaseline) warnings.push('scene3d_lookdev.json 缺少非黑主体光学基线 (optics: nonBlackMeanLum / highlightP95Lum / dominantPalette)');
  if (is3dScene && !hasOrbitShots) warnings.push('3D 场景缺少多视角旋转采集图（orig_*_orbitL.png / orig_*_orbitR.png），易漏检薄片/低模锯齿');
  if (is3dScene && !hasMotionProbe) warnings.push('3D 场景缺少静态/转动内部动效探针 (collect3DMotionProbeFn)');

  const md = [
    `# ${labId} 采集完整性自检报告（Gate A）`,
    '',
    `> 生成时间：${new Date().toISOString()}`,
    '',
    '| 指标 | 数值 | 状态 |',
    '| :--- | :---: | :---: |',
    `| 基线元信息 (\`ref_meta.json\`) | ${meta ? '已采集' : '缺失'} | ${meta ? 'PASS' : 'FAIL'} |`,
    `| 可见元素总数 | ${visibleCount} | ${visibleCount > 0 ? 'PASS' : 'FAIL'} |`,
    `| 交互元素总数 | ${interactionCount} | ${interactionCount > 0 ? 'PASS' : 'FAIL'} |`,
    `| 状态总数 | ${statesCount} | ${statesCount > 0 ? 'PASS' : 'FAIL'} |`,
    `| 参考截图场景键数 (\`orig_*.png\`) | ${origShots.length} | ${origShots.length > 0 ? 'PASS' : 'FAIL'} |`,
    `| 动效条目数 / 帧序列目录 (\`motion_*\`) | ${animationsCount} / ${motionDirs.length} | ${animationsCount > 0 && motionDirs.length > 0 ? 'PASS' : 'FAIL'} |`,
    `| 已加载字体条目数 | ${loadedFonts} | ${loadedFonts > 0 ? 'PASS' : 'FAIL'} |`,
    `| 素材条目数 | ${assetsCount} | ${assetsCount > 0 ? 'PASS' : 'FAIL'} |`,
    `| 语言数 | ${languagesCount} | ${languagesCount > 0 ? 'PASS' : 'FAIL'} |`,
    `| 视口数 | ${viewportsCount} | ${viewportsCount > 0 ? 'PASS' : 'FAIL'} |`,
    ...(is3dScene
      ? [
          `| 3D LookDev 光学基线 (\`scene3d_lookdev.json\`) | ${hasOpticsBaseline ? '已采集' : '缺失'} | ${hasOpticsBaseline ? 'PASS' : 'FAIL'} |`,
          `| 3D 多角度旋转截图 (\`orig_*_orbitL/R\`) | ${hasOrbitShots ? '已采集' : '缺失'} | ${hasOrbitShots ? 'PASS' : 'FAIL'} |`,
          `| 3D 内部动效探针 (\`motionProbe\`) | ${hasMotionProbe ? '已采集' : '缺失'} | ${hasMotionProbe ? 'PASS' : 'FAIL'} |`,
        ]
      : []),
    '',
    '## 场景键列表',
    ...(origShots.length ? origShots.map((f) => `- \`${f.slice('orig_'.length, -'.png'.length)}\` (${f})`) : ['- （无）']),
    '',
    '## 缺失与告警',
    ...(warnings.length ? warnings.map((w) => `- ${w}`) : ['- 无']),
    '',
  ].join('\n');

  const outPath = path.join(refDir, 'coverage_report.md');
  fs.writeFileSync(outPath, md);
  console.log(`已生成: ${outPath}（告警数: ${warnings.length}）`);
  process.exit(warnings.length === 0 ? 0 : 1);
}

main();
