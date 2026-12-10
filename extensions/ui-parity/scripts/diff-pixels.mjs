#!/usr/bin/env node
/**
 * 双轨像素差分与 3D Canvas 结构相似度验收脚本：
 * - 轨道 1（DOM 区域）：按 pixelmatch YIQ 阈值严格比对（默认 ≤ 0.1%）
 * - 轨道 2（3D Canvas 独立评估）：当配置 canvasRect 或检测到超大遮罩时，自动对 Canvas 区域执行
 *   背景自适应前景分离亮度/高光 P95、前景直方图分布差（paletteHistDist）、12×12 块级 SSIM 与
 *   尺度自适应 Sobel 边缘梯度 SSIM（edgeGradSSIM），支持 --strict-3d 强制 3D 轨道不达标即 FAIL。
 *
 * 用法：
 *   node scripts/parity/diff-pixels.mjs --ref <ref_dir> --local <exact_dir> --out <diff_dir> [--threshold 0.1] [--max-ratio 0.001] [--masks <masks.json>] [--canvas-box x,y,w,h] [--strict-3d]
 *   node scripts/parity/diff-pixels.mjs --orig <a.png> --exact <b.png> --diff <out.png> [--canvas-box x,y,w,h] [--strict-3d]
 */

import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { PNG } from 'pngjs';
import pixelmatch from 'pixelmatch';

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

function parseBox(raw) {
  if (!raw || typeof raw !== 'string') return null;
  const nums = raw.split(',').map((s) => Number(s.trim()));
  if (nums.length !== 4 || nums.some((n) => !Number.isFinite(n))) return null;
  return { x: nums[0], y: nums[1], width: nums[2], height: nums[3] };
}

function applyMasks(img, masks = []) {
  for (const m of masks) {
    const x0 = Math.max(0, Math.floor(m.x));
    const y0 = Math.max(0, Math.floor(m.y));
    const x1 = Math.min(img.width, Math.ceil(m.x + m.width));
    const y1 = Math.min(img.height, Math.ceil(m.y + m.height));
    for (let y = y0; y < y1; y++) {
      for (let x = x0; x < x1; x++) {
        const idx = (img.width * y + x) << 2;
        img.data[idx] = 0;
        img.data[idx + 1] = 0;
        img.data[idx + 2] = 0;
        img.data[idx + 3] = 255;
      }
    }
  }
}

/**
 * 对指定矩形（通常为 3D Canvas 舞台区）做结构相似度（块级 SSIM + 自适应 Sobel 边缘梯度 SSIM）、
 * 背景自适应前景分离亮度/高光 P95、前景色相直方图 L1 分布差与色彩均值对比。
 */
export function evaluateRegionMetrics(imgA, imgB, rect, thresholds = {}) {
  const {
    minSsim = 0.8,
    minEdgeSsim = 0.65,
    maxLumDelta = 12,
    maxRgbDiff = 28,
    maxPaletteDist = 0.35,
    maxHighlightDelta = 24,
  } = thresholds;

  const x0 = Math.max(0, Math.floor(rect.x));
  const y0 = Math.max(0, Math.floor(rect.y));
  const x1 = Math.min(imgA.width, Math.ceil(rect.x + rect.width));
  const y1 = Math.min(imgA.height, Math.ceil(rect.y + rect.height));
  const w = x1 - x0;
  const h = y1 - y0;
  if (w <= 4 || h <= 4) return null;

  // 采样画布边缘 8 点中位数推断背景色（兼容深黑暗室背景与浅色实验室背景）
  const inferBg = (img) => {
    const pts = [
      [x0 + 2, y0 + 2],
      [x1 - 3, y0 + 2],
      [x0 + 2, y1 - 3],
      [x1 - 3, y1 - 3],
      [Math.floor((x0 + x1) * 0.5), y0 + 2],
      [Math.floor((x0 + x1) * 0.5), y1 - 3],
      [x0 + 2, Math.floor((y0 + y1) * 0.5)],
      [x1 - 3, Math.floor((y0 + y1) * 0.5)],
    ];
    const rs = [];
    const gs = [];
    const bs = [];
    for (const [px, py] of pts) {
      const cx = Math.max(0, Math.min(img.width - 1, px));
      const cy = Math.max(0, Math.min(img.height - 1, py));
      const idx = (img.width * cy + cx) << 2;
      rs.push(img.data[idx]);
      gs.push(img.data[idx + 1]);
      bs.push(img.data[idx + 2]);
    }
    rs.sort((a, b) => a - b);
    gs.sort((a, b) => a - b);
    bs.sort((a, b) => a - b);
    return [rs[4], gs[4], bs[4]];
  };

  const bgA = inferBg(imgA);
  const bgB = inferBg(imgB);
  const isFg = (r, g, b, bg) => Math.hypot(r - bg[0], g - bg[1], b - bg[2]) > 20;

  let sumLumA = 0;
  let sumLumB = 0;
  let sumAbsRgb = 0;
  let count = 0;

  let nbCountA = 0;
  let nbCountB = 0;
  let nbLumA = 0;
  let nbLumB = 0;
  let nbRgbDiff = 0;
  let nbUnionCount = 0;
  const lumsA = [];
  const lumsB = [];
  const histA = new Float64Array(64);
  const histB = new Float64Array(64);

  const step = Math.max(1, Math.floor(Math.min(w, h) / 160));
  for (let y = y0; y < y1; y += step) {
    for (let x = x0; x < x1; x += step) {
      const idx = (imgA.width * y + x) << 2;
      const rA = imgA.data[idx];
      const gA = imgA.data[idx + 1];
      const bA = imgA.data[idx + 2];
      const rB = imgB.data[idx];
      const gB = imgB.data[idx + 1];
      const bB = imgB.data[idx + 2];
      const lumA = 0.299 * rA + 0.587 * gA + 0.114 * bA;
      const lumB = 0.299 * rB + 0.587 * gB + 0.114 * bB;
      const rgbDiff = (Math.abs(rA - rB) + Math.abs(gA - gB) + Math.abs(bA - bB)) / 3;

      sumLumA += lumA;
      sumLumB += lumB;
      sumAbsRgb += rgbDiff;
      count++;

      const fgA = isFg(rA, gA, bA, bgA);
      const fgB = isFg(rB, gB, bB, bgB);
      if (fgA) {
        nbCountA++;
        nbLumA += lumA;
        lumsA.push(lumA);
        const binA = ((rA >> 6) << 4) | ((gA >> 6) << 2) | (bA >> 6);
        histA[binA]++;
      }
      if (fgB) {
        nbCountB++;
        nbLumB += lumB;
        lumsB.push(lumB);
        const binB = ((rB >> 6) << 4) | ((gB >> 6) << 2) | (bB >> 6);
        histB[binB]++;
      }
      if (fgA || fgB) {
        nbUnionCount++;
        nbRgbDiff += rgbDiff;
      }
    }
  }

  lumsA.sort((a, b) => a - b);
  lumsB.sort((a, b) => a - b);
  const p95A = lumsA.length ? lumsA[Math.min(lumsA.length - 1, Math.floor(lumsA.length * 0.95))] : 0;
  const p95B = lumsB.length ? lumsB[Math.min(lumsB.length - 1, Math.floor(lumsB.length * 0.95))] : 0;

  let paletteHistDist = 0;
  if (nbCountA > 0 && nbCountB > 0) {
    for (let i = 0; i < 64; i++) {
      paletteHistDist += Math.abs(histA[i] / nbCountA - histB[i] / nbCountB);
    }
    paletteHistDist *= 0.5;
  } else if (nbCountA !== nbCountB) {
    paletteHistDist = 1;
  }

  // 12x12 网格块级 SSIM + 自适应步长 Sobel 边缘结构相关性
  const grid = 12;
  const cw = w / grid;
  const ch = h / grid;
  const lumGridA = [];
  const lumGridB = [];
  const edgeGridA = [];
  const edgeGridB = [];
  const gStep = Math.max(2, Math.round(Math.min(w, h) / 400));

  const getLum = (img, x, y) => {
    // 严格钳位在 Canvas 区域 [x0, x1-1]×[y0, y1-1] 内，避免 Sobel 边缘差分越界混入邻接 DOM 像素
    const cx = Math.max(x0, Math.min(x1 - 1, x));
    const cy = Math.max(y0, Math.min(y1 - 1, y));
    const idx = (img.width * cy + cx) << 2;
    return 0.299 * img.data[idx] + 0.587 * img.data[idx + 1] + 0.114 * img.data[idx + 2];
  };

  for (let gy = 0; gy < grid; gy++) {
    for (let gx = 0; gx < grid; gx++) {
      const bx0 = Math.floor(x0 + gx * cw);
      const by0 = Math.floor(y0 + gy * ch);
      const bx1 = Math.min(x1, Math.ceil(x0 + (gx + 1) * cw));
      const by1 = Math.min(y1, Math.ceil(y0 + (gy + 1) * ch));
      let a = 0;
      let b = 0;
      let ea = 0;
      let eb = 0;
      let n = 0;
      for (let y = by0; y < by1; y += gStep) {
        for (let x = bx0; x < bx1; x += gStep) {
          a += getLum(imgA, x, y);
          b += getLum(imgB, x, y);
          const gxA = getLum(imgA, x + gStep, y) - getLum(imgA, x - gStep, y);
          const gyA = getLum(imgA, x, y + gStep) - getLum(imgA, x, y - gStep);
          const gxB = getLum(imgB, x + gStep, y) - getLum(imgB, x - gStep, y);
          const gyB = getLum(imgB, x, y + gStep) - getLum(imgB, x, y - gStep);
          ea += Math.hypot(gxA, gyA);
          eb += Math.hypot(gxB, gyB);
          n++;
        }
      }
      lumGridA.push(n > 0 ? a / n : 0);
      lumGridB.push(n > 0 ? b / n : 0);
      edgeGridA.push(n > 0 ? ea / n : 0);
      edgeGridB.push(n > 0 ? eb / n : 0);
    }
  }

  const calcSsim = (arrA, arrB) => {
    const meanA = arrA.reduce((s, v) => s + v, 0) / arrA.length;
    const meanB = arrB.reduce((s, v) => s + v, 0) / arrB.length;
    let varA = 0;
    let varB = 0;
    let cov = 0;
    for (let i = 0; i < arrA.length; i++) {
      const da = arrA[i] - meanA;
      const db = arrB[i] - meanB;
      varA += da * da;
      varB += db * db;
      cov += da * db;
    }
    varA /= arrA.length;
    varB /= arrB.length;
    cov /= arrA.length;
    const C1 = (0.01 * 255) ** 2;
    const C2 = (0.03 * 255) ** 2;
    return ((2 * meanA * meanB + C1) * (2 * cov + C2)) / ((meanA ** 2 + meanB ** 2 + C1) * (varA + varB + C2));
  };

  const ssim = calcSsim(lumGridA, lumGridB);
  const edgeSsim = calcSsim(edgeGridA, edgeGridB);
  const meanNonBlackLumRef = nbCountA > 0 ? nbLumA / nbCountA : 0;
  const meanNonBlackLumLocal = nbCountB > 0 ? nbLumB / nbCountB : 0;
  const nonBlackLumDelta = Math.abs(meanNonBlackLumRef - meanNonBlackLumLocal);
  const nonBlackRgbDiff = nbUnionCount > 0 ? nbRgbDiff / nbUnionCount : 0;
  const highlightDelta = Math.abs(p95A - p95B);

  const canvasFailReasons = [];
  if (ssim < minSsim) canvasFailReasons.push(`structuralSSIM=${ssim.toFixed(4)} < ${minSsim}`);
  if (edgeSsim < minEdgeSsim) canvasFailReasons.push(`edgeGradSSIM=${edgeSsim.toFixed(4)} < ${minEdgeSsim}`);
  if (nonBlackLumDelta > maxLumDelta) canvasFailReasons.push(`nonBlackLumDelta=${nonBlackLumDelta.toFixed(1)} > ${maxLumDelta}`);
  if (nonBlackRgbDiff > maxRgbDiff) canvasFailReasons.push(`nonBlackRgbDiff=${nonBlackRgbDiff.toFixed(1)} > ${maxRgbDiff}`);
  if (paletteHistDist > maxPaletteDist) canvasFailReasons.push(`paletteHistDist=${paletteHistDist.toFixed(3)} > ${maxPaletteDist}`);
  if (highlightDelta > maxHighlightDelta) canvasFailReasons.push(`highlightP95Delta=${highlightDelta.toFixed(1)} > ${maxHighlightDelta}`);

  return {
    rect: { x: x0, y: y0, width: w, height: h },
    meanLuminanceRef: Number((sumLumA / Math.max(1, count)).toFixed(2)),
    meanLuminanceLocal: Number((sumLumB / Math.max(1, count)).toFixed(2)),
    luminanceDelta: Number(Math.abs((sumLumA - sumLumB) / Math.max(1, count)).toFixed(2)),
    meanChannelDiff: Number((sumAbsRgb / Math.max(1, count)).toFixed(2)),
    nonBlackLuminanceRef: Number(meanNonBlackLumRef.toFixed(2)),
    nonBlackLuminanceLocal: Number(meanNonBlackLumLocal.toFixed(2)),
    nonBlackLumDelta: Number(nonBlackLumDelta.toFixed(2)),
    nonBlackRgbDiff: Number(nonBlackRgbDiff.toFixed(2)),
    paletteHistDist: Number(paletteHistDist.toFixed(3)),
    highlightP95Ref: Number(p95A.toFixed(1)),
    highlightP95Local: Number(p95B.toFixed(1)),
    highlightDelta: Number(highlightDelta.toFixed(1)),
    structuralSSIM: Number(ssim.toFixed(4)),
    edgeGradSSIM: Number(edgeSsim.toFixed(4)),
    canvasPass: canvasFailReasons.length === 0,
    canvasFailReasons,
  };
}

export function diffSinglePair({
  origPath,
  exactPath,
  diffPath,
  threshold = 0.1,
  maxRatio = 0.001,
  masks = [],
  canvasRect = null,
  strict3d = false,
  canvasThresholds = {},
}) {
  const imgA = PNG.sync.read(fs.readFileSync(origPath));
  const imgB = PNG.sync.read(fs.readFileSync(exactPath));
  if (imgA.width !== imgB.width || imgA.height !== imgB.height) {
    return {
      pass: false,
      domPass: false,
      canvasPass: false,
      reason: `尺寸不一致: orig=${imgA.width}x${imgA.height}, exact=${imgB.width}x${imgB.height}`,
      diffPixels: -1,
      totalPixels: imgA.width * imgA.height,
      diffRatio: 1,
    };
  }

  const totalPixels = imgA.width * imgA.height;

  // 若未显式传入 canvasRect，但 masks 中存在面积 > 20% 的大块遮罩，自动把它作为 3D 区域单独评估
  let effectiveCanvasRect = canvasRect;
  let oversizedMaskWarning = null;
  if (!effectiveCanvasRect && masks.length > 0) {
    const largest = [...masks].sort((a, b) => b.width * b.height - a.width * a.height)[0];
    if (largest && (largest.width * largest.height) / totalPixels > 0.2) {
      effectiveCanvasRect = largest;
      oversizedMaskWarning = `检测到超大遮罩(${largest.width}x${largest.height})，已自动触发 3D Canvas 独立结构相似度与光学指标评估`;
    }
  }

  // 在涂黑 mask 前先对 3D Canvas 区域做独立光学与结构评估
  const canvasMetrics = effectiveCanvasRect
    ? evaluateRegionMetrics(imgA, imgB, effectiveCanvasRect, canvasThresholds)
    : null;

  if (masks.length > 0) {
    applyMasks(imgA, masks);
    applyMasks(imgB, masks);
  }
  const diff = new PNG({ width: imgA.width, height: imgA.height });
  const diffPixels = pixelmatch(imgA.data, imgB.data, diff.data, imgA.width, imgA.height, {
    threshold,
    includeAA: false,
  });
  const diffRatio = totalPixels > 0 ? diffPixels / totalPixels : 0;
  const domPass = diffRatio <= maxRatio;
  const canvasPass = canvasMetrics ? canvasMetrics.canvasPass : true;
  const pass = strict3d ? domPass && canvasPass : domPass;

  if (diffPath) {
    fs.mkdirSync(path.dirname(diffPath), { recursive: true });
    fs.writeFileSync(diffPath, PNG.sync.write(diff));
  }
  return {
    pass,
    domPass,
    canvasPass,
    diffPixels,
    totalPixels,
    diffRatio,
    diffPercent: `${(diffRatio * 100).toFixed(4)}%`,
    maxPercent: `${(maxRatio * 100).toFixed(4)}%`,
    diffPath: diffPath || null,
    ...(canvasMetrics ? { canvasMetrics } : {}),
    ...(oversizedMaskWarning ? { oversizedMaskWarning } : {}),
  };
}

function main() {
  const args = parseArgs(process.argv);
  const threshold = Number(args.threshold ?? 0.1);
  const maxRatio = Number(args['max-ratio'] ?? 0.001);
  const cliCanvasRect = parseBox(args['canvas-box']);
  const strict3d = Boolean(args['strict-3d']);
  const toFiniteNum = (raw) => {
    if (raw === undefined || raw === true) return undefined;
    const n = Number(raw);
    return Number.isFinite(n) ? n : undefined;
  };
  const canvasThresholds = Object.fromEntries(
    [
      ['minSsim', toFiniteNum(args['min-ssim'])],
      ['minEdgeSsim', toFiniteNum(args['min-edge-ssim'])],
      ['maxLumDelta', toFiniteNum(args['max-lum-delta'])],
      ['maxRgbDiff', toFiniteNum(args['max-rgb-diff'])],
      ['maxPaletteDist', toFiniteNum(args['max-palette-dist'])],
      ['maxHighlightDelta', toFiniteNum(args['max-highlight-delta'])],
    ].filter(([, v]) => v !== undefined),
  );
  const masksMap = args.masks && fs.existsSync(args.masks)
    ? JSON.parse(fs.readFileSync(args.masks, 'utf8'))
    : {};

  if (args.orig && args.exact) {
    const res = diffSinglePair({
      origPath: args.orig,
      exactPath: args.exact,
      diffPath: args.diff || null,
      threshold,
      maxRatio,
      masks: Array.isArray(masksMap) ? masksMap : [],
      canvasRect: cliCanvasRect,
      strict3d,
      canvasThresholds,
    });
    console.log(JSON.stringify(res, null, 2));
    process.exit(res.pass ? 0 : 1);
  }

  if (!args.ref || !args.local || !args.out) {
    console.error('用法: diff-pixels.mjs --ref <ref_dir> --local <exact_dir> --out <diff_dir> [--threshold 0.1] [--max-ratio 0.001] [--masks masks.json] [--canvas-box x,y,w,h] [--strict-3d] [--scenes s00_default,s01_ch01]');
    process.exit(2);
  }

  const allRefFiles = fs.readdirSync(args.ref).filter((f) => f.startsWith('orig_') && f.endsWith('.png')).sort();
  const selectedScenes =
    typeof args.scenes === 'string' && args.scenes.trim()
      ? args.scenes
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean)
      : null;
  const refFileSet = new Set(allRefFiles);
  const targetScenes = selectedScenes
    ? selectedScenes
    : allRefFiles.map((f) => f.slice('orig_'.length, -'.png'.length));
  fs.mkdirSync(args.out, { recursive: true });

  const results = [];
  for (const scene of targetScenes) {
    const file = `orig_${scene}.png`;
    if (!refFileSet.has(file)) {
      results.push({ scene, pass: false, domPass: false, canvasPass: false, reason: `缺少参考截图: ${file}` });
      continue;
    }
    const origPath = path.join(args.ref, file);
    const exactPath = path.join(args.local, `exact_${scene}.png`);
    const diffPath = path.join(args.out, `diff_${scene}.png`);

    if (!fs.existsSync(exactPath)) {
      results.push({ scene, pass: false, domPass: false, canvasPass: false, reason: `缺少本地截图: exact_${scene}.png` });
      continue;
    }
    const sceneConfig = masksMap[scene] || {};
    const sceneMaxRatio = typeof sceneConfig.maxRatio === 'number' ? sceneConfig.maxRatio : maxRatio;
    const sceneMasks = Array.isArray(sceneConfig.masks) ? sceneConfig.masks : [];
    const sceneCanvasRect = sceneConfig.canvasRect || cliCanvasRect;
    const res = diffSinglePair({
      origPath,
      exactPath,
      diffPath,
      threshold,
      maxRatio: sceneMaxRatio,
      masks: sceneMasks,
      canvasRect: sceneCanvasRect,
      strict3d,
      canvasThresholds,
    });
    results.push({ scene, ...res });
  }

  const passed = results.filter((r) => r.pass).length;
  const domPassed = results.filter((r) => r.domPass !== false).length;
  const canvasEntries = results.filter((r) => r.canvasMetrics);
  const canvasPassed = canvasEntries.filter((r) => r.canvasPass).length;
  const ssimList = canvasEntries.map((r) => r.canvasMetrics.structuralSSIM);
  const edgeSsimList = canvasEntries.map((r) => r.canvasMetrics.edgeGradSSIM);
  const nbLumList = canvasEntries.map((r) => r.canvasMetrics.nonBlackLumDelta);
  const nbRgbList = canvasEntries.map((r) => r.canvasMetrics.nonBlackRgbDiff);
  const paletteList = canvasEntries.map((r) => r.canvasMetrics.paletteHistDist);
  const avg = (arr, digits) => (arr.length > 0 ? Number((arr.reduce((a, b) => a + b, 0) / arr.length).toFixed(digits)) : null);
  const avgCanvasSSIM = avg(ssimList, 4);
  const avgEdgeGradSSIM = avg(edgeSsimList, 4);
  const avgNonBlackLumDelta = avg(nbLumList, 2);
  const avgNonBlackRgbDiff = avg(nbRgbList, 2);
  const avgPaletteHistDist = avg(paletteList, 3);

  // 汇总最差 Top-5 失败场景，终端直接可读，避免每次通读上千行 pixel_diff_summary.json
  const worstScenes = results
    .filter((r) => !r.pass)
    .sort((a, b) => {
      const sa = a.canvasMetrics?.structuralSSIM ?? 1;
      const sb = b.canvasMetrics?.structuralSSIM ?? 1;
      if (sa !== sb) return sa - sb;
      return (b.diffRatio ?? 1) - (a.diffRatio ?? 1);
    })
    .slice(0, 5)
    .map((r) => ({
      scene: r.scene,
      domPass: r.domPass,
      diffPercent: r.diffPercent || null,
      canvasPass: r.canvasPass,
      structuralSSIM: r.canvasMetrics?.structuralSSIM ?? null,
      edgeGradSSIM: r.canvasMetrics?.edgeGradSSIM ?? null,
      reasons: r.reason ? [r.reason] : r.canvasMetrics?.canvasFailReasons || (r.domPass === false ? ['DOM 像素超容差'] : []),
    }));

  const summary = {
    generatedAt: new Date().toISOString(),
    strict3d,
    ...(selectedScenes ? { selectedScenes } : {}),
    total: results.length,
    passed,
    failed: results.length - passed,
    domPassed,
    canvasTotal: canvasEntries.length,
    canvasPassed,
    avgCanvasSSIM,
    avgEdgeGradSSIM,
    avgNonBlackLumDelta,
    avgNonBlackRgbDiff,
    avgPaletteHistDist,
    worstScenes,
    results,
  };
  // 仅局部 --scenes 过滤时写入独立子集摘要，防止覆盖全量 pixel_diff_summary.json 误导 Gate B 审计
  const summaryFileName = selectedScenes ? 'pixel_diff_subset_summary.json' : 'pixel_diff_summary.json';
  fs.writeFileSync(path.join(args.out, summaryFileName), JSON.stringify(summary, null, 2));
  console.log(
    JSON.stringify(
      {
        summaryFile: summaryFileName,
        strict3d,
        ...(selectedScenes ? { selectedScenes } : {}),
        total: summary.total,
        passed: summary.passed,
        failed: summary.failed,
        domPassed,
        canvasTotal: canvasEntries.length,
        canvasPassed,
        avgCanvasSSIM,
        avgEdgeGradSSIM,
        avgNonBlackLumDelta,
        avgNonBlackRgbDiff,
        avgPaletteHistDist,
        worstScenes,
      },
      null,
      2,
    ),
  );
  process.exit(summary.failed === 0 ? 0 : 1);
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  main();
}
