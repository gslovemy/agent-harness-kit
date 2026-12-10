#!/usr/bin/env node
/**
 * 采集完整性自检脚本（Gate A 辅助）：扫描参考采集目录并生成 coverage_report.md。
 *
 * 用法：
 *   node scripts/parity/coverage-report.mjs --ref <ref_dir> [--scope <name>] [--matrix <parity_matrix.json>]
 *   node scripts/parity/coverage-report.mjs --lab <scopeId>   # 兼容模式（默认 doc/<id>/assets/ref_detail）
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
  if (!p || !fs.existsSync(p)) return null;
  try { return JSON.parse(fs.readFileSync(p, 'utf8')); } catch { return null; }
}

function main() {
  const args = parseArgs(process.argv);
  const scopeId = args.scope || args.lab || '';
  const refDir = args.ref || (scopeId ? path.join('doc', scopeId, 'assets', 'ref_detail') : '');
  const label = scopeId || (refDir ? path.basename(path.resolve(refDir)) : '');
  if (!refDir) {
    console.error('用法: coverage-report.mjs --ref <ref_dir> [--scope <name>] [--matrix <json>] | --lab <id>');
    process.exit(2);
  }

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
  const spec2dSvg = readJsonIfExists(path.join(refDir, 'scene2d_svg_spec.json'));
  const matrixPath = args.matrix || (scopeId ? path.join('doc', scopeId, 'assets', 'parity_matrix.json') : path.join(path.dirname(refDir), 'parity_matrix.json'));
  const parityMatrix = readJsonIfExists(matrixPath);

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
  const hasSubjectBBox = Boolean(
    lookdev3d?.canvases?.some((c) => c.subjectBBox) ||
      (Array.isArray(lookdev3d?.scenes) &&
        lookdev3d.scenes.some((s) => s.subjectBBox || s.canvases?.some((c) => c.subjectBBox))),
  );
  const hasMotionProbe = Boolean(lookdev3d?.motionProbe || lookdev3d?.scenes?.some((s) => s.motionProbe));
  const expectedPresets = Number(extraMeta.presetsCount || 0);
  const matrixCount = Array.isArray(parityMatrix)
    ? parityMatrix.length
    : Array.isArray(parityMatrix?.presets)
      ? parityMatrix.presets.length
      : Array.isArray(parityMatrix?.chapters)
        ? parityMatrix.chapters.length
        : Array.isArray(parityMatrix?.lessons)
          ? parityMatrix.lessons.length
          : Array.isArray(parityMatrix?.entries)
            ? parityMatrix.entries.length
            : parityMatrix && typeof parityMatrix === 'object'
              ? Object.keys(parityMatrix).length
              : 0;
  const has2dCanvasOrSvg =
    extraMeta.has2dCanvas === true ||
    extraMeta.hasGraphicSvg === true ||
    (!is3dScene && (styles?.canvasCount ?? 0) > 0);
  const has2dSvgSpec = Boolean(spec2dSvg && ((spec2dSvg.canvas2dCount ?? 0) > 0 || (spec2dSvg.graphicSvgCount ?? 0) > 0));

  const lookdevEntries = [
    ...(Array.isArray(lookdev3d?.canvases) ? lookdev3d.canvases.map((c, i) => ({ key: `canvas#${i}`, optics: c.optics })) : []),
    ...(Array.isArray(lookdev3d?.scenes) ? lookdev3d.scenes.map((s) => ({ key: s.sceneKey || 'scene', optics: s.optics })) : []),
  ];
  const suspectedTransparentDistortions = lookdevEntries
    .filter(({ optics }) => {
      if (!optics || !Array.isArray(optics.bgRGB) || !Array.isArray(optics.dominantPalette) || !optics.dominantPalette.length) {
        return false;
      }
      const isPureBlackBg = optics.bgRGB[0] === 0 && optics.bgRGB[1] === 0 && optics.bgRGB[2] === 0;
      const topShare = Number(optics.dominantPalette[0]?.share || 0);
      const nonBlackRatio = Number(optics.nonBlackRatio || 0);
      const effBg = optics.effectiveBgRGB;
      const effIsLight = Array.isArray(effBg) && (0.299 * effBg[0] + 0.587 * effBg[1] + 0.114 * effBg[2]) > 80;
      return isPureBlackBg && (effIsLight || (topShare >= 0.95 && nonBlackRatio >= 0.25));
    })
    .map((e) => e.key);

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
  if (is3dScene && lookdev3d && !hasOpticsBaseline) warnings.push('scene3d_lookdev.json 缺少非黑主体光学基线 (optics)');
  if (is3dScene && lookdev3d && !hasSubjectBBox) warnings.push('scene3d_lookdev.json 缺少前景主体包围盒 (subjectBBox)');
  if (is3dScene && suspectedTransparentDistortions.length > 0) {
    warnings.push(`疑似透明 WebGL 画布背景采样失真：${suspectedTransparentDistortions.slice(0, 6).join(', ')}`);
  }
  if (is3dScene && !hasOrbitShots) warnings.push('3D 场景缺少多视角旋转采集图（orig_*_orbitL.png / orig_*_orbitR.png）');
  if (is3dScene && !hasMotionProbe) warnings.push('3D 场景缺少静态/转动内部动效探针 (collect3DMotionProbeFn)');
  if (has2dCanvasOrSvg && !has2dSvgSpec) {
    warnings.push('检测到 2D Canvas 或图形 SVG 但缺少 scene2d_svg_spec.json');
  }
  if (expectedPresets > 1 && matrixCount < expectedPresets) {
    warnings.push(`多预设/多状态基线（presetsCount=${expectedPresets}）缺少完整 ${matrixPath}（当前仅 ${matrixCount} 项）`);
  }

  const md = [
    `# ${label} 采集完整性自检报告（Gate A）`,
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
          `| 3D 前景主体构图包围盒 (\`subjectBBox\`) | ${hasSubjectBBox ? '已采集' : '缺失'} | ${hasSubjectBBox ? 'PASS' : 'FAIL'} |`,
          `| 3D 背景合成失真检测 | ${suspectedTransparentDistortions.length === 0 ? '无异常' : `${suspectedTransparentDistortions.length} 场景疑似失真`} | ${suspectedTransparentDistortions.length === 0 ? 'PASS' : 'FAIL'} |`,
          `| 3D 多角度旋转截图 (\`orig_*_orbitL/R\`) | ${hasOrbitShots ? '已采集' : '缺失'} | ${hasOrbitShots ? 'PASS' : 'FAIL'} |`,
          `| 3D 内部动效探针 (\`motionProbe\`) | ${hasMotionProbe ? '已采集' : '缺失'} | ${hasMotionProbe ? 'PASS' : 'FAIL'} |`,
        ]
      : []),
    ...(has2dCanvasOrSvg
      ? [`| 2D Canvas / SVG 标定 (\`scene2d_svg_spec.json\`) | ${has2dSvgSpec ? '已采集' : '缺失'} | ${has2dSvgSpec ? 'PASS' : 'FAIL'} |`]
      : []),
    ...(expectedPresets > 1 || parityMatrix
      ? [`| 多预设数值真值矩阵 (\`parity_matrix.json\`) | ${matrixCount}${expectedPresets > 1 ? ` / ${expectedPresets}` : ''} | ${expectedPresets <= 1 || matrixCount >= expectedPresets ? 'PASS' : 'FAIL'} |`]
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
