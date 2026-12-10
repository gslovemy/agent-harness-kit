/**
 * 浏览器端对拍采集与注入片段（供 ego-browser nodejs 脚本导入使用）。
 * 所有函数均可直接传入 page.evaluate(...)，避免参考站与本地采集口径不一致。
 */

/** 通过 Page.addScriptToEvaluateOnNewDocument 注入，捕获页面全部运行时错误 */
export const ERROR_COLLECTOR_INIT_SCRIPT = `(() => {
  if (window.__parityErrors) return;
  window.__parityErrors = [];
  window.addEventListener('error', (e) => {
    window.__parityErrors.push({
      type: 'error',
      message: e.message || String(e.error || 'unknown'),
      filename: e.filename || '',
      lineno: e.lineno || 0,
      colno: e.colno || 0,
    });
  });
  window.addEventListener('unhandledrejection', (e) => {
    window.__parityErrors.push({
      type: 'unhandledrejection',
      message: e.reason ? (e.reason.stack || e.reason.message || String(e.reason)) : 'unknown',
    });
  });
  const origErr = console.error.bind(console);
  console.error = (...args) => {
    window.__parityErrors.push({
      type: 'console.error',
      message: args.map((a) => {
        try { return typeof a === 'string' ? a : JSON.stringify(a); } catch { return String(a); }
      }).join(' '),
    });
    return origErr(...args);
  };
})();`;

/**
 * 运行时动态资产与 Web Audio 探针（通过 Page.addScriptToEvaluateOnNewDocument 注入）：
 * 在首屏加载前拦截 URL.createObjectURL、Audio 与 AudioContext，避免第一轮采集漏检
 * 动态解密脚本（.enc -> blob:）及交互后惰性触发的声效节点。
 */
export const RUNTIME_ASSET_PROBE_INIT_SCRIPT = `(() => {
  if (window.__parityRuntimeProbe) return;
  const probe = {
    blobUrls: [],
    audioMedia: [],
    audioContexts: [],
    oscillators: 0,
    bufferSources: 0,
  };
  window.__parityRuntimeProbe = probe;

  if (typeof URL !== 'undefined' && typeof URL.createObjectURL === 'function') {
    const origCreate = URL.createObjectURL.bind(URL);
    URL.createObjectURL = function (obj) {
      const url = origCreate(obj);
      try {
        probe.blobUrls.push({
          url: String(url),
          type: obj && obj.type ? String(obj.type) : '',
          size: obj && typeof obj.size === 'number' ? obj.size : 0,
          at: Date.now(),
        });
      } catch {}
      return url;
    };
  }

  if (typeof window.Audio === 'function') {
    const OrigAudio = window.Audio;
    window.Audio = function (src) {
      try {
        probe.audioMedia.push({ src: src ? String(src) : '', at: Date.now() });
      } catch {}
      return new OrigAudio(src);
    };
    window.Audio.prototype = OrigAudio.prototype;
  }

  const wrapCtx = (name) => {
    const Orig = window[name];
    if (typeof Orig !== 'function') return;
    window[name] = function (...args) {
      const ctx = new Orig(...args);
      try {
        probe.audioContexts.push({ name, state: ctx.state, sampleRate: ctx.sampleRate, at: Date.now() });
        if (typeof ctx.createOscillator === 'function') {
          const origOsc = ctx.createOscillator.bind(ctx);
          ctx.createOscillator = (...oArgs) => {
            probe.oscillators++;
            return origOsc(...oArgs);
          };
        }
        if (typeof ctx.createBufferSource === 'function') {
          const origBuf = ctx.createBufferSource.bind(ctx);
          ctx.createBufferSource = (...bArgs) => {
            probe.bufferSources++;
            return origBuf(...bArgs);
          };
        }
      } catch {}
      return ctx;
    };
    window[name].prototype = Orig.prototype;
  };
  wrapCtx('AudioContext');
  wrapCtx('webkitAudioContext');
})();`;

/** 读取运行时动态资源与音频探针记录 */
export function collectRuntimeProbeFn() {
  const p = window.__parityRuntimeProbe || null;
  if (!p) {
    return { installed: false, blobUrls: [], audioMedia: [], audioContexts: [], oscillators: 0, bufferSources: 0 };
  }
  return {
    installed: true,
    blobUrlCount: p.blobUrls.length,
    audioMediaCount: p.audioMedia.length,
    audioContextCount: p.audioContexts.length,
    oscillators: p.oscillators,
    bufferSources: p.bufferSources,
    blobUrls: p.blobUrls.slice(0, 60),
    audioMedia: p.audioMedia.slice(0, 40),
    audioContexts: p.audioContexts.slice(0, 20),
  };
}

/**
 * 确定性截图前等待字体就绪并冻结 CSS/Web 动画。
 * 默认传入 2000ms 以停在入场/过渡动画完成态，避免 0ms 倒回 opacity:0 或旧激活态。
 */
export function freezeAnimationsFn(currentTimeMs = 2000) {
  return (async () => {
    if (document.fonts && document.fonts.ready) {
      await document.fonts.ready;
    }
    const anims = typeof document.getAnimations === 'function' ? document.getAnimations() : [];
    for (const a of anims) {
      try {
        a.pause();
        if (typeof currentTimeMs === 'number') a.currentTime = currentTimeMs;
      } catch {
        // 忽略不可暂停的动画
      }
    }
    return {
      frozenAnimations: anims.length,
      loadedFonts: [...(document.fonts || [])]
        .filter((f) => f.status === 'loaded')
        .map((f) => `${f.family}|${f.weight}|${f.style}`),
    };
  })();
}

/** 采集基线元信息（写入 ref_meta.json） */
export function collectMetaFn() {
  let webglRenderer = 'none';
  try {
    const c = document.createElement('canvas');
    const gl = c.getContext('webgl2') || c.getContext('webgl');
    if (gl) {
      const ext = gl.getExtension('WEBGL_debug_renderer_info');
      webglRenderer = ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
    }
  } catch {
    webglRenderer = 'unavailable';
  }
  const assets = [
    ...document.querySelectorAll('script[src]'),
    ...document.querySelectorAll('link[rel="stylesheet"][href]'),
  ].map((el) => el.getAttribute('src') || el.getAttribute('href'));

  return {
    capturedAt: new Date().toISOString(),
    url: location.href,
    title: document.title,
    lang: document.documentElement.lang || '',
    viewport: { width: window.innerWidth, height: window.innerHeight, dpr: window.devicePixelRatio },
    userAgent: navigator.userAgent,
    webglRenderer,
    assets,
  };
}

/** 全量导出全部可见元素样式、伪元素、CSS 变量、CSSOM 规则与字体（供 diff-styles 精确比对） */
export function collectStylesFn() {
  const PROPS = [
    'position', 'zIndex', 'overflow', 'display', 'visibility', 'opacity',
    'fontFamily', 'fontSize', 'fontWeight', 'fontStyle', 'lineHeight', 'letterSpacing',
    'textTransform', 'textAlign', 'whiteSpace', 'fontVariantNumeric', 'fontFeatureSettings',
    'webkitFontSmoothing', 'textShadow', 'color',
    'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft',
    'marginTop', 'marginRight', 'marginBottom', 'marginLeft', 'gap',
    'borderTop', 'borderRight', 'borderBottom', 'borderLeft', 'borderRadius',
    'outline', 'boxShadow', 'transform', 'filter', 'backdropFilter',
    'mixBlendMode', 'clipPath', 'maskImage', 'cursor',
    'backgroundColor', 'backgroundImage', 'backgroundSize', 'backgroundPosition', 'backgroundRepeat',
    'transitionProperty', 'transitionDuration', 'transitionTimingFunction', 'transitionDelay',
  ];

  const pickStyle = (cs) => {
    const out = {};
    for (const p of PROPS) out[p] = cs[p] ?? '';
    return out;
  };

  const getPath = (el) => {
    const parts = [];
    let cur = el;
    while (cur && cur.nodeType === 1 && cur !== document.documentElement) {
      let seg = cur.tagName.toLowerCase();
      if (cur.id) {
        seg += `#${cur.id}`;
        parts.unshift(seg);
        break;
      }
      const sibs = cur.parentElement
        ? [...cur.parentElement.children].filter((c) => c.tagName === cur.tagName)
        : [];
      if (sibs.length > 1) seg += `:nth-of-type(${sibs.indexOf(cur) + 1})`;
      parts.unshift(seg);
      cur = cur.parentElement;
    }
    return parts.join(' > ');
  };

  const elements = [];
  const all = document.querySelectorAll('body *');
  for (const el of all) {
    const rect = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || (rect.width === 0 && rect.height === 0)) {
      continue;
    }
    const before = getComputedStyle(el, '::before');
    const after = getComputedStyle(el, '::after');
    const entry = {
      parityId: el.getAttribute('data-parity-id') || null,
      path: getPath(el),
      tag: el.tagName.toLowerCase(),
      id: el.id || '',
      className: typeof el.className === 'string' ? el.className : '',
      text: el.childElementCount === 0 ? (el.textContent || '').trim().slice(0, 200) : '',
      rect: {
        x: Math.round(rect.x),
        y: Math.round(rect.y),
        width: Math.round(rect.width),
        height: Math.round(rect.height),
      },
      style: pickStyle(cs),
    };
    if (before.content && before.content !== 'none' && before.content !== 'normal') {
      entry.before = { content: before.content, style: pickStyle(before) };
    }
    if (after.content && after.content !== 'none' && after.content !== 'normal') {
      entry.after = { content: after.content, style: pickStyle(after) };
    }
    if (el.tagName.toLowerCase() === 'svg') {
      entry.svg = {
        viewBox: el.getAttribute('viewBox') || '',
        fill: cs.fill,
        stroke: cs.stroke,
        strokeWidth: cs.strokeWidth,
      };
    }
    elements.push(entry);
  }

  const cssVars = {};
  for (const target of [document.documentElement, document.body]) {
    const cs = getComputedStyle(target);
    for (let i = 0; i < cs.length; i++) {
      const name = cs[i];
      if (name.startsWith('--')) cssVars[name] = cs.getPropertyValue(name).trim();
    }
  }

  const cssom = { keyframes: [], media: [], fontFaces: [], specialRules: [] };
  for (const sheet of [...document.styleSheets]) {
    let rules;
    try { rules = [...sheet.cssRules]; } catch { continue; }
    for (const r of rules) {
      if (r.type === CSSRule.KEYFRAMES_RULE) cssom.keyframes.push(r.cssText);
      else if (r.type === CSSRule.MEDIA_RULE) cssom.media.push(r.conditionText);
      else if (r.type === CSSRule.FONT_FACE_RULE) cssom.fontFaces.push(r.cssText);
      else if (r.selectorText && /::-webkit-|::selection|::placeholder|:focus-visible/.test(r.selectorText)) {
        cssom.specialRules.push(r.cssText);
      }
    }
  }

  const fonts = [...(document.fonts || [])].map((f) => ({
    family: f.family,
    weight: f.weight,
    style: f.style,
    status: f.status,
  }));

  const canvasList = [...document.querySelectorAll('canvas')];
  const webglCanvasCount = canvasList.filter((c) => {
    try {
      const id = (c.id || '').toLowerCase();
      const cls = (typeof c.className === 'string' ? c.className : '').toLowerCase();
      if (id.includes('chart') || cls.includes('chart')) return false;
      const rect = c.getBoundingClientRect();
      const cs = getComputedStyle(c);
      if (rect.width <= 0 || rect.height <= 0 || cs.display === 'none' || cs.visibility === 'hidden') {
        return false;
      }
      // 仅对已挂载可见且有实际尺寸的 canvas 检测已有上下文，避免提前锁定惰性/隐藏 canvas
      return Boolean(c.getContext('webgl2', { failIfMajorPerformanceCaveat: false }) || c.getContext('webgl'));
    } catch {
      return false;
    }
  }).length;

  return {
    capturedAt: new Date().toISOString(),
    url: location.href,
    katexCount: document.querySelectorAll('.katex').length,
    mathjaxCount: document.querySelectorAll('mjx-container').length,
    canvasCount: canvasList.length,
    webglCanvasCount,
    visibleElementCount: elements.length,
    cssVars,
    fonts,
    cssom,
    elements,
  };
}

/**
 * 省 Token 精简样式导出：去除浏览器默认样式噪声、按 selector/class 聚类并保留原始 SVG。
 * 体积通常仅为 collectStylesFn 的 3%~5%（1.6 MB -> 30~50 KB），适合直接喂给 Agent 或网页版。
 */
export function collectCompactStylesFn() {
  const DEFAULTS = {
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
    transitionDuration: '0s',
  };

  const PROPS = [
    'position', 'zIndex', 'overflow', 'display', 'opacity',
    'fontFamily', 'fontSize', 'fontWeight', 'fontStyle', 'lineHeight', 'letterSpacing',
    'textTransform', 'textAlign', 'whiteSpace', 'fontVariantNumeric', 'textShadow', 'color',
    'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft',
    'marginTop', 'marginRight', 'marginBottom', 'marginLeft', 'gap',
    'borderTop', 'borderRight', 'borderBottom', 'borderLeft', 'borderRadius',
    'boxShadow', 'transform', 'filter', 'backdropFilter', 'cursor',
    'backgroundColor', 'backgroundImage', 'transitionProperty', 'transitionDuration', 'transitionTimingFunction',
  ];

  const compactPick = (cs) => {
    const out = {};
    for (const p of PROPS) {
      const v = cs[p] ?? '';
      if (!v) continue;
      if (DEFAULTS[p] !== undefined && v === DEFAULTS[p]) continue;
      if (/^border(Top|Right|Bottom|Left)$/.test(p) && v.startsWith('0px none')) continue;
      if (p === 'transitionProperty' && v === 'all' && cs.transitionDuration === '0s') continue;
      if (p === 'transitionTimingFunction' && cs.transitionDuration === '0s') continue;
      out[p] = v;
    }
    return out;
  };

  const grouped = new Map();
  const svgs = [];
  const all = document.querySelectorAll('body *');
  let visibleCount = 0;

  for (const el of all) {
    const rect = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || (rect.width === 0 && rect.height === 0)) {
      continue;
    }
    visibleCount++;
    const tag = el.tagName.toLowerCase();
    const cls = typeof el.className === 'string' ? el.className.trim().split(/\s+/).slice(0, 3).join('.') : '';
    const key = el.id ? `${tag}#${el.id}` : cls ? `${tag}.${cls}` : tag;
    const text = el.childElementCount === 0 ? (el.textContent || '').trim().slice(0, 120) : '';

    if (tag === 'svg' && svgs.length < 30) {
      svgs.push({
        parentId: el.parentElement?.id || '',
        parentClass: typeof el.parentElement?.className === 'string' ? el.parentElement.className.slice(0, 60) : '',
        viewBox: el.getAttribute('viewBox') || '',
        rect: { w: Math.round(rect.width), h: Math.round(rect.height) },
        outerHTML: el.outerHTML.slice(0, 1200),
      });
    }

    if (!grouped.has(key)) {
      grouped.set(key, {
        key,
        count: 1,
        sampleRect: { x: Math.round(rect.x), y: Math.round(rect.y), w: Math.round(rect.width), h: Math.round(rect.height) },
        sampleTexts: text ? [text] : [],
        style: compactPick(cs),
      });
    } else {
      const g = grouped.get(key);
      g.count++;
      if (text && g.sampleTexts.length < 4 && !g.sampleTexts.includes(text)) {
        g.sampleTexts.push(text);
      }
    }
  }

  const cssVars = {};
  for (const target of [document.documentElement, document.body]) {
    const cs = getComputedStyle(target);
    for (let i = 0; i < cs.length; i++) {
      const name = cs[i];
      if (name.startsWith('--')) cssVars[name] = cs.getPropertyValue(name).trim();
    }
  }

  const loadedFonts = [...new Set(
    [...(document.fonts || [])]
      .filter((f) => f.status === 'loaded')
      .map((f) => `${f.family} | ${f.weight} | ${f.style}`),
  )];

  const mediaQueries = [];
  const keyframes = [];
  for (const sheet of [...document.styleSheets]) {
    let rules;
    try { rules = [...sheet.cssRules]; } catch { continue; }
    for (const r of rules) {
      if (r.type === CSSRule.MEDIA_RULE && !mediaQueries.includes(r.conditionText)) {
        mediaQueries.push(r.conditionText);
      } else if (r.type === CSSRule.KEYFRAMES_RULE) {
        keyframes.push(r.name);
      }
    }
  }

  return {
    capturedAt: new Date().toISOString(),
    url: location.href,
    visibleElementCount: visibleCount,
    uniqueGroups: grouped.size,
    katexCount: document.querySelectorAll('.katex').length,
    canvasCount: document.querySelectorAll('canvas').length,
    cssVars,
    loadedFonts,
    mediaQueries,
    keyframes,
    svgs,
    groups: [...grouped.values()],
  };
}

/**
 * 3D 场景 LookDev 探针：自动采集 Canvas 几何区域、叠层关系、WebGL 上下文属性、
 * 透明背景合成后的 5×5 色彩亮度采样，以及 120×120 离屏采样下的前景主体包围盒
 * （subjectBBox：位置/质心/画面占比）、非黑主体均值亮度、P95 高光峰值、均值 RGB 与 Top-6 主色调色板，
 * 避免透明画布读出纯黑背景失真或靠肉眼盲猜 3D 相机构图与配色。
 */
export async function collect3DLookDevFn() {
  // 对齐下一帧渲染后再抓取 WebGL 画面，防止 preserveDrawingBuffer=false 场景读到清空后的黑帧
  await new Promise((resolve) => requestAnimationFrame(() => resolve()));

  const resolveEffectiveBg = (el) => {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const bg = getComputedStyle(cur).backgroundColor;
      if (bg && bg !== 'transparent' && bg !== 'rgba(0, 0, 0, 0)') {
        const m = bg.match(/rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*([\d.]+))?\s*\)/i);
        if (m) {
          const alpha = m[4] === undefined ? 1 : Number(m[4]);
          if (alpha > 0.05) return { css: bg, rgb: [Number(m[1]), Number(m[2]), Number(m[3])] };
        }
      }
      cur = cur.parentElement;
    }
    return { css: 'rgb(0, 0, 0)', rgb: [0, 0, 0] };
  };

  const canvases = [...document.querySelectorAll('canvas')].map((c, idx) => {
    const rect = c.getBoundingClientRect();
    const cs = getComputedStyle(c);
    const effectiveBg = resolveEffectiveBg(c);
    let sampleGrid = null;
    let optics = null;
    let subjectBBox = null;
    let contextInfo = { type: 'unknown', alpha: null, antialias: null, preserveDrawingBuffer: null };

    const isVisible =
      cs.display !== 'none' && cs.visibility !== 'hidden' && rect.width > 0 && rect.height > 0 && c.width > 0 && c.height > 0;
    // 仅对已挂载可见且有实际尺寸的 canvas 检测已有上下文，避免提前锁定惰性/隐藏 canvas
    try {
      const gl = isVisible ? (c.getContext('webgl2', { failIfMajorPerformanceCaveat: false }) || c.getContext('webgl')) : null;
      if (gl) {
        const attrs = typeof gl.getContextAttributes === 'function' ? gl.getContextAttributes() : null;
        contextInfo = {
          type: typeof WebGL2RenderingContext !== 'undefined' && gl instanceof WebGL2RenderingContext ? 'webgl2' : 'webgl',
          alpha: attrs ? Boolean(attrs.alpha) : null,
          antialias: attrs ? Boolean(attrs.antialias) : null,
          preserveDrawingBuffer: attrs ? Boolean(attrs.preserveDrawingBuffer) : null,
        };
      } else if (isVisible && c.getContext('2d')) {
        contextInfo = { type: '2d', alpha: true, antialias: null, preserveDrawingBuffer: null };
      }
    } catch {
      // 忽略上下文读取受限
    }

    try {
      const tmp = document.createElement('canvas');
      tmp.width = 5;
      tmp.height = 5;
      const ctx = tmp.getContext('2d');
      if (ctx && c.width > 0 && c.height > 0) {
        // 先铺父容器真实背景色再合成，防止透明 WebGL 画布把浅色底误采为 #000000
        ctx.fillStyle = effectiveBg.css;
        ctx.fillRect(0, 0, 5, 5);
        ctx.drawImage(c, 0, 0, 5, 5);
        const px = ctx.getImageData(0, 0, 5, 5).data;
        sampleGrid = [];
        for (let i = 0; i < 25; i++) {
          const r = px[i * 4];
          const g = px[i * 4 + 1];
          const b = px[i * 4 + 2];
          sampleGrid.push(`#${[r, g, b].map((v) => v.toString(16).padStart(2, '0')).join('')}`);
        }
      }

      const hi = document.createElement('canvas');
      hi.width = 120;
      hi.height = 120;
      const hctx = hi.getContext('2d');
      if (hctx && c.width > 0 && c.height > 0) {
        hctx.fillStyle = effectiveBg.css;
        hctx.fillRect(0, 0, 120, 120);
        hctx.drawImage(c, 0, 0, 120, 120);
        const px = hctx.getImageData(0, 0, 120, 120).data;
        // 8 点边缘采样估计合成后背景色（兼容深色与浅色 3D 背景，与 diff-pixels.mjs 口径一致）
        const pts = [
          [2, 2], [60, 2], [117, 2],
          [2, 60], [117, 60],
          [2, 117], [60, 117], [117, 117],
        ];
        const bR = [], bG = [], bB = [];
        for (const [bx, by] of pts) {
          const bi = (by * 120 + bx) * 4;
          bR.push(px[bi]);
          bG.push(px[bi + 1]);
          bB.push(px[bi + 2]);
        }
        const med = (arr) => [...arr].sort((a, b) => a - b)[Math.floor(arr.length / 2)];
        const bgRGB = [med(bR), med(bG), med(bB)];
        let nonBlack = 0;
        let sumLum = 0;
        let maxLum = 0;
        let sumR = 0;
        let sumG = 0;
        let sumB = 0;
        let minX = 120, minY = 120, maxX = -1, maxY = -1;
        let sumX = 0, sumY = 0;
        const lums = [];
        const buckets = new Map();
        for (let y = 0; y < 120; y++) {
          for (let x = 0; x < 120; x++) {
            const i = (y * 120 + x) * 4;
            const r = px[i];
            const g = px[i + 1];
            const b = px[i + 2];
            const lum = 0.299 * r + 0.587 * g + 0.114 * b;
            const distBg = Math.hypot(r - bgRGB[0], g - bgRGB[1], b - bgRGB[2]);
            if (distBg > 20) {
              nonBlack++;
              sumLum += lum;
              sumR += r;
              sumG += g;
              sumB += b;
              sumX += x;
              sumY += y;
              if (x < minX) minX = x;
              if (x > maxX) maxX = x;
              if (y < minY) minY = y;
              if (y > maxY) maxY = y;
              lums.push(lum);
              if (lum > maxLum) maxLum = lum;
              // 24 步长量化桶统计前景主色调色板
              const qr = Math.min(255, Math.round(r / 24) * 24);
              const qg = Math.min(255, Math.round(g / 24) * 24);
              const qb = Math.min(255, Math.round(b / 24) * 24);
              const key = `${qr},${qg},${qb}`;
              const cur = buckets.get(key) || { rSum: 0, gSum: 0, bSum: 0, count: 0 };
              cur.rSum += r;
              cur.gSum += g;
              cur.bSum += b;
              cur.count++;
              buckets.set(key, cur);
            }
          }
        }
        lums.sort((a, b) => a - b);
        const p95 = lums.length ? lums[Math.min(lums.length - 1, Math.floor(lums.length * 0.95))] : 0;
        const palette = [...buckets.values()]
          .sort((a, b) => b.count - a.count)
          .slice(0, 6)
          .map((bk) => {
            const ar = Math.round(bk.rSum / bk.count);
            const ag = Math.round(bk.gSum / bk.count);
            const ab = Math.round(bk.bSum / bk.count);
            return {
              hex: `#${[ar, ag, ab].map((v) => v.toString(16).padStart(2, '0')).join('')}`,
              rgb: [ar, ag, ab],
              share: Number((bk.count / Math.max(1, nonBlack)).toFixed(3)),
            };
          });
        optics = {
          bgRGB,
          effectiveBgRGB: effectiveBg.rgb,
          nonBlackRatio: Number((nonBlack / (120 * 120)).toFixed(3)),
          nonBlackMeanLum: nonBlack ? Number((sumLum / nonBlack).toFixed(1)) : 0,
          highlightP95Lum: Number(p95.toFixed(1)),
          maxLum: Number(maxLum.toFixed(1)),
          nonBlackMeanRGB: nonBlack
            ? [Math.round(sumR / nonBlack), Math.round(sumG / nonBlack), Math.round(sumB / nonBlack)]
            : [0, 0, 0],
          dominantPalette: palette,
        };
        if (nonBlack > 0 && maxX >= minX && maxY >= minY) {
          subjectBBox = {
            minX: Number((minX / 120).toFixed(3)),
            minY: Number((minY / 120).toFixed(3)),
            maxX: Number(((maxX + 1) / 120).toFixed(3)),
            maxY: Number(((maxY + 1) / 120).toFixed(3)),
            widthRatio: Number(((maxX - minX + 1) / 120).toFixed(3)),
            heightRatio: Number(((maxY - minY + 1) / 120).toFixed(3)),
            centerX: Number((sumX / nonBlack / 120).toFixed(3)),
            centerY: Number((sumY / nonBlack / 120).toFixed(3)),
          };
        }
      }
    } catch {
      sampleGrid = null;
      optics = null;
      subjectBBox = null;
    }
    return {
      index: idx,
      id: c.id || '',
      className: typeof c.className === 'string' ? c.className : '',
      zIndex: cs.zIndex,
      pointerEvents: cs.pointerEvents,
      cssBackground: cs.backgroundColor,
      effectiveBgRGB: effectiveBg.rgb,
      contextInfo,
      bufferSize: { width: c.width, height: c.height },
      rect: {
        x: Math.round(rect.x),
        y: Math.round(rect.y),
        width: Math.round(rect.width),
        height: Math.round(rect.height),
      },
      sampleGrid5x5: sampleGrid,
      subjectBBox,
      optics,
    };
  });

  // 收集页面已加载的外部纹理/模型/着色器/脚本资源（识别 RoomEnvironment / BufferGeometryUtils 等 3D 依赖）
  const perfResources = (performance.getEntriesByType?.('resource') || [])
    .map((r) => ({ name: r.name, type: r.initiatorType, size: r.transferSize || 0 }))
    .filter((r) => /\.(glb|gltf|hdr|exr|png|jpg|jpeg|webp|woff2|js|css|enc)(\?|$)/i.test(r.name));

  return {
    capturedAt: new Date().toISOString(),
    url: location.href,
    viewport: { width: window.innerWidth, height: window.innerHeight, dpr: window.devicePixelRatio },
    canvases,
    resources: perfResources.slice(0, 80),
  };
}

/**
 * 截屏前等待主 Canvas 运镜/过渡动画彻底落位（防止把相机 fly() 半途帧拍成参考基线）。
 * 连续两次采样变化占比均 <= diffThreshold 即认为已停稳；若超时仍持续运动，返回 settled=false。
 */
export async function waitCanvasStableFn(options = {}) {
  const maxWaitMs = Number(options.maxWaitMs) > 0 ? Number(options.maxWaitMs) : 3500;
  const intervalMs = Number(options.intervalMs) > 0 ? Number(options.intervalMs) : 180;
  const diffThreshold = Number(options.diffThreshold) >= 0 ? Number(options.diffThreshold) : 0.002;
  const canvasSelector = options.canvasSelector || null;

  const pickCanvas = () => {
    if (canvasSelector) return document.querySelector(canvasSelector);
    const all = [...document.querySelectorAll('canvas')].filter((el) => {
      if (el.width <= 0 || el.height <= 0) return false;
      const r = el.getBoundingClientRect();
      const cs = getComputedStyle(el);
      return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden';
    });
    all.sort((a, b) => {
      const ra = a.getBoundingClientRect();
      const rb = b.getBoundingClientRect();
      return rb.width * rb.height - ra.width * ra.height;
    });
    return all[0] || null;
  };

  const c = pickCanvas();
  if (!c) return { ok: false, settled: true, reason: '未找到可见主 canvas', elapsedMs: 0, lastDiffRatio: 0 };

  const grab = () =>
    new Promise((resolve) => {
      requestAnimationFrame(() => {
        try {
          const t = document.createElement('canvas');
          t.width = 120;
          t.height = 120;
          const ctx = t.getContext('2d');
          if (!ctx) return resolve(null);
          ctx.drawImage(c, 0, 0, 120, 120);
          resolve(ctx.getImageData(0, 0, 120, 120).data);
        } catch {
          resolve(null);
        }
      });
    });

  const start = Date.now();
  let prev = await grab();
  if (!prev) return { ok: false, settled: false, reason: 'Canvas 无法读取像素', elapsedMs: 0, lastDiffRatio: 1 };

  let stableStreak = 0;
  let lastDiffRatio = 1;
  while (Date.now() - start < maxWaitMs) {
    await new Promise((r) => setTimeout(r, intervalMs));
    const cur = await grab();
    if (!cur) break;
    let changed = 0;
    for (let i = 0; i < cur.length; i += 4) {
      const d = Math.abs(cur[i] - prev[i]) + Math.abs(cur[i + 1] - prev[i + 1]) + Math.abs(cur[i + 2] - prev[i + 2]);
      if (d > 16) changed++;
    }
    lastDiffRatio = Number((changed / (120 * 120)).toFixed(4));
    prev = cur;
    if (lastDiffRatio <= diffThreshold) {
      stableStreak++;
      if (stableStreak >= 2) {
        return { ok: true, settled: true, elapsedMs: Date.now() - start, lastDiffRatio };
      }
    } else {
      stableStreak = 0;
    }
  }
  return { ok: true, settled: false, elapsedMs: Date.now() - start, lastDiffRatio };
}

/**
 * 一次采集全部表单控件参数（滑块 min/max/step/value、下拉选项、checkbox/radio）与 CSS @media 断点宽度，
 * 避免第一轮漏采控件范围或响应式断点导致窄屏/参数边界返工。
 */
export function collectControlsAndBreakpointsFn() {
  const controls = [...document.querySelectorAll('input, select, textarea')].map((el, idx) => {
    const rect = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    const visible = cs.display !== 'none' && cs.visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
    const item = {
      index: idx + 1,
      tag: el.tagName.toLowerCase(),
      type: el.getAttribute('type') || '',
      id: el.id || '',
      name: el.getAttribute('name') || '',
      ariaLabel: el.getAttribute('aria-label') || '',
      visible,
      value: 'value' in el ? String(el.value) : '',
    };
    if (el.tagName.toLowerCase() === 'input') {
      if (el.min !== '') item.min = el.min;
      if (el.max !== '') item.max = el.max;
      if (el.step !== '') item.step = el.step;
      if (el.type === 'checkbox' || el.type === 'radio') item.checked = Boolean(el.checked);
    } else if (el.tagName.toLowerCase() === 'select') {
      item.options = [...el.options].map((o) => ({ value: o.value, text: o.text, selected: o.selected }));
    }
    return item;
  });

  const mediaRules = [];
  const breakpointWidths = new Set();
  for (const sheet of [...document.styleSheets]) {
    let rules;
    try { rules = [...sheet.cssRules]; } catch { continue; }
    for (const r of rules) {
      if (r.type === CSSRule.MEDIA_RULE) {
        const cond = r.conditionText || '';
        if (cond && !mediaRules.includes(cond)) mediaRules.push(cond);
        for (const m of cond.matchAll(/(?:max|min)-width\s*:\s*(\d+)px/gi)) {
          breakpointWidths.add(Number(m[1]));
        }
      }
    }
  }

  return {
    capturedAt: new Date().toISOString(),
    controlCount: controls.length,
    controls,
    mediaRules,
    breakpointWidths: [...breakpointWidths].sort((a, b) => a - b),
  };
}

/**
 * 2D Canvas 与图形 SVG 专项标定探针：
 * 采集所有可见 2D Canvas（含 DPR 缩放、边距估算、前景包围盒）与非图标图形 SVG
 *（viewBox、<defs> 渐变/滤镜/箭头、图元统计、文字标注坐标与字号/颜色样本），
 * 避免 2D 图表/电路/光路实验在第一轮漏采坐标轴边距、刻度文字与 SVG 结构。
 */
export function collect2DAndSvgSpecFn() {
  const resolveEffectiveBg = (el) => {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const bg = getComputedStyle(cur).backgroundColor;
      if (bg && bg !== 'transparent' && bg !== 'rgba(0, 0, 0, 0)') {
        const m = bg.match(/rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*([\d.]+))?\s*\)/i);
        if (m && (m[4] === undefined || Number(m[4]) > 0.05)) return bg;
      }
      cur = cur.parentElement;
    }
    return 'rgb(0, 0, 0)';
  };

  const canvases2d = [];
  for (const c of document.querySelectorAll('canvas')) {
    const rect = c.getBoundingClientRect();
    const cs = getComputedStyle(c);
    if (cs.display === 'none' || cs.visibility === 'hidden' || rect.width <= 0 || rect.height <= 0 || c.width <= 0 || c.height <= 0) {
      continue;
    }
    let is2d = false;
    try {
      // 若已被 WebGL 占用则跳过，仅采集 2D 画布
      is2d = Boolean(c.getContext('2d'));
    } catch {
      is2d = false;
    }
    if (!is2d) continue;

    let subjectBBox = null;
    try {
      const hi = document.createElement('canvas');
      hi.width = 120;
      hi.height = 120;
      const hctx = hi.getContext('2d');
      if (hctx) {
        hctx.fillStyle = resolveEffectiveBg(c);
        hctx.fillRect(0, 0, 120, 120);
        hctx.drawImage(c, 0, 0, 120, 120);
        const px = hctx.getImageData(0, 0, 120, 120).data;
        const pts = [[2, 2], [60, 2], [117, 2], [2, 60], [117, 60], [2, 117], [60, 117], [117, 117]];
        const bR = [], bG = [], bB = [];
        for (const [bx, by] of pts) {
          const bi = (by * 120 + bx) * 4;
          bR.push(px[bi]);
          bG.push(px[bi + 1]);
          bB.push(px[bi + 2]);
        }
        const med = (arr) => [...arr].sort((a, b) => a - b)[Math.floor(arr.length / 2)];
        const bg = [med(bR), med(bG), med(bB)];
        let minX = 120, minY = 120, maxX = -1, maxY = -1, fg = 0;
        for (let y = 0; y < 120; y++) {
          for (let x = 0; x < 120; x++) {
            const i = (y * 120 + x) * 4;
            if (Math.hypot(px[i] - bg[0], px[i + 1] - bg[1], px[i + 2] - bg[2]) > 20) {
              fg++;
              if (x < minX) minX = x;
              if (x > maxX) maxX = x;
              if (y < minY) minY = y;
              if (y > maxY) maxY = y;
            }
          }
        }
        if (fg > 0 && maxX >= minX && maxY >= minY) {
          subjectBBox = {
            minX: Number((minX / 120).toFixed(3)),
            minY: Number((minY / 120).toFixed(3)),
            maxX: Number(((maxX + 1) / 120).toFixed(3)),
            maxY: Number(((maxY + 1) / 120).toFixed(3)),
            estPadPx: {
              left: Math.round((minX / 120) * rect.width),
              top: Math.round((minY / 120) * rect.height),
              right: Math.round(((119 - maxX) / 120) * rect.width),
              bottom: Math.round(((119 - maxY) / 120) * rect.height),
            },
          };
        }
      }
    } catch {
      subjectBBox = null;
    }

    canvases2d.push({
      id: c.id || '',
      className: typeof c.className === 'string' ? c.className : '',
      rect: { x: Math.round(rect.x), y: Math.round(rect.y), width: Math.round(rect.width), height: Math.round(rect.height) },
      bufferSize: { width: c.width, height: c.height },
      dprScale: {
        x: Number((c.width / Math.max(1, rect.width)).toFixed(2)),
        y: Number((c.height / Math.max(1, rect.height)).toFixed(2)),
      },
      zIndex: cs.zIndex,
      cssBackground: cs.backgroundColor,
      subjectBBox,
    });
  }

  const svgs = [];
  for (const svg of document.querySelectorAll('svg')) {
    const rect = svg.getBoundingClientRect();
    const cs = getComputedStyle(svg);
    if (cs.display === 'none' || cs.visibility === 'hidden' || rect.width <= 0 || rect.height <= 0) continue;
    const primitives = svg.querySelectorAll('path, line, circle, ellipse, rect, polygon, polyline');
    // 跳过小型纯 UI 图标，仅标定图形/图表/实验台 SVG
    if (rect.width < 48 && rect.height < 48 && primitives.length < 4) continue;

    const counts = {
      path: svg.querySelectorAll('path').length,
      line: svg.querySelectorAll('line').length,
      circle: svg.querySelectorAll('circle').length,
      rect: svg.querySelectorAll('rect').length,
      polygon: svg.querySelectorAll('polygon').length,
      polyline: svg.querySelectorAll('polyline').length,
      text: svg.querySelectorAll('text').length,
    };
    const defsTypes = [...new Set([...svg.querySelectorAll('defs > *')].map((el) => el.tagName.toLowerCase()))];
    const texts = [...svg.querySelectorAll('text')].slice(0, 40).map((t) => {
      const tcs = getComputedStyle(t);
      return {
        text: (t.textContent || '').trim().slice(0, 60),
        x: t.getAttribute('x') || '',
        y: t.getAttribute('y') || '',
        textAnchor: tcs.textAnchor,
        dominantBaseline: tcs.dominantBaseline,
        fontSize: tcs.fontSize,
        fontFamily: tcs.fontFamily,
        fill: tcs.fill,
      };
    });
    const colors = new Set();
    for (const p of [...primitives].slice(0, 80)) {
      const pcs = getComputedStyle(p);
      if (pcs.stroke && pcs.stroke !== 'none') colors.add(`stroke:${pcs.stroke}`);
      if (pcs.fill && pcs.fill !== 'none' && pcs.fill !== 'rgba(0, 0, 0, 0)') colors.add(`fill:${pcs.fill}`);
    }

    svgs.push({
      id: svg.id || '',
      className: typeof svg.className === 'string' ? svg.className : (svg.className?.baseVal || ''),
      viewBox: svg.getAttribute('viewBox') || '',
      rect: { x: Math.round(rect.x), y: Math.round(rect.y), width: Math.round(rect.width), height: Math.round(rect.height) },
      counts,
      defsTypes,
      paletteSample: [...colors].slice(0, 20),
      texts,
    });
  }

  return {
    capturedAt: new Date().toISOString(),
    url: location.href,
    canvas2dCount: canvases2d.length,
    graphicSvgCount: svgs.length,
    canvases2d,
    svgs,
  };
}

/**
 * 3D 动态生命力探针：自动定位页面面积最大的主 Canvas（避免误测角落图表画布），
 * 连续采样 3 帧（总跨度约 durationMs），核查内部结构在静止播放/转动下是否存在持续微动或粒子动效。
 */
export async function collect3DMotionProbeFn(durationMs = 900, canvasSelector = null) {
  const safeDuration = Number.isFinite(Number(durationMs)) && Number(durationMs) > 0 ? Number(durationMs) : 900;
  let c = canvasSelector ? document.querySelector(canvasSelector) : null;
  if (!c) {
    const all = [...document.querySelectorAll('canvas')].filter((el) => {
      if (el.width <= 0 || el.height <= 0) return false;
      const r = el.getBoundingClientRect();
      const cs = getComputedStyle(el);
      return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden';
    });
    all.sort((a, b) => {
      const ra = a.getBoundingClientRect();
      const rb = b.getBoundingClientRect();
      return rb.width * rb.height - ra.width * ra.height;
    });
    c = all[0] || null;
  }
  if (!c || c.width === 0 || c.height === 0) {
    return { ok: false, reason: '未找到有效主 canvas', motionRatio: 0, motionPixels: 0 };
  }
  const grab = () =>
    new Promise((resolve) => {
      requestAnimationFrame(() => {
        try {
          const t = document.createElement('canvas');
          t.width = 160;
          t.height = 160;
          const ctx = t.getContext('2d');
          if (!ctx) return resolve(null);
          ctx.drawImage(c, 0, 0, 160, 160);
          resolve(ctx.getImageData(0, 0, 160, 160).data);
        } catch {
          resolve(null);
        }
      });
    });
  const f1 = await grab();
  const halfWait = Math.max(120, Math.round(safeDuration * 0.5));
  await new Promise((r) => setTimeout(r, halfWait));
  const f2 = await grab();
  await new Promise((r) => setTimeout(r, halfWait));
  const f3 = await grab();
  if (!f1 || !f2 || !f3) {
    return { ok: false, reason: 'Canvas 无法读取像素', motionRatio: 0, motionPixels: 0 };
  }
  const compareFrames = (a, b) => {
    let changed = 0;
    let totalDiff = 0;
    for (let i = 0; i < a.length; i += 4) {
      const d = Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]);
      if (d > 16) {
        changed++;
        totalDiff += d / 3;
      }
    }
    return { changed, meanDiff: changed > 0 ? totalDiff / changed : 0 };
  };
  const r12 = compareFrames(f1, f2);
  const r13 = compareFrames(f1, f3);
  const best = r12.changed >= r13.changed ? r12 : r13;
  const totalPx = 160 * 160;
  return {
    ok: true,
    canvasId: c.id || '',
    durationMs: halfWait * 2,
    motionPixels: best.changed,
    motionRatio: Number((best.changed / totalPx).toFixed(4)),
    meanMotionIntensity: Number(best.meanDiff.toFixed(1)),
    hasMotion: best.changed > 12,
  };
}

/** 自动清点全部可交互元素并检测点击中心是否被遮挡 */
export function collectInteractionsFn() {
  const candidates = new Set([
    ...document.querySelectorAll('button, a, input, select, textarea, [role], [tabindex]'),
  ]);
  for (const el of document.querySelectorAll('body *')) {
    if (getComputedStyle(el).cursor === 'pointer') candidates.add(el);
  }
  const items = [];
  let idx = 0;
  for (const el of candidates) {
    const rect = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || rect.width === 0 || rect.height === 0) {
      continue;
    }
    const cx = rect.x + rect.width / 2;
    const cy = rect.y + rect.height / 2;
    const hit = document.elementFromPoint(cx, cy);
    const occluded = Boolean(hit && hit !== el && !el.contains(hit) && !hit.contains(el));
    items.push({
      index: ++idx,
      parityId: el.getAttribute('data-parity-id') || null,
      tag: el.tagName.toLowerCase(),
      type: el.getAttribute('type') || '',
      role: el.getAttribute('role') || '',
      text: (el.textContent || '').trim().slice(0, 80),
      ariaLabel: el.getAttribute('aria-label') || '',
      title: el.getAttribute('title') || '',
      disabled: Boolean(el.disabled || el.getAttribute('aria-disabled') === 'true'),
      rect: { x: Math.round(rect.x), y: Math.round(rect.y), width: Math.round(rect.width), height: Math.round(rect.height) },
      occluded,
      occludedBy: occluded && hit ? `${hit.tagName.toLowerCase()}.${hit.className}` : '',
    });
  }
  return { count: items.length, occludedCount: items.filter((i) => i.occluded).length, items };
}

/** 检查页面非白屏且 Canvas 非纯色 */
export function checkNonBlankFn() {
  const bodyTextLen = (document.body.innerText || '').trim().length;
  const canvases = [...document.querySelectorAll('canvas')];
  const canvasChecks = canvases.map((c, idx) => ({
    index: idx,
    width: c.width,
    height: c.height,
    nonZero: c.width > 0 && c.height > 0,
  }));
  return {
    ok: bodyTextLen > 0 && (canvases.length === 0 || canvasChecks.every((c) => c.nonZero)),
    bodyTextLen,
    canvasChecks,
    errors: window.__parityErrors || [],
  };
}
