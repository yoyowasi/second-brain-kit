import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/second-brain/scripts"))

import sb_rules  # noqa: E402
from sb_rules import Rule  # noqa: E402

SAMPLE = """---
type: system
tags: []
created: 2026-11-26T12:00
---
# 배운 규칙 (dream)
<!-- dream-last-id: 24 -->
<!-- dream-last-pid: 5 -->

## 전역
- [L01] 작업 후 보고에 …
  - 출처: dream 2026-10-27
- [L02] 두 번째 규칙입니다.
  - 이유: 이유 문구
  - 적용: 적용 문구
  - 출처: 기억해 2026-11-26
- [L03] 세 번째 규칙입니다.

## 프로젝트 fe-cf
<!-- key: C--cubecore-fe-cf -->
- [P01] 여러 항목을 고칠 때는 파트 단위로 나눠 하나씩 진행한다.
  - 이유: …
  - 적용: …
  - 출처: dream 2026-11-01
  - file: feedback-fix-by-part.md
"""

MEM_DESCRIPTION = "여러 항목을 고칠 때는 파트 단위로 진행한다."
MEM = """---
name: fix by part
description: %s
source: dream
---
규칙 본문.

**Why:** 한 번에 고치면
검토가 어렵다.

더 있는 문단.

**How to apply:** 파트별로 나눈다.
""" % MEM_DESCRIPTION

LEGACY_CLAUDE_MD = """# 내 전역 지침

<!-- brain:start -->
# Second Brain
안내 문구.

# 배운 규칙 (dream)
<!-- dream-last-id: 24 -->
- [L01] 작업 후 보고에 수정·생성한 파일을 적는다.
- [L06] PR 머지는 CI 체크가 모두 녹색인지 확인한 뒤에만 한다.
- [L24]  끝 공백과  이중 공백 유지 
<!-- brain:end -->
- [L99] 블록 밖 줄
"""


class RulesTests(unittest.TestCase):
    def test_roundtrip(self):
        b = sb_rules.parse(SAMPLE)
        self.assertEqual(sb_rules.parse(sb_rules.render(b)), b)
        self.assertEqual((b.last_id, b.last_pid), (24, 5))
        self.assertEqual(b.rules[0], Rule("L01", "작업 후 보고에 …", "global", origin="dream 2026-10-27"))
        self.assertEqual(b.rules[3].key, "C--cubecore-fe-cf")
        self.assertEqual(b.rules[3].label, "fe-cf")
        self.assertEqual(b.rules[3].file, "feedback-fix-by-part.md")
        self.assertEqual(b.created, "2026-11-26T12:00")

    def test_render_layout(self):
        self.assertEqual(sb_rules.render(sb_rules.parse(SAMPLE)), SAMPLE)

    def test_parse_ignores_frontmatter_updated(self):
        self.assertEqual(sb_rules.parse(SAMPLE.replace("tags: []", "tags: []\nupdated: 2026-11-27T09:00")).rules,
                         sb_rules.parse(SAMPLE).rules)

    def test_parse_accepts_tab_indented_sub_lines(self):
        # Obsidian 은 목록을 Tab 키로 들여쓰면 탭 문자를 넣는다(기본 설정). render 는 스페이스 두 칸으로 다시 쓴다
        tabbed = SAMPLE.replace("  - 이유: 이유 문구", "\t- 이유: 이유 문구").replace("  - 출처: dream 2026-10-27",
                                                                               "    - 출처: dream 2026-10-27")
        self.assertNotEqual(tabbed, SAMPLE)
        b = sb_rules.parse(tabbed)
        self.assertEqual(b, sb_rules.parse(SAMPLE))
        self.assertEqual(sb_rules.render(b), SAMPLE)
        with self.assertRaisesRegex(sb_rules.RulesError, r"줄 \d+"):
            sb_rules.parse(SAMPLE.replace("  - 이유: 이유 문구", "\t- 몰라: 값"))

    def test_render_keeps_existing_frontmatter(self):
        # Obsidian 이 더한 frontmatter(updated·aliases·태그 값)는 다시 쓸 때 그대로 둔다. 새 원본만 기본 frontmatter
        front = "---\ntype: system\ntags: [ai, 규칙]\naliases: [규칙 원본]\ncreated: 2026-11-26T12:00\nupdated: 2026-11-27T09:00\n---\n"
        text = front + SAMPLE.split("---\n", 2)[2]
        b = sb_rules.parse(text)
        self.assertEqual(sb_rules.render(b), text)
        sb_rules.add(b, "global", "새 규칙", origin="기억해 2026-11-27")
        out = sb_rules.render(b)
        self.assertTrue(out.startswith(front), out[:200])
        self.assertIn("- [L25] 새 규칙\n", out)
        fresh = sb_rules.render(sb_rules.Book([], 0, 0, "2026-11-27T10:00"))
        self.assertTrue(fresh.startswith("---\ntype: system\ntags: []\ncreated: 2026-11-27T10:00\n---\n# 배운 규칙 (dream)\n"))

    def test_parse_rejects_broken_rule_line(self):
        with self.assertRaisesRegex(sb_rules.RulesError, r"줄 \d+"):
            sb_rules.parse(SAMPLE.replace("- [L01] ", "- L01 "))

    def test_parse_rejects_other_garbage(self):
        for bad in (SAMPLE.replace("  - 이유: 이유 문구", "  - 몰라: 값"),
                    SAMPLE.replace("[P01]", "[L50]"),
                    SAMPLE.replace("[L03]", "[P03]"),
                    SAMPLE.replace("<!-- key: C--cubecore-fe-cf -->", "<!-- foo: 1 -->")):
            with self.assertRaisesRegex(sb_rules.RulesError, r"줄 \d+"):
                sb_rules.parse(bad)

    def test_error_line_number(self):
        with self.assertRaisesRegex(sb_rules.RulesError, "줄 11"):
            sb_rules.parse(SAMPLE.replace("- [L01] ", "- L01 "))

    def test_add_numbers_and_limits(self):
        b = sb_rules.parse(SAMPLE)
        r = sb_rules.add(b, "global", "새 규칙.", origin="기억해 2026-11-26")
        self.assertEqual((r.id, b.last_id), ("L25", 25))
        p = sb_rules.add(b, "project", "프로젝트 규칙", key="C--work-shop", label="shop", origin="기억해 2026-11-26")
        self.assertEqual(p.id, "P06")
        self.assertEqual(b.last_pid, 6)
        with self.assertRaises(sb_rules.RulesError):
            sb_rules.add(b, "global", "새  규칙")
        sb_rules.add(b, "project", "프로젝트 규칙", key="C--other", label="other")  # 다른 프로젝트는 허용
        with self.assertRaises(sb_rules.RulesError):
            sb_rules.add(b, "project", "프로젝트  규칙。", key="C--work-shop", label="shop")
        full = sb_rules.Book([Rule("L%02d" % i, "r%d" % i, "global") for i in range(1, 31)], 30, 0, "")
        with self.assertRaisesRegex(sb_rules.RulesError, "30"):
            sb_rules.add(full, "global", "하나 더")

    def test_add_never_reuses_ids_when_counters_stale(self):
        text = SAMPLE.replace("<!-- dream-last-id: 24 -->", "<!-- dream-last-id: 1 -->")
        text = text.replace("<!-- dream-last-pid: 5 -->\n", "")
        b = sb_rules.parse(text)
        self.assertEqual(sb_rules.add(b, "global", "새 전역").id, "L04")
        self.assertEqual(sb_rules.add(b, "project", "새 프로젝트", key="C--cubecore-fe-cf", label="fe-cf").id, "P02")

    def test_add_to_earlier_project_group_roundtrips(self):
        b = sb_rules.parse(SAMPLE)
        sb_rules.add(b, "project", "다른 프로젝트 규칙", key="K2", label="two")
        sb_rules.add(b, "project", "첫 프로젝트 새 규칙", key="C--cubecore-fe-cf", label="fe-cf")
        self.assertEqual(sb_rules.parse(sb_rules.render(b)), b)

    def test_add_rejects_newlines(self):
        b = sb_rules.parse(SAMPLE)
        for kw in ({"text": "a\nb"}, {"why": "a\r"}, {"how": "a\nb"}, {"origin": "a\nb"}):
            args = dict(text="정상 문구 %d" % len(kw))
            args.update(kw)
            with self.assertRaises(sb_rules.RulesError):
                sb_rules.add(b, "global", **args)
        with self.assertRaises(sb_rules.RulesError):
            sb_rules.add(b, "project", "정상", key="K\n", label="x")
        with self.assertRaises(sb_rules.RulesError):
            sb_rules.add(b, "project", "정상", key="K", label="x\ny")

    def test_add_id_past_99(self):
        b = sb_rules.Book([], 99, 0, "")
        self.assertEqual(sb_rules.add(b, "global", "x").id, "L100")

    def test_import_legacy_keeps_text_bytes(self):
        b = sb_rules.import_legacy(LEGACY_CLAUDE_MD, [("C--cubecore-fe-cf", "feedback-fix-by-part.md", MEM)],
                                   {"L06": "dream 2026-10-27"}, "2026-11-26")
        lines = [l for l in LEGACY_CLAUDE_MD.splitlines() if l.startswith("- [L") and "L99" not in l]
        self.assertEqual(["- [%s] %s" % (r.id, r.text) for r in b.rules if r.scope == "global"], lines)
        self.assertEqual(b.last_id, 24)
        p = [r for r in b.rules if r.scope == "project"][0]
        self.assertEqual((p.id, p.file, p.text), ("P01", "feedback-fix-by-part.md", MEM_DESCRIPTION))
        self.assertEqual((p.key, p.label), ("C--cubecore-fe-cf", "C--cubecore-fe-cf"))
        self.assertEqual(p.why, "한 번에 고치면 검토가 어렵다.")
        self.assertEqual(p.how, "파트별로 나눈다.")
        self.assertEqual(p.origin, "옮김 2026-11-26")
        self.assertEqual(b.rules[0].origin, "옮김 2026-11-26")
        self.assertEqual(b.rules[1].origin, "dream 2026-10-27")
        self.assertEqual(b.last_pid, 1)
        self.assertEqual(b.created, "2026-11-26T00:00")
        self.assertEqual(sb_rules.parse(sb_rules.render(b)), b)

    def test_import_legacy_missing_last_id_uses_max(self):
        md = LEGACY_CLAUDE_MD.replace("<!-- dream-last-id: 24 -->\n", "")
        self.assertEqual(sb_rules.import_legacy(md, [], {}, "2026-11-26").last_id, 24)

    def test_import_memory_origin_and_no_why(self):
        mem = "---\ndescription: 짧은 규칙\nsource: dream\n---\n본문만.\n"
        b = sb_rules.import_legacy("", [("K", "a.md", mem)], {"K/a.md": "dream 2026-10-01"}, "2026-11-26")
        r = b.rules[0]
        self.assertEqual((r.origin, r.why, r.how), ("dream 2026-10-01", "", ""))


def wb(path, text):
    """줄바꿈 변환 없이 UTF-8 로 쓴다(write_text 의 newline 인자는 3.10+ 라 쓰지 않는다)."""
    Path(path).write_bytes(text.encode("utf-8"))


BOOK = sb_rules.parse(SAMPLE)
PKEY = "C--cubecore-fe-cf"
RULE_SAME_TEXT = Rule("P01", MEM_DESCRIPTION, "project", key=PKEY, label="fe-cf", file="feedback-fix-by-part.md")
RULE_NEW_TEXT = Rule("P01", "완전히 새 문구.", "project", key=PKEY, label="fe-cf", file="feedback-fix-by-part.md")

CLAUDE_MD = "# 내 지침\n<!-- brain:start -->\n# Second Brain\n- 안내\n\n# 배운 규칙 (dream)\n- [L01] 옛 줄\n<!-- brain:end -->\n"
AGENTS_MD = "# 코덱스 지침\nORCA 사용자 줄\n<!-- brain:start -->\n# Second Brain\n- 안내\n<!-- brain:end -->\n"
BROKEN = SAMPLE.replace("- [L01] ", "- L01 ")


class RegionTests(unittest.TestCase):
    def test_claude_region_layout(self):
        r = sb_rules.claude_region(BOOK).split("\n")
        self.assertEqual(r[0], '<!-- 이 구역은 볼트 99_System/배운 규칙.md 에서 만든 사본. 고치려면 /inbox($inbox), "기억해", 또는 그 파일 -->')
        self.assertEqual(r[1], "# 배운 규칙 (dream)")
        self.assertEqual(r[2], 'dream 제안을 승인했거나 "기억해"로 직접 준 작업 규칙. 원본은 볼트 99_System/배운 규칙.md, 전역 최대 30줄, 줄마다 [Lnn] ID.')
        self.assertEqual(r[3], "<!-- dream-last-id: 24 -->")
        self.assertEqual(r[4:], ["- [L01] 작업 후 보고에 …", "- [L02] 두 번째 규칙입니다.", "- [L03] 세 번째 규칙입니다."])

    def test_codex_region_has_project_rules(self):
        r = sb_rules.codex_region(BOOK).split("\n")
        self.assertEqual(r[:7], sb_rules.claude_region(BOOK).split("\n")[:7])
        self.assertEqual(r[7:], ["", "## 프로젝트별 규칙",
                                 "- [P01] (fe-cf에서만) 여러 항목을 고칠 때는 파트 단위로 나눠 하나씩 진행한다."])
        only_global = sb_rules.Book([x for x in BOOK.rules if x.scope == "global"], 24, 0, "")
        self.assertEqual(sb_rules.codex_region(only_global), sb_rules.claude_region(only_global))

    def test_replace_region_keeps_crlf_and_bom(self):
        doc = "\ufeff# 내 지침\r\n<!-- brain:start -->\r\n# Second Brain\r\n- 안내\r\n\r\n# 배운 규칙 (dream)\r\n- [L01] a\r\n<!-- brain:end -->\r\n"
        new, how = sb_rules.replace_region(doc, sb_rules.claude_region(BOOK))
        self.assertEqual(how, "wrapped")
        self.assertTrue(new.startswith("\ufeff# 내 지침\r\n<!-- brain:start -->\r\n# Second Brain\r\n- 안내\r\n"))
        self.assertNotIn("\n", new.replace("\r\n", ""))
        self.assertTrue(new.endswith("<!-- brain:rules:end -->\r\n<!-- brain:end -->\r\n"))
        self.assertEqual(sb_rules.replace_region(new, sb_rules.claude_region(BOOK)), (new, "same"))

    def test_replace_region_replaced_and_added(self):
        new, _ = sb_rules.replace_region(CLAUDE_MD, sb_rules.claude_region(BOOK))
        changed = new.replace("- [L01] 작업 후 보고에 …", "- [L01] 손으로 고침")
        again, how = sb_rules.replace_region(changed, sb_rules.claude_region(BOOK))
        self.assertEqual((again, how), (new, "replaced"))
        doc = "앞\n<!-- brain:start -->\n# Second Brain\n<!-- brain:end -->\n뒤\n"
        added, how = sb_rules.replace_region(doc, "x")
        self.assertEqual(how, "added")
        self.assertTrue(added.startswith("앞\n<!-- brain:start -->\n# Second Brain\n"))
        self.assertTrue(added.endswith("<!-- brain:rules:end -->\n<!-- brain:end -->\n뒤\n"))
        self.assertIn("<!-- brain:rules:start -->\nx\n<!-- brain:rules:end -->", added)

    def test_replace_region_wrapped_stops_at_next_heading(self):
        # 옛 형식: 규칙 절은 다음 `# ` 제목 앞에서 끝난다(import_legacy·setup 과 같은 규칙). 그 뒤는 바이트 그대로
        tail = "# 내 메모\n- 내 줄  \n- [L77] 규칙 모양 내 줄\n"
        for nl in ("\n", "\r\n"):
            with self.subTest(nl=repr(nl)):
                doc = (CLAUDE_MD.replace("<!-- brain:end -->", tail + "<!-- brain:end -->")).replace("\n", nl)
                new, how = sb_rules.replace_region(doc, sb_rules.claude_region(BOOK))
                self.assertEqual(how, "wrapped")
                after = (tail + "<!-- brain:end -->\n").replace("\n", nl)
                self.assertTrue(new.endswith(sb_rules.REGION_END + nl + after), repr(new[-200:]))
                self.assertNotIn("옛 줄", new)
                self.assertEqual(sb_rules.replace_region(new, sb_rules.claude_region(BOOK)), (new, "same"))

    def test_replace_region_without_brain_block(self):
        with self.assertRaises(sb_rules.RulesError):
            sb_rules.replace_region("# 아무것도 없음\n", "x")

    def test_memory_new_file_format(self):
        r = Rule("P07", "새 규칙 문구", "project", key="K", label="k", why="이유다", how="이렇게", origin="기억해 2026-11-26")
        t = sb_rules.memory_text(r, None)
        self.assertTrue(t.startswith("---\nname: "))
        for part in ("description: 새 규칙 문구\n", "metadata:\n  type: feedback\n", "source: dream\n---\n",
                     "새 규칙 문구\n", "**Why:** 이유다", "**How to apply:** 이렇게", "출처: 기억해 2026-11-26"):
            self.assertIn(part, t)

    def test_existing_memory_only_description_changes(self):
        old = MEM
        self.assertEqual(sb_rules.memory_text(RULE_SAME_TEXT, old), old)
        new = sb_rules.memory_text(RULE_NEW_TEXT, old)
        self.assertIn("description: 완전히 새 문구.", new)
        self.assertEqual([l for l in new.splitlines() if not l.startswith("description:")],
                         [l for l in old.splitlines() if not l.startswith("description:")])
        crlf = old.replace("\n", "\r\n")
        self.assertEqual(sb_rules.memory_text(RULE_NEW_TEXT, crlf).replace("\r\n", "\n"), new)


def _can_symlink():
    t = tempfile.mkdtemp(prefix="rules-symprobe-")
    try:
        (Path(t) / "a").write_bytes(b"x")
        os.symlink(str(Path(t) / "a"), str(Path(t) / "b"))
        return True
    except (OSError, NotImplementedError, AttributeError):
        return False
    finally:
        import shutil
        shutil.rmtree(t, ignore_errors=True)


class CopyTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix="rules-copy-")
        self.addCleanup(t.cleanup)
        self.root = Path(os.path.realpath(t.name))
        self.claude = self.root / "claude"
        self.codex = self.root / "codex"
        self.backup = self.root / "backup"
        self.claude.mkdir()
        self.codex.mkdir()
        wb((self.claude / "CLAUDE.md"), CLAUDE_MD)
        wb((self.codex / "AGENTS.md"), AGENTS_MD)
        self.mem = self.claude / "projects" / PKEY / "memory"

    def test_sync_then_check_clean_and_idempotent(self):
        changed = sb_rules.sync(BOOK, self.claude, self.codex, self.backup, "20261126-1200")
        self.assertEqual(len(changed), 4)  # CLAUDE.md, AGENTS.md, 메모리 파일(새로), MEMORY.md(새로)
        self.assertEqual(sb_rules.check(BOOK, self.claude, self.codex), [])
        self.assertEqual(sb_rules.sync(BOOK, self.claude, self.codex, self.backup, "20261126-1201"), [])
        agents = (self.codex / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("- [P01] (fe-cf에서만) ", agents)
        self.assertIn("ORCA 사용자 줄", agents)
        self.assertTrue(agents.startswith("# 코덱스 지침\nORCA 사용자 줄\n<!-- brain:start -->\n"))
        self.assertTrue((self.mem / "feedback-fix-by-part.md").exists())
        self.assertIn("(feedback-fix-by-part.md)", (self.mem / "MEMORY.md").read_text(encoding="utf-8"))

    def test_memory_pointer_not_duplicated_and_existing_memory_kept(self):
        self.mem.mkdir(parents=True)
        wb((self.mem / "feedback-fix-by-part.md"), MEM.replace(MEM_DESCRIPTION, "옛 문구"))
        wb((self.mem / "MEMORY.md"), "- [옛](feedback-fix-by-part.md) — 내가 쓴 줄")
        sb_rules.sync(BOOK, self.claude, None, self.backup, "20261126-1200")
        self.assertEqual((self.mem / "MEMORY.md").read_text(encoding="utf-8"), "- [옛](feedback-fix-by-part.md) — 내가 쓴 줄")
        self.assertEqual((self.mem / "feedback-fix-by-part.md").read_text(encoding="utf-8"), MEM.replace(MEM_DESCRIPTION, BOOK.rules[3].text))
        self.assertEqual(sb_rules.check(BOOK, self.claude, None), [])

    def test_hand_edited_copy_is_backed_up_and_restored(self):
        sb_rules.sync(BOOK, self.claude, self.codex, self.backup, "20261126-1200")
        path = self.claude / "CLAUDE.md"
        good = path.read_text(encoding="utf-8")
        wb(path, good.replace("- [L01] 작업 후 보고에 …", "- [L01] 손으로 고침"))
        diff = sb_rules.check(BOOK, self.claude, self.codex)
        self.assertEqual(len(diff), 1)
        self.assertTrue(diff[0].startswith(str(path) + ": "))
        changed = sb_rules.sync(BOOK, self.claude, self.codex, self.backup, "20261126-1201")
        self.assertEqual(changed, [path])
        self.assertEqual(path.read_text(encoding="utf-8"), good)
        saved = self.backup / "20261126-1201-CLAUDE.md"
        self.assertIn("손으로 고침", saved.read_text(encoding="utf-8"))

    def test_codex_over_32k_refused(self):
        big = AGENTS_MD + "x" * (32700 - len(AGENTS_MD.encode("utf-8")) + 100)
        wb((self.codex / "AGENTS.md"), big)
        before = (self.codex / "AGENTS.md").read_bytes()
        with self.assertRaisesRegex(sb_rules.RulesError, "32"):
            sb_rules.sync(BOOK, self.claude, self.codex, self.backup, "20261126-1200")
        self.assertEqual((self.codex / "AGENTS.md").read_bytes(), before)
        self.assertEqual((self.claude / "CLAUDE.md").read_text(encoding="utf-8"), CLAUDE_MD)  # 다른 파일도 안 씀
        self.assertFalse(self.mem.exists())

    def test_override_file_preferred_when_non_empty(self):
        (self.codex / "AGENTS.override.md").write_text("", encoding="utf-8")
        self.assertIn(self.codex / "AGENTS.md", sb_rules.wanted(BOOK, None, self.codex))
        wb((self.codex / "AGENTS.override.md"), AGENTS_MD)
        w = sb_rules.wanted(BOOK, None, self.codex)
        self.assertIn(self.codex / "AGENTS.override.md", w)
        self.assertNotIn(self.codex / "AGENTS.md", w)

    def test_no_brain_block_is_skipped_and_noted(self):
        wb((self.claude / "CLAUDE.md"), "# 블록 없음\n")
        self.assertNotIn(self.claude / "CLAUDE.md", sb_rules.wanted(BOOK, self.claude, None))
        notes = [l for l in sb_rules.check(BOOK, self.claude, None) if sb_rules.is_note(l)]
        self.assertIn("%s: brain 블록 없음" % (self.claude / "CLAUDE.md"), notes)

    def test_check_warns_duplicates(self):
        dup = sb_rules.parse(SAMPLE.replace("- [L03] 세 번째 규칙입니다.", "- [L02] 세 번째 규칙입니다.\n- [L04] 두 번째 규칙입니다"))
        out = sb_rules.check(dup, None, None)
        self.assertTrue(any(l.startswith("[brain] 규칙 번호 중복: ") and "L02" in l for l in out))
        self.assertTrue(any(l.startswith("[brain] 같은 규칙 두 줄: ") for l in out))

    def test_bytes_kept_with_bom_and_crlf(self):
        claude_doc = "﻿# 내 지침\r\n<!-- brain:start -->\r\n# Second Brain\r\n- 안내\r\n\r\n# 배운 규칙 (dream)\r\n- [L01] 옛\r\n<!-- brain:end -->\r\n뒤 줄\r\n"
        codex_doc = "# 코덱스\r\nORCA 사용자 줄\r\n<!-- brain:start -->\r\n# Second Brain\r\n<!-- brain:end -->\r\n끝\r\n"
        wb(self.claude / "CLAUDE.md", claude_doc)
        wb(self.codex / "AGENTS.md", codex_doc)
        sb_rules.sync(BOOK, self.claude, self.codex, self.backup, "20261126-1200")
        for path, doc, region in ((self.claude / "CLAUDE.md", claude_doc, sb_rules.claude_region(BOOK)),
                                  (self.codex / "AGENTS.md", codex_doc, sb_rules.codex_region(BOOK))):
            raw = path.read_bytes()
            self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"))  # 줄바꿈은 전부 CRLF
            text = raw.decode("utf-8")
            block = sb_rules.REGION_START + "\r\n" + region.replace("\n", "\r\n") + "\r\n" + sb_rules.REGION_END
            self.assertIn(block, text)
            a = text.index(block)
            outside = text[:a] + text[a + len(block):]
            # 구역 밖은 원본과 바이트 단위로 같다(원본에서 옛 배운 규칙 절만 빠짐)
            if "# 배운 규칙 (dream)" in doc:
                rest = doc.replace("# 배운 규칙 (dream)\r\n- [L01] 옛\r\n", "\r\n")
            else:  # 구역이 새로 들어간다: 앞뒤에 빈 줄 하나씩
                rest = doc.replace("<!-- brain:end -->", "\r\n\r\n<!-- brain:end -->")
            self.assertEqual(outside, rest)
        self.assertTrue((self.claude / "CLAUDE.md").read_bytes().startswith("﻿# 내 지침".encode("utf-8")))

    def test_codex_32k_boundary(self):
        base = AGENTS_MD + "x" * (32700 - len(AGENTS_MD.encode("utf-8")))
        wb(self.codex / "AGENTS.md", base)
        before = (self.codex / "AGENTS.md").read_bytes()
        with self.assertRaisesRegex(sb_rules.RulesError, "32"):
            sb_rules.sync(BOOK, None, self.codex, self.backup, "s")
        self.assertEqual((self.codex / "AGENTS.md").read_bytes(), before)
        # 구역을 넣은 결과가 정확히 32768 바이트면 받아들인다
        wb(self.codex / "AGENTS.md", AGENTS_MD)
        size0 = len(sb_rules.wanted(BOOK, None, self.codex)[self.codex / "AGENTS.md"].encode("utf-8"))
        wb(self.codex / "AGENTS.md", AGENTS_MD + "x" * (sb_rules.CODEX_MAX_BYTES - size0))
        sb_rules.sync(BOOK, None, self.codex, self.backup, "s")
        self.assertEqual(len((self.codex / "AGENTS.md").read_bytes()), sb_rules.CODEX_MAX_BYTES)
        wb(self.codex / "AGENTS.md", AGENTS_MD + "x" * (sb_rules.CODEX_MAX_BYTES - size0 + 1))
        with self.assertRaises(sb_rules.RulesError):
            sb_rules.wanted(BOOK, None, self.codex)

    @unittest.skipUnless(_can_symlink(), "심볼릭 링크를 만들 수 없는 환경")
    def test_symlinked_instruction_file_stays_a_link(self):
        real = self.root / "dotfiles" / "CLAUDE.md"
        real.parent.mkdir()
        wb(real, CLAUDE_MD)
        (self.claude / "CLAUDE.md").unlink()
        os.symlink(str(real), str(self.claude / "CLAUDE.md"))
        sb_rules.sync(BOOK, self.claude, None, self.backup, "20261126-1200")
        self.assertTrue((self.claude / "CLAUDE.md").is_symlink())
        self.assertIn("brain:rules:start", real.read_text(encoding="utf-8"))
        self.assertEqual(sorted(p.name for p in real.parent.iterdir()), ["CLAUDE.md"])  # 임시 파일 안 남음

    def test_broken_markers_are_an_error_and_write_nothing(self):
        broken = CLAUDE_MD.replace("# 배운 규칙 (dream)", sb_rules.REGION_START + "\n# 배운 규칙 (dream)")
        wb(self.claude / "CLAUDE.md", broken)
        with self.assertRaisesRegex(sb_rules.RulesError, "CLAUDE.md"):
            sb_rules.check(BOOK, self.claude, self.codex)
        with self.assertRaises(sb_rules.RulesError):
            sb_rules.sync(BOOK, self.claude, self.codex, self.backup, "s")
        self.assertEqual((self.claude / "CLAUDE.md").read_text(encoding="utf-8"), broken)
        self.assertEqual((self.codex / "AGENTS.md").read_text(encoding="utf-8"), AGENTS_MD)  # 다른 파일도 안 씀
        reversed_ = CLAUDE_MD.replace("# 배운 규칙 (dream)", sb_rules.REGION_END + "\n" + sb_rules.REGION_START)
        with self.assertRaises(sb_rules.RulesError):
            sb_rules.replace_region(reversed_, "x")

    def test_bom_memory_file_description_updated(self):
        self.mem.mkdir(parents=True)
        old = "﻿" + MEM.replace(MEM_DESCRIPTION, "옛 문구")
        wb(self.mem / "feedback-fix-by-part.md", old)
        new = sb_rules.memory_text(RULE_NEW_TEXT, old)
        self.assertTrue(new.startswith("﻿---"))
        self.assertIn("description: 완전히 새 문구.", new)
        self.assertEqual(sb_rules.memory_text(RULE_NEW_TEXT, new), new)

    def test_windows_forbidden_names_rejected_before_any_write(self):
        for field, value in (("file", "a*b.md"), ("file", 'a"b.md'), ("key", "C--x?y"), ("file", "a|b.md"), ("key", "a<b>")):
            bad = Rule("P09", "문구", "project", key="K", label="k", file="ok.md")
            setattr(bad, field, value)
            book = sb_rules.Book(list(BOOK.rules) + [bad], 24, 9, "")
            with self.assertRaises(sb_rules.RulesError):
                sb_rules.sync(book, self.claude, self.codex, self.backup, "s")
            self.assertEqual((self.claude / "CLAUDE.md").read_text(encoding="utf-8"), CLAUDE_MD)
            self.assertEqual((self.codex / "AGENTS.md").read_text(encoding="utf-8"), AGENTS_MD)

    def test_undecodable_file_is_copy_io_error(self):
        (self.codex / "AGENTS.md").write_bytes("한글".encode("cp949"))
        with self.assertRaises(sb_rules.CopyIOError):
            sb_rules.check(BOOK, None, self.codex)


class CliTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix="rules-cli-")
        self.addCleanup(t.cleanup)
        self.root = Path(os.path.realpath(t.name))
        self.claude = self.root / "claude"
        self.codex = self.root / "codex"
        self.home = self.root / "home"
        self.vault = self.root / "vault"
        for d in (self.claude, self.codex, self.home, self.vault / "99_System"):
            d.mkdir(parents=True)
        wb((self.claude / "CLAUDE.md"), CLAUDE_MD)
        wb((self.codex / "AGENTS.md"), AGENTS_MD)
        (self.home / "config.json").write_text(json.dumps({"agents": ["claude", "codex"]}), encoding="utf-8")
        self.src = self.vault / "99_System" / "배운 규칙.md"
        self.before = sorted(self.claude.rglob("*"))

    def sb_cli(self, *args, vault_with="", no_vault=False):
        if vault_with:
            wb(self.src, vault_with)
        env = dict(os.environ, CLAUDE_CONFIG_DIR=str(self.claude), CODEX_HOME=str(self.codex),
                   SECOND_BRAIN_HOME=str(self.home), PYTHONDONTWRITEBYTECODE="1")
        env.pop("SECOND_BRAIN", None)
        if not no_vault:
            env["SECOND_BRAIN"] = str(self.vault)
        script = Path(__file__).resolve().parents[1] / "skills/second-brain/scripts/sb.py"
        return subprocess.run([sys.executable, str(script), *args], env=env, cwd=self.root, capture_output=True,
                              text=True, encoding="utf-8", timeout=30)

    def out(self, r):
        return r.stdout + r.stderr

    def test_concurrent_adds_keep_every_rule(self):
        """두 세션의 "기억해"가 겹쳐도 '추가'됐다고 한 규칙은 원본과 사본에 모두 남는다."""
        from concurrent.futures import ThreadPoolExecutor
        wb(self.src, "---\ntype: system\n---\n# 배운 규칙 (dream)\n\n## 전역\n")
        texts = [f"동시에 넣는 규칙 {i}번이다" for i in range(6)]
        with ThreadPoolExecutor(6) as pool:
            done = list(pool.map(lambda t: self.sb_cli("rules", "add", "--scope", "global", t), texts))
        self.assertEqual([r.returncode for r in done], [0] * 6, [self.out(r) for r in done])
        rules = sb_rules.parse(self.src.read_text(encoding="utf-8")).rules
        self.assertEqual(sorted(r.text for r in rules), texts)
        self.assertEqual(len({r.id for r in rules}), 6)
        copy = (self.claude / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertEqual([t for t in texts if t not in copy], [])

    def test_busy_lock_stops_without_writing(self):
        wb(self.src, "---\ntype: system\n---\n# 배운 규칙 (dream)\n\n## 전역\n")
        before = self.src.read_bytes()
        script = Path(__file__).resolve().parents[1] / "skills/second-brain/scripts/sb.py"
        hold = ("import runpy, sys\nm = runpy.run_path(sys.argv[1])\n"
                "with m['write_lock']('rules'):\n    print('held', flush=True)\n    sys.stdin.readline()\n")
        env = dict(os.environ, SECOND_BRAIN_HOME=str(self.home), PYTHONDONTWRITEBYTECODE="1")
        p = subprocess.Popen([sys.executable, "-c", hold, str(script)], env=env, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE)
        try:
            self.assertEqual(p.stdout.readline().strip(), b"held")
            r = self.sb_cli("rules", "check", "--fix", "--quiet")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("다른 세션이 쓰는 중", self.out(r))
            self.assertEqual(self.src.read_bytes(), before)
        finally:
            p.communicate(b"\n", timeout=30)
        self.assertEqual(self.sb_cli("rules", "add", "--scope", "global", "잠금이 풀린 뒤 넣는다").returncode, 0)

    def test_sync_refuses_broken_book(self):
        r = self.sb_cli("rules", "sync", vault_with=BROKEN)
        self.assertNotEqual(r.returncode, 0)
        self.assertRegex(self.out(r), r"줄 \d+")
        self.assertEqual((self.claude / "CLAUDE.md").read_text(encoding="utf-8"), CLAUDE_MD)

    def test_sync_without_vault_writes_nothing(self):
        r = self.sb_cli("rules", "sync", no_vault=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("볼트", self.out(r))
        self.assertEqual(sorted(self.claude.rglob("*")), self.before)

    def test_check_exit_codes_and_fix(self):
        r = self.sb_cli("rules", "check", vault_with=SAMPLE)
        self.assertEqual(r.returncode, 1)
        self.assertIn("CLAUDE.md", r.stdout)
        r = self.sb_cli("rules", "check", "--fix")
        self.assertEqual(r.returncode, 0, self.out(r))
        lines = [l for l in r.stdout.splitlines() if l.startswith("[brain] 규칙 사본을 원본대로 맞춤: ")]
        self.assertEqual(len(lines), 1)
        self.assertIn("(백업 ", lines[0])
        self.assertIn("AGENTS.md", lines[0])
        r = self.sb_cli("rules", "check")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, ""), self.out(r))
        r = self.sb_cli("rules", "check", "--fix")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, ""))
        self.assertTrue(list((self.home / "state" / "rules-backup").glob("*-CLAUDE.md")))

    def test_check_quiet_has_no_listing(self):
        r = self.sb_cli("rules", "check", "--quiet", vault_with=SAMPLE)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout.strip(), "")

    def test_check_broken_source_exit_2(self):
        r = self.sb_cli("rules", "check", vault_with=BROKEN)
        self.assertEqual(r.returncode, 2)
        self.assertRegex(self.out(r), r"줄 \d+")
        self.assertEqual((self.claude / "CLAUDE.md").read_text(encoding="utf-8"), CLAUDE_MD)

    def test_check_missing_vault_or_source(self):
        r = self.sb_cli("rules", "check", "--quiet", no_vault=True)
        self.assertEqual((r.returncode, self.out(r).strip()), (0, ""))
        r = self.sb_cli("rules", "check", "--quiet")  # 볼트는 있고 원본이 없다
        self.assertEqual((r.returncode, self.out(r).strip()), (0, ""))
        r = self.sb_cli("rules", "check", no_vault=True)
        self.assertEqual(r.returncode, 1)
        self.assertRegex(self.out(r), "볼트|원본")
        r = self.sb_cli("rules", "check")
        self.assertEqual(r.returncode, 1)
        self.assertRegex(self.out(r), "볼트|원본")

    def test_only_selected_agents(self):
        (self.home / "config.json").write_text(json.dumps({"agents": ["claude"]}), encoding="utf-8")
        self.sb_cli("rules", "sync", vault_with=SAMPLE)
        self.assertEqual((self.codex / "AGENTS.md").read_text(encoding="utf-8"), AGENTS_MD)
        self.assertIn("brain:rules:start", (self.claude / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_list(self):
        r = self.sb_cli("rules", "list")
        self.assertEqual(r.returncode, 3)
        self.assertIn("원본 없음", r.stderr)
        r = self.sb_cli("rules", "list", vault_with=SAMPLE)
        self.assertEqual(r.returncode, 0)
        self.assertIn("- [L02] 두 번째 규칙입니다.", r.stdout.splitlines())
        r = self.sb_cli("rules", "list", "--plain")
        self.assertIn("- [P01] [프로젝트 fe-cf] 여러 항목", r.stdout)
        self.assertEqual(self.sb_cli("rules", "path").stdout.strip(), str(self.src))

    def test_cli_add_rejects_secret_and_duplicate(self):
        wb(self.src, SAMPLE)
        self.assertNotEqual(self.sb_cli("rules", "add", "--scope", "global", "password=abc12345 를 쓴다").returncode, 0)
        r = self.sb_cli("rules", "add", "--scope", "global", "보고 전에 테스트를 돌린다")
        self.assertEqual(r.returncode, 0, self.out(r))
        self.assertIn("[L25]", r.stdout)
        book = sb_rules.parse(self.src.read_text(encoding="utf-8"))
        self.assertTrue(book.rules[3].origin.startswith("기억해 "))
        self.assertIn("보고 전에 테스트를 돌린다", (self.claude / "CLAUDE.md").read_text(encoding="utf-8"))  # add 뒤 sync
        self.assertNotEqual(self.sb_cli("rules", "add", "--scope", "global", "보고 전에 테스트를 돌린다.").returncode, 0)
        self.assertNotEqual(self.sb_cli("rules", "add", "--scope", "project", "키 없는 프로젝트 규칙").returncode, 0)
        r = self.sb_cli("rules", "add", "--scope", "project", "--key", "C--x-shop", "--why", "W", "상점 규칙")
        self.assertEqual(r.returncode, 0, self.out(r))
        p = sb_rules.parse(self.src.read_text(encoding="utf-8")).rules[-1]
        self.assertEqual((p.id, p.label, p.why), ("P06", "C--x-shop", "W"))

    def test_cli_add_rejects_path_key_before_writing_for_any_agents(self):
        # key 는 ~/.claude/projects 폴더 이름이다. 경로면 원본에 쓰기 전에 멈춘다(Codex 만 설치했어도)
        for agents in (["codex"], ["claude", "codex"], ["claude"]):
            with self.subTest(agents=agents):
                (self.home / "config.json").write_text(json.dumps({"agents": agents}), encoding="utf-8")
                wb(self.src, SAMPLE)
                for key in ("C:\\work\\shop", "/home/me/shop", "..", "a:b"):
                    r = self.sb_cli("rules", "add", "--scope", "project", "--key", key, "경로 key 규칙")
                    self.assertEqual(r.returncode, 1, self.out(r))
                    self.assertIn("폴더 이름", r.stderr)
                    self.assertEqual(self.src.read_text(encoding="utf-8"), SAMPLE)
                self.assertEqual((self.codex / "AGENTS.md").read_text(encoding="utf-8"), AGENTS_MD)

    def test_cli_add_without_source_says_how_to_create_it(self):
        r = self.sb_cli("rules", "add", "--scope", "global", "첫 규칙")
        self.assertEqual(r.returncode, 1)
        self.assertIn("sb rules import", r.stderr)
        self.assertIn("빈 원본", r.stderr)
        self.assertFalse(self.src.exists())

    def test_import_then_refuse(self):
        wb((self.claude / "CLAUDE.md"), LEGACY_CLAUDE_MD)
        mem = self.claude / "projects" / PKEY / "memory"
        mem.mkdir(parents=True)
        wb((mem / "feedback-fix-by-part.md"), MEM)
        wb((mem / "mine.md"), "---\ndescription: 내가 쓴\n---\n본문\n")
        r = self.sb_cli("rules", "import")
        self.assertEqual(r.returncode, 0, self.out(r))
        book = sb_rules.parse(self.src.read_text(encoding="utf-8"))
        self.assertEqual(len([x for x in book.rules if x.scope == "global"]), 3)
        proj = [x for x in book.rules if x.scope == "project"]
        self.assertEqual([(x.key, x.file) for x in proj], [(PKEY, "feedback-fix-by-part.md")])
        self.assertTrue(proj[0].origin.startswith("옮김 "))
        self.assertRegex(book.created, r"^\d{4}-\d\d-\d\dT\d\d:\d\d$")
        before = self.src.read_bytes()
        r = self.sb_cli("rules", "import")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.src.read_bytes(), before)

    def test_check_broken_markers_exit_2_even_quiet(self):
        wb(self.claude / "CLAUDE.md", CLAUDE_MD.replace("# 배운 규칙 (dream)", sb_rules.REGION_START))
        for extra in ((), ("--quiet",)):
            r = self.sb_cli("rules", "check", *extra, vault_with=SAMPLE)
            self.assertEqual(r.returncode, 2, self.out(r))
            self.assertIn("CLAUDE.md", self.out(r))
            self.assertNotIn("Traceback", self.out(r))
        r = self.sb_cli("rules", "sync")
        self.assertEqual(r.returncode, 2)
        self.assertEqual((self.codex / "AGENTS.md").read_text(encoding="utf-8"), AGENTS_MD)

    def test_undecodable_agents_file_no_traceback(self):
        (self.codex / "AGENTS.md").write_bytes("한글 지침".encode("cp949"))
        for extra in (("check", "--quiet", "--fix"), ("sync",)):
            r = self.sb_cli("rules", *extra, vault_with=SAMPLE)
            self.assertEqual(r.returncode, 2, self.out(r))
            self.assertNotIn("Traceback", self.out(r))
            self.assertIn("[brain] 규칙 사본 확인 실패: ", r.stderr)
            self.assertIn("AGENTS.md", r.stderr)
        self.assertEqual((self.codex / "AGENTS.md").read_bytes(), "한글 지침".encode("cp949"))


if __name__ == "__main__":
    unittest.main()
