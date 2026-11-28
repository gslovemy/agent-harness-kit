#!/usr/bin/env node
/**
 * 省 Token 多宫格对拍拼图生成器（Contact Sheet）：
 * 将 orig_<scene>.png | exact_<scene>.png | diff_<scene>.png 缩放后横向拼合为三联行，
 * 每张拼图最多容纳 4~6 个场景，大幅减少人工与多模态 Agent 逐张 read_file 的 Token 消耗。
 *
 * 用法：
 *   node scripts/parity/make-contact-sheet.mjs --lab <labId> [--scenes s00_default,s11_ch1_reacted] [--per-sheet 4] [--thumb-w 480] [--out-dir <dir>]
 */

import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { PNG } from 'pngjs';

function parseArgs(argv) {
  const args = { perSheet: 4, thumbW: 480 };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--lab' && argv[i + 1]) args.lab = argv[++i];
    else if (k === '--ref' && argv[i + 1]) args.ref = argv[++i];
    else if (k === '--local' && argv[i + 1]) args.local = argv[++i];
    else if (k === '--diff' && argv[i + 1]) args.diff = argv[++i];
    else if (k === '--out-dir' && argv[i + 1]) args.outDir = argv[++i];
    else if (k === '--scenes' && argv[i + 1]) args.scenes = argv[++i].split(',').map((s) => s.trim()).filter(Boolean);
    else if (k === '--per-sheet' && argv[i + 1]) args.perSheet = Math.max(1, Number(argv[++i]) || 4);
    else if (k === '--thumb-w' && argv[i + 1]) args.thumbW = Math.max(200, Number(argv[++i]) || 480);
  }
  return args;
}

/** 轻量级双线性缩放（纯 pngjs，零外部依赖） */
function resizePng(src, targetW, targetH) {
  const dst = new PNG({ width: targetW, height: targetH });
  const xRatio = src.width / targetW;
  const yRatio = src.height / targetH;
  for (let y = 0; y < targetH; y++) {
    const sy = Math.min(src.height - 1, Math.floor(y * yRatio));
    for (let x = 0; x < targetW; x++) {
      const sx = Math.min(src.width - 1, Math.floor(x * xRatio));
      const si = (sy * src.width + sx) << 2;
      const di = (y * targetW + x) << 2;
      dst.data[di] = src.data[si];
      dst.data[di + 1] = src.data[si + 1];
      dst.data[di + 2] = src.data[si + 2];
      dst.data[di + 3] = 255;
    }
  }
  return dst;
}

function blit(dst, src, dx, dy) {
  for (let y = 0; y < src.height; y++) {
    const ty = dy + y;
    if (ty < 0 || ty >= dst.height) continue;
    for (let x = 0; x < src.width; x++) {
      const tx = dx + x;
      if (tx < 0 || tx >= dst.width) continue;
      const si = (y * src.width + x) << 2;
      const di = (ty * dst.width + tx) << 2;
      dst.data[di] = src.data[si];
      dst.data[di + 1] = src.data[si + 1];
      dst.data[di + 2] = src.data[si + 2];
      dst.data[di + 3] = 255;
    }
  }
}

function fillRect(img, x0, y0, w, h, rgba) {
  for (let y = y0; y < Math.min(img.height, y0 + h); y++) {
    for (let x = x0; x < Math.min(img.width, x0 + w); x++) {
      const i = (y * img.width + x) << 2;
      img.data[i] = rgba[0];
      img.data[i + 1] = rgba[1];
      img.data[i + 2] = rgba[2];
      img.data[i + 3] = rgba[3];
    }
  }
}

export function buildContactSheets({ refDir, localDir, diffDir, outDir, scenes, perSheet = 4, thumbW = 480 }) {
  fs.mkdirSync(outDir, { recursive: true });
  const refFiles = fs.existsSync(refDir)
    ? fs.readdirSync(refDir).filter((f) => f.startsWith('orig_') && f.endsWith('.png')).sort()
    : [];
  const allScenes = refFiles.map((f) => f.slice('orig_'.length, -'.png'.length));
  const targetScenes = (scenes && scenes.length > 0 ? scenes : allScenes).filter((sc) =>
    fs.existsSync(path.join(refDir, `orig_${sc}.png`)) && fs.existsSync(path.join(localDir, `exact_${sc}.png`)),
  );

  const generated = [];
  const gap = 8;
  const pad = 12;

  for (let start = 0; start < targetScenes.length; start += perSheet) {
    const chunk = targetScenes.slice(start, start + perSheet);
    const hasDiff = chunk.some((sc) => diffDir && fs.existsSync(path.join(diffDir, `diff_${sc}.png`)));
    const cols = hasDiff ? 3 : 2;
    const thumbH = Math.round((thumbW * 900) / 1440);
    const sheetW = pad * 2 + cols * thumbW + (cols - 1) * gap;
    const sheetH = pad * 2 + chunk.length * thumbH + (chunk.length - 1) * gap;

    const sheet = new PNG({ width: sheetW, height: sheetH });
    fillRect(sheet, 0, 0, sheetW, sheetH, [16, 18, 22, 255]);

    chunk.forEach((sc, rowIdx) => {
      const y = pad + rowIdx * (thumbH + gap);
      const origPng = PNG.sync.read(fs.readFileSync(path.join(refDir, `orig_${sc}.png`)));
      const exactPng = PNG.sync.read(fs.readFileSync(path.join(localDir, `exact_${sc}.png`)));
      blit(sheet, resizePng(origPng, thumbW, thumbH), pad, y);
      blit(sheet, resizePng(exactPng, thumbW, thumbH), pad + thumbW + gap, y);

      if (hasDiff) {
        const dp = path.join(diffDir, `diff_${sc}.png`);
        if (fs.existsSync(dp)) {
          const diffPng = PNG.sync.read(fs.readFileSync(dp));
          blit(sheet, resizePng(diffPng, thumbW, thumbH), pad + (thumbW + gap) * 2, y);
        }
      }
    });

    const sheetIdx = Math.floor(start / perSheet) + 1;
    const outFile = path.join(outDir, `contact_sheet_${String(sheetIdx).padStart(2, '0')}.png`);
    fs.writeFileSync(outFile, PNG.sync.write(sheet));
    generated.push({ file: outFile, scenes: chunk, cols });
  }

  return generated;
}

function main() {
  const args = parseArgs(process.argv);
  const labDir = args.lab ? path.join('doc', args.lab, 'assets') : null;
  const refDir = args.ref || (labDir ? path.join(labDir, 'ref_detail') : '');
  const localDir = args.local || (labDir ? (fs.existsSync(path.join(labDir, 'exact_ui')) ? path.join(labDir, 'exact_ui') : path.join(labDir, 'local_parity')) : '');
  const diffDir = args.diff || (labDir ? (fs.existsSync(path.join(labDir, 'diff')) ? path.join(labDir, 'diff') : path.join(labDir, 'diffs')) : '');
  const outDir = args.outDir || (labDir ? path.join(labDir, 'contact_sheets') : 'tmp/contact_sheets');

  if (!refDir || !localDir) {
    console.error('用法: make-contact-sheet.mjs --lab <labId> [--scenes a,b] [--per-sheet 4] [--thumb-w 480]');
    process.exit(2);
  }

  const sheets = buildContactSheets({
    refDir,
    localDir,
    diffDir,
    outDir,
    scenes: args.scenes,
    perSheet: args.perSheet,
    thumbW: args.thumbW,
  });
  console.log(JSON.stringify({ totalSheets: sheets.length, sheets }, null, 2));
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  main();
}
