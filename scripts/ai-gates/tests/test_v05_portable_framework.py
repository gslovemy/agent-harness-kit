#!/usr/bin/env python3
"""End-to-end tests for Agent Harness Kit v0.5.0 portable framework:
- Four-runtime adapter compiler (Antigravity + Cursor + Claude Code + Codex)
- Token budget & SSOT gate
- One-command bootstrap (React+Vite+TS / Python repo auto-profiling)
- Three-track supplement (scan / scaffold / safety guardrails / apply)
- Pluggable patrol (enable/disable drivers, isolated worktree upgrade, anti-degradation ratchet)
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def _find_kit_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "kit.layout.json").is_file() and (parent / "core/cli/bootstrap.py").is_file():
            return parent
        cand = parent / ".agents/kit"
        if (cand / "kit.layout.json").is_file() and (cand / "core/cli/bootstrap.py").is_file():
            return cand
    raise FileNotFoundError("kit root not found")


KIT = _find_kit_root()
BOOTSTRAP = KIT / "core/cli/bootstrap.py"
SUPPLEMENT = KIT / "core/cli/supplement.py"
TOKEN_GATE = KIT / "core/cli/token_budget_gate.py"
ADAPTER_COMPILE = KIT / "core/cli/adapter_compile.py"
CHECK_ADAPTERS = KIT / "core/cli/check_adapters.py"
PATROL = KIT / "extensions/patrol/patrol.py"
DARWIN_ADAPTER = KIT / "extensions/patrol/evaluators/darwin_adapter.py"


def _run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=False)


def _init_git(root: Path) -> None:
    _run(["git", "init", "-b", "main"], cwd=root)
    _run(["git", "config", "user.email", "test@example.com"], cwd=root)
    _run(["git", "config", "user.name", "Test Bot"], cwd=root)


class V05PortableFrameworkTests(unittest.TestCase):
    def test_kit_self_skills_pass_token_budget_gate(self) -> None:
        res = _run([sys.executable, str(TOKEN_GATE), "--root", str(KIT), "--kit-self", "--json"])
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        payload = json.loads(res.stdout)
        self.assertEqual(payload["code"], "KIT_TOKEN_BUDGET_OK")

    def test_bootstrap_typescript_repo_and_four_runtime_adapters(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "demo-web"
            root.mkdir()
            (root / "package.json").write_text(
                json.dumps(
                    {
                        "name": "demo-web",
                        "scripts": {"dev": "vite", "build": "tsc -b && vite build", "test": "vitest run"},
                        "dependencies": {"react": "^19.0.0"},
                        "devDependencies": {"vite": "^6.0.0", "typescript": "^5.7.0"},
                    }
                ),
                encoding="utf-8",
            )
            (root / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")

            res = _run([sys.executable, str(BOOTSTRAP), "--root", str(root), "--auto", "--mode", "symlink", "--json"])
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["code"], "KIT_BOOTSTRAP_OK")
            self.assertEqual(payload["data"]["project_id"], "demo-web")
            self.assertIn("universal", payload["data"]["installed_packs"])
            self.assertIn("frontend-ts", payload["data"]["installed_packs"])

            # Four runtimes present and valid
            agy_rule = root / ".agents/rules/factuality-and-baseline.md"
            cur_rule = root / ".cursor/rules/factuality-and-baseline.mdc"
            self.assertTrue(agy_rule.is_file())
            self.assertTrue(cur_rule.is_file())
            self.assertIn("trigger: always_on", agy_rule.read_text(encoding="utf-8"))
            self.assertIn("alwaysApply: true", cur_rule.read_text(encoding="utf-8"))
            fe_agy = (root / ".agents/rules/frontend-discipline.md").read_text(encoding="utf-8")
            self.assertIn('globs: "src/**/*.ts, src/**/*.tsx, src/**/*.css"', fe_agy)
            self.assertTrue((root / ".agents/skills").is_symlink())
            self.assertTrue((root / ".cursor/skills").is_symlink())
            self.assertTrue((root / ".claude/skills").is_symlink())
            self.assertEqual((root / "CLAUDE.md").read_text(encoding="utf-8"), "@AGENTS.md\n")

            # Tampering with generated Antigravity rule must be caught by check_adapters
            agy_rule.write_text("# tampered\n", encoding="utf-8")
            bad = _run([sys.executable, str(CHECK_ADAPTERS), "--root", str(root), "--json"])
            self.assertEqual(bad.returncode, 1)

            # Recompiling restores valid state
            fix = _run([sys.executable, str(ADAPTER_COMPILE), "--root", str(root), "--json"])
            self.assertEqual(fix.returncode, 0, fix.stdout + fix.stderr)
            ok = _run([sys.executable, str(CHECK_ADAPTERS), "--root", str(root), "--json"])
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)

    def test_token_budget_catches_oversized_skill_and_missing_ssot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "budget-app"
            root.mkdir()
            (root / "pyproject.toml").write_text("[project]\nname = 'budget-app'\n", encoding="utf-8")
            boot = _run([sys.executable, str(BOOTSTRAP), "--root", str(root), "--auto", "--mode", "symlink", "--json"])
            self.assertEqual(boot.returncode, 0, boot.stdout + boot.stderr)

            # Create an oversized skill without registering in AGENTS.md
            fat_dir = root / ".agents/budget-app/skills/fat-skill"
            fat_dir.mkdir(parents=True)
            (fat_dir / "SKILL.md").write_text(
                "---\nname: fat-skill\ndescription: too big\n---\n\n" + ("x" * 5000) + "\n",
                encoding="utf-8",
            )
            res = _run([sys.executable, str(TOKEN_GATE), "--root", str(root), "--json"])
            self.assertEqual(res.returncode, 1)
            errs = " ".join(json.loads(res.stdout)["data"]["errors"])
            self.assertIn("Skill size exceeds budget", errs)
            self.assertIn("SSOT missing entry", errs)

    def test_supplement_three_tracks_and_stable_guardrail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "supp-app"
            root.mkdir()
            (root / "package.json").write_text(
                json.dumps({"name": "supp-app", "dependencies": {"react": "^19.0.0", "three": "^0.180.0"}}),
                encoding="utf-8",
            )
            boot = _run([sys.executable, str(BOOTSTRAP), "--root", str(root), "--auto", "--mode", "symlink", "--json"])
            self.assertEqual(boot.returncode, 0, boot.stdout + boot.stderr)

            # Scan detects Three.js stack drift
            scanned = _run([sys.executable, str(SUPPLEMENT), "scan", "--root", str(root), "--json"])
            self.assertEqual(scanned.returncode, 0, scanned.stdout + scanned.stderr)
            gaps = json.loads(scanned.stdout)["data"]["gaps"]
            self.assertTrue(any(g["suggested_id"] == "3d-lookdev" for g in gaps))

            # Attempting to create always_on rule without --approve-stable must be blocked (exit 2)
            blocked = _run(
                [
                    sys.executable,
                    str(SUPPLEMENT),
                    "scaffold",
                    "--root",
                    str(root),
                    "--track",
                    "B",
                    "--id",
                    "unapproved-core",
                    "--scope",
                    "always",
                    "--json",
                ]
            )
            self.assertEqual(blocked.returncode, 2)
            self.assertEqual(json.loads(blocked.stdout)["code"], "KIT_SUPPLEMENT_APPROVAL_REQUIRED")

            # Scaffolding C-track skill + B-track experimental rule + apply passes all gates
            sc_c = _run(
                [
                    sys.executable,
                    str(SUPPLEMENT),
                    "scaffold",
                    "--root",
                    str(root),
                    "--track",
                    "C",
                    "--id",
                    "3d-lookdev",
                    "--desc",
                    "Three.js 3D 质感验收",
                    "--json",
                ]
            )
            self.assertEqual(sc_c.returncode, 0, sc_c.stdout + sc_c.stderr)
            sc_b = _run(
                [
                    sys.executable,
                    str(SUPPLEMENT),
                    "scaffold",
                    "--root",
                    str(root),
                    "--track",
                    "B",
                    "--id",
                    "shader-guard",
                    "--desc",
                    "着色器变更约束",
                    "--json",
                ]
            )
            self.assertEqual(sc_b.returncode, 0, sc_b.stdout + sc_b.stderr)
            applied = _run([sys.executable, str(SUPPLEMENT), "apply", "--root", str(root), "--json"])
            self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
            self.assertIn("3d-lookdev", (root / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertTrue((root / ".agents/rules/shader-guard.md").is_file())

    def test_patrol_pluggable_drivers_worktree_isolation_and_ratchet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "patrol-app"
            launchd_dir = Path(tmp) / "launchd"
            root.mkdir()
            _init_git(root)
            (root / "package.json").write_text(
                json.dumps({"name": "patrol-app", "dependencies": {"react": "^19.0.0", "prisma": "^6.0.0"}}),
                encoding="utf-8",
            )
            boot = _run([sys.executable, str(BOOTSTRAP), "--root", str(root), "--auto", "--mode", "symlink", "--json"])
            self.assertEqual(boot.returncode, 0, boot.stdout + boot.stderr)
            _run(["git", "add", "-A"], cwd=root)
            _run(["git", "commit", "-m", "chore: initial bootstrap"], cwd=root)

            # 1. Enable & disable all three pluggable drivers cleanly
            for drv, extra in (
                ("github-actions", []),
                ("local-launchd", ["--launchd-dir", str(launchd_dir)]),
                ("git-hook", []),
            ):
                en = _run([sys.executable, str(PATROL), "enable", "--root", str(root), "--driver", drv, *extra, "--json"])
                self.assertEqual(en.returncode, 0, en.stdout + en.stderr)
                if drv == "local-launchd":
                    st = _run([sys.executable, str(PATROL), "status", "--root", str(root), "--launchd-dir", str(launchd_dir), "--json"])
                    self.assertEqual(st.returncode, 0, st.stdout + st.stderr)
                    self.assertTrue(json.loads(st.stdout)["data"]["drivers"]["local-launchd"])
                dis = _run([sys.executable, str(PATROL), "disable", "--root", str(root), "--driver", drv, *extra, "--json"])
                self.assertEqual(dis.returncode, 0, dis.stdout + dis.stderr)

            self.assertFalse((root / ".github/workflows/kit-patrol.yml").exists())
            self.assertFalse((launchd_dir / "com.kit.patrol.patrol-app.plist").exists())
            self.assertFalse((root / ".git/hooks/post-merge").exists())

            # 2. Run worktree-isolated L2 patrol: main branch stays untouched, isolated branch created
            res = _run(
                [
                    sys.executable,
                    str(PATROL),
                    "run",
                    "--root",
                    str(root),
                    "--mode",
                    "l1_auto_l2_pr",
                    "--worktree-isolate",
                    "--json",
                ]
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            data = json.loads(res.stdout)["data"]
            self.assertTrue(data["changed"])
            self.assertTrue(data["branch"].startswith("chore/kit-patrol-"))
            cur_branch = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root).stdout.strip()
            self.assertEqual(cur_branch, "main")
            self.assertTrue((root / ".agents/patrol-app/evolution/patrol-latest.md").is_file())

            # 3. Anti-degradation ratchet rejects regressed Skill text
            spec = importlib.util.spec_from_file_location("darwin_adapter_test", DARWIN_ADAPTER)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            good_skill = (
                "---\nname: good\ndescription: test\n---\n\n"
                "## 1. 红线\n- 禁止跳过测试。\n- 🔴 CHECKPOINT：人确认。\n"
                "## 2. 步骤\n1. 执行命令\n2. 失败时回滚。\n"
            )
            bad_skill = "---\nname: good\n---\n\n建议可以考虑灵活把握，Cursor only。\n"
            ev = mod.evaluate_skill_change(good_skill, bad_skill, mode="structural")
            self.assertFalse(ev["accepted"])
            self.assertTrue(ev["regressions"])

    def test_one_click_install_to_project_and_incremental_update(self) -> None:
        install_script = KIT / "scripts/install_to_project.sh"
        self.assertTrue(install_script.is_file())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "other-fe-app"
            root.mkdir()
            (root / "package.json").write_text(
                json.dumps(
                    {
                        "name": "other-fe-app",
                        "scripts": {"dev": "vite", "build": "vite build", "test": "vitest run"},
                        "dependencies": {"react": "^19.0.0"},
                        "devDependencies": {"vite": "^6.0.0"},
                    }
                ),
                encoding="utf-8",
            )
            (root / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")

            # 1. 一键全量安装全部通用 Skill 与扩展脚本
            res = _run(
                [
                    "bash",
                    str(install_script),
                    str(root),
                    "--skills",
                    "all",
                    "--ext",
                    "patrol,ui-parity,web-handoff",
                    "--json",
                ]
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            payload = json.loads(res.stdout)
            self.assertEqual(payload["code"], "KIT_BOOTSTRAP_OK")
            for sk in ("git-commit-pro", "arch-de-entropy", "ui-parity", "web-handoff", "kit-patrol"):
                self.assertTrue((root / ".agents/other-fe-app/skills" / sk / "SKILL.md").is_file(), sk)
                self.assertIn(sk, (root / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertTrue((root / "scripts/parity/diff-pixels.mjs").is_file())
            self.assertTrue((root / "scripts/parity/capture-template.mjs").is_file())
            self.assertTrue((root / "scripts/handoff/pack-for-web.mjs").is_file())
            self.assertTrue((root / "scripts/handoff/apply-handoff.mjs").is_file())
            self.assertTrue((root / "scripts/dev_worktree.sh").is_file())

            # 2. 老项目追加自定义 Rule/Skill 与 AGENTS 自定义段落后，--update 必须保留用户资产
            custom_rule = root / ".agents/other-fe-app/rules/custom-domain.md"
            custom_rule.write_text(
                "---\nscope: on_demand\ndescription: \"自定义业务约束\"\n---\n\n# 自定义\n",
                encoding="utf-8",
            )
            custom_skill = root / ".agents/other-fe-app/skills/my-biz/SKILL.md"
            custom_skill.parent.mkdir(parents=True, exist_ok=True)
            custom_skill.write_text(
                "---\nname: my-biz\ndescription: \"自定义业务 Skill\"\n---\n\n# Biz\n",
                encoding="utf-8",
            )
            agents_path = root / "AGENTS.md"
            agents_path.write_text(
                agents_path.read_text(encoding="utf-8") + "\n## 自定义章节\n- 必须保留这段说明。\n",
                encoding="utf-8",
            )

            upd = _run(["bash", str(install_script), str(root), "--update", "--json"])
            self.assertEqual(upd.returncode, 0, upd.stdout + upd.stderr)
            upd_payload = json.loads(upd.stdout)
            self.assertIn("ui-parity", upd_payload["data"]["enabled_extensions"])
            self.assertIn("web-handoff", upd_payload["data"]["enabled_extensions"])
            self.assertIn("ui-parity", upd_payload["data"]["installed_skills"])
            self.assertIn("enabled_extensions: \"patrol,ui-parity,web-handoff\"", (root / ".agents/other-fe-app/project.meta.yaml").read_text(encoding="utf-8"))
            self.assertTrue(custom_rule.is_file())
            self.assertTrue(custom_skill.is_file())
            agents_after = agents_path.read_text(encoding="utf-8")
            self.assertIn("必须保留这段说明", agents_after)
            self.assertIn("my-biz", agents_after)
            self.assertIn("custom-domain.md", agents_after)

            # 3. 验证参数化后的 web-handoff 脚本在通用目录结构下可用（含 ./ 前缀、合法文件名含 ..、拦截越界与路径穿越）
            if shutil_which := __import__("shutil").which("node"):
                doc_dir = root / "docs/checkout"
                src_dir = root / "src/checkout"
                doc_dir.mkdir(parents=True, exist_ok=True)
                src_dir.mkdir(parents=True, exist_ok=True)
                (doc_dir / "spec.md").write_text("# Checkout Spec\n", encoding="utf-8")
                pack_res = _run(
                    [
                        shutil_which,
                        str(root / "scripts/handoff/pack-for-web.mjs"),
                        "--scope",
                        "checkout",
                        "--src",
                        "src/checkout",
                        "--doc",
                        "docs/checkout",
                        "--allow",
                        "src/checkout/,docs/checkout/",
                    ],
                    cwd=root,
                )
                self.assertEqual(pack_res.returncode, 0, pack_res.stdout + pack_res.stderr)
                self.assertTrue((root / "tmp/handoff/checkout/00_prompt.md").is_file())

                resp_ok = root / "tmp/resp_ok.md"
                resp_ok.write_text(
                    "=== FILE: src/checkout/foo..bar.ts ===\nexport const ok = true;\n=== END FILE ===\n",
                    encoding="utf-8",
                )
                apply_ok = _run(
                    [
                        shutil_which,
                        str(root / "scripts/handoff/apply-handoff.mjs"),
                        "--input",
                        str(resp_ok),
                        "--allow",
                        "./src/checkout/,./docs/checkout/",
                    ],
                    cwd=root,
                )
                self.assertEqual(apply_ok.returncode, 0, apply_ok.stdout + apply_ok.stderr)
                self.assertTrue((src_dir / "foo..bar.ts").is_file())

                resp_bad = root / "tmp/resp_bad.md"
                resp_bad.write_text(
                    "=== FILE: src/checkout/../../evil.ts ===\n// traversal\n=== END FILE ===\n",
                    encoding="utf-8",
                )
                apply_bad = _run(
                    [
                        shutil_which,
                        str(root / "scripts/handoff/apply-handoff.mjs"),
                        "--input",
                        str(resp_bad),
                        "--allow",
                        "./src/checkout/,./docs/checkout/",
                    ],
                    cwd=root,
                )
                self.assertEqual(apply_bad.returncode, 2)

    def test_newbie_regressions_six_fixes(self) -> None:
        """覆盖 5 轮盲测暴露的 6 项核心修复，防止回退。"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "ts-app"
            root.mkdir()
            _init_git(root)
            (root / "package.json").write_text(
                json.dumps(
                    {
                        "name": "ts-app",
                        "dependencies": {"react": "^19.0.0", "three": "^0.180.0"},
                        "devDependencies": {"vite": "^6.0.0", "typescript": "^5.8.0"},
                    }
                ),
                encoding="utf-8",
            )
            (root / "src").mkdir()
            (root / "src/app.ts").write_text("export const ok = 1;\n", encoding="utf-8")
            (root / "doc").mkdir()
            (root / "doc/notes.md").write_text("# notes\n", encoding="utf-8")
            _run(["git", "add", "-A"], cwd=root)
            _run(["git", "commit", "-m", "chore: init"], cwd=root)
            # 构造 doc/ 下的 3 次 fix 提交，验证 scan 不再把 doc/ 当成代码热点噪声
            for idx in range(3):
                (root / "doc/notes.md").write_text(f"# notes {idx}\n", encoding="utf-8")
                _run(["git", "add", "-A"], cwd=root)
                _run(["git", "commit", "-m", f"fix(doc): update {idx}"], cwd=root)

            boot = _run([sys.executable, str(BOOTSTRAP), "--root", str(root), "--auto", "--json"])
            self.assertEqual(boot.returncode, 0, boot.stdout + boot.stderr)

            # 1. 多行 YAML description: >- 不再渲染为字面量 ">-"
            agents_text = (root / "AGENTS.md").read_text(encoding="utf-8")
            self.assertNotIn("| >- |", agents_text)

            # 2. JS/TS 项目默认 example-no-console 限定在 src/**，不误杀 scripts/ CLI 的 console.log
            const_cfg = json.loads((root / ".agents/ts-app/constitution.rules.json").read_text(encoding="utf-8"))
            ex_rule = next(r for r in const_cfg["rules"] if r["id"] == "example-no-console")
            self.assertIn("src/**/*.ts", ex_rule["path_globs"])

            # 3. 嵌套路径 .agents/kit/scripts/ai-gates/quality_gate.sh 与 run_benchmarks.sh 均直接通过，且支持 --json 在末尾
            qg = _run(
                ["bash", str(root / ".agents/kit/scripts/ai-gates/quality_gate.sh"), "--skip-analyze", "--json"],
                cwd=root,
            )
            self.assertEqual(qg.returncode, 0, qg.stdout + qg.stderr)
            self.assertEqual(json.loads(qg.stdout)["code"], "KIT_QUALITY_GATE_OK")

            bm = _run(["bash", str(root / ".agents/kit/scripts/ai-gates/run_benchmarks.sh")], cwd=root)
            self.assertEqual(bm.returncode, 0, bm.stdout + bm.stderr)

            # 4. scan 过滤 doc/ 与 .agents/ 噪声热点
            scan = _run([sys.executable, str(root / ".agents/kit/core/cli/supplement.py"), "scan", "--root", str(root), "--json"])
            self.assertEqual(scan.returncode, 0, scan.stdout + scan.stderr)
            gap_ids = [g["suggested_id"] for g in json.loads(scan.stdout)["data"]["gaps"]]
            self.assertFalse(any("doc" in gid or "agents" in gid for gid in gap_ids), gap_ids)

            # 5. Track A scaffold --json 严格单条合法 JSON（无 stdout 污染），且支持 --path-glob 与 next_steps
            sc_a = _run(
                [
                    sys.executable,
                    str(root / ".agents/kit/core/cli/supplement.py"),
                    "scaffold",
                    "--root",
                    str(root),
                    "--track",
                    "A",
                    "--id",
                    "no-ts-ignore",
                    "--desc",
                    "禁止新增 @ts-ignore",
                    "--pattern",
                    "@ts-ignore",
                    "--seed-line",
                    "// @ts-ignore",
                    "--seed-file",
                    "src/app.ts",
                    "--path-glob",
                    "src/**/*.ts",
                    "--json",
                ]
            )
            self.assertEqual(sc_a.returncode, 0, sc_a.stdout + sc_a.stderr)
            sc_a_payload = json.loads(sc_a.stdout)
            self.assertEqual(sc_a_payload["code"], "KIT_SUPPLEMENT_SCAFFOLDED")
            self.assertTrue(sc_a_payload["data"].get("next_steps"))
            cand = json.loads((root / ".agents/ts-app/evolution/candidates/no-ts-ignore.json").read_text(encoding="utf-8"))
            self.assertEqual(cand["path_globs"], ["src/**/*.ts"])

            # 6. Track B scaffold 支持 --globs 自动写入 frontmatter
            sc_b = _run(
                [
                    sys.executable,
                    str(root / ".agents/kit/core/cli/supplement.py"),
                    "scaffold",
                    "--root",
                    str(root),
                    "--track",
                    "B",
                    "--id",
                    "guard-src-core",
                    "--desc",
                    "核心目录防复发约束",
                    "--globs",
                    "src/**/*.ts,src/**/*.tsx",
                    "--json",
                ]
            )
            self.assertEqual(sc_b.returncode, 0, sc_b.stdout + sc_b.stderr)
            rule_text = (root / ".agents/ts-app/rules/guard-src-core.md").read_text(encoding="utf-8")
            self.assertIn('globs: ["src/**/*.ts", "src/**/*.tsx"]', rule_text)

    def test_multiline_yaml_and_prefixed_skill_dedup(self) -> None:
        ac_spec = importlib.util.spec_from_file_location("ac_test", ADAPTER_COMPILE)
        ac = importlib.util.module_from_spec(ac_spec)
        ac_spec.loader.exec_module(ac)
        meta_folded, _ = ac.parse_rule_source(
            "---\nname: demo\ndescription: >-\n  第一行说明\n  第二行说明\n---\n\n正文\n"
        )
        self.assertEqual(meta_folded["description"], "第一行说明 第二行说明")
        meta_literal, _ = ac.parse_rule_source(
            "---\nname: demo2\ndescription: |\n  line1\n  line2\n---\n"
        )
        self.assertEqual(meta_literal["description"], "line1\nline2")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "prefixed-app"
            root.mkdir()
            _init_git(root)
            (root / "package.json").write_text(
                json.dumps({"name": "prefixed-app", "dependencies": {"three": "^0.187.0"}}),
                encoding="utf-8",
            )
            boot = _run([sys.executable, str(BOOTSTRAP), "--root", str(root), "--auto", "--mode", "symlink", "--json"])
            self.assertEqual(boot.returncode, 0, boot.stdout + boot.stderr)
            sc = _run(
                [
                    sys.executable,
                    str(SUPPLEMENT),
                    "scaffold",
                    "--root",
                    str(root),
                    "--track",
                    "C",
                    "--id",
                    "lab-3d-lookdev",
                    "--desc",
                    "3D 舞台质感还原",
                    "--json",
                ]
            )
            self.assertEqual(sc.returncode, 0, sc.stdout + sc.stderr)
            scanned = _run([sys.executable, str(SUPPLEMENT), "scan", "--root", str(root), "--json"])
            self.assertEqual(scanned.returncode, 0, scanned.stdout + scanned.stderr)
            gaps = json.loads(scanned.stdout)["data"]["gaps"]
            self.assertFalse(any(g["suggested_id"] == "3d-lookdev" for g in gaps))

            rep = _run([sys.executable, str(PATROL), "run", "--root", str(root), "--mode", "report_only", "--json"])
            self.assertEqual(rep.returncode, 0, rep.stdout + rep.stderr)
            self.assertEqual(json.loads(rep.stdout)["data"]["l3_alerts"], [])

    def test_dry_run_is_strictly_read_only_and_matches_conflict_semantics(self) -> None:
        installer = KIT / "scripts/install_to_project.sh"
        with tempfile.TemporaryDirectory() as tmp:
            # 1. 目标目录不存在时必须失败且绝不创建目录
            missing = Path(tmp) / "does-not-exist"
            miss_res = _run(["bash", str(installer), str(missing), "--dry-run", "--json"])
            self.assertEqual(miss_res.returncode, 1)
            self.assertEqual(json.loads(miss_res.stdout)["code"], "KIT_BOOTSTRAP_TARGET_NOT_FOUND")
            self.assertFalse(missing.exists())

            # 2. 正常仓库 --dry-run 严格零写入，且对既有自定义文件发出 overwrite_warnings
            root = Path(tmp) / "dry-demo"
            root.mkdir()
            (root / "package.json").write_text(
                json.dumps({"name": "dry-demo", "dependencies": {"react": "^19.0.0"}}),
                encoding="utf-8",
            )
            (root / "CLAUDE.md").write_text("# Custom team Claude guide\n", encoding="utf-8")
            (root / ".cursor/rules").mkdir(parents=True)
            (root / ".cursor/rules/local.mdc").write_text("# hand-authored rule\n", encoding="utf-8")

            before_files = sorted(str(p.relative_to(root)) for p in root.rglob("*"))
            dry = _run(["bash", str(installer), str(root), "--dry-run", "--json"])
            self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
            payload = json.loads(dry.stdout)
            self.assertEqual(payload["code"], "KIT_BOOTSTRAP_DRY_RUN")
            self.assertTrue(payload["data"]["dry_run"])
            self.assertEqual(payload["data"]["profile"]["stack"], "TypeScript")
            warnings = " ".join(payload["data"]["overwrite_warnings"])
            self.assertIn("CLAUDE.md", warnings)
            self.assertIn(".cursor/rules/local.mdc", warnings)
            after_files = sorted(str(p.relative_to(root)) for p in root.rglob("*"))
            self.assertEqual(before_files, after_files)

            # 3. 已有项目包且未传 --update 时，--dry-run 与真实跑均冲突报错且不提前写入 .agents/kit
            pack_only = Path(tmp) / "conflict-demo"
            pack_only.mkdir()
            (pack_only / ".agents/conflict-demo").mkdir(parents=True)
            (pack_only / ".agents/conflict-demo/project.meta.yaml").write_text(
                'project:\n  id: "conflict-demo"\nkit:\n  version: "0.5.0"\n',
                encoding="utf-8",
            )
            dry_conflict = _run([sys.executable, str(BOOTSTRAP), "--root", str(pack_only), "--auto", "--dry-run", "--json"])
            self.assertEqual(dry_conflict.returncode, 1)
            self.assertEqual(json.loads(dry_conflict.stdout)["code"], "KIT_BOOTSTRAP_CONFLICT")
            real_conflict = _run([sys.executable, str(BOOTSTRAP), "--root", str(pack_only), "--auto", "--json"])
            self.assertEqual(real_conflict.returncode, 1)
            self.assertEqual(json.loads(real_conflict.stdout)["code"], "KIT_BOOTSTRAP_CONFLICT")
            self.assertFalse((pack_only / ".agents/kit").exists())

            # 4. --update 绝不向存量仓重注已被业务移除的示例 benchmarks
            upd_repo = Path(tmp) / "upd-demo"
            upd_repo.mkdir()
            (upd_repo / "pyproject.toml").write_text("[project]\nname = 'upd-demo'\n", encoding="utf-8")
            init_res = _run([sys.executable, str(BOOTSTRAP), "--root", str(upd_repo), "--auto", "--mode", "symlink", "--json"])
            self.assertEqual(init_res.returncode, 0, init_res.stdout + init_res.stderr)
            ex_case = upd_repo / ".agents/upd-demo/benchmarks/cases/01-example-no-console"
            self.assertTrue(ex_case.is_dir())
            import shutil as _shutil
            _shutil.rmtree(ex_case)
            upd_res = _run([sys.executable, str(BOOTSTRAP), "--root", str(upd_repo), "--auto", "--update", "--mode", "symlink", "--json"])
            self.assertEqual(upd_res.returncode, 0, upd_res.stdout + upd_res.stderr)
            self.assertFalse(ex_case.exists())

    def test_uninstall_preserves_user_assets_and_handles_purge_pack(self) -> None:
        installer = KIT / "scripts/install_to_project.sh"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "uninstall-app"
            root.mkdir()
            _init_git(root)
            (root / "package.json").write_text(
                json.dumps({"name": "uninstall-app", "dependencies": {"react": "^19.0.0"}}),
                encoding="utf-8",
            )
            (root / "AGENTS.md").write_text("# My Team Architecture\n\nKeep this section.\n", encoding="utf-8")

            boot = _run(
                [
                    "bash",
                    str(installer),
                    str(root),
                    "--ext",
                    "ui-parity",
                    "--mode",
                    "copy",
                    "--json",
                ]
            )
            self.assertEqual(boot.returncode, 0, boot.stdout + boot.stderr)

            # 模拟用户自研脚本、手写规则、自定义 CLAUDE.md、修改过的 workflow、以及双类型 git hooks
            (root / "scripts/ai-gates/custom_biz_gate.py").write_text("print('biz')\n", encoding="utf-8")
            (root / "scripts/ai-config/custom_helper.sh").write_text("#!/usr/bin/env bash\necho ok\n", encoding="utf-8")
            (root / "scripts/parity/my_shot.mjs").write_text("console.log('custom')\n", encoding="utf-8")
            (root / ".cursor/rules/local.mdc").write_text("# hand rule\n", encoding="utf-8")
            (root / "CLAUDE.md").write_text("@AGENTS.md\n\n# Extra custom Claude notes\n", encoding="utf-8")
            pr_wf = root / ".github/workflows/pr-gate.yml"
            pr_wf.write_text(pr_wf.read_text(encoding="utf-8") + "\n# team custom step\n", encoding="utf-8")
            (root / ".git/hooks/pre-commit").write_text(
                "#!/usr/bin/env bash\n# KIT_AI_HOOK\n./scripts/ai-gates/pre_commit.sh\n",
                encoding="utf-8",
            )
            (root / ".git/hooks/pre-push").write_text("#!/usr/bin/env bash\necho user-hook\n", encoding="utf-8")

            # 1. --uninstall --dry-run 严格不删除任何文件
            dry = _run(["bash", str(installer), str(root), "--uninstall", "--dry-run", "--json"])
            self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
            self.assertEqual(json.loads(dry.stdout)["code"], "KIT_UNINSTALL_DRY_RUN")
            self.assertTrue((root / ".agents/kit").is_dir())
            self.assertTrue((root / ".git/hooks/pre-commit").is_file())

            # 2. 默认 --uninstall：删除 Kit 托管资产，完整保护用户文件与项目包
            un = _run(["bash", str(installer), str(root), "--uninstall", "--json"])
            self.assertEqual(un.returncode, 0, un.stdout + un.stderr)
            self.assertEqual(json.loads(un.stdout)["code"], "KIT_UNINSTALL_OK")
            self.assertFalse((root / ".agents/kit").exists())
            self.assertFalse((root / ".agents/skills").exists())
            self.assertFalse((root / ".cursor/skills").exists())
            self.assertFalse((root / ".claude/skills").exists())
            self.assertFalse((root / ".git/hooks/pre-commit").exists())
            self.assertFalse((root / "scripts/ai-gates/constitution_scan.py").exists())
            # 全部用户资产必须完好保留
            self.assertTrue((root / "scripts/ai-gates/custom_biz_gate.py").is_file())
            self.assertTrue((root / "scripts/ai-config/custom_helper.sh").is_file())
            self.assertTrue((root / "scripts/parity/my_shot.mjs").is_file())
            self.assertTrue((root / ".cursor/rules/local.mdc").is_file())
            self.assertTrue((root / "CLAUDE.md").is_file())
            self.assertTrue((root / ".github/CODEOWNERS").is_file())
            self.assertTrue(pr_wf.is_file())
            self.assertTrue((root / ".git/hooks/pre-push").is_file())
            self.assertTrue((root / ".agents/uninstall-app/project.meta.yaml").is_file())
            self.assertTrue((root / "AGENTS.md").is_file())

            # 3. --uninstall --purge-pack：移除项目包并仅剥离手写 AGENTS.md 的 Kit 区块，保留用户原稿
            purge = _run(["bash", str(installer), str(root), "--uninstall", "--purge-pack", "--json"])
            self.assertEqual(purge.returncode, 0, purge.stdout + purge.stderr)
            self.assertFalse((root / ".agents/uninstall-app").exists())
            agents_text = (root / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("Keep this section.", agents_text)
            self.assertNotIn("KIT:RULES_TABLE:START", agents_text)

            # 4. launchd plist 跨克隆保护（仅删包含当前 root 的 plist，绝不误杀同名其他仓库 plist）
            spec = importlib.util.spec_from_file_location("kit_bootstrap_mod_test", BOOTSTRAP)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            fake_launchd = Path(tmp) / "LaunchAgents"
            fake_launchd.mkdir()
            other_repo = Path(tmp) / "other-checkout"
            other_repo.mkdir()
            plist_other = fake_launchd / "com.kit.patrol.other-checkout.plist"
            plist_other.write_text("<plist><string>/prod/some-other-path</string></plist>", encoding="utf-8")
            res_other = mod.uninstall_repo(other_repo, project_id="other-checkout", dry_run=False, launchd_dir=fake_launchd)
            self.assertTrue(plist_other.is_file())
            self.assertTrue(any("belongs to another checkout" in x for x in res_other["preserved_modified_files"]))

            # 5. 纯 Kit 全新安装的仓库执行 --uninstall --purge-pack 应删除未手改的 AGENTS.md 与 CLAUDE.md 并收敛空目录
            clean_repo = Path(tmp) / "clean-app"
            clean_repo.mkdir()
            (clean_repo / "pyproject.toml").write_text("[project]\nname = 'clean-app'\n", encoding="utf-8")
            b2 = _run([sys.executable, str(BOOTSTRAP), "--root", str(clean_repo), "--auto", "--mode", "copy", "--json"])
            self.assertEqual(b2.returncode, 0, b2.stdout + b2.stderr)
            p2 = _run([sys.executable, str(BOOTSTRAP), "--root", str(clean_repo), "--uninstall", "--purge-pack", "--json"])
            self.assertEqual(p2.returncode, 0, p2.stdout + p2.stderr)
            self.assertFalse((clean_repo / "AGENTS.md").exists())
            self.assertFalse((clean_repo / "CLAUDE.md").exists())
            self.assertFalse((clean_repo / ".agents").exists())
            self.assertFalse((clean_repo / ".cursor").exists())
            self.assertFalse((clean_repo / ".claude").exists())
            self.assertFalse((clean_repo / "scripts").exists())

    def test_uninstall_guards_submodule_symlink_and_self_repo(self) -> None:
        # 1. 自杀防线：拒绝在独立 Kit 源仓自身运行 --uninstall
        self_res = _run([sys.executable, str(BOOTSTRAP), "--root", str(KIT), "--uninstall", "--json"])
        self.assertEqual(self_res.returncode, 1)
        self.assertEqual(json.loads(self_res.stdout)["code"], "KIT_UNINSTALL_REFUSED")

        with tempfile.TemporaryDirectory() as tmp:
            # 2. symlink 形态只删链接自身，绝不伤源目录
            sym_repo = Path(tmp) / "sym-app"
            sym_repo.mkdir()
            (sym_repo / "pyproject.toml").write_text("[project]\nname = 'sym-app'\n", encoding="utf-8")
            b1 = _run([sys.executable, str(BOOTSTRAP), "--root", str(sym_repo), "--auto", "--mode", "symlink", "--json"])
            self.assertEqual(b1.returncode, 0, b1.stdout + b1.stderr)
            u1 = _run([sys.executable, str(BOOTSTRAP), "--root", str(sym_repo), "--uninstall", "--json"])
            self.assertEqual(u1.returncode, 0, u1.stdout + u1.stderr)
            self.assertFalse((sym_repo / ".agents/kit").exists())
            self.assertTrue((KIT / "kit.layout.json").is_file())

            # 3. git submodule 形态不自动删 .agents/kit，并输出标准 git 卸载命令
            sub_repo = Path(tmp) / "sub-app"
            sub_repo.mkdir()
            (sub_repo / "pyproject.toml").write_text("[project]\nname = 'sub-app'\n", encoding="utf-8")
            b2 = _run([sys.executable, str(BOOTSTRAP), "--root", str(sub_repo), "--auto", "--mode", "copy", "--json"])
            self.assertEqual(b2.returncode, 0, b2.stdout + b2.stderr)
            (sub_repo / ".agents/kit/.git").write_text("gitdir: ../../.git/modules/.agents/kit\n", encoding="utf-8")
            u2 = _run([sys.executable, str(BOOTSTRAP), "--root", str(sub_repo), "--uninstall", "--json"])
            self.assertEqual(u2.returncode, 0, u2.stdout + u2.stderr)
            self.assertTrue((sub_repo / ".agents/kit").is_dir())
            manual = " ".join(json.loads(u2.stdout)["data"]["manual_steps"])
            self.assertIn("git submodule deinit", manual)

            # 4. 多项目包 monorepo 未传 --id 拒绝模糊卸载
            mono = Path(tmp) / "mono-app"
            for name in ("web", "api"):
                (mono / ".agents" / name).mkdir(parents=True)
                (mono / ".agents" / name / "project.meta.yaml").write_text(
                    f'project:\n  id: "{name}"\n', encoding="utf-8"
                )
            u3 = _run([sys.executable, str(BOOTSTRAP), "--root", str(mono), "--uninstall", "--json"])
            self.assertEqual(u3.returncode, 1)
            self.assertEqual(json.loads(u3.stdout)["code"], "KIT_UNINSTALL_FAILED")

    def test_demo_ratchet_context_ignores_legacy_and_blocks_added_line(self) -> None:
        scan = KIT / "scripts/ai-gates/constitution_scan.py"
        rules = KIT / "constitution.rules.json.example"
        diff = KIT / "benchmarks/cases/02-demo-ratchet-context/seed.diff"
        res = _run([sys.executable, str(scan), "--rules", str(rules), "--diff-file", str(diff), "--json"])
        self.assertEqual(res.returncode, 1)
        payload = json.loads(res.stdout)
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["violations"][0]["file"], "src/checkout.ts")
        self.assertEqual(payload["violations"][0]["line"], 12)
        self.assertIn("new debug leak", payload["violations"][0]["content"])

    def test_stage4_review_regressions_patrol_plist_parity_and_arg_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # 1. --purge-pack 脱离 --uninstall 以及 --uninstall --update 混用必须拒绝
            dummy = Path(tmp) / "dummy"
            dummy.mkdir()
            bad1 = _run([sys.executable, str(BOOTSTRAP), "--root", str(dummy), "--purge-pack", "--json"])
            self.assertEqual(bad1.returncode, 1)
            self.assertEqual(json.loads(bad1.stdout)["code"], "KIT_BOOTSTRAP_INVALID_ARGS")
            bad2 = _run([sys.executable, str(BOOTSTRAP), "--root", str(dummy), "--uninstall", "--update", "--json"])
            self.assertEqual(bad2.returncode, 1)
            self.assertEqual(json.loads(bad2.stdout)["code"], "KIT_BOOTSTRAP_INVALID_ARGS")

            # 2. 已有单包 alpha 时传 --id beta，--dry-run 与真实跑必须同构报错且不创建 beta
            alpha_repo = Path(tmp) / "alpha-repo"
            alpha_repo.mkdir()
            (alpha_repo / "pyproject.toml").write_text("[project]\nname = 'alpha'\n", encoding="utf-8")
            b_alpha = _run([sys.executable, str(BOOTSTRAP), "--root", str(alpha_repo), "--id", "alpha", "--mode", "symlink", "--json"])
            self.assertEqual(b_alpha.returncode, 0, b_alpha.stdout + b_alpha.stderr)
            d_beta = _run([sys.executable, str(BOOTSTRAP), "--root", str(alpha_repo), "--id", "beta", "--dry-run", "--json"])
            self.assertEqual(d_beta.returncode, 1)
            self.assertEqual(json.loads(d_beta.stdout)["code"], "KIT_BOOTSTRAP_CONFLICT")
            r_beta = _run([sys.executable, str(BOOTSTRAP), "--root", str(alpha_repo), "--id", "beta", "--json"])
            self.assertEqual(r_beta.returncode, 1)
            self.assertEqual(json.loads(r_beta.stdout)["code"], "KIT_BOOTSTRAP_CONFLICT")
            self.assertFalse((alpha_repo / ".agents/beta").exists())

            # 3. 启用 patrol 后默认 --uninstall 应重置 patrol.enabled=false、清 .agents/kit-patrol-logs 且不误杀前缀同名仓库 plist
            p_repo = Path(tmp) / "app"
            p_repo.mkdir()
            _init_git(p_repo)
            (p_repo / "pyproject.toml").write_text("[project]\nname = 'app'\n", encoding="utf-8")
            b_p = _run([sys.executable, str(BOOTSTRAP), "--root", str(p_repo), "--auto", "--ext", "patrol", "--mode", "symlink", "--json"])
            self.assertEqual(b_p.returncode, 0, b_p.stdout + b_p.stderr)
            en = _run([sys.executable, str(PATROL), "enable", "--root", str(p_repo), "--driver", "github-actions", "--json"])
            self.assertEqual(en.returncode, 0, en.stdout + en.stderr)
            (p_repo / ".agents/kit-patrol-logs").mkdir(parents=True, exist_ok=True)
            (p_repo / ".agents/kit-patrol-logs/patrol.log").write_text("log\n", encoding="utf-8")

            # 验证 patrol.py 能正确识别英文 Skill size exceeds budget (L3)
            fat_sk = p_repo / ".agents/app/skills/huge-skill"
            fat_sk.mkdir(parents=True)
            (fat_sk / "SKILL.md").write_text("---\nname: huge-skill\ndescription: huge\n---\n" + ("a" * 5000), encoding="utf-8")
            pat_run = _run([sys.executable, str(PATROL), "run", "--root", str(p_repo), "--mode", "report_only", "--json"])
            self.assertEqual(pat_run.returncode, 0, pat_run.stdout + pat_run.stderr)
            alerts = " ".join(json.loads(pat_run.stdout)["data"]["l3_alerts"])
            self.assertIn("Skill size exceeds budget", alerts)

            # 前缀同名仓库 plist (/tmp/.../app vs /tmp/.../app-prod) 绝不可跨克隆误杀
            import plistlib
            spec = importlib.util.spec_from_file_location("kit_bootstrap_mod_s4", BOOTSTRAP)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            fake_launchd = Path(tmp) / "LaunchAgents"
            fake_launchd.mkdir()
            plist_prod = fake_launchd / "com.kit.patrol.app.plist"
            plist_prod.write_bytes(plistlib.dumps({"Label": "com.kit.patrol.app", "WorkingDirectory": f"{p_repo.resolve()}-prod"}))

            un_res = mod.uninstall_repo(p_repo, dry_run=False, launchd_dir=fake_launchd)
            self.assertTrue(plist_prod.is_file())
            self.assertFalse((p_repo / ".agents/kit-patrol-logs").exists())
            meta_after = (p_repo / ".agents/app/project.meta.yaml").read_text(encoding="utf-8")
            self.assertIn("enabled: false", meta_after)
            self.assertTrue(any("patrol.enabled=false" in s for s in un_res["stripped_blocks"]))

            # 4. scripts/parity/ 中用户预存自定义同名文件不可被卸载误删
            parity_repo = Path(tmp) / "parity-app"
            parity_repo.mkdir()
            (parity_repo / "package.json").write_text(json.dumps({"name": "parity-app", "dependencies": {"react": "^19.0.0"}}), encoding="utf-8")
            b_par = _run([sys.executable, str(BOOTSTRAP), "--root", str(parity_repo), "--ext", "ui-parity", "--mode", "copy", "--json"])
            self.assertEqual(b_par.returncode, 0, b_par.stdout + b_par.stderr)
            dp = parity_repo / "scripts/parity/diff-pixels.mjs"
            dp.write_text("// custom user override\n", encoding="utf-8")
            u_par = _run([sys.executable, str(BOOTSTRAP), "--root", str(parity_repo), "--uninstall", "--json"])
            self.assertEqual(u_par.returncode, 0, u_par.stdout + u_par.stderr)
            self.assertTrue(dp.is_file())
            self.assertIn("custom user override", dp.read_text(encoding="utf-8"))

    def test_real_world_safe_adoption_migration_ratchet_and_symmetrical_rollback(self) -> None:
        installer = KIT / "scripts/install_to_project.sh"
        with tempfile.TemporaryDirectory() as tmp:
            # 1. 已有手写 .cursor/rules/*.mdc + .cursor/skills/* + 超过 8KB 的 AGENTS.md
            repo = Path(tmp) / "legacy-node-cli"
            repo.mkdir()
            (repo / "package.json").write_text(json.dumps({"name": "legacy-node-cli", "scripts": {"test": "node --test"}}), encoding="utf-8")
            (repo / "AGENTS.md").write_text("# Team Guide\n\n" + ("Keep rule line.\n" * 520), encoding="utf-8")
            (repo / ".cursor/rules").mkdir(parents=True)
            (repo / ".cursor/rules/no-mock.mdc").write_text("---\ndescription: Real tests only\n---\n\nAlways run real tests.\n", encoding="utf-8")
            (repo / ".cursor/skills/my-ops").mkdir(parents=True)
            (repo / ".cursor/skills/my-ops/SKILL.md").write_text("---\nname: my-ops\ndescription: Custom ops\n---\n\n# Ops\n", encoding="utf-8")

            dry_human = _run(["bash", str(installer), str(repo), "--dry-run"])
            self.assertEqual(dry_human.returncode, 0, dry_human.stdout + dry_human.stderr)
            self.assertIn("DRY-RUN Preview:", dry_human.stdout)
            self.assertIn("Auto-Migrate", dry_human.stdout)
            self.assertIn("no-mock.mdc", dry_human.stdout)
            # 纯 Node CLI 不应误推 frontend-ts
            self.assertNotIn("frontend-ts", dry_human.stdout)

            inst = _run(["bash", str(installer), str(repo), "--json"])
            self.assertEqual(inst.returncode, 0, inst.stdout + inst.stderr)
            data = json.loads(inst.stdout)["data"]
            self.assertTrue(data["checks"]["passed"])
            self.assertTrue((repo / ".agents/legacy-node-cli/rules/no-mock.md").is_file())
            self.assertTrue((repo / ".agents/legacy-node-cli/skills/my-ops/SKILL.md").is_file())
            self.assertTrue((repo / ".cursor/rules/no-mock.mdc").is_file())
            self.assertTrue((repo / ".agents/rules/no-mock.md").is_file())
            self.assertTrue(any("ratchet cap" in n for n in data["notes"]))

            # 2. 仅有手写 CLAUDE.md（无 AGENTS.md）的仓库：安装无损迁入 AGENTS.md，--purge-pack 对称还原回 CLAUDE.md
            claude_repo = Path(tmp) / "claude-only"
            claude_repo.mkdir()
            orig_claude = "# Existing Claude Rules\n\n" + ("Detail line.\n" * 700)
            (claude_repo / "CLAUDE.md").write_text(orig_claude, encoding="utf-8")
            (claude_repo / "Cargo.toml").write_text('[package]\nname = "claude-only"\n', encoding="utf-8")
            b_c = _run(["bash", str(installer), str(claude_repo), "--json"])
            self.assertEqual(b_c.returncode, 0, b_c.stdout + b_c.stderr)
            self.assertEqual(json.loads(b_c.stdout)["data"]["profile"]["stack"], "Rust")
            self.assertEqual((claude_repo / "CLAUDE.md").read_text(encoding="utf-8").strip(), "@AGENTS.md")
            self.assertIn("Existing Claude Rules", (claude_repo / "AGENTS.md").read_text(encoding="utf-8"))

            p_c = _run(["bash", str(installer), str(claude_repo), "--uninstall", "--purge-pack", "--json"])
            self.assertEqual(p_c.returncode, 0, p_c.stdout + p_c.stderr)
            self.assertFalse((claude_repo / "AGENTS.md").exists())
            self.assertTrue((claude_repo / "CLAUDE.md").is_file())
            self.assertIn("Existing Claude Rules", (claude_repo / "CLAUDE.md").read_text(encoding="utf-8"))
            self.assertNotIn("KIT:RULES_TABLE:START", (claude_repo / "CLAUDE.md").read_text(encoding="utf-8"))
            self.assertFalse((claude_repo / ".github/CODEOWNERS").exists())

    def test_symlink_claude_md_conflicting_agents_multiline_desc_and_dual_rollback(self) -> None:
        installer = KIT / "scripts/install_to_project.sh"
        with tempfile.TemporaryDirectory() as tmp:
            # 1. CLAUDE.md -> AGENTS.md 软链绝不可沿软链清空原 AGENTS.md！
            sym_c = Path(tmp) / "sym-claude"
            sym_c.mkdir()
            (sym_c / "pyproject.toml").write_text("[project]\nname = 'sym-claude'\n", encoding="utf-8")
            (sym_c / "AGENTS.md").write_text("# Sacred AGENTS content\n", encoding="utf-8")
            import os as _os
            _os.symlink("AGENTS.md", sym_c / "CLAUDE.md")
            # 同时预置与 Kit 同名的 .claude/agents/planner.md、手写 .cursor/hooks/local.sh、以及多行 description 规则
            (sym_c / ".claude/agents").mkdir(parents=True)
            (sym_c / ".claude/agents/planner.md").write_text("# User custom planner\n", encoding="utf-8")
            (sym_c / ".cursor/hooks").mkdir(parents=True)
            (sym_c / ".cursor/hooks/local.sh").write_text("#!/usr/bin/env bash\necho hi\n", encoding="utf-8")
            (sym_c / ".cursor/rules").mkdir(parents=True)
            (sym_c / ".cursor/rules/multi.mdc").write_text(
                "---\ndescription: |\n  Line 1 | pipe\n  Line 2\n---\n\nBody.\n",
                encoding="utf-8",
            )

            inst = _run(["bash", str(installer), str(sym_c), "--json"])
            self.assertEqual(inst.returncode, 0, inst.stdout + inst.stderr)
            self.assertIn("Sacred AGENTS content", (sym_c / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertFalse((sym_c / "CLAUDE.md").is_symlink())
            self.assertEqual((sym_c / "CLAUDE.md").read_text(encoding="utf-8"), "@AGENTS.md\n")
            self.assertTrue((sym_c / ".agents/sym-claude/agents/legacy-planner.md").is_file())
            self.assertIn("User custom planner", (sym_c / ".agents/sym-claude/agents/legacy-planner.md").read_text(encoding="utf-8"))
            self.assertTrue((sym_c / ".cursor/hooks/local.sh").is_file())
            # check_adapters 放行用户手写 hook，必须全绿
            chk = _run([sys.executable, str(CHECK_ADAPTERS), "--root", str(sym_c), "--json"])
            self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)

            # 2. 原仓同时有 AGENTS.md 与手写 CLAUDE.md：--purge-pack --dry-run 准确预告且真跑对称双还原
            dual = Path(tmp) / "dual-docs"
            dual.mkdir()
            (dual / "pyproject.toml").write_text("[project]\nname = 'dual-docs'\n", encoding="utf-8")
            (dual / "AGENTS.md").write_text("# Original AGENTS\n", encoding="utf-8")
            (dual / "CLAUDE.md").write_text("# Original CLAUDE\n", encoding="utf-8")
            b_d = _run(["bash", str(installer), str(dual), "--json"])
            self.assertEqual(b_d.returncode, 0, b_d.stdout + b_d.stderr)
            self.assertTrue((dual / ".agents/dual-docs/CLAUDE.legacy.md").is_file())

            dry_p = _run(["bash", str(installer), str(dual), "--uninstall", "--purge-pack", "--dry-run", "--json"])
            self.assertEqual(dry_p.returncode, 0, dry_p.stdout + dry_p.stderr)
            dry_blocks = " ".join(json.loads(dry_p.stdout)["data"]["will_strip_blocks"])
            self.assertIn("CLAUDE.legacy.md -> CLAUDE.md", dry_blocks)

            real_p = _run(["bash", str(installer), str(dual), "--uninstall", "--purge-pack", "--json"])
            self.assertEqual(real_p.returncode, 0, real_p.stdout + real_p.stderr)
            self.assertEqual((dual / "CLAUDE.md").read_text(encoding="utf-8"), "# Original CLAUDE\n")
            self.assertIn("Original AGENTS", (dual / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertNotIn("KIT:RULES_TABLE:START", (dual / "AGENTS.md").read_text(encoding="utf-8"))

            # 3. 反向软链 AGENTS.md -> CLAUDE.md 安全物化拆链，绝不形成自引用死循环
            rev = Path(tmp) / "rev-symlink"
            rev.mkdir()
            (rev / "pyproject.toml").write_text("[project]\nname = 'rev-symlink'\n", encoding="utf-8")
            (rev / "CLAUDE.md").write_text("# Sacred CLAUDE via AGENTS symlink\n", encoding="utf-8")
            _os.symlink("CLAUDE.md", rev / "AGENTS.md")
            b_rev = _run(["bash", str(installer), str(rev), "--json"])
            self.assertEqual(b_rev.returncode, 0, b_rev.stdout + b_rev.stderr)
            self.assertFalse((rev / "AGENTS.md").is_symlink())
            self.assertIn("Sacred CLAUDE via AGENTS symlink", (rev / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertEqual((rev / "CLAUDE.md").read_text(encoding="utf-8"), "@AGENTS.md\n")
            u_rev = _run(["bash", str(installer), str(rev), "--uninstall", "--purge-pack", "--json"])
            self.assertEqual(u_rev.returncode, 0, u_rev.stdout + u_rev.stderr)
            self.assertFalse((rev / "AGENTS.md").exists())
            self.assertIn("Sacred CLAUDE via AGENTS symlink", (rev / "CLAUDE.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
