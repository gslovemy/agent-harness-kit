#!/usr/bin/env node
/**
 * 解析 Gemini 网页版输出的多文件分隔块，一键安全落盘到本地仓库。
 *
 * 约定格式：
 * === FILE: src/labs/<labId>/types.ts ===
 * ...完整文件内容...
 * === END FILE ===
 *
 * 用法（macOS 剪贴板直接落盘）：
 *   pbpaste | node scripts/parity/apply-handoff.mjs --lab <labId> [--dry-run] [--verify]
 * 或从文件读取：
 *   node scripts/parity/apply-handoff.mjs --lab <labId> --input response.md [--dry-run] [--verify]
 */

import fs from 'node:fs';
import path from 'node:path';
import { execSync } from 'node:child_process';

const ROOT = process.cwd();

function parseArgs(argv) {
  const args = {
    lab: '',
    input: '',
    dryRun: false,
    verify: false,
  };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--lab' && argv[i + 1]) args.lab = argv[++i];
    else if (k === '--input' && argv[i + 1]) args.input = argv[++i];
    else if (k === '--dry-run') args.dryRun = true;
    else if (k === '--verify') args.verify = true;
    else if (!k.startsWith('--') && !args.lab) args.lab = k;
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

function isAllowedPath(relPath, labId) {
  if (!relPath || relPath.includes('..') || path.isAbsolute(relPath)) return false;
  const normalized = path.posix.normalize(relPath);
  if (normalized.startsWith('..')) return false;

  const allowedPrefixes = [
    `src/labs/${labId}/`,
    `doc/${labId}/`,
    `public/labs/${labId}/`,
  ];
  if (allowedPrefixes.some((p) => normalized.startsWith(p))) return true;
  if (/^src\/labs\/registry\/[a-z0-9_-]+\.ts$/.test(normalized)) return true;
  return false;
}

async function main() {
  const args = parseArgs(process.argv);
  if (!args.lab) {
    console.error('用法: pbpaste | node scripts/parity/apply-handoff.mjs --lab <labId> [--dry-run] [--verify]');
    process.exit(1);
  }

  const rawText = args.input ? fs.readFileSync(args.input, 'utf8') : await readStdin();
  if (!rawText.trim()) {
    console.error('[apply-handoff] 未读取到任何输入内容。请确认剪贴板已复制 Gemini 回复，或使用 --input <file>。');
    process.exit(1);
  }

  const blocks = parseFileBlocks(rawText);
  if (blocks.length === 0) {
    console.error('[apply-handoff] 未解析到任何 `=== FILE: <path> === ... === END FILE ===` 代码块。');
    console.error('请确认 Gemini 网页版严格按交接协议输出了分隔标记。');
    process.exit(1);
  }

  const blocked = blocks.filter((b) => !isAllowedPath(b.relPath, args.lab));
  if (blocked.length > 0) {
    console.error('[apply-handoff] 检测到超出安全白名单的路径，已中止写入：');
    for (const b of blocked) {
      console.error(`  - 禁止路径: ${b.relPath}`);
    }
    console.error(`允许范围: src/labs/${args.lab}/**, doc/${args.lab}/**, public/labs/${args.lab}/**, src/labs/registry/*.ts`);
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
    console.log('\n[apply-handoff] 正在执行验证：pnpm test && pnpm build ...');
    try {
      execSync('pnpm test && pnpm build', { cwd: ROOT, stdio: 'inherit' });
      console.log('\n[apply-handoff] 验证通过（pnpm test && pnpm build 全绿）！');
    } catch {
      console.error('\n[apply-handoff] 验证失败。可运行以下命令生成修复包喂回 Gemini 网页版：');
      console.error(`  node scripts/parity/pack-for-web.mjs --lab ${args.lab} --mode fix --run-check`);
      process.exit(1);
    }
  }
}

main().catch((err) => {
  console.error('[apply-handoff] 执行异常:', err);
  process.exit(1);
});
