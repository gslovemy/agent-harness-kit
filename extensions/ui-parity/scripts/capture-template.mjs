/**
 * 通用一站式浏览器采集/对拍脚本模板（供支持 taskSpace / CDP 的 Node 运行时执行）。
 *
 * 用法示例：
 *   # 1. 参考页全量采集
 *   SCOPE=demo REF_URL="https://example.com/demo" OUT_DIR="doc/demo/assets/ref_detail" \
 *     ego-browser nodejs tmp/capture_demo.mjs
 *
 *   # 2. 本地局部场景快拍（配合 diff-pixels.mjs --scenes）
 *   SCOPE=demo MODE=local LOCAL_URL="http://localhost:5173/demo" SCENES="s00_default" \
 *     ego-browser nodejs tmp/capture_demo.mjs
 */

import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import {
  ERROR_COLLECTOR_INIT_SCRIPT,
  RUNTIME_ASSET_PROBE_INIT_SCRIPT,
  checkNonBlankFn,
  collect2DAndSvgSpecFn,
  collect3DLookDevFn,
  collect3DMotionProbeFn,
  collectCompactStylesFn,
  collectControlsAndBreakpointsFn,
  collectInteractionsFn,
  collectMetaFn,
  collectRuntimeProbeFn,
  collectStylesFn,
  freezeAnimationsFn,
  waitCanvasStableFn,
} from './browser-snippets.mjs';

const SCOPE = process.env.SCOPE || process.env.LAB_ID || '';
const MODE = (process.env.MODE || 'ref').toLowerCase(); // 'ref' | 'local'
const TARGET_URL = MODE === 'local' ? process.env.LOCAL_URL : process.env.REF_URL;
const SCENES_FILTER = process.env.SCENES
  ? new Set(
      process.env.SCENES.split(',')
        .map((s) => s.trim())
        .filter(Boolean),
    )
  : null;

const OUT_DIR =
  process.env.OUT_DIR ||
  (SCOPE ? path.join('doc', SCOPE, 'assets', MODE === 'local' ? 'exact_ui' : 'ref_detail') : '');
const SHOT_PREFIX = MODE === 'local' ? 'exact_' : 'orig_';

function shouldCapture(sceneKey) {
  return !SCENES_FILTER || SCENES_FILTER.has(sceneKey);
}

function writeJson(filename, data) {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  fs.writeFileSync(path.join(OUT_DIR, filename), JSON.stringify(data, null, 2));
}

async function setViewport(page, width = 1440, height = 900, dpr = 1) {
  await page.cdp('Emulation.setDeviceMetricsOverride', {
    width,
    height,
    deviceScaleFactor: dpr,
    mobile: false,
  });
}

async function captureDeterministicShot(page, sceneKey, waitOpts = {}) {
  if (!shouldCapture(sceneKey)) return false;
  await page.evaluate(waitCanvasStableFn, waitOpts);
  await page.evaluate(freezeAnimationsFn, 2000);
  const shotPath = path.join(OUT_DIR, `${SHOT_PREFIX}${sceneKey}.png`);
  await page.screenshot({ path: shotPath });
  return true;
}

/**
 * 扩展钩子：按具体页面补充多状态、多视图、多语言或 3D 旋转采集。
 */
async function captureExtraScenes(_page, _helpers) {
  return {
    extraLookdevScenes: [],
    parityMatrix: null,
    orbitDragSpec: null,
    extraMeta: {},
  };
}

export async function runCapture() {
  if (!SCOPE || !TARGET_URL) {
    throw new Error('缺少必需环境变量：SCOPE（或 LAB_ID）与 REF_URL（或 MODE=local 时的 LOCAL_URL）');
  }
  if (typeof globalThis.taskSpace !== 'function') {
    throw new Error('本模板需通过支持全局 taskSpace 的浏览器运行时执行');
  }
  fs.mkdirSync(OUT_DIR, { recursive: true });

  const task = await globalThis.taskSpace(`audit ${SCOPE} ${MODE}`);
  const page = task.page('p1');
  try {
    await page.cdp('Page.addScriptToEvaluateOnNewDocument', { source: ERROR_COLLECTOR_INIT_SCRIPT });
    await page.cdp('Page.addScriptToEvaluateOnNewDocument', { source: RUNTIME_ASSET_PROBE_INIT_SCRIPT });
    await setViewport(page, 1440, 900, 1);

    await page.goto(TARGET_URL, { waitUntil: 'networkidle' });
    await page.evaluate(waitCanvasStableFn, { maxWaitMs: 4000 });
    await page.evaluate(freezeAnimationsFn, 2000);

    const meta = await page.evaluate(collectMetaFn);
    const stylesAudit = await page.evaluate(collectStylesFn);
    const stylesCompact = await page.evaluate(collectCompactStylesFn);
    const controlsBp = await page.evaluate(collectControlsAndBreakpointsFn);
    const interactions = await page.evaluate(collectInteractionsFn);
    const nonBlank = await page.evaluate(checkNonBlankFn);

    writeJson('ref_meta.json', meta);
    writeJson('exact_styles_audit.json', stylesAudit);
    writeJson('exact_styles_compact.json', stylesCompact);
    writeJson('controls_and_breakpoints.json', controlsBp);
    writeJson('interaction_inventory.json', interactions);

    await captureDeterministicShot(page, 's00_default');
    const lookdevDefault = await page.evaluate(collect3DLookDevFn);
    const motionProbe = await page.evaluate(collect3DMotionProbeFn, 900);
    const spec2dSvg = await page.evaluate(collect2DAndSvgSpecFn);

    const extras = await captureExtraScenes(page, {
      setViewport: (w, h, d) => setViewport(page, w, h, d),
      captureShot: (key, opts) => captureDeterministicShot(page, key, opts),
      shouldCapture,
      writeJson,
      OUT_DIR,
    });

    const scenes3d = [
      { sceneKey: 's00_default', ...lookdevDefault, motionProbe },
      ...(extras.extraLookdevScenes || []),
    ];
    if (stylesAudit.webglCanvasCount > 0 || scenes3d.length > 1) {
      writeJson('scene3d_lookdev.json', {
        capturedAt: new Date().toISOString(),
        orbitDragSpec: extras.orbitDragSpec || null,
        motionProbe,
        scenes: scenes3d,
      });
    }
    if (spec2dSvg.canvas2dCount > 0 || spec2dSvg.graphicSvgCount > 0) {
      writeJson('scene2d_svg_spec.json', spec2dSvg);
    }
    if (extras.parityMatrix) {
      fs.writeFileSync(
        path.join(path.dirname(OUT_DIR), 'parity_matrix.json'),
        JSON.stringify(extras.parityMatrix, null, 2),
      );
    }

    const runtimeProbe = await page.evaluate(collectRuntimeProbeFn);
    writeJson('runtime_probe.json', runtimeProbe);

    console.log(
      JSON.stringify(
        {
          scope: SCOPE,
          mode: MODE,
          outDir: OUT_DIR,
          visibleElements: stylesAudit.visibleElementCount,
          interactions: interactions.count,
          occludedInteractions: interactions.occludedCount,
          webglCanvasCount: stylesAudit.webglCanvasCount,
          canvas2dCount: spec2dSvg.canvas2dCount,
          graphicSvgCount: spec2dSvg.graphicSvgCount,
          breakpoints: controlsBp.breakpointWidths,
          runtimeErrors: nonBlank.errors.length,
          audioContexts: runtimeProbe.audioContextCount || 0,
          blobUrls: runtimeProbe.blobUrlCount || 0,
        },
        null,
        2,
      ),
    );
  } finally {
    await task.finish({ keep: [] });
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  runCapture().catch((err) => {
    console.error(err);
    process.exit(1);
  });
}
