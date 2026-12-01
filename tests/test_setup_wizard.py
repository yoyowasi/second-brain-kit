import contextlib
import io
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT / "tools"))
import setup as wizard  # noqa: E402  (stdlib 에 setup 모듈은 없다)

SB = KIT / "skills" / "second-brain" / "scripts" / "sb.py"
USER_GUIDE_LINE = "- 내 개인 안내 줄: 항상 존댓말로 답한다"
RULE_RE = re.compile(r"(?m)^- \[L\d+\] .*$")
ORCA = {"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "orca-hook start", "timeout": 5}]}]}}
LEGACY_RULES = [f"- [L{n:02d}] 규칙 {n} 입니다" for n in range(1, 25) if n not in (10, 16)]
POWERSHELL = shutil.which("powershell")  # 시험은 shutil.which 를 바꿔 두므로 미리 찾아 둔다
REAL_WHICH = shutil.which


def rule_lines(path):
    return RULE_RE.findall(path.read_text(encoding="utf-8"))


def desc_line(path):
    return next(ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.startswith("description:"))


JOURNAL_DEFAULT = ["claude", "codex"]  # brain_common.journal_source_on 의 기본값(에이전트와 상관없음)


def eff(cfg, key):
    """hook 이 읽는 값(brain_common.agents·dream_source_on·journal_source_on 과 같은 뜻). 키가 없거나 목록이 아니면
    dream 은 agents(agents 도 목록이 아니면 ["claude"]), 일지는 agents 와 상관없이 ["claude", "codex"]."""
    agents = cfg.get("agents", ["claude"])
    agents = agents if isinstance(agents, list) else ["claude"]
    default = agents if key == "dream_sources" else JOURNAL_DEFAULT
    value = cfg.get(key, default)
    return value if isinstance(value, list) else default


def hook_view(configs):
    """실제 hooks/brain_common.py 가 각 config 에서 dream·일지에 넣는 도구(eff 가 hook 과 같은지 맞춰 보는 데 쓴다)."""
    code = ("import json, sys; sys.path.insert(0, sys.argv[1]); import brain_common as bc; out = []\n"
            "for cfg in json.loads(sys.stdin.read()):\n"
            "    bc.CFG = cfg\n"
            "    out.append([[n for n in ('claude', 'codex') if bc.dream_source_on(n)],"
            " [n for n in ('claude', 'codex') if bc.journal_source_on(n)]])\n"
            "print(json.dumps(out))")
    with tempfile.TemporaryDirectory(prefix="hook-view-") as tmp:
        env = dict(os.environ, SECOND_BRAIN_HOME=tmp, CLAUDE_CONFIG_DIR=tmp, CODEX_HOME=tmp,
                   PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, "-B", "-c", code, str(KIT / "hooks")], input=json.dumps(configs),
                           capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
    if r.returncode != 0:
        raise AssertionError(r.stdout + r.stderr)
    return [tuple(x) for x in json.loads(r.stdout)]


def effective(a):
    """argparse 결과가 뜻하는 설치(다시 실행할 명령이 같은 설치를 하는지 비교용)."""
    home = Path(a.home).expanduser()
    claude = Path(a.claude_dir).expanduser() if a.claude_dir else home / ".claude"
    return {"yes": a.yes, "agents": wizard._split(a.agents), "backend": a.model_backend, "model": a.model or None,
            "vault": str(wizard._vault_path(a.vault) or ""), "python": a.python, "home": os.path.abspath(home),
            "claude": os.path.abspath(claude), "codex_home": a.codex_home or None,
            "flags": (a.codex, a.antigravity, a.all)}


def run_quiet(fn, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return fn(*args, **kwargs)


class WizardBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="setup-wizard-test-")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.claude = self.home / ".claude"
        self.codex = self.home / ".codex"
        self.sb_home = self.home / ".second-brain"
        self.vault = self.home / "vault"
        self.env = {"SECOND_BRAIN_HOME": str(self.sb_home), "CLAUDE_CONFIG_DIR": str(self.claude),
                    "CODEX_HOME": str(self.codex)}
        patches = [mock.patch.object(shutil, "which", lambda name, *a, **k: None),
                   mock.patch.dict(os.environ, self.env)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        for key in ("SECOND_BRAIN", "LOCALAPPDATA"):
            os.environ.pop(key, None)

    def detect(self):
        return wizard.detect(self.home, self.claude, self.codex, {"SECOND_BRAIN_HOME": str(self.sb_home)})

    def sb(self, *args):
        env = dict(os.environ, SECOND_BRAIN=str(self.vault), PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, str(SB), *args], capture_output=True, text=True,
                              encoding="utf-8", env=env, timeout=60)

    def answers(self, agents=("claude", "codex"), vault=True, backend="claude", model="haiku"):
        return wizard.Answers(list(agents), self.vault if vault else None, backend, model, list(agents))

    def make_vault(self):
        r = subprocess.run([sys.executable, str(SB), "init", str(self.vault)], capture_output=True, text=True,
                           encoding="utf-8", env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class DetectAskTests(WizardBase):
    def test_detect_both_agents(self):
        self.claude.mkdir()
        self.codex.mkdir()
        fake = self.home / "bin" / "codex"
        fake.parent.mkdir()
        fake.write_text("not really", encoding="utf-8")
        (self.codex / "models_cache.json").write_text(
            json.dumps({"models": [{"slug": "gpt-6-luna"}, {"id": "gpt-6"}, {"name": "mini"}]}), encoding="utf-8")
        with mock.patch.object(shutil, "which", lambda name, *a, **k: str(fake) if name == "codex" else None):
            d = self.detect()
        self.assertTrue(d.claude and d.codex)
        self.assertEqual(d.codex_exe, str(fake))
        self.assertEqual(d.codex_models, ["gpt-6-luna", "gpt-6", "mini"])
        self.assertFalse(d.antigravity)
        self.assertIsNone(d.vault)
        self.assertFalse(d.legacy_rules)

    def test_detect_nothing(self):
        d = self.detect()
        self.assertFalse(d.claude or d.codex or d.antigravity)
        self.assertEqual(d.codex_models, [])

    def test_detect_vault_and_legacy_rules(self):
        self.claude.mkdir()
        self.make_vault()
        (self.claude / "CLAUDE.md").write_text(
            "<!-- brain:start -->\n# 배운 규칙 (dream)\n- [L01] x\n<!-- brain:end -->\n", encoding="utf-8")
        d = self.detect()
        # sb.py init 은 볼트를 실제 경로로 적는다(macOS /var -> /private/var, Windows 8.3 짧은 이름 -> 긴 이름)
        self.assertEqual(d.vault, Path(os.path.realpath(self.vault)))
        self.assertTrue(d.legacy_rules)
        self.assertIsNone(d.rules_file)

    def test_ask_scripted_codex_only(self):
        d = wizard.Detected("nt", "python", False, True, None, None, False, None, False, None,
                            ["gpt-6-luna", "gpt-6"], self.home, self.claude, self.codex, self.sb_home)
        answers = iter(["codex", "", "1", ""])  # 에이전트, 볼트 건너뜀, 모델 1번, 대화 기본값
        a = run_quiet(wizard.ask, d, lambda prompt: next(answers))
        # 일지 출처도 정해서 돌려준다(hook 의 일지 기본값은 둘 다라서 codex 만이면 적어 둬야 한다)
        self.assertEqual(a, wizard.Answers(["codex"], None, "codex", "gpt-6-luna", ["codex"], journal_sources=["codex"]))

    def test_ask_claude_defaults(self):
        (self.vault / "n.md").parent.mkdir(parents=True)
        (self.vault / "n.md").write_text("x", encoding="utf-8")
        d = wizard.Detected("posix", "python3", True, False, None, None, False, self.vault, False, None, [],
                            self.home, self.claude, self.codex, self.sb_home)
        a = run_quiet(wizard.ask, d, lambda prompt: "")
        self.assertEqual(a, wizard.Answers(["claude"], self.vault, "claude", "haiku", ["claude"], journal_sources=["claude"]))

    def test_eff_matches_real_hook_defaults(self):
        configs = [{}, {"agents": ["codex"]}, {"agents": ["claude"]}, {"agents": ["claude", "codex"]},
                   {"agents": ["codex"], "journal_sources": ["codex"]}, {"agents": [], "dream_sources": "x"},
                   {"agents": "codex", "journal_sources": "codex"}, {"agents": ["gemini"], "dream_sources": ["codex"]}]
        want = [(eff(c, "dream_sources"), [n for n in JOURNAL_DEFAULT if n in eff(c, "journal_sources")])
                for c in configs]
        want = [([n for n in ("claude", "codex") if n in d], j) for d, j in want]
        self.assertEqual(hook_view(configs), [tuple(x) for x in want])


class ApplyTests(WizardBase):
    def author_layout(self):
        self.claude.mkdir()
        self.codex.mkdir()
        self.make_vault()
        (self.claude / "CLAUDE.md").write_text(
            "# 내 지침\n" + USER_GUIDE_LINE + "\n- \"기억해\" 는 프로젝트 메모리에 쓴다\n\n<!-- brain:start -->\n# Second Brain\n"
            "- 옛 안내 줄\n\n# 배운 규칙 (dream)\n<!-- dream-last-id: 26 -->\n" + "\n".join(LEGACY_RULES) +
            "\n<!-- brain:end -->\n", encoding="utf-8")
        self.dream_memories = []
        for n in range(1, 6):
            p = self.claude / "projects" / f"proj-{n}" / "memory" / f"feedback-{n}.md"
            p.parent.mkdir(parents=True)
            p.write_text(f"---\nname: m{n}\ndescription: 프로젝트 규칙 {n} 번\nsource: dream\n---\n본문\n\n**Why:** 이유 {n}\n\n"
                         f"**How to apply:** 적용 {n}\n", encoding="utf-8")
            self.dream_memories.append(p)
        self.plain = self.claude / "projects" / "proj-1" / "memory" / "feedback-mine.md"
        self.plain.write_text("---\nname: mine\ndescription: 내가 쓴 것\nmetadata:\n  type: feedback\n---\n본문\n",
                              encoding="utf-8")
        (self.codex / "hooks.json").write_text(json.dumps(ORCA), encoding="utf-8")

    def test_apply_migrates_author_layout(self):
        self.author_layout()
        before_lines = rule_lines(self.claude / "CLAUDE.md")
        before_desc = {p: desc_line(p) for p in self.dream_memories}
        d = self.detect()
        self.assertTrue(d.legacy_rules)
        notes = run_quiet(wizard.apply, d, self.answers(), sys.executable)
        self.assertEqual(rule_lines(self.claude / "CLAUDE.md"), before_lines)
        self.assertEqual({p: desc_line(p) for p in self.dream_memories}, before_desc)
        self.assertIn(USER_GUIDE_LINE, (self.claude / "CLAUDE.md").read_text(encoding="utf-8"))
        self.assertTrue((self.vault / "99_System" / "배운 규칙.md").exists())
        self.assertEqual(self.sb("rules", "check").returncode, 0)
        source = (self.vault / "99_System" / "배운 규칙.md").read_text(encoding="utf-8")
        self.assertIn("<!-- dream-last-id: 26 -->", source)  # L24 가 마지막 번호가 아니라 원래 기록을 읽는다
        self.assertTrue(any("--key" in n for n in notes if "옮기지 않음" in n))
        self.assertTrue(any("source: dream" in n and "옮기지 않음" in n for n in notes), notes)
        self.assertTrue(any("feedback-mine.md" in n for n in notes))
        self.assertTrue(any("CLAUDE.md:" in n and "기억해" in n for n in notes), notes)  # 구역 밖 기억해 줄
        self.assertTrue(any("신뢰" in n for n in notes))
        self.assertTrue(any("DREAM_SYNC" in n for n in notes))
        hooks = json.loads((self.codex / "hooks.json").read_text(encoding="utf-8"))
        self.assertEqual(hooks["hooks"]["SessionStart"][0], ORCA["hooks"]["SessionStart"][0])
        self.assertIn("brain-dream.py", json.dumps(hooks))
        cfg = json.loads((self.sb_home / "config.json").read_text(encoding="utf-8"))
        self.assertEqual((cfg["agents"], cfg["model_backend"], cfg["model"]), (["claude", "codex"], "claude", "haiku"))
        self.assertEqual(cfg["vault"], str(self.vault))
        self.assertTrue((self.sb_home / "hooks" / "brain_common.py").is_file())
        self.assertTrue((self.home / ".agents" / "skills" / "inbox" / "agents" / "openai.yaml").is_file())

    def test_new_format_region_line_missing_from_source_is_not_a_local_rule(self):
        # 표식이 있는 새 형식 구역은 원본에서 만든 사본이다. 원본에 없는 줄은 다른 PC 에서 뺀 규칙(또는 손으로 고친 사본)이라
        # '이 PC 에만 있던 규칙'으로 보여 주지 않는다(보여 주면 README 대로 `sb rules add` 로 되살리게 된다). 사본은 백업 후 맞춘다
        self.author_layout()
        run_quiet(wizard.apply, self.detect(), self.answers(), sys.executable)
        md = self.claude / "CLAUDE.md"
        text = md.read_text(encoding="utf-8")
        md.write_text(text.replace("<!-- brain:rules:end -->", "- [L30] x\n<!-- brain:rules:end -->"), encoding="utf-8")
        self.assertIn("- [L30] x", md.read_text(encoding="utf-8"))
        d = self.detect()
        self.assertIsNotNone(d.rules_file)
        self.assertFalse(any("이 PC 에만" in line for line in wizard.plan(d, self.answers())))
        notes = run_quiet(wizard.apply, d, self.answers(), sys.executable)
        self.assertFalse(any("이 PC 에만" in n for n in notes), notes)
        backups = list((self.sb_home / "state" / "rules-backup").rglob("*CLAUDE.md"))
        self.assertTrue(any("[L30]" in p.read_text(encoding="utf-8") for p in backups), backups)
        self.assertNotIn("- [L30] x", md.read_text(encoding="utf-8"))

    def test_config_merge_keeps_other_keys(self):
        self.sb_home.mkdir()
        cfg = self.sb_home / "config.json"
        cfg.write_text(json.dumps({"vault": "old", "custom": {"a": 1}, "model": "old-model"}), encoding="utf-8")
        run_quiet(wizard.apply, self.detect(), self.answers(("claude",), vault=False), sys.executable)
        data = json.loads(cfg.read_text(encoding="utf-8"))
        self.assertEqual(data["custom"], {"a": 1})
        self.assertEqual(data["vault"], "old")  # 볼트를 정하지 않았으면 이전 값 유지
        self.assertEqual((data["agents"], data["model"]), (["claude"], "haiku"))
        self.assertNotIn("codex_exe", data)
        self.assertTrue(list(self.sb_home.glob("config.json.bak-*")))

    def test_codex_only_does_not_touch_claude(self):
        run_quiet(wizard.apply, self.detect(), self.answers(("codex",), vault=False, backend="codex", model="gpt-6"),
                  sys.executable)
        self.assertFalse(self.claude.exists())
        self.assertIn("brain-dream.py", (self.codex / "hooks.json").read_text(encoding="utf-8"))
        self.assertTrue((self.codex / "AGENTS.md").is_file())


class MainTests(WizardBase):
    def setUp(self):
        super().setUp()
        # 가짜 실행 파일(요약 도구가 있는지 보는 데만 쓴다). 시험에서 self.tools 에서 빼면 그 도구가 없는 PC 가 된다
        self.tools = {}
        for name in ("codex", "claude"):
            fake = self.home / "bin" / name
            fake.parent.mkdir(exist_ok=True)
            fake.write_text("x", encoding="utf-8")
            self.tools[name] = str(fake)
        self.fake_codex = Path(self.tools["codex"])
        patch = mock.patch.object(shutil, "which", lambda name, *a, **k: self.tools.get(name))
        patch.start()
        self.addCleanup(patch.stop)

    def config(self):
        return json.loads((self.sb_home / "config.json").read_text(encoding="utf-8"))

    def interactive(self, answers, *extra):
        out = io.StringIO()
        argv = ["install", "--home", str(self.home), "--claude-dir", str(self.claude),
                "--codex-home", str(self.codex), "--python", "python", *extra]
        feed = iter(answers)

        def fake_input(prompt=""):  # 터미널처럼 질문과 답을 출력에 남긴다
            answer = next(feed)
            out.write(f"{prompt}{answer}\n")
            return answer

        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), \
                mock.patch.object(sys.stdin, "isatty", return_value=True), \
                mock.patch("builtins.input", side_effect=fake_input):
            code = wizard.main(argv)
        return code, out.getvalue()

    def main(self, *args):
        argv = ["install", "--yes", "--home", str(self.home), "--claude-dir", str(self.claude),
                "--codex-home", str(self.codex), "--python", "python", *args]
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = wizard.main(argv)
        return code, out.getvalue()

    def test_noninteractive_says_why_no_questions(self):
        code, out = self.main("--agents", "claude")
        self.assertEqual(code, 0, out)
        self.assertIn("묻지 않고", out)

    def test_interactive_codex_only_recomputes_defaults(self):
        self.claude.mkdir()
        self.codex.mkdir()
        (self.codex / "models_cache.json").write_text(json.dumps({"models": [{"slug": "gpt-6-luna"}]}), encoding="utf-8")
        # 에이전트, 볼트(건너뜀), 모델(기본), 대화(기본), 진행
        code, out = self.interactive(["codex", "", "", "", ""])
        self.assertEqual(code, 0, out)
        cfg = self.config()
        self.assertEqual((cfg["agents"], cfg["model_backend"], cfg["model"], eff(cfg, "dream_sources")),
                         (["codex"], "codex", "gpt-6-luna", ["codex"]))

    def test_interactive_switching_backend_does_not_keep_claude_model(self):
        self.claude.mkdir()
        self.codex.mkdir()
        (self.codex / "models_cache.json").write_text(json.dumps({"models": [{"slug": "gpt-6-luna"}]}), encoding="utf-8")
        # 에이전트, 볼트(건너뜀), 요약 도구, 모델(기본), 대화(기본), 진행
        code, out = self.interactive(["claude,codex", "", "codex", "", "", ""])
        self.assertEqual(code, 0, out)
        cfg = self.config()
        self.assertEqual((cfg["model_backend"], cfg["model"], eff(cfg, "dream_sources")),
                         ("codex", "gpt-6-luna", ["claude", "codex"]))

    def test_interactive_offers_starter_vault_for_missing_folder(self):
        new = self.home / "newvault"
        code, out = self.interactive(["claude", str(new), "", "", "", ""])
        self.assertEqual(code, 0, out)
        self.assertTrue((new / "99_System").is_dir())
        self.assertEqual(self.config()["vault"], str(new))

    def test_interactive_cancel_exits_0(self):
        code, out = self.interactive(["claude", "", "", "", "n"])
        self.assertEqual(code, 0, out)
        self.assertIn("취소함", out)
        self.assertFalse((self.sb_home / "config.json").exists())

    def test_noninteractive_agents_switch_drops_old_backend_and_sources(self):
        self.assertEqual(self.main("--agents", "claude")[0], 0)
        self.assertEqual(self.config()["model"], "haiku")
        code, out = self.main("--agents", "codex")
        self.assertEqual(code, 2, out)
        self.assertIn("--model", out)
        self.assertIn("-Model", out)
        code, out = self.main("--agents", "codex", "--model", "gpt-6")
        self.assertEqual(code, 0, out)
        cfg = self.config()
        self.assertEqual((cfg["model_backend"], cfg["model"], eff(cfg, "dream_sources")), ("codex", "gpt-6", ["codex"]))

    def test_agents_flag_with_all_keeps_codex(self):
        code, out = self.main("--agents", "claude", "--all")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.config()["agents"], ["claude", "codex"])
        self.assertIn("brain-dream.py", (self.codex / "hooks.json").read_text(encoding="utf-8"))

    def test_missing_vault_is_noted_and_skipped(self):
        code, out = self.main("--agents", "claude", "--vault", str(self.home / "nope"))
        self.assertEqual(code, 0, out)
        self.assertIn("볼트 폴더가 없어", out)

    def test_rules_failure_exits_3_with_failure_first(self):
        self.claude.mkdir()
        self.make_vault()
        bad = b"<!-- brain:start -->" + bytes([10]) + b"# Second Brain" + bytes([10]) + b"# \xb9\xe8" + bytes([10])
        bad += b"- [L01] x" + bytes([10]) + b"<!-- brain:end -->" + bytes([10])
        (self.claude / "CLAUDE.md").write_bytes(bad)
        code, out = self.main("--agents", "claude", "--vault", str(self.vault))
        self.assertEqual(code, 3, out)
        tail = out.split("마무리 안내:")[1]
        self.assertTrue(tail.strip().splitlines()[0].lstrip(" *").startswith("실패:"), tail)
        self.assertIn("sb rules import", out)

    def test_codex_backend_without_exe_is_failure(self):
        with mock.patch.object(shutil, "which", lambda *a, **k: None):
            code, out = self.main("--agents", "codex", "--model", "gpt-6")
        self.assertEqual(code, 3, out)
        self.assertIn("Codex 실행 파일", out)

    def test_login_hint_and_sb_home_warning(self):
        code, out = self.main("--agents", "claude")
        self.assertEqual(code, 0, out)
        self.assertIn("claude auth login", out)
        self.assertNotIn("SECOND_BRAIN_HOME", out)
        other = self.home / "elsewhere"
        with mock.patch.dict(os.environ, {"SECOND_BRAIN_HOME": str(other)}):
            code, out = self.main("--agents", "claude")
        self.assertIn("$HOME/.second-brain/hooks", out)

    def test_noninteractive_codex_without_model_exits_2(self):
        code, out = self.main("--agents", "codex")
        self.assertEqual(code, 2, out)
        self.assertIn("model", out)
        self.assertFalse(self.codex.exists())

    def test_reinstall_uses_previous_answers(self):
        code, out = self.main("--agents", "claude,codex", "--model-backend", "codex", "--model", "gpt-6")
        self.assertEqual(code, 0, out)
        cfg = self.sb_home / "config.json"
        first = json.loads(cfg.read_text(encoding="utf-8"))
        self.assertEqual((first["agents"], first["model_backend"], first["model"]),
                         (["claude", "codex"], "codex", "gpt-6"))
        code, out = self.main()
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(cfg.read_text(encoding="utf-8")), first)

    def test_unknown_agent_name_exits_2(self):
        code, out = self.main("--agents", "claude,cdex")
        self.assertEqual(code, 2, out)
        self.assertIn("cdex", out)
        self.assertFalse((self.sb_home / "config.json").exists())

    def test_agents_accepts_space_separated_list(self):
        code, out = self.main("--agents", "claude codex")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.config()["agents"], ["claude", "codex"])

    def write_config(self, data):
        self.sb_home.mkdir(parents=True, exist_ok=True)
        (self.sb_home / "config.json").write_text(json.dumps(data), encoding="utf-8")

    def test_legacy_config_with_both_agents_never_drops_claude(self):
        self.write_config({"vault": str(self.home / "nowhere")})  # 옛 sb init/setup 이 쓰던 모양
        self.assertEqual(self.main("--agents", "claude,codex")[0], 0)
        cfg = self.config()
        for key in ("dream_sources", "journal_sources"):
            self.assertIn("claude", eff(cfg, key))
            self.assertEqual(eff(cfg, key), ["claude", "codex"])
        self.assertNotIn("dream_sources", cfg)  # 키가 없었으면 쓰지 않는다

    def test_agents_only_config_gets_codex_added(self):
        self.write_config({"agents": ["claude"]})
        self.assertEqual(self.main("--agents", "claude,codex")[0], 0)
        cfg = self.config()
        self.assertEqual((eff(cfg, "dream_sources"), eff(cfg, "journal_sources")),
                         (["claude", "codex"], ["claude", "codex"]))

    def test_explicit_sources_survive_and_new_agent_is_appended(self):
        self.write_config({"agents": ["claude", "codex"], "dream_sources": ["claude", "codex"],
                          "journal_sources": ["claude"]})  # Codex 일지 끄기
        self.assertEqual(self.main("--agents", "claude,codex")[0], 0)
        cfg = self.config()
        self.assertEqual((cfg["dream_sources"], cfg["journal_sources"]), (["claude", "codex"], ["claude"]))

    def test_explicit_empty_sources_stay_empty(self):
        self.write_config({"agents": ["claude", "codex"], "dream_sources": [], "journal_sources": []})
        self.assertEqual(self.main("--agents", "claude,codex")[0], 0)
        cfg = self.config()
        self.assertEqual((cfg["dream_sources"], cfg["journal_sources"]), ([], []))

    def test_newly_added_agent_joins_existing_sources_lists(self):
        self.write_config({"agents": ["claude"], "dream_sources": ["claude"], "journal_sources": ["claude"]})
        self.assertEqual(self.main("--agents", "claude,codex")[0], 0)
        cfg = self.config()
        self.assertEqual((cfg["dream_sources"], cfg["journal_sources"]), (["claude", "codex"], ["claude", "codex"]))
        cfg["dream_sources"] = ["claude"]  # 이미 쓰던 codex 의 출처를 사용자가 뺀 것은 그대로
        self.write_config(cfg)
        self.assertEqual(self.main("--agents", "claude,codex")[0], 0)
        self.assertEqual(self.config()["dream_sources"], ["claude"])

    def test_interactive_added_agent_joins_sources_default(self):
        self.write_config({"agents": ["claude"], "dream_sources": ["claude"], "journal_sources": ["claude"]})
        self.claude.mkdir()
        self.codex.mkdir()
        (self.codex / "models_cache.json").write_text(json.dumps({"models": [{"slug": "gpt-6"}]}), encoding="utf-8")
        # 에이전트, 볼트(건너뜀), 요약 도구(기본 claude), 모델(기본), 대화(기본), 진행
        code, out = self.interactive(["claude,codex", "", "", "", "", ""])
        self.assertEqual(code, 0, out)
        cfg = self.config()
        self.assertEqual((cfg["dream_sources"], cfg["journal_sources"]), (["claude", "codex"], ["claude", "codex"]))

    # ---- 대화 출처: 키마다 hook 기본값(dream=agents, 일지=claude·codex)과 다르거나 키가 이미 있을 때만 쓴다
    def sources(self):
        cfg = self.config()
        return eff(cfg, "dream_sources"), eff(cfg, "journal_sources")

    def fresh(self, data=None):
        shutil.rmtree(self.sb_home, ignore_errors=True)
        if data is not None:
            self.write_config(data)

    def test_single_agent_install_journals_only_that_agent(self):
        code, out = self.main("--agents", "codex", "--model", "gpt-6")
        self.assertEqual(code, 0, out)
        cfg = self.config()
        self.assertEqual(cfg["journal_sources"], ["codex"])  # Claude 기록이 codex(OpenAI)로 요약되지 않는다
        self.assertNotIn("dream_sources", cfg)  # dream 기본값(agents)과 같다
        self.assertEqual(hook_view([cfg]), [(["codex"], ["codex"])])
        self.assertIn("일지 대화 codex", out)
        code, out = self.main("--agents", "claude")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.sources(), (["claude"], ["claude"]))
        self.fresh()
        self.assertEqual(self.main("--agents", "claude")[0], 0)
        self.assertEqual(self.config()["journal_sources"], ["claude"])

    def test_both_agents_fresh_writes_no_source_keys_and_dropping_codex_stops_its_journal(self):
        self.assertEqual(self.main("--agents", "claude,codex")[0], 0)
        cfg = self.config()
        self.assertNotIn("dream_sources", cfg)
        self.assertNotIn("journal_sources", cfg)
        self.assertEqual(self.main("--agents", "claude")[0], 0)
        self.assertEqual(self.sources(), (["claude"], ["claude"]))
        self.assertEqual(hook_view([self.config()]), [(["claude"], ["claude"])])

    def test_legacy_journal_opt_out_survives_adding_codex(self):
        # agents 가 없는 옛 config 의 일지 끄기(README 안내)는 그대로 두고, dream 은 Codex 를 새로 얻는다
        self.claude.mkdir()
        for how in ("flag", "detected", "interactive"):
            with self.subTest(how=how):
                self.fresh({"vault": str(self.home / "nowhere"), "journal_sources": ["claude"]})
                if how == "flag":
                    code, out = self.main("--agents", "claude,codex")
                elif how == "detected":
                    code, out = self.main()
                else:
                    code, out = self.interactive([""] * 9)
                self.assertEqual(code, 0, out)
                cfg = self.config()
                self.assertEqual(cfg["agents"], ["claude", "codex"])
                self.assertEqual(cfg["journal_sources"], ["claude"])
                self.assertNotIn("dream_sources", cfg)
                self.assertEqual(hook_view([cfg]), [(["claude", "codex"], ["claude"])])
        self.fresh({"vault": str(self.home / "nowhere"), "journal_sources": []})
        self.assertEqual(self.main("--agents", "claude,codex")[0], 0)
        self.assertEqual(self.sources(), (["claude", "codex"], []))

    def test_missing_journal_key_is_never_taken_from_dream(self):
        both = ["claude", "codex"]
        for prev, flags, dream in (({"agents": both, "dream_sources": ["claude"]}, ("--agents", "claude,codex"), ["claude"]),
                                   ({"agents": both, "dream_sources": ["claude"]}, (), ["claude"]),
                                   ({"agents": both, "dream_sources": ["codex"]}, ("--agents", "claude,codex"), ["codex"]),
                                   ({"agents": both, "dream_sources": []}, ("--agents", "claude,codex"), [])):
            with self.subTest(prev=prev, flags=flags):
                self.fresh(prev)
                code, out = self.main(*flags)
                self.assertEqual(code, 0, out)
                cfg = self.config()
                self.assertEqual(cfg["dream_sources"], dream)
                self.assertNotIn("journal_sources", cfg)  # 없던 키는 그대로 없음(hook: 둘 다 일지)
        # 대화형으로 엔터만 쳐도 같다(dream 과 일지 기본값이 달라 따로 묻는다)
        self.claude.mkdir(exist_ok=True)
        self.fresh({"agents": both, "dream_sources": ["claude"]})
        code, out = self.interactive([""] * 9)
        self.assertEqual(code, 0, out)
        self.assertNotIn("journal_sources", self.config())
        # 같은 config 에서 대화형으로 codex 만 고르고 dream 에 codex 를 직접 적으면 일지도 codex 만(Claude 기록은 안 감)
        self.fresh({"agents": both, "dream_sources": ["claude"]})
        code, out = self.interactive(["codex", "", "gpt-6", "codex", "", ""])  # 에이전트, 볼트, 모델, dream, 일지, 진행
        self.assertEqual(code, 0, out)
        self.assertEqual(self.sources(), (["codex"], ["codex"]))
        # 목록이 아닌 값은 hook 이 기본값으로 읽는다: 고른 값이 기본값과 같으면 건드리지 않는다
        self.fresh({"agents": both, "dream_sources": ["claude"], "journal_sources": "codex"})
        self.assertEqual(self.main("--agents", "claude,codex")[0], 0)
        self.assertEqual(self.sources(), (["claude"], both))
        # 한 에이전트만 남기면 그 에이전트만 일지에(Claude 를 고른 채 Claude 일지가 빠지지 않는다)
        self.fresh({"agents": ["claude"], "dream_sources": []})
        self.assertEqual(self.main("--agents", "claude")[0], 0)
        self.assertEqual(self.sources(), ([], ["claude"]))
        self.fresh({"agents": both, "dream_sources": ["claude"]})
        self.assertEqual(self.main("--agents", "codex", "--model", "gpt-6")[0], 0)
        self.assertEqual(self.sources(), ([], ["codex"]))

    def test_interactive_and_yes_agree_for_empty_or_unknown_previous_agents(self):
        self.claude.mkdir()
        for prev, want in (({"agents": [], "dream_sources": [], "journal_sources": []},
                            (["claude", "codex"], ["claude", "codex"])),
                           ({"agents": ["gemini"], "dream_sources": ["codex"]}, (["codex", "claude"], None))):
            got = []
            for mode in ("yes", "interactive"):
                self.fresh(prev)
                if mode == "yes":
                    code, out = self.main("--agents", "claude,codex")
                else:
                    code, out = self.interactive([""] * 9, "--agents", "claude,codex")
                self.assertEqual(code, 0, out)
                cfg = self.config()
                got.append((cfg.get("dream_sources"), cfg.get("journal_sources")))
            with self.subTest(prev=prev):
                self.assertEqual(got, [want, want])

    def test_sources_prompts_show_journal_separately_and_ignore_order(self):
        self.claude.mkdir()
        self.fresh({"agents": ["claude", "codex"], "journal_sources": ["claude"]})  # Codex 일지 끄기
        code, out = self.interactive(["", "", "", "", "codex claude", "", ""])
        self.assertEqual(code, 0, out)
        self.assertIn("dream 에 넣을 대화", out)
        self.assertIn("일지에 넣을 대화", out)
        self.assertRegex(out, r"일지 대화 claude(?![,\w])")  # 계획 줄에 일지 값도 보인다
        cfg = self.config()
        self.assertEqual(cfg["journal_sources"], ["claude"])  # dream 에 다른 순서로 적어도 끄기는 그대로
        self.assertNotIn("dream_sources", cfg)
        # 같은 집합을 다른 순서로 적으면 이전 값과 같다
        self.fresh({"agents": ["claude", "codex"], "dream_sources": ["claude", "codex"],
                    "journal_sources": ["claude", "codex"]})
        code, out = self.interactive(["", "", "", "", "codex,claude", ""])
        self.assertEqual(code, 0, out)
        cfg = self.config()
        self.assertEqual((cfg["dream_sources"], cfg["journal_sources"]), (["claude", "codex"], ["claude", "codex"]))
        # 일지 끄기에서 codex 만 고르면 일지 기본값이 (없음)으로 보인다
        self.fresh({"agents": ["claude", "codex"], "journal_sources": ["claude"]})
        code, out = self.interactive(["codex", "", "gpt-6", "", "", ""])
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"일지에 넣을 대화[^\n]*\[\(없음\)\]")
        self.assertEqual(self.sources(), (["codex"], []))

    def test_sources_prompt_accepts_none_and_rejects_bare_comma(self):
        self.claude.mkdir()
        for word in ("없음", "none", "(없음)", "NONE"):
            with self.subTest(word=word):
                self.fresh()
                code, out = self.interactive(["", "", "", "", word, ""], "--agents", "claude,codex")
                self.assertEqual(code, 0, out)
                cfg = self.config()
                self.assertEqual((cfg["dream_sources"], cfg["journal_sources"]), ([], []))
        self.fresh()
        code, out = self.interactive(["", "", "", "", ",", "", ""], "--agents", "claude,codex")
        self.assertEqual(code, 0, out)
        self.assertIn("이름이 없습니다", out)  # 쉼표만 적으면 다시 묻는다(조용히 비우지 않는다)
        cfg = self.config()
        self.assertNotIn("dream_sources", cfg)
        self.assertNotIn("journal_sources", cfg)

    def test_sources_answer_must_be_a_chosen_agent(self):
        # codex 만 골랐는데 dream·일지에 claude 를 적으면 다시 묻는다(Claude 기록이 codex exec 로 가지 않는다)
        self.claude.mkdir()
        code, out = self.interactive(["", "", "claude", "", ""], "--agents", "codex", "--model", "gpt-x")
        self.assertEqual(code, 0, out)
        self.assertIn("고르지 않은 에이전트: claude", out)
        self.assertEqual(self.sources(), (["codex"], ["codex"]))
        self.fresh()
        code, out = self.interactive(["", "", "", "claude codex", "codex", "", ""], "--agents", "claude")
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("고르지 않은 에이전트: codex"), 2, out)
        self.assertEqual(self.sources(), (["claude"], ["claude"]))
        self.assertEqual(hook_view([self.config()]), [(["claude"], ["claude"])])

    def test_ask_without_defaults_reads_the_previous_config(self):
        self.claude.mkdir()
        self.codex.mkdir()
        self.make_vault()
        both = ["claude", "codex"]
        for prev in ({"agents": both, "dream_sources": ["claude"], "model_backend": "claude", "model": "sonnet"},
                     {"vault": str(self.vault), "journal_sources": ["claude"]},
                     {"vault": str(self.vault), "journal_sources": []}):
            with self.subTest(prev=prev):
                self.fresh(prev)
                prompts = []
                d = self.detect()
                a = run_quiet(wizard.ask, d, lambda prompt: prompts.append(prompt) or "")
                self.assertTrue(any(p.startswith("dream 에 넣을 대화") for p in prompts), prompts)  # 따로 묻는다
                run_quiet(wizard.apply, d, a, "python")
                api = {k: self.config().get(k) for k in ("agents", "model_backend", "model", "dream_sources",
                                                         "journal_sources", "vault")}
                self.fresh(prev)
                code, out = self.interactive([""] * 9)  # main() 대화형, 전부 엔터
                self.assertEqual(code, 0, out)
                self.assertEqual(api, {k: self.config().get(k) for k in api})
                for key in ("dream_sources", "journal_sources"):
                    if key in prev:
                        self.assertEqual(api[key], prev[key])  # 이전 목록(빈 목록 포함)이 그대로
        self.assertEqual(api["model"], "haiku")  # 마지막 config 에는 모델이 없었다
        self.fresh({"agents": ["claude"], "model_backend": "claude", "model": "sonnet"})
        a = run_quiet(wizard.ask, self.detect(), lambda prompt: "")
        self.assertEqual((a.agents, a.model), (["claude"], "sonnet"))

    def test_duplicate_agent_names_are_merged_and_rerun_writes_nothing(self):
        code, out = self.main("--agents", "claude,claude")
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"agents=claude, 요약")  # claude,claude 가 아니다
        cfg = self.config()
        self.assertEqual((cfg["agents"], cfg["journal_sources"]), (["claude"], ["claude"]))
        before = (self.sb_home / "config.json").read_bytes()
        backups = sorted(self.sb_home.glob("config.json.bak-*"))
        code, out = self.main("--agents", "Claude claude")
        self.assertEqual(code, 0, out)
        self.assertIn("config.json: 변경 없음", out)
        self.assertEqual((self.sb_home / "config.json").read_bytes(), before)
        self.assertEqual(sorted(self.sb_home.glob("config.json.bak-*")), backups)
        self.fresh()
        self.assertEqual(self.main("--agents", "codex,claude,codex")[0], 0)
        self.assertEqual(self.config()["agents"], ["codex", "claude"])
        self.fresh()
        code, out = self.interactive([""] * 7, "--agents", "claude,claude")
        self.assertEqual(code, 0, out)
        self.assertEqual((self.config()["agents"], self.config()["journal_sources"]), (["claude"], ["claude"]))
        self.assertEqual(wizard._split("codex, claude codex,CODEX"), ["codex", "claude"])

    # ---- 요약 도구·모델: --yes 와 대화형이 같은 규칙. 명시한 플래그는 늘 쓰고, 그 질문은 하지 않는다
    def outcome(self):
        cfg = self.config() if (self.sb_home / "config.json").exists() else {}
        return {k: cfg.get(k) for k in ("agents", "model_backend", "model")}

    def test_backend_and_model_resolve_the_same_in_both_paths(self):
        self.claude.mkdir()
        self.codex.mkdir()
        cache = self.codex / "models_cache.json"
        both = ["claude", "codex"]
        # (이름, 이전 config, 대화형 플래그, 대화형 답, --yes 플래그, 기대 agents·도구·모델)
        cases = [("C4a", None, ("--model", "gpt-x"), ["codex", "", "", ""],
                  ("--agents", "codex", "--model", "gpt-x"), (["codex"], "codex", "gpt-x")),
                 ("C4b", None, ("--agents", "claude,codex", "--model", "gpt-x"), ["", "", "codex", "", ""],
                  ("--agents", "claude,codex", "--model-backend", "codex", "--model", "gpt-x"), (both, "codex", "gpt-x")),
                 ("C4c", {"agents": ["codex"]}, (), ["claude codex", "", "", "", "", ""],
                  ("--agents", "claude,codex"), (both, "claude", "haiku")),
                 ("C14", None, ("--agents", "codex", "--model-backend", "claude"), ["", "", "", "", ""],
                  ("--agents", "codex", "--model-backend", "claude"), (["codex"], "claude", "haiku")),
                 ("same-flags", None, ("--agents", "claude,codex", "--model-backend", "codex", "--model", "gpt-x"),
                  ["", "", "", ""], ("--agents", "claude,codex", "--model-backend", "codex", "--model", "gpt-x"),
                  (both, "codex", "gpt-x")),
                 ("prev-backend", {"agents": both, "model_backend": "codex", "model": "gpt-y"}, (), [""] * 6, (),
                  (both, "codex", "gpt-y"))]
        for with_cache in (True, False):
            if with_cache:
                cache.write_text(json.dumps({"models": [{"slug": "gpt-5"}, {"slug": "gpt-6-luna"}]}), encoding="utf-8")
            elif cache.exists():
                cache.unlink()
            for name, prev, iflags, answers, yflags, want in cases:
                with self.subTest(case=name, cache=with_cache):
                    got = []
                    for mode in ("interactive", "yes"):
                        self.fresh(prev)
                        code, out = self.interactive(answers, *iflags) if mode == "interactive" else self.main(*yflags)
                        self.assertEqual(code, 0, f"{mode}: {out}")
                        got.append(self.outcome())
                    self.assertEqual(got[0], got[1])
                    self.assertEqual((got[0]["agents"], got[0]["model_backend"], got[0]["model"]), want)

    def test_backend_flag_outside_agents_is_honored_and_its_tool_is_checked(self):
        del self.tools["codex"]  # codex 실행 파일이 없는 PC
        flags = ("--agents", "claude", "--model-backend", "codex", "--model", "gpt-x")
        for mode in ("yes", "interactive"):
            with self.subTest(mode=mode):
                self.fresh()
                code, out = self.main(*flags) if mode == "yes" else self.interactive(["", "", "", ""], *flags)
                self.assertEqual(code, 3, out)
                self.assertIn("Codex 실행 파일", out)
                self.assertEqual(self.outcome(), {"agents": ["claude"], "model_backend": "codex", "model": "gpt-x"})

    def test_missing_claude_cli_for_claude_backend_is_failure(self):
        del self.tools["claude"]
        for flags in (("--agents", "claude"), ("--agents", "codex", "--model-backend", "claude")):
            with self.subTest(flags=flags):
                self.fresh()
                code, out = self.main(*flags)
                self.assertEqual(code, 3, out)
                self.assertIn("claude CLI", out)
        self.tools["claude"] = str(self.home / "bin" / "claude")
        self.fresh()
        self.assertEqual(self.main("--agents", "codex", "--model-backend", "claude")[0], 0)

    def test_claude_cli_is_found_where_the_hook_looks(self):
        # hook(brain_common)은 PATH 앞에 ~/.local/bin 등을 붙여 claude 를 찾는다. 설치기도 같은 곳을 본다
        local = self.home / ".local" / "bin"
        local.mkdir(parents=True)
        fake = local / ("claude.cmd" if os.name == "nt" else "claude")
        fake.write_text("@echo off" + chr(10) if os.name == "nt" else "#!/bin/sh" + chr(10), encoding="utf-8")
        fake.chmod(0o755)
        with mock.patch.object(shutil, "which", REAL_WHICH), mock.patch.dict(os.environ, {"PATH": ""}):
            found = wizard._find_claude(self.home)
        self.assertIsNotNone(found)
        self.assertEqual(Path(found).parent, local)

    def test_interactive_list_prompt_reasks_on_unknown_and_accepts_spaces(self):
        self.claude.mkdir()
        self.codex.mkdir()
        # 잘못된 이름 -> 다시 묻는다 -> 공백 구분 입력
        code, out = self.interactive(["cladue", "claude codex", "", "", "", "", ""], "--model-backend", "claude")
        self.assertEqual(code, 0, out)
        self.assertIn("알 수 없는 이름: cladue", out)
        self.assertEqual(self.config()["agents"], ["claude", "codex"])

    def test_interactive_list_prompt_keeps_default_after_three_failures(self):
        self.claude.mkdir()
        code, out = self.interactive(["x", "y", "z", "", "", "", "", ""])
        self.assertIn("기본값", out)
        self.assertEqual(self.config()["agents"], ["claude", "codex"])  # 찾은 에이전트가 기본값(가짜 codex 가 PATH 에 있다)

    def test_exit_2_message_keeps_original_options(self):
        code, out = self.main("--agents", "codex", "--model-backend", "codex")
        self.assertEqual(code, 2, out)
        self.assertIn("--agents codex --model-backend codex --model <이름>", out)

    def rerun_round_trip(self, argv):
        """출력한 POSIX 줄을 실제 argparse 로 다시 읽으면 원래 명령 + --model 과 같은 설치가 되는지."""
        line = wizard._rerun_args(argv, "posix")
        again = wizard._parse(["install", *shlex.split(line), "--model", "gpt-x"])
        self.assertEqual(effective(again), effective(wizard._parse([*argv, "--model", "gpt-x"])), line)
        return line

    def test_rerun_args_round_trip_through_argparse(self):
        home, other = Path.home(), self.home / "other home"
        cases = [["--agents", "codex", "install"], ["--yes", "install", "--agents", "codex"],
                 ["install", "--vault", "install", "--agents", "codex"], ["install", "--python", "python3", "--agents", "codex"],
                 ["install", "--python", "py -3", "--agents", "codex"], ["install", "--python", "python", "--agents", "codex"],
                 ["install", "--home", str(other), "--claude-dir", str(home / ".claude"), "--agents", "codex"],
                 ["install", "--home", str(home), "--claude-dir", str(home / ".claude"), "--agents", "codex", "--all"],
                 ["install", "--model", "", "--agents", "codex", "--vault", '"' + str(other / "My Vault") + '"'],
                 ["install", "--agents=codex", "--model-backend=Codex", "--codex-home", "~/.codex", "--python", ""],
                 ["install", "--vault=-x", "--agents", "codex"], ["install", "--codex-home=-x", "--python=-p y", "--agents",
                                                                    "codex"],
                 ["install", "--home=-h", "--claude-dir=-c", "--agents", "codex"]]
        for argv in cases:
            with self.subTest(argv=argv):
                self.rerun_round_trip(argv)  # 동작(install)이 두 번 들어가면 argparse 가 거부한다
        self.assertNotIn("install", shlex.split(wizard._rerun_args(["--agents", "codex", "install"], "posix")))
        tokens = shlex.split(wizard._rerun_args(["install", "--vault", "install"], "posix"))
        self.assertEqual(tokens[tokens.index("--vault") + 1], os.path.abspath("install"))  # 값 install 은 그대로(절대 경로로)
        # '-' 로 시작하는 값은 --opt=값 으로 적는다(따로 적으면 argparse 가 옵션으로 읽는다)
        for shell in ("posix", "powershell"):
            line = wizard._rerun_args(["install", "--codex-home=-x", "--home=-h", "--python=-p", "--agents", "codex"], shell)
            for want in ("--codex-home=-x", "--home=-h", "--python=-p"):
                self.assertIn(want, line)
        self.assertIn("--python python3", wizard._rerun_args(["install", "--python", "python3"], "posix"))
        self.assertIn("--python 'py -3'", wizard._rerun_args(["install", "--python", "py -3"], "posix"))
        self.assertNotIn("--python", wizard._rerun_args(["install", "--python", "python"], "posix"))
        self.assertNotIn("--home", wizard._rerun_args(["install", "--home", str(home)], "posix"))
        self.assertIn("--claude-dir", wizard._rerun_args(["install", "--home", str(other), "--claude-dir",
                                                          str(home / ".claude")], "posix"))
        self.assertNotIn("--claude-dir", wizard._rerun_args(["install", "--home", str(other), "--claude-dir",
                                                             str(other / ".claude")], "posix"))

    def test_rerun_args_powershell_quoting(self):
        ps = wizard._quote
        self.assertEqual(ps("", "powershell"), "'\"\"'")  # PS 5.1 은 '' 인자를 아예 빼고 넘긴다
        self.assertEqual(ps("C:\\x y\\", "powershell"), "'C:\\x y\\\\'")  # PS 5.1 이 감싼 따옴표를 \" 로 먹지 않게
        self.assertEqual(ps("C:\\xy\\", "powershell"), "C:\\xy\\")  # 공백이 없으면 감싸지 않으니 그대로
        self.assertEqual(ps("it's", "powershell"), "'it''s'")
        self.assertIn("--python 'py -3'", wizard._rerun_args(["install", "--python", "py -3"], "powershell"))

    @unittest.skipUnless(os.name == "nt" and POWERSHELL, "PowerShell 5.1 은 Windows 에서만 시험한다")
    def test_rerun_args_powershell_line_survives_windows_powershell(self):
        cases = [["install", "--yes", "--python", "", "--agents", "codex", "--home", str(self.home / "x y") + "\\",
                  "--claude-dir", str(self.home / "x y" / ".claude"), "--codex-home", str(self.home / "c x") + "\\",
                  "--vault", '"' + str(self.home / "내 볼트") + '\\"'],
                 ["--agents", "codex", "install", "--python", "py -3", "--vault", "C:\\My Vault\\"],
                 ["install", "--codex-home=-x", "--python=-p y\\", "--agents", "codex"]]
        printer = self.home / "argv.py"
        printer.write_text("import json, sys" + chr(10) + "print(json.dumps(sys.argv[1:]))" + chr(10), encoding="utf-8")
        script = self.home / "replay.ps1"
        lines = []
        for argv in cases:
            lines.append("& '" + sys.executable.replace("'", "''") + "' '" + str(printer).replace("'", "''") + "' install "
                         + wizard._rerun_args(argv, "powershell") + " --model gpt-x")
        script.write_text(chr(10).join(lines) + chr(10), encoding="utf-8-sig")
        r = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                            "-File", str(script)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        got = [json.loads(line) for line in r.stdout.splitlines() if line.startswith("[")]
        self.assertEqual(len(got), len(cases), r.stdout + r.stderr)
        for argv, replayed in zip(cases, got):
            with self.subTest(argv=argv):
                self.assertEqual(effective(wizard._parse(replayed)), effective(wizard._parse([*argv, "--model", "gpt-x"])),
                                 replayed)

    def test_exit_2_rerun_line_drops_action_anywhere(self):
        code, out = self.run_main(["--yes", "--home", str(self.home), "--claude-dir", str(self.claude), "--codex-home",
                                   str(self.codex), "--agents", "codex", "install"])
        self.assertEqual(code, 2, out)
        line = next(ln for ln in out.splitlines() if ln.strip().startswith("python tools/setup.py install"))
        self.assertEqual(line.split().count("install"), 1, line)

    def test_model_backend_is_case_insensitive(self):
        self.assertEqual(wizard._parse(["install", "--model-backend", "Codex"]).model_backend, "codex")
        code, out = self.main("--agents", "Claude,Codex", "--model-backend", "CLAUDE")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.config()["model_backend"], "claude")

    def eof_main(self, *extra):
        out = io.StringIO()
        argv = ["install", "--home", str(self.home), "--claude-dir", str(self.claude), "--codex-home", str(self.codex),
                "--python", "python", *extra]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), \
                mock.patch.object(sys.stdin, "isatty", return_value=True), \
                mock.patch("builtins.input", side_effect=EOFError):
            code = wizard.main(argv)
        return code, out.getvalue()

    def test_eof_at_first_question_uses_noninteractive_defaults(self):
        # Windows 는 NUL(< NUL, </dev/null)도 터미널로 본다: 첫 질문에서 EOF 면 묻지 않는 경로로 간다
        code, out = self.eof_main("--agents", "codex")
        self.assertEqual(code, 2, out)
        self.assertIn("EOF", out)
        self.assertIn("--model <이름>", out)
        self.assertFalse((self.sb_home / "config.json").exists())
        code, out = self.eof_main("--agents", "claude")
        self.assertEqual(code, 0, out)
        self.assertIn("EOF", out)
        self.assertEqual(self.config()["agents"], ["claude"])

    def test_eof_after_an_answer_cancels(self):
        # 실제 터미널에서 답을 하나 준 뒤 Ctrl+Z·Ctrl+D 로 입력을 끝내면 기본값으로 설치하지 않고 취소한다
        out = io.StringIO()
        argv = ["install", "--home", str(self.home), "--claude-dir", str(self.claude), "--codex-home", str(self.codex),
                "--python", "python"]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), \
                mock.patch.object(sys.stdin, "isatty", return_value=True), \
                mock.patch("builtins.input", side_effect=["claude", EOFError]):
            code = wizard.main(argv)
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("취소함", out.getvalue())
        self.assertFalse((self.sb_home / "config.json").exists())

    def test_nul_stdin_does_not_crash(self):
        system = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8",
                   PATH=str(system) if os.name == "nt" else "/usr/bin:/bin")
        r = subprocess.run([sys.executable, "-B", str(KIT / "tools" / "setup.py"), "install", "--agents", "codex",
                            "--home", str(self.home), "--claude-dir", str(self.claude), "--codex-home", str(self.codex),
                            "--python", "python"], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=env, timeout=60)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertIn("--model <이름>", r.stdout)
        self.assertFalse((self.sb_home / "config.json").exists())

    def test_closed_stdin_uses_noninteractive_path(self):
        # 0<&- 처럼 stdin 이 닫히면 sys.stdin 은 None: 질문 없이 기본값(--yes 와 같은 길)
        argv = ["install", "--home", str(self.home), "--claude-dir", str(self.claude), "--codex-home", str(self.codex),
                "--python", "python"]
        with mock.patch.object(sys, "stdin", None):
            code, out = self.run_main([*argv, "--agents", "codex"])
            self.assertEqual(code, 2, out)
            self.assertIn("입력(stdin)이 닫혀 있음", out)
            self.assertIn("--model <이름>", out)
            code, out = self.run_main([*argv, "--yes", "--agents", "claude"])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.config()["agents"], ["claude"])

    def test_relative_vault_is_stored_as_absolute_path(self):
        cwd = self.in_temp_cwd()
        rel = os.path.join("vaults", "My Vault")
        (cwd / rel).mkdir(parents=True)
        (cwd / rel / "n.md").write_text("x", encoding="utf-8")
        code, out = self.main("--agents", "claude", "--vault", rel)
        self.assertEqual(code, 0, out)
        stored = Path(self.config()["vault"])
        self.assertTrue(stored.is_absolute(), stored)
        self.assertTrue(stored.samefile(cwd / rel))
        # 대화형: 이름만 적으면 현재 폴더 아래에 스타터 볼트를 만들고, 질문·계획 줄·config 모두 절대 경로
        self.fresh()
        code, out = self.interactive(["claude", "newvault", "", "", "", ""])
        self.assertEqual(code, 0, out)
        stored = Path(self.config()["vault"])
        self.assertTrue(stored.is_absolute(), stored)
        self.assertTrue(stored.samefile(cwd / "newvault"))
        self.assertIn(f"{stored} 에 볼트(노트)가 없습니다", out)
        self.assertIn(f"스타터 볼트 새로 만듦: {stored}", out)
        answers = iter([rel])
        path, create = run_quiet(wizard._ask_vault, self.detect(), lambda prompt: next(answers), None)
        self.assertTrue(path.is_absolute() and path.samefile(cwd / rel) and not create, path)
        # API 로 상대 경로를 줘도 apply 가 절대 경로로 적는다
        self.fresh()
        a = wizard.Answers(["claude"], Path(rel), "claude", "haiku", ["claude"])
        run_quiet(wizard.apply, self.detect(), a, "python")
        self.assertTrue(Path(self.config()["vault"]).is_absolute())

    def test_vault_quotes_are_stripped(self):
        clean = wizard._clean_vault
        self.assertEqual(clean('"C:\\x\\My Vault"'), "C:\\x\\My Vault")  # 탐색기 '경로로 복사'
        self.assertEqual(clean("'/tmp/My Vault'"), "/tmp/My Vault")
        self.assertEqual(clean('C:\\x\\My Vault"'), "C:\\x\\My Vault")  # 셸이 남긴 끝 따옴표
        self.assertEqual(clean('"C:\\x\\My Vault'), "C:\\x\\My Vault")
        self.assertEqual(clean("  \"/v\"  "), "/v")
        self.assertEqual(clean("'s-Hertogenbosch"), "'s-Hertogenbosch")  # 짝이 없는 작은따옴표는 이름의 일부
        if os.name == "nt":
            for raw in ('C:"', '"C:"', "C:", 'C:\\"', "C:\\\\"):
                with self.subTest(raw=raw):
                    self.assertEqual(clean(raw), "C:\\")  # C: 만 남으면 그 드라이브의 현재 폴더라는 뜻이 된다
        self.make_vault()
        answers = iter(['"' + str(self.vault) + '"'])
        self.assertEqual(run_quiet(wizard._ask_vault, self.detect(), lambda prompt: next(answers), None),
                         (self.vault, False))
        answers = iter(["'" + str(self.vault) + "'"])
        self.assertEqual(run_quiet(wizard._ask_vault, self.detect(), lambda prompt: next(answers), None),
                         (self.vault, False))
        code, out = self.main("--agents", "claude", "--vault", '"' + str(self.vault) + '"')
        self.assertEqual(code, 0, out)
        self.assertEqual(self.config()["vault"], str(self.vault))

    def in_temp_cwd(self):
        cwd = self.home / "cwd"
        cwd.mkdir()
        old = os.getcwd()
        os.chdir(cwd)
        self.addCleanup(os.chdir, old)
        patch = mock.patch.dict(os.environ, {"USERPROFILE": str(self.home), "HOME": str(self.home)})
        patch.start()
        self.addCleanup(patch.stop)
        self.assertEqual(Path("~").expanduser(), self.home)
        return cwd

    def run_main(self, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = wizard.main(argv)
        return code, out.getvalue()

    def test_tilde_home_claude_and_codex_dirs_expand(self):
        cwd = self.in_temp_cwd()
        code, out = self.run_main(["install", "--yes", "--home", "~", "--agents", "claude", "--python", "python"])
        self.assertEqual(code, 0, out)
        self.assertIn("brain-journal.py", (self.claude / "settings.json").read_text(encoding="utf-8"))
        self.assertFalse((cwd / "~").exists())
        code, out = self.run_main(["install", "--yes", "--claude-dir", "~/.claude", "--codex-home", "~/.codex",
                                   "--agents", "claude,codex", "--model-backend", "claude", "--python", "python"])
        self.assertEqual(code, 0, out)
        self.assertIn("brain-dream.py", (self.codex / "hooks.json").read_text(encoding="utf-8"))
        self.assertFalse((cwd / "~").exists())
        with mock.patch.dict(os.environ, {"CODEX_HOME": "~/.codex-env"}):
            code, out = self.run_main(["install", "--yes", "--agents", "codex", "--model", "gpt-6", "--python", "python"])
        self.assertEqual(code, 0, out)
        self.assertIn("brain-dream.py", (self.home / ".codex-env" / "hooks.json").read_text(encoding="utf-8"))
        self.assertFalse((cwd / "~").exists())
        code, out = self.run_main(["remove", "--home", "~", "--codex-home", "~/.codex"])
        self.assertEqual(code, 0, out)
        self.assertNotIn("brain-dream.py", (self.codex / "hooks.json").read_text(encoding="utf-8"))
        self.assertFalse((cwd / "~").exists())

    def test_tilde_codex_home_in_hooks_and_sb(self):
        self.write_config({"agents": ["codex"]})
        env = dict(os.environ, USERPROFILE=str(self.home), HOME=str(self.home), CODEX_HOME="~/.codex-x",
                   PYTHONDONTWRITEBYTECODE="1")
        for folder, code in ((KIT / "hooks", "import brain_common as m; print(m.CODEX_HOME)"),
                             (SB.parent, "import sb as m; print(m._rules_agents()[1])")):
            with self.subTest(module=code.split()[1]):
                r = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); " + code,
                                    str(folder)], capture_output=True, text=True, encoding="utf-8", env=env,
                                   timeout=60, cwd=str(self.home))
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(Path(r.stdout.strip()), self.home / ".codex-x")

    def test_tilde_in_second_brain_home_is_expanded(self):
        env = {"SECOND_BRAIN_HOME": "~/.second-brain-x"}
        self.assertEqual(wizard._sb_home(self.home, env), Path("~/.second-brain-x").expanduser())

    def test_starter_vault_failure_is_failure(self):
        blocker = self.home / "blocked"
        blocker.write_text("file", encoding="utf-8")  # 파일 아래에는 폴더를 만들 수 없다
        code, out = self.interactive(["claude", str(blocker / "vault"), "", "", "", ""])
        self.assertEqual(code, 3, out)
        self.assertIn("스타터 볼트를 만들지 못해", out)

    def test_install_sh_accepts_equals_style(self):
        text = (KIT / "install.sh").read_text(encoding="utf-8")
        for opt in ("--agents", "--model", "--model-backend", "--vault"):
            self.assertIn(opt + "=*", text)

    def test_no_vault_noninteractive_skips_rules(self):
        code, out = self.main("--agents", "claude")
        self.assertEqual(code, 0, out)
        self.assertIn("볼트", out)

    def test_legacy_all_flag_installs_codex_part(self):
        code, out = self.main("--all")
        self.assertEqual(code, 0, out)
        self.assertTrue((self.sb_home / "hooks" / "brain_common.py").is_file())
        self.assertIn("brain-journal.py", (self.claude / "settings.json").read_text(encoding="utf-8"))
        self.assertIn("brain-dream.py", (self.codex / "hooks.json").read_text(encoding="utf-8"))
        self.assertTrue((self.home / ".gemini" / "config" / "skills" / "second-brain" / "SKILL.md").is_file())

    def test_remove_keeps_files(self):
        self.main("--all")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = wizard.main(["remove", "--home", str(self.home), "--claude-dir", str(self.claude),
                                "--codex-home", str(self.codex)])
        self.assertEqual(code, 0, out.getvalue())
        self.assertNotIn("brain-journal.py", (self.claude / "settings.json").read_text(encoding="utf-8"))
        self.assertNotIn("brain-dream.py", (self.codex / "hooks.json").read_text(encoding="utf-8"))
        self.assertTrue((self.sb_home / "hooks" / "brain_common.py").is_file())


class ExtraApplyTests(WizardBase):
    def test_second_pc_crlf_old_format_shown_before_and_after(self):
        ApplyTests.author_layout(self)
        run_quiet(wizard.apply, self.detect(), self.answers(), sys.executable)
        md = self.claude / "CLAUDE.md"
        lines = ["# 내 지침", "<!-- brain:start -->", "# Second Brain", "", "# 배운 규칙 (dream)",
                 "<!-- dream-last-id: 30 -->", "- [L01] 규칙 1 입니다", "- [L30] x", "<!-- brain:end -->", ""]
        md.write_bytes((chr(13) + chr(10)).join(lines).encode("utf-8"))
        d = self.detect()
        answers = self.answers()
        self.assertTrue(any("[L30]" in line and "rules-backup" in line for line in wizard.plan(d, answers)))
        notes = run_quiet(wizard.apply, d, answers, sys.executable)
        self.assertTrue(any("[L30]" in n and "이 PC 에만" in n and "rules-backup" in n for n in notes), notes)
        backups = list((self.sb_home / "state" / "rules-backup").rglob("*CLAUDE.md"))
        self.assertTrue(any("[L30]" in p.read_text(encoding="utf-8") for p in backups))
        self.assertNotIn("- [L30] x", md.read_text(encoding="utf-8"))

    def test_retrust_note_only_when_command_changed(self):
        first = run_quiet(wizard.apply, self.detect(), self.answers(("codex",), vault=False), sys.executable)
        trust = [n for n in first if "Codex hook 신뢰" in n]
        self.assertEqual(len(trust), 1, first)
        self.assertIn("한 번 신뢰", trust[0])
        self.assertIn("저절로 뜨기를 기다리지 말고", trust[0])  # 신뢰 창이 저절로 뜬다고 약속하지 않는다
        self.assertFalse(any("다시 신뢰" in n for n in first), first)
        second = run_quiet(wizard.apply, self.detect(), self.answers(("codex",), vault=False), "python3")
        self.assertTrue(any("다시 신뢰" in n for n in second), second)

    def test_top_level_feedback_type_is_found(self):
        mem = self.claude / "projects" / "p" / "memory" / "f.md"
        mem.parent.mkdir(parents=True)
        mem.write_text("---" + chr(10) + "type: feedback" + chr(10) + "---" + chr(10) + "x", encoding="utf-8")
        self.assertEqual(wizard._unmigrated_feedback(self.claude), [mem])

    def test_detected_has_no_home_default(self):
        with self.assertRaises(TypeError):
            wizard.Detected("nt", "python", False, False, None, None, False, None, False, None, [])

    def test_old_format_section_after_rules_survives_install(self):
        # 옛 형식 brain 블록에서 규칙 절 뒤에 내 절이 있으면, 규칙 구역은 다음 `# ` 제목 앞에서 끝나고 내 절은 글자 그대로 남는다
        self.claude.mkdir()
        self.make_vault()
        mine = "# 내 메모\n- 내 줄은 그대로  \n- [L77] 규칙 모양이어도 내 줄\n"
        md = self.claude / "CLAUDE.md"
        md.write_text("# 내 지침\n\n<!-- brain:start -->\n# Second Brain\n- 안내\n\n# 배운 규칙 (dream)\n"
                      "<!-- dream-last-id: 2 -->\n- [L01] 첫 규칙\n- [L02] 둘째 규칙\n\n" + mine + "<!-- brain:end -->\n",
                      encoding="utf-8")
        d = self.detect()
        notes = run_quiet(wizard.apply, d, self.answers(("claude",)), sys.executable)
        text = md.read_text(encoding="utf-8")
        self.assertTrue(text.endswith("<!-- brain:rules:end -->\n\n" + mine + "<!-- brain:end -->\n"), text)
        self.assertEqual(text.count("- [L01] 첫 규칙"), 1)
        source = (self.vault / "99_System" / "배운 규칙.md").read_text(encoding="utf-8")
        self.assertIn("- [L02] 둘째 규칙", source)
        self.assertNotIn("L77", source)  # import 도 다음 제목에서 멈춘다
        self.assertIn("규칙 확인: 사본이 원본과 같다", notes)
        self.assertFalse(any(n.startswith(wizard.FAIL) and "규칙" in n for n in notes), notes)
        run_quiet(wizard.apply, self.detect(), self.answers(("claude",)), sys.executable)  # 다시 설치(sync)
        self.assertEqual(md.read_text(encoding="utf-8"), text)

    def test_reinstall_for_codex_only_refreshes_existing_claude_skill_copy(self):
        # hook 은 ~/.claude/skills 의 sb.py 를 먼저 쓴다. Claude 로 설치한 뒤 Codex 만 골라 다시 설치해도 그 사본이 새 버전이어야
        # 세션 시작 hook 이 옛 sb.py(rules 명령 없음)로 argparse 오류를 내지 않는다
        old = self.claude / "skills" / "second-brain" / "scripts" / "sb.py"
        old.parent.mkdir(parents=True)
        old.write_text("print('old')\n", encoding="utf-8")
        other = self.home / ".gemini" / "config" / "skills" / "second-brain" / "SKILL.md"  # 키트 사본이 아닌 같은 이름 스킬
        other.parent.mkdir(parents=True)
        other.write_text("남의 스킬\n", encoding="utf-8")
        d = self.detect()
        a = self.answers(("codex",), vault=False, backend="codex", model="gpt-6")
        self.assertTrue(any("이미 있는 second-brain 스킬 사본" in line and str(old.parents[1]) in line
                            for line in wizard.plan(d, a)))
        run_quiet(wizard.apply, d, a, sys.executable)
        kit = KIT / "skills" / "second-brain" / "scripts"
        for base in (self.claude / "skills", self.home / ".agents" / "skills"):
            scripts = base / "second-brain" / "scripts"
            self.assertEqual((scripts / "sb.py").read_bytes(), (kit / "sb.py").read_bytes(), base)
            self.assertEqual((scripts / "sb_rules.py").read_bytes(), (kit / "sb_rules.py").read_bytes(), base)
        self.assertFalse((self.claude / "skills" / "inbox").exists())  # Claude 전용 스킬은 고른 에이전트에만
        self.assertFalse((self.claude / "settings.json").exists())
        self.assertEqual(other.read_text(encoding="utf-8"), "남의 스킬\n")
        self.assertFalse((other.parent / "scripts").exists())

    def test_deselected_agent_keeps_hooks_and_is_told(self):
        both = self.answers(vault=False)
        run_quiet(wizard.apply, self.detect(), both, sys.executable)
        notes = run_quiet(wizard.apply, self.detect(), self.answers(("codex",), vault=False, backend="codex",
                                                                    model="gpt-6"), sys.executable)
        left = [n for n in notes if "이번에 고르지 않았지만" in n]
        self.assertEqual(len(left), 1, notes)
        self.assertIn("Claude Code", left[0])
        self.assertIn("settings.json", left[0])
        self.assertIn("remove", left[0])
        self.assertIn("brain-journal.py", (self.claude / "settings.json").read_text(encoding="utf-8"))  # 자동으로 빼지 않는다
        notes = run_quiet(wizard.apply, self.detect(), self.answers(("claude",), vault=False), sys.executable)
        left = [n for n in notes if "이번에 고르지 않았지만" in n]
        self.assertEqual(len(left), 1, notes)
        self.assertIn("hooks.json", left[0])
        self.assertIn("brain-dream.py", (self.codex / "hooks.json").read_text(encoding="utf-8"))
        notes = run_quiet(wizard.apply, self.detect(), both, sys.executable)
        self.assertFalse(any("이번에 고르지 않았지만" in n for n in notes), notes)

    def test_codex_hooks_turned_off_in_config_toml_is_shown(self):
        self.codex.mkdir()
        toml = self.codex / "config.toml"
        cases = (("[features]\nhooks = false\n", 2), ('model = "x"\nfeatures.hooks = false  # 끔\n', 2),
                 ("features = { web = true, hooks = false }\n", 1), ('[ "features" ]\n"hooks"=false\n', 2),
                 ("[features]\nhooks = true\n", None), ("[profiles.a.features]\nhooks = false\n", None),
                 ("[[x]]\nhooks = false\n[features]\nweb = false\n", None), ("hooks = false\n", None))
        for body, line in cases:
            with self.subTest(body=body):
                toml.write_bytes(body.encode("utf-8"))
                off = wizard._codex_hooks_off(self.codex)
                if line is None:
                    self.assertEqual(off, [])
                else:
                    self.assertEqual(len(off), 1, off)
                    self.assertIn(f"config.toml:{line} ", off[0])
                    self.assertIn("true", off[0])
        toml.write_bytes(b"[features]\r\nhooks = false\r\n")
        notes = run_quiet(wizard.apply, self.detect(), self.answers(("codex",), vault=False, backend="codex",
                                                                    model="gpt-6"), sys.executable)
        self.assertTrue(any("Codex hook 이 꺼져 있다" in n and "config.toml:2 " in n for n in notes), notes)
        self.assertEqual(toml.read_bytes(), b"[features]\r\nhooks = false\r\n")  # config.toml 은 고치지 않는다
        notes = run_quiet(wizard.apply, self.detect(), self.answers(("claude",), vault=False), sys.executable)
        self.assertFalse(any("Codex hook 이 꺼져 있다" in n for n in notes), notes)  # Codex 를 고르지 않으면 보지 않는다

    def test_vault_agents_md_wording_check_fresh_and_old_starter(self):
        self.make_vault()
        a = self.answers(("codex",), backend="codex", model="gpt-6")
        d = self.detect()
        fresh = wizard._edit_yourself(d, a, self.claude, self.vault)
        self.assertFalse(any("직접 고칠 줄" in n for n in fresh), fresh)  # 새 스타터 볼트에는 고칠 줄이 없다
        agents = self.vault / "AGENTS.md"
        old = ["4. 분류가 확실하지 않은 것은 인박스에 둔다. 사용자와 대화 중일 때만 Claude Code `/inbox` 절차로 처리한다.",
               "2. AI의 작업 방식에 대한 교정·규칙이면 볼트가 아니라 그 에이전트의 메모리·지침 파일에 둔다.",
               "- **사용자가 요청하거나 승인할 때만 쓰는 것**: 규칙 반영(에이전트 지침 파일·이 파일, dream 제안 반영).",
               "   - 처리는 사용자가 Claude Code `/inbox` 또는 Codex `$inbox`에서 한다.",  # 이미 고친 줄
               "- 평범한 줄"]
        agents.write_text("\n".join(old) + "\n", encoding="utf-8")
        notes = [n for n in wizard._edit_yourself(d, a, self.claude, self.vault) if "볼트 AGENTS.md" in n]
        self.assertEqual(len(notes), 1)
        for no in (1, 2, 3):
            self.assertIn(f"AGENTS.md:{no} ", notes[0])
        self.assertNotIn("AGENTS.md:4 ", notes[0])
        self.assertNotIn("AGENTS.md:5 ", notes[0])
        self.assertIn("$inbox(Codex)", notes[0])

    def test_codex_is_found_where_the_hook_looks(self):
        # hook(brain_common)은 PATH 앞에 ~/.local/bin 등을 붙여 codex 를 찾는다. 설치기도 같은 곳을 봐야 거짓 '실패:' 가 없다
        local = self.home / ".local" / "bin"
        local.mkdir(parents=True)
        fake = local / ("codex.cmd" if os.name == "nt" else "codex")
        fake.write_text("@echo off" + chr(10) if os.name == "nt" else "#!/bin/sh" + chr(10), encoding="utf-8")
        fake.chmod(0o755)
        with mock.patch.object(shutil, "which", REAL_WHICH), mock.patch.dict(os.environ, {"PATH": ""}):
            found, bundled = wizard._find_codex({}, {}, self.home)
        self.assertIsNotNone(found)
        self.assertEqual(Path(found).parent, local)
        self.assertFalse(bundled)

    def test_manual_command_empties_stdin_like_readme(self):
        readme = (KIT / "README.md").read_text(encoding="utf-8")
        hook_dir = self.home / ".second-brain" / "hooks"
        ps = wizard._manual_command("python", hook_dir, windows=True)[0]
        self.assertIn(f'$env:DREAM_SYNC=1; $null | python "{hook_dir / "brain-dream.py"}"; Remove-Item Env:DREAM_SYNC', ps)
        self.assertIn('$env:DREAM_SYNC=1; $null | python "$HOME\\.second-brain\\hooks\\brain-dream.py"; '
                      "Remove-Item Env:DREAM_SYNC", readme)
        exe = self.home / "Py thon" / "python.exe"
        exe.parent.mkdir()
        exe.write_text("x", encoding="utf-8")
        self.assertIn(f'$null | & "{exe}" "', wizard._manual_command(str(exe), hook_dir, windows=True)[0])
        sh = wizard._manual_command("python3", hook_dir, windows=False)[0]
        self.assertTrue(sh.endswith(f'DREAM_SYNC=1 python3 "{(hook_dir / "brain-dream.py").as_posix()}" < /dev/null'), sh)
        self.assertIn("DREAM_SYNC=1 python3 ~/.second-brain/hooks/brain-dream.py < /dev/null", readme)


class LeftoverFixTests(WizardBase):
    """최종 재검토 뒤 남은 작은 문제 F1~F3."""

    def run_main(self, *args):
        tools = {}
        for name in ("codex", "claude"):  # 요약 도구가 있는지 보는 데만 쓰는 가짜 실행 파일
            fake = self.home / "bin" / name
            fake.parent.mkdir(exist_ok=True)
            fake.write_text("x", encoding="utf-8")
            tools[name] = str(fake)
        argv = ["install", "--yes", "--home", str(self.home), "--claude-dir", str(self.claude),
                "--codex-home", str(self.codex), *args]
        out = io.StringIO()
        with mock.patch.object(shutil, "which", lambda name, *a, **k: tools.get(name)), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = wizard.main(argv)
        return code, out.getvalue()

    def directory_link(self, target, link):
        link.parent.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(target), str(link))  # 정션은 관리자 권한 없이 만들 수 있다
        else:
            link.symlink_to(target, target_is_directory=True)
        # 임시 폴더를 지우기 전에 링크만 뗀다(링크를 따라가 대상 폴더를 지우지 않게). addCleanup 은 나중 것이 먼저 돈다
        self.addCleanup(lambda: (os.rmdir(link) if os.name == "nt" else link.unlink()) if os.path.lexists(link) else None)

    def test_user_section_rule_shaped_line_is_not_a_local_rule(self):
        # F1. 두 번째 PC: 원본은 이미 있고 이 PC 의 CLAUDE.md 는 옛 형식이다. 규칙 절의 [L03] 은 '이 PC 에만 있던 규칙'이지만,
        # 규칙 절 뒤 내 절의 [L77] 모양 줄은 설치가 그대로 남기는 내 줄이라 보여 주지 않는다(보여 주면 한 번 더 넣게 된다)
        self.claude.mkdir()
        self.make_vault()
        md = self.claude / "CLAUDE.md"
        head = ("<!-- brain:start -->\n# Second Brain\n- 안내\n\n# 배운 규칙 (dream)\n<!-- dream-last-id: 2 -->\n"
                "- [L01] 첫 규칙\n- [L02] 둘째 규칙\n")
        md.write_text(head + "<!-- brain:end -->\n", encoding="utf-8")
        run_quiet(wizard.apply, self.detect(), self.answers(("claude",)), sys.executable)  # 첫 PC 가 원본을 만든다
        md.write_text(head + "- [L03] 이 PC 에만 있는 규칙\n\n# 내 메모\n- [L77] 규칙 모양이어도 내 줄\n<!-- brain:end -->\n",
                      encoding="utf-8")
        d = self.detect()
        self.assertIsNotNone(d.rules_file)
        notes = [line for line in wizard.plan(d, self.answers(("claude",))) if "이 PC 에만" in line]
        self.assertEqual(len(notes), 1, notes)
        self.assertIn("[L03]", notes[0])
        self.assertNotIn("[L77]", notes[0])

    def test_claude_config_dir_hint_keeps_the_options_given(self):
        # F2. CLAUDE_CONFIG_DIR 이 다른 폴더면 다시 설치하라는 안내에 처음 준 옵션(--python 등)이 그대로 들어간다
        other = self.home / "other-claude"
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(other)}):
            code, out = self.run_main("--agents", "claude", "--python", "python3")
        self.assertEqual(code, 0, out)
        hint = out[out.index("CLAUDE_CONFIG_DIR 이"):]
        self.assertIn("python3 tools/setup.py install", hint)
        self.assertIn("--python python3", hint)
        self.assertIn("--claude-dir " + shlex.quote(str(other)), hint)
        # 설명 문장에는 방금 설치한 폴더가 일부러 나온다. 다시 설치하는 명령줄에만 옛 폴더가 없어야 한다.
        # 따옴표 없이 찾는다: shlex.quote 로 찾으면 Windows 경로는 따옴표가 붙어 원래 나올 수 없는 검색어가 된다.
        commands = hint.split(chr(10), 1)[1]
        self.assertNotIn(str(self.claude), commands)
        self.assertIn("(PowerShell) python3 tools/setup.py install", hint)

    def test_skill_copies_linked_to_the_kit_are_skipped(self):
        # F3. 스킬 사본 자리가 킷 폴더를 가리키는 링크(정션)면 같은 파일이라 복사가 SameFileError 로 멈췄다. 이제 건너뛴다.
        # 킷 쪽에는 아무 파일도 생기지 않는다(Codex 의 agents/openai.yaml 을 킷 저장소 안에 쓰지 않는다)
        kit = self.home / "kit"
        for rel in ("second-brain/SKILL.md", "second-brain/scripts/sb.py", "inbox/SKILL.md", "init-project/SKILL.md"):
            (kit / "skills" / rel).parent.mkdir(parents=True, exist_ok=True)
            (kit / "skills" / rel).write_text(rel, encoding="utf-8")
        before = sorted(p.relative_to(kit).as_posix() for p in kit.rglob("*"))
        for name in ("second-brain", "inbox", "init-project"):
            self.directory_link(kit / "skills" / name, self.claude / "skills" / name)
            self.directory_link(kit / "skills" / name, self.home / ".agents" / "skills" / name)
        with mock.patch.object(wizard.cs, "KIT", kit), mock.patch.object(wizard.cx, "KIT", kit):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                wizard.cs.copy_skill(self.claude / "skills" / "second-brain")
                wizard.cs.copy_claude_skills(self.claude)
                wizard.cx.copy_codex_skills(self.home)
        self.assertEqual(out.getvalue().count("건너뜀"), 6, out.getvalue())
        self.assertEqual(sorted(p.relative_to(kit).as_posix() for p in kit.rglob("*")), before)


if __name__ == "__main__":
    unittest.main()
