#!/usr/bin/env node
/**
 * 解析网页大模型输出的多文件分隔块，按路径白名单一键安全落盘到本地仓库。
 *
 * 约定格式：
 * === FILE: src/feature/types.ts ===
 * ...完整文件内容...
 * === END FILE ===
 *
 * 用法：
 *   pbpaste | node scripts/handoff/apply-handoff.mjs --allow "src/feature/,docs/feature/" [--dry-run] [--verify] [--check-cmd "npm test"]
 *   node scripts/handoff/apply-handoff.mjs --input response.md --lab <id> [--dry-run] [--verify]   # 兼容模式
 */

import fs from 'node:fs';
import path from 'node:path';
import { execSync } from 'node:child_process';

const ROOT = process.cwd();

function parseArgs(argv) {
  const args = {
    scope: '',
    lab: '',
    allow: '',
    input: '',
    checkCmd: '',
    dryRun: false,
    verify: false,
  };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--scope' && argv[i + 1]) args.scope = argv[++i];
    else if (k === '--lab' && argv[i + 1]) args.lab = argv[++i];
    else if (k === '--allow' && argv[i + 1]) args.allow = argv[++i];
    else if (k === '--input' && argv[i + 1]) args.input = argv[++i];
    else if (k === '--check-cmd' && argv[i + 1]) args.checkCmd = argv[++i];
    else if (k === '--dry-run') args.dryRun = true;
    else if (k === '--verify') args.verify = true;
    else if (!k.startsWith('--') && !args.scope) args.scope = k;
  }
  return args;
}

function readStdin() {
  return new Promise((resolve, reject) => {
    if (process.stdin.isTTY) {
      resolve('');
      return;
    }
    let data = '';
    process.stdin.setEncoding('utf8');
    process.stdin.on('data', (chunk) => {
      data += chunk;
    });
    process.stdin.on('end', () => resolve(data));
    process.stdin.on('error', reject);
  });
}

function stripOuterCodeFence(rawContent) {
  const trimmed = rawContent.replace(/^\r?\n/, '').replace(/\r?\n$/, '');
  const fenceMatch = trimmed.match(/^```[a-zA-Z0-9_-]*\r?\n([\s\S]*?)\r?\n```$/);
  if (fenceMatch) {
    return fenceMatch[1] + '\n';
  }
  return trimmed + '\n';
}

function parseFileBlocks(text) {
  const regex = /^===\s*FILE:\s*(.+?)\s*===\s*\r?\n([\s\S]*?)^===\s*END FILE\s*===\s*$/gm;
  const files = [];
  let match;
  while ((match = regex.exec(text)) !== null) {
    const relPath = match[1].trim().replace(/\\/g, '/').replace(/^\/+/, '');
    const content = stripOuterCodeFence(match[2]);
    files.push({ relPath, content });
  }
  return files;
}

function resolveAllowedPrefixes(args) {
  if (args.allow) {
    return args.allow
      .split(',')
      .map((s) => path.posix.normalize(s.trim().replace(/\\/g, '/').replace(/^\/+/, '')))
      .filter((s) => s && s !== '.' && !s.split('/').includes('..'));
  }
  if (args.lab) {
    return [
      `src/labs/${args.lab}/`,
      `doc/${args.lab}/`,
      `public/labs/${args.lab}/`,
      'src/labs/registry/',
    ];
  }
  return [];
}

function isSensitiveBlocked(normalized) {
  if (normalized === '.git' || normalized.startsWith('.git/')) return true;
  const base = path.posix.basename(normalized);
  if (base === '.env' || base.startsWith('.env.')) return true;
  return false;
}

function isWithinRootRealpath(absTarget) {
  const realRoot = fs.realpathSync(ROOT);
  let probe = absTarget;
  while (!fs.existsSync(probe)) {
    const parent = path.dirname(probe);
    if (parent === probe) break;
    probe = parent;
  }
  const realProbe = fs.realpathSync(probe);
  return realProbe === realRoot || realProbe.startsWith(realRoot + path.sep);
}

function isAllowedPath(relPath, prefixes) {
  if (!relPath || path.isAbsolute(relPath)) return false;
  const normalized = path.posix.normalize(relPath.replace(/\\/g, '/'));
  const segments = normalized.split('/');
  if (normalized === '.' || segments.includes('..') || isSensitiveBlocked(normalized)) return false;
  if (!isWithinRootRealpath(path.resolve(ROOT, normalized))) return false;
  return prefixes.some((p) => {
    const cleanDir = p.endsWith('/') ? p : `${p}/`;
    const cleanExact = p.endsWith('/') ? p.slice(0, -1) : p;
    return normalized === cleanExact || normalized.startsWith(cleanDir);
  });
}

function inferCheckCommand() {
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
      // 忽略解析异常
    }
  }
  if (fs.existsSync(path.join(ROOT, 'pyproject.toml'))) return 'python3 -m pytest';
  return '';
}

async function main() {
  const args = parseArgs(process.argv);
  const prefixes = resolveAllowedPrefixes(args);
  if (prefixes.length === 0) {
    console.error('用法: pbpaste | node apply-handoff.mjs --allow "<prefix1>,<prefix2>" [--dry-run] [--verify] [--check-cmd "<cmd>"]');
    console.error('兼容模式: --lab <id>');
    process.exit(1);
  }

  const rawText = args.input ? fs.readFileSync(args.input, 'utf8') : await readStdin();
  if (!rawText.trim()) {
    console.error('[apply-handoff] 未读取到任何输入内容。请确认剪贴板已复制回复，或使用 --input <file>。');
    process.exit(1);
  }

  const blocks = parseFileBlocks(rawText);
  if (blocks.length === 0) {
    console.error('[apply-handoff] 未解析到任何 `=== FILE: <path> === ... === END FILE ===` 代码块。');
    process.exit(1);
  }

  const blocked = blocks.filter((b) => !isAllowedPath(b.relPath, prefixes));
  if (blocked.length > 0) {
    console.error('[apply-handoff] 检测到超出安全白名单的路径，已中止写入：');
    for (const b of blocked) {
      console.error(`  - 禁止路径: ${b.relPath}`);
    }
    console.error(`允许范围: ${prefixes.join(', ')}`);
    process.exit(2);
  }

  console.log(`\n[apply-handoff] 共解析到 ${blocks.length} 个文件${args.dryRun ? '（dry-run 预览，未落盘）' : ''}：`);
  for (const { relPath, content } of blocks) {
    const absPath = path.join(ROOT, relPath);
    const existed = fs.existsSync(absPath);
    const lines = content.split('\n').length - 1;
    console.log(`  ${existed ? '更新' : '新建'} ${relPath} (${lines} 行)`);

    if (!args.dryRun) {
      fs.mkdirSync(path.dirname(absPath), { recursive: true });
      fs.writeFileSync(absPath, content, 'utf8');
    }
  }

  if (!args.dryRun && args.verify) {
    const cmd = args.checkCmd || inferCheckCommand();
    if (!cmd) {
      console.log('\n[apply-handoff] 未指定 --check-cmd 且无法自动推断验证命令，已跳过验证。');
      return;
    }
    console.log(`\n[apply-handoff] 正在执行验证：${cmd} ...`);
    try {
      execSync(cmd, { cwd: ROOT, stdio: 'inherit' });
      console.log(`\n[apply-handoff] 验证通过（${cmd}）！`);
    } catch {
      console.error('\n[apply-handoff] 验证失败。可补充 --mode fix --run-check 重新打包修复。');
      process.exit(1);
    }
  }
}

main().catch((err) => {
  console.error('[apply-handoff] 执行异常:', err);
  process.exit(1);
});
