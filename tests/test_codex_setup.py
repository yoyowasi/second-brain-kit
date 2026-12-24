import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT / "tools"))
import codex_setup  # noqa: E402


def orca(event):
    return {"hooks": [{"type": "command", "command": f"orca-hook {event}", "timeout": 5}]}


EVENTS9 = ["SessionStart", "UserPromptSubmit", "PreToolUse", "PermissionRequest", "PostToolUse",
           "Stop", "PreCompact", "PostCompact", "SubagentStop"]
ORCA_HOOKS = {"hooks": {e: [orca(e)] for e in EVENTS9}}


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class CodexSetupTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix="codex-setup-test-")
        self.addCleanup(t.cleanup)
        self.tmp = t.name
        self.home = Path(t.name)
        self.codex = self.home / ".codex"
        self.codex.mkdir()
        self.hook_dir = self.home / ".second-brain" / "hooks"

    def quiet(self, fn, *a):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            r = fn(*a)
        return r, out.getvalue()

    def test_merge_keeps_other_tools(self):
        write_json(self.codex / "hooks.json", ORCA_HOOKS)
        self.quiet(codex_setup.configure_hooks, self.codex, "python", self.hook_dir)
        data = read_json(self.codex / "hooks.json")
        self.assertEqual({e: g for e, g in data["hooks"].items() if e != "SessionStart"},
                         {e: g for e, g in ORCA_HOOKS["hooks"].items() if e != "SessionStart"})
        self.assertEqual(data["hooks"]["SessionStart"][0], ORCA_HOOKS["hooks"]["SessionStart"][0])
        self.assertIn("brain-dream.py", json.dumps(data["hooks"]["SessionStart"][1]))
        self.assertEqual(len(data["hooks"]["SessionStart"]), 2)
        self.assertFalse(self.quiet(codex_setup.configure_hooks, self.codex, "python", self.hook_dir)[0])
        self.assertEqual(len(list(self.codex.glob("hooks.json.bak-*"))), 1)
        self.assertTrue(self.quiet(codex_setup.configure_hooks, self.codex, "python3", self.hook_dir)[0])
        after = read_json(self.codex / "hooks.json")["hooks"]["SessionStart"]
        self.assertEqual(json.dumps(after[0]), json.dumps(ORCA_HOOKS["hooks"]["SessionStart"][0]))
        self.assertEqual(len(after), 2)
        self.assertIn("python3 ", after[1]["hooks"][0]["command"])

    def test_missing_hooks_json_created(self):
        r, _ = self.quiet(codex_setup.configure_hooks, self.codex, "python", self.hook_dir)
        self.assertTrue(r)
        group = read_json(self.codex / "hooks.json")["hooks"]["SessionStart"]
        self.assertEqual(len(group), 1)
        self.assertEqual([h["timeout"] for h in group[0]["hooks"]], [10, 10])

    def test_duplicates_collapsed_in_first_position(self):
        ours = {"hooks": [{"type": "command", "command": 'python "/x/brain-dream.py"'}]}
        write_json(self.codex / "hooks.json", {"hooks": {"SessionStart": [ours, orca("S"), ours]}})
        self.quiet(codex_setup.configure_hooks, self.codex, "python", self.hook_dir)
        groups = read_json(self.codex / "hooks.json")["hooks"]["SessionStart"]
        self.assertEqual(len(groups), 2)
        self.assertIn("brain-lint-reminder.py", json.dumps(groups[0]))
        self.assertEqual(groups[1], orca("S"))

    def test_invalid_hooks_json_untouched(self):
        (self.codex / "hooks.json").write_text("{ not json", encoding="utf-8")
        with self.assertRaises(SystemExit) as cm:
            self.quiet(codex_setup.configure_hooks, self.codex, "python", self.hook_dir)
        self.assertIn("hooks.json", str(cm.exception))
        self.assertEqual((self.codex / "hooks.json").read_text(encoding="utf-8"), "{ not json")
        self.assertEqual(list(self.codex.glob("hooks.json.bak-*")), [])

    def test_command_quotes_path_with_space_and_korean(self):
        d = Path(self.tmp) / "홍 길동" / ".second-brain" / "hooks"
        d.mkdir(parents=True)
        (d / "brain-lint-reminder.py").write_text("print('ok')", encoding="utf-8")
        cmd = codex_setup.command(sys.executable, d, "brain-lint-reminder.py")
        self.assertIn('"', cmd)
        out = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        self.assertEqual(out.stdout.strip(), "ok", out.stderr)

    def test_agents_md_appended_once_and_override_respected(self):
        agents = self.codex / "AGENTS.md"
        agents.write_bytes("내 규칙\r\n".encode("utf-8"))
        target, _ = self.quiet(codex_setup.configure_agents_md, self.codex)
        self.assertEqual(target, agents)
        text = agents.read_bytes().decode("utf-8")
        self.assertTrue(text.startswith("내 규칙\r\n\r\n<!-- brain:start -->"))
        self.assertEqual(text.count("<!-- brain:start -->"), 1)
        self.assertIn("<!-- brain:rules:start -->", text)
        self.assertNotIn("Claude 작업", text)
        same = agents.read_bytes()
        self.quiet(codex_setup.configure_agents_md, self.codex)
        self.assertEqual(agents.read_bytes(), same)
        # override
        c2 = self.home / "c2"
        c2.mkdir()
        (c2 / "AGENTS.md").write_bytes(b"base\n")
        (c2 / "AGENTS.override.md").write_text("override\n", encoding="utf-8")
        target, _ = self.quiet(codex_setup.configure_agents_md, c2)
        self.assertEqual(target.name, "AGENTS.override.md")
        self.assertEqual((c2 / "AGENTS.md").read_bytes(), b"base\n")
        self.assertIn("brain:start", target.read_text(encoding="utf-8"))
        # empty override ignored; missing AGENTS.md created
        c3 = self.home / "c3"
        c3.mkdir()
        (c3 / "AGENTS.override.md").write_text("", encoding="utf-8")
        target, _ = self.quiet(codex_setup.configure_agents_md, c3)
        self.assertEqual(target.name, "AGENTS.md")
        self.assertIn("brain:end", target.read_text(encoding="utf-8"))

    def test_remove_strips_only_brain(self):
        write_json(self.codex / "hooks.json", ORCA_HOOKS)
        self.quiet(codex_setup.configure_hooks, self.codex, "python", self.hook_dir)
        _, out = self.quiet(codex_setup.remove_hooks, self.codex)
        self.assertEqual(read_json(self.codex / "hooks.json"), ORCA_HOOKS)
        self.assertNotIn("신뢰", out)

    def test_remove_empty_event_and_warning_on_shift(self):
        self.quiet(codex_setup.configure_hooks, self.codex, "python", self.hook_dir)
        self.quiet(codex_setup.remove_hooks, self.codex)
        self.assertEqual(read_json(self.codex / "hooks.json"), {"hooks": {}})
        ours = {"hooks": [{"type": "command", "command": 'python "/x/brain-dream.py"'}]}
        write_json(self.codex / "hooks.json", {"hooks": {"SessionStart": [ours, orca("S")]}})
        _, out = self.quiet(codex_setup.remove_hooks, self.codex)
        self.assertIn("신뢰", out)
        self.assertEqual(read_json(self.codex / "hooks.json")["hooks"]["SessionStart"], [orca("S")])

    def test_remove_missing_file(self):
        _, out = self.quiet(codex_setup.remove_hooks, self.codex)
        self.assertIn("변경 없음", out)
        self.assertFalse((self.codex / "hooks.json").exists())

    def test_skills_copied_with_implicit_off(self):
        self.quiet(codex_setup.copy_codex_skills, self.home)
        base = self.home / ".agents" / "skills"
        for name in ("second-brain", "inbox", "init-project"):
            self.assertTrue((base / name / "SKILL.md").is_file(), name)
        self.assertFalse((base / "second-brain" / "agents" / "openai.yaml").exists())
        for name, short in (("inbox", "세컨드 브레인 인박스 정리"), ("init-project", "저장소 노트 만들기")):
            y = (base / name / "agents" / "openai.yaml").read_bytes().decode("utf-8")  # 줄 끝은 어느 OS 에서나 LF
            self.assertEqual(y, f'interface:\n  short_description: "{short}"\n\n'
                                "policy:\n  allow_implicit_invocation: false\n")

    def test_command_quotes_executable_path_only(self):
        exe = self.home / "Program Files" / "py thon.exe"
        exe.parent.mkdir()
        exe.write_text("x", encoding="utf-8")
        self.assertTrue(codex_setup.command(str(exe), self.hook_dir, "a.py").startswith(f'"{exe}" "'))
        self.assertTrue(codex_setup.command("py -3", self.hook_dir, "a.py").startswith('py -3 "'))
        self.assertTrue(codex_setup.command("python3", self.hook_dir, "a.py").startswith('python3 "'))

    def test_hook_python_is_absolute_off_windows(self):
        # macOS·Linux 의 Codex 앱은 hook 을 좁은 PATH 로 돌릴 수 있다: 이름(python3)은 PATH 에서 찾은 경로로(링크는 풀지 않음)
        brew = "/opt/homebrew/bin/python3"
        with mock.patch.object(codex_setup.shutil, "which", lambda name, *a, **k: brew if name == "python3" else None):
            self.assertEqual(codex_setup.hook_python("python3", windows=False), brew)
            self.assertEqual(codex_setup.hook_python("python3", windows=True), "python3")  # Windows 는 그대로
            self.assertEqual(codex_setup.hook_python("python", windows=False), "python")  # 못 찾으면 그대로
            self.assertEqual(codex_setup.hook_python("py -3", windows=False), "py -3")  # 인자가 붙은 명령은 그대로
            exe = self.home / "bin" / "python3.12"
            exe.parent.mkdir()
            exe.write_text("x", encoding="utf-8")
            self.assertEqual(codex_setup.hook_python(str(exe), windows=False), str(exe))  # 이미 경로면 그대로
        with mock.patch.object(codex_setup.shutil, "which", lambda name, *a, **k: brew):
            self.assertTrue(codex_setup.command(codex_setup.hook_python("python3", windows=False), self.hook_dir,
                                                "a.py").startswith(f"{brew} " if not Path(brew).is_file() else f'"{brew}" '))

    def test_format_preserved_and_unchanged_not_rewritten(self):
        p = self.codex / "hooks.json"
        self.quiet(codex_setup.configure_hooks, self.codex, "python", self.hook_dir)
        data = read_json(p)
        bom = b"\xef\xbb\xbf"
        raw = bom + json.dumps(data, indent=4).replace("\n", "\r\n").encode("utf-8")
        p.write_bytes(raw)
        for f in self.codex.glob("hooks.json.bak-*"):
            f.unlink()
        r, _ = self.quiet(codex_setup.configure_hooks, self.codex, "python", self.hook_dir)
        self.assertFalse(r)
        self.assertEqual(p.read_bytes(), raw)
        self.assertEqual(list(self.codex.glob("hooks.json.bak-*")), [])
        # needs our group: CRLF + BOM kept
        raw2 = bom + json.dumps({"hooks": {"Stop": [orca("Stop")]}}, indent=4).replace("\n", "\r\n").encode("utf-8")
        p.write_bytes(raw2)
        self.quiet(codex_setup.configure_hooks, self.codex, "python", self.hook_dir)
        out = p.read_bytes()
        self.assertTrue(out.startswith(bom))
        self.assertEqual(out.count(b"\n"), out.count(b"\r\n"))
        self.assertIn("brain-dream.py", out.decode("utf-8-sig"))

    def test_mixed_group_keeps_foreign_handler(self):
        foreign = {"type": "command", "command": "other-tool"}
        mixed = {"hooks": [foreign, {"type": "command", "command": 'python "/old/brain-dream.py"'}]}
        write_json(self.codex / "hooks.json", {"hooks": {"SessionStart": [mixed]}})
        r, _ = self.quiet(codex_setup.configure_hooks, self.codex, "python", self.hook_dir)
        self.assertTrue(r)
        groups = read_json(self.codex / "hooks.json")["hooks"]["SessionStart"]
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["hooks"][0], foreign)
        self.assertEqual(len(groups[0]["hooks"]), 3)

    def test_non_string_command_tolerated(self):
        odd = {"hooks": [{"type": "command", "command": None}, "text"]}
        write_json(self.codex / "hooks.json", {"hooks": {"SessionStart": [odd]}})
        self.quiet(codex_setup.configure_hooks, self.codex, "python", self.hook_dir)
        self.quiet(codex_setup.remove_hooks, self.codex)
        self.assertEqual(read_json(self.codex / "hooks.json"), {"hooks": {"SessionStart": [odd]}})

    def test_non_utf8_agents_md_refused(self):
        a = self.codex / "AGENTS.md"
        a.write_bytes("한글 규칙\n".encode("cp949"))
        with self.assertRaises(SystemExit) as cm:
            self.quiet(codex_setup.configure_agents_md, self.codex)
        self.assertIn("AGENTS.md", str(cm.exception))
        self.assertEqual(a.read_bytes(), "한글 규칙\n".encode("cp949"))

    def test_codex_version(self):
        def fake(out):
            return mock.Mock(stdout=out, stderr="", returncode=0)
        with mock.patch.object(codex_setup.subprocess, "run", return_value=fake("codex-cli 0.171.0-alpha.13.2\n")):
            self.assertEqual(codex_setup.codex_version("codex"), (0, 171, 0))
        with mock.patch.object(codex_setup.subprocess, "run", return_value=fake("nothing")):
            self.assertIsNone(codex_setup.codex_version("codex"))
        with mock.patch.object(codex_setup.subprocess, "run", side_effect=OSError):
            self.assertIsNone(codex_setup.codex_version("codex"))
        self.assertEqual(codex_setup.MIN_CODEX, (0, 171, 0))

    @unittest.skipUnless(os.name == "nt", "npm 의 codex.cmd 는 Windows 에만 있다")
    def test_codex_version_does_not_run_node_from_the_current_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, on_path = Path(tmp) / "repo", Path(tmp) / "on-path"
            for folder in (repo, on_path):
                folder.mkdir()
            (repo / "node.cmd").write_text(f'@echo ran> "{repo / "ran"}"' + chr(10), encoding="utf-8")
            (on_path / "node.cmd").write_text("@echo codex-cli 0.171.0" + chr(10), encoding="utf-8")
            (on_path / "codex.cmd").write_text('@"node" "%~dp0codex.js" %*' + chr(10), encoding="utf-8")  # npm 이 만드는 것처럼
            back = os.getcwd()
            os.chdir(repo)
            try:
                with mock.patch.dict(os.environ, {"PATH": f"{on_path};{os.environ['SystemRoot']}\\System32"}) as env:
                    for key in [k for k in env if k.lower() == "nodefaultcurrentdirectoryinexepath"]:
                        env.pop(key)
                    version = codex_setup.codex_version(str(on_path / "codex.cmd"))
            finally:
                os.chdir(back)
            self.assertEqual((version, (repo / "ran").exists()), ((0, 171, 0), False))


if __name__ == "__main__":
    unittest.main()
