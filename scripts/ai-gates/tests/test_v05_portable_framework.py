#!/usr/bin/env python3
"""End-to-end tests for Agent Workflow Kit v0.5.0 portable framework:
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
            self.assertIn("Skill 体积超标", errs)
            self.assertIn("SSOT 漏登记", errs)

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


if __name__ == "__main__":
    unittest.main()
