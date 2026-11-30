"""배운 규칙 원본(99_System/배운 규칙.md)의 메모리 속 모델: 파싱·렌더·추가·옛 형식 가져오기."""
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

TITLE = "# 배운 규칙 (dream)"
GLOBAL_LIMIT = 30
SUB_KEYS = (("이유", "why"), ("적용", "how"), ("출처", "origin"), ("file", "file"))

RULE_RE = re.compile(r"^- \[([LP])(\d{2,})\] (.*)$")
# 하위 줄 들여쓰기: render 는 스페이스 두 칸으로 쓰지만, Obsidian 은 목록을 Tab 키로 들여쓰면 탭 문자를 넣는다(기본 설정)
SUB_RE = re.compile(r"^(?:\t| {2,})- (이유|적용|출처|file): ?(.*)$")
LAST_ID_RE = re.compile(r"^<!-- dream-last-id: (\d+) -->$")
LAST_PID_RE = re.compile(r"^<!-- dream-last-pid: (\d+) -->$")
KEY_RE = re.compile(r"^<!-- key: (.+?) -->$")


class RulesError(ValueError):
    pass


class NoBlockError(RulesError):
    """지침 파일에 brain 블록이 없다(설치기가 넣기 전)."""


class CopyIOError(RulesError):
    """사본 파일을 읽거나 쓰지 못했다(인코딩·권한·잠금)."""


@dataclass
class Rule:
    id: str
    text: str
    scope: str
    key: str = ""
    label: str = ""
    why: str = ""
    how: str = ""
    origin: str = ""
    file: str = ""


@dataclass
class Book:
    rules: List[Rule]
    last_id: int
    last_pid: int
    created: str
    # 원본 frontmatter 의 줄(--- 사이). 다시 쓸 때 그대로 둔다(Obsidian 이 더한 updated·aliases·태그 값).
    # None 이면 새 원본이라 기본 frontmatter 를 쓴다. 규칙 비교에는 넣지 않는다.
    front: Optional[List[str]] = field(default=None, compare=False)


def parse(text: str) -> Book:
    lines = text.splitlines()
    book = Book([], 0, 0, "")
    i = 0
    if lines and lines[0].strip() == "---":
        i = 1
        while i < len(lines) and lines[i].strip() != "---":
            m = re.match(r"^created:\s*(.*?)\s*$", lines[i])
            if m:
                book.created = m.group(1)
            i += 1
        if i >= len(lines):
            raise RulesError("줄 1: frontmatter 가 닫히지 않았습니다")
        book.front = lines[1:i]
        i += 1
    section = ""  # "", "global", "project"
    label = ""
    key = ""
    current = None  # type: Optional[Rule]
    for idx in range(i, len(lines)):
        no = idx + 1
        line = lines[idx]
        if not line.strip():
            continue
        if line == TITLE:
            continue
        m = LAST_ID_RE.match(line)
        if m:
            book.last_id = int(m.group(1))
            continue
        m = LAST_PID_RE.match(line)
        if m:
            book.last_pid = int(m.group(1))
            continue
        if line == "## 전역":
            section, label, key, current = "global", "", "", None
            continue
        if line.startswith("## 프로젝트 "):
            section, label, key, current = "project", line[len("## 프로젝트 "):], "", None
            continue
        m = KEY_RE.match(line)
        if m and section == "project":
            key = m.group(1)
            continue
        m = RULE_RE.match(line)
        if m:
            kind = m.group(1)
            if section == "":
                raise RulesError("줄 %d: 규칙이 `## 전역`/`## 프로젝트` 절 밖에 있습니다: %s" % (no, line))
            if (kind == "L") != (section == "global"):
                raise RulesError("줄 %d: %s 번호가 이 절과 맞지 않습니다: %s" % (no, kind, line))
            current = Rule(kind + m.group(2), m.group(3), section,
                           key=key if section == "project" else "",
                           label=label if section == "project" else "")
            book.rules.append(current)
            continue
        m = SUB_RE.match(line)
        if m and current is not None:
            setattr(current, dict(SUB_KEYS)[m.group(1)], m.group(2))
            continue
        raise RulesError("줄 %d: 알 수 없는 줄입니다: %s" % (no, line))
    return book


def render(book: Book) -> str:
    front = book.front if book.front is not None else ["type: system", "tags: []", "created: %s" % book.created]
    out = ["---"] + list(front) + ["---", TITLE,
           "<!-- dream-last-id: %d -->" % book.last_id,
           "<!-- dream-last-pid: %d -->" % book.last_pid, ""]

    def rule_lines(r: Rule) -> List[str]:
        res = ["- [%s] %s" % (r.id, r.text)]
        for name, attr in SUB_KEYS:
            value = getattr(r, attr)
            if value:
                res.append("  - %s: %s" % (name, value))
        return res

    out.append("## 전역")
    for r in book.rules:
        if r.scope == "global":
            out.extend(rule_lines(r))
    groups = []  # type: List[Tuple[str, str]]
    for r in book.rules:
        if r.scope == "project" and (r.key, r.label) not in groups:
            groups.append((r.key, r.label))
    for gkey, glabel in groups:
        out.append("")
        out.append("## 프로젝트 %s" % glabel)
        if gkey:
            out.append("<!-- key: %s -->" % gkey)
        for r in book.rules:
            if r.scope == "project" and (r.key, r.label) == (gkey, glabel):
                out.extend(rule_lines(r))
    return "\n".join(out) + "\n"


def _normalize(text: str) -> str:
    t = re.sub(r"\s+", " ", text).strip()
    while t and t[-1] in ".。":
        t = t[:-1].rstrip()
    return t


def add(book: Book, scope: str, text: str, key: str = "", label: str = "", why: str = "",
        how: str = "", origin: str = "") -> Rule:
    if scope not in ("global", "project"):
        raise RulesError("범위는 global 또는 project 여야 합니다: %s" % scope)
    if not text.strip():
        raise RulesError("규칙 문구가 비어 있습니다")
    for name, value in (("문구", text), ("이유", why), ("적용", how), ("출처", origin),
                        ("label", label), ("key", key)):
        if "\n" in value or "\r" in value:
            raise RulesError("%s 에 줄바꿈을 넣을 수 없습니다" % name)
    if scope == "project" and not key:
        raise RulesError("프로젝트 규칙에는 key 가 필요합니다")
    same = [r for r in book.rules if r.scope == scope and (scope == "global" or r.key == key)]
    if scope == "global" and len(same) >= GLOBAL_LIMIT:
        raise RulesError("전역 규칙이 이미 %d개입니다. 합칠 줄을 정해 주세요" % GLOBAL_LIMIT)
    norm = _normalize(text)
    for r in same:
        if _normalize(r.text) == norm:
            raise RulesError("같은 규칙이 이미 있습니다: [%s] %s" % (r.id, r.text))
    # 손으로 지운·낮춘 last-id 주석이 있어도 번호를 다시 쓰지 않는다
    highest = max([int(r.id[1:]) for r in book.rules if r.scope == scope] or [0])
    if scope == "global":
        book.last_id = max(book.last_id, highest) + 1
        rid = "L%02d" % book.last_id
    else:
        book.last_pid = max(book.last_pid, highest) + 1
        rid = "P%02d" % book.last_pid
    rule = Rule(rid, text, scope, key=key, label=label, why=why, how=how, origin=origin)
    if scope == "global":  # 전역 규칙은 항상 프로젝트 규칙 앞에 둔다(render 와 같은 순서)
        pos = 0
        for n, r in enumerate(book.rules):
            if r.scope == "global":
                pos = n + 1
        book.rules.insert(pos, rule)
    else:  # 같은 프로젝트 묶음의 마지막 규칙 바로 뒤(새 프로젝트면 맨 뒤)
        pos = len(book.rules)
        for n, r in enumerate(book.rules):
            if r.scope == "project" and r.key == key:
                pos = n + 1
        book.rules.insert(pos, rule)
    return rule


def _first_paragraph(body: str, marker: str) -> str:
    pos = body.find(marker)
    if pos < 0:
        return ""
    parts = []  # type: List[str]
    for ln in body[pos + len(marker):].splitlines():
        if not ln.strip():
            if parts:
                break
            continue
        parts.append(ln.strip())
    return " ".join(parts)


def _parse_memory(text: str) -> Tuple[str, str, str]:
    lines = text.splitlines()
    desc = ""
    body_start = 0
    if lines and lines[0].strip() == "---":
        j = 1
        while j < len(lines) and lines[j].strip() != "---":
            m = re.match(r"^description:\s*(.*?)\s*$", lines[j])
            if m and not desc:
                desc = m.group(1)
            j += 1
        body_start = j + 1
    body = "\n".join(lines[body_start:])
    return desc, _first_paragraph(body, "**Why:**"), _first_paragraph(body, "**How to apply:**")


def import_legacy(claude_md: str, memories: List[Tuple[str, str, str]],
                  origins: Dict[str, str], today: str) -> Book:
    s = claude_md.find("<!-- brain:start -->")
    e = claude_md.find("<!-- brain:end -->")
    block = claude_md[s:e] if 0 <= s < e else claude_md
    rules = []  # type: List[Rule]
    last_id = None  # type: Optional[int]
    inside = False
    for ln in block.splitlines():
        if ln == TITLE:
            inside = True
            continue
        if not inside:
            continue
        if ln.startswith("# "):
            break
        m = LAST_ID_RE.match(ln)
        if m:
            last_id = int(m.group(1))
            continue
        m = RULE_RE.match(ln)
        if m and m.group(1) == "L":
            rid = "L" + m.group(2)
            rules.append(Rule(rid, m.group(3), "global", origin=origins.get(rid, "옮김 " + today)))
    if last_id is None:
        last_id = max([int(r.id[1:]) for r in rules] or [0])
    n = 0
    for key, fname, mtext in memories:
        desc, why, how = _parse_memory(mtext)
        n += 1
        rules.append(Rule("P%02d" % n, desc, "project", key=key, label=key, why=why, how=how,
                          origin=origins.get("%s/%s" % (key, fname), "옮김 " + today), file=fname))
    return Book(rules, last_id, n, today + "T00:00")


# ---------------------------------------------------------------------------
# 사본 렌더·확인·동기화
# ---------------------------------------------------------------------------

REGION_START = "<!-- brain:rules:start -->"
REGION_END = "<!-- brain:rules:end -->"
BRAIN_START = "<!-- brain:start -->"
BRAIN_END = "<!-- brain:end -->"
CODEX_MAX_BYTES = 32768
NO_BLOCK = "brain 블록 없음"
GUIDE = '<!-- 이 구역은 볼트 99_System/배운 규칙.md 에서 만든 사본. 고치려면 /inbox($inbox), "기억해", 또는 그 파일 -->'
DESCRIPTION = ('dream 제안을 승인했거나 "기억해"로 직접 준 작업 규칙. 원본은 볼트 99_System/배운 규칙.md, '
               '전역 최대 30줄, 줄마다 [Lnn] ID.')
HEADING_RE = re.compile(r"^" + re.escape(TITLE) + r"[ \t]*\r?$", re.M)
NEXT_HEADING_RE = re.compile(r"^# ", re.M)


def _head(book: Book) -> List[str]:
    lines = [GUIDE, TITLE, DESCRIPTION, "<!-- dream-last-id: %d -->" % book.last_id]
    lines.extend("- [%s] %s" % (r.id, r.text) for r in book.rules if r.scope == "global")
    return lines


def claude_region(book: Book) -> str:
    return "\n".join(_head(book))


def codex_region(book: Book) -> str:
    lines = _head(book)
    project = [r for r in book.rules if r.scope == "project"]
    if project:
        lines.extend(["", "## 프로젝트별 규칙"])
        lines.extend("- [%s] (%s에서만) %s" % (r.id, r.label or r.key, r.text) for r in project)
    return "\n".join(lines)


def _slug(rule: Rule) -> str:
    return rule.file or "dream-%s.md" % rule.id


def memory_text(rule: Rule, existing: Optional[str]) -> str:
    if existing is None:
        name = _slug(rule)
        name = name[:-3] if name.endswith(".md") else name
        out = ["---", "name: %s" % name, "description: %s" % rule.text, "metadata:", "  type: feedback",
               "source: dream", "---", rule.text, ""]
        if rule.why:
            out.extend(["**Why:** %s" % rule.why, ""])
        if rule.how:
            out.extend(["**How to apply:** %s" % rule.how, ""])
        if rule.origin:
            out.append("출처: %s" % rule.origin)
        return "\n".join(out).rstrip("\n") + "\n"
    bom = "\ufeff" if existing.startswith("\ufeff") else ""
    lines = existing[len(bom):].splitlines(True)
    if lines and lines[0].strip() == "---":
        end = len(lines)
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                end = j
                break
        for j in range(1, end):
            m = re.match(r"^description:[ \t]*(.*?)\s*$", lines[j])
            if m:
                if m.group(1) == rule.text:
                    return existing
                eol = lines[j][len(lines[j].rstrip("\r\n")):]
                lines[j] = "description: %s%s" % (rule.text, eol)
                return bom + "".join(lines)
        eol = "\r\n" if lines[0].endswith("\r\n") else "\n"
        lines.insert(1, "description: %s%s" % (rule.text, eol))
        return bom + "".join(lines)
    return existing


def replace_region(doc: str, region: str) -> Tuple[str, str]:
    nl = "\r\n" if "\r\n" in doc else "\n"
    s = doc.find(BRAIN_START)
    e = doc.find(BRAIN_END, s + 1) if s >= 0 else -1
    if s < 0 or e < 0:
        raise NoBlockError("brain 블록(%s … %s)이 없습니다" % (BRAIN_START, BRAIN_END))
    block = REGION_START + nl + region.replace("\n", nl) + nl + REGION_END
    a = doc.find(REGION_START, s, e)
    b = doc.find(REGION_END, s, e)
    if (a < 0) != (b < 0) or (a >= 0 and b < a):
        raise RulesError("규칙 구역 표식(%s, %s)이 하나만 있거나 순서가 뒤바뀌었습니다" % (REGION_START, REGION_END))
    if a >= 0:
        end = b + len(REGION_END)
        if doc[a:end] == block:
            return doc, "same"
        return doc[:a] + block + doc[end:], "replaced"
    m = HEADING_RE.search(doc, s, e)
    if m:
        # 옛 형식: 제목부터 다음 `# ` 제목(없으면 brain 끝) 앞까지가 규칙 절이다(import_legacy·setup 과 같은 규칙).
        # 그 뒤의 내 절(예: `# 내 메모`)은 글자 그대로 둔다
        h = m.start()
        nxt = NEXT_HEADING_RE.search(doc, m.end(), e)
        stop = nxt.start() if nxt else e
        section = doc[h:stop]
        trailing = section[len(section.rstrip()):] or nl
        return doc[:h] + block + trailing + doc[stop:], "wrapped"
    before = doc[:e]
    if not before.endswith("\n"):
        before += nl
    if not (before.endswith(nl + nl) or before.endswith(BRAIN_START + nl)):
        before += nl
    return before + block + nl + doc[e:], "added"


def _read(path: Path) -> Optional[str]:
    try:
        with open(str(path), encoding="utf-8", newline="") as f:
            return f.read()
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as e:
        raise CopyIOError("%s: %s" % (path, getattr(e, "strerror", None) or e))


_BAD_NAME = re.compile(r'[/\\:*?"<>|\x00-\x1f]')  # 경로 구분자 + Windows 파일 이름 금지 문자


def _safe_name(value: str, what: str) -> str:
    if (not value or value in (".", "..") or _BAD_NAME.search(value) or value != value.rstrip(". ")):
        raise RulesError("%s 에 경로 문자를 넣을 수 없습니다: %s" % (what, value))
    return value


def _plan(book: Book, claude_dir: Optional[Path], codex_home: Optional[Path]):
    """쓸 파일 전부를 먼저 계산한다. 오류(32 KiB 초과 등)는 어떤 파일도 쓰기 전에 낸다."""
    targets = {}  # type: Dict[Path, str]
    notes = []  # type: List[str]

    def region_file(path: Path, region: str) -> None:
        text = _read(path)
        if text is None:
            return
        try:
            targets[path] = replace_region(text, region)[0]
        except NoBlockError:
            notes.append("%s: %s" % (path, NO_BLOCK))
        except RulesError as e:  # 표식이 깨진 파일은 오류다: 점검은 2, 동기화는 아무것도 쓰지 않는다
            raise RulesError("%s: %s" % (path, e))

    if claude_dir is not None:
        region_file(claude_dir / "CLAUDE.md", claude_region(book))
        pointers = {}  # type: Dict[Path, str]
        for r in book.rules:
            if r.scope != "project" or not r.key:
                continue
            folder = claude_dir / "projects" / _safe_name(r.key, "key") / "memory"
            path = folder / _safe_name(_slug(r), "file")
            targets[path] = memory_text(r, _read(path))
            index = folder / "MEMORY.md"
            if index not in pointers:
                pointers[index] = _read(index) or ""
            cur = pointers[index]
            if "(%s)" % path.name not in cur:
                nl = "\r\n" if "\r\n" in cur else "\n"
                if cur and not cur.endswith("\n"):
                    cur += nl
                pointers[index] = cur + "- [%s](%s) — dream 규칙%s" % (r.text[:40], path.name, nl)
        targets.update(pointers)
    if codex_home is not None:
        override = codex_home / "AGENTS.override.md"
        try:
            use = override if override.exists() and override.stat().st_size > 0 else codex_home / "AGENTS.md"
        except OSError as e:
            raise CopyIOError("%s: %s" % (override, e.strerror or e))
        region_file(use, codex_region(book))
        if use in targets and len(targets[use].encode("utf-8")) > CODEX_MAX_BYTES:
            raise RulesError("%s 가 %d바이트(32 KiB)를 넘어 Codex 가 일부를 읽지 못합니다. 아무것도 쓰지 않았습니다: "
                             "지침 파일의 다른 내용이나 규칙을 줄이세요" % (use, CODEX_MAX_BYTES))
    return targets, notes


def wanted(book: Book, claude_dir: Optional[Path], codex_home: Optional[Path]) -> Dict[Path, str]:
    return _plan(book, claude_dir, codex_home)[0]


def is_note(line: str) -> bool:
    return line.endswith(": " + NO_BLOCK)


def is_warning(line: str) -> bool:
    return line.startswith("[brain] ")


def is_diff(line: str) -> bool:
    return not (is_note(line) or is_warning(line))


def _warnings(book: Book) -> List[str]:
    out = []  # type: List[str]
    seen = {}  # type: Dict[str, int]
    for r in book.rules:
        seen[r.id] = seen.get(r.id, 0) + 1
    dup = sorted(i for i, n in seen.items() if n > 1)
    if dup:
        out.append("[brain] 규칙 번호 중복: %s" % ", ".join(dup))
    texts = {}  # type: Dict[Tuple[str, str, str], List[str]]
    for r in book.rules:
        texts.setdefault((r.scope, r.key, _normalize(r.text)), []).append(r.id)
    for ids in texts.values():
        if len(ids) > 1:
            out.append("[brain] 같은 규칙 두 줄: %s" % ", ".join(ids))
    return out


def _describe(path: Path, old: Optional[str]) -> str:
    if old is None:
        return "%s: 파일이 없음(새로 만들어야 함)" % path
    if path.name == "MEMORY.md":
        return "%s: 규칙 포인터 줄이 없음" % path
    if path.name in ("CLAUDE.md", "AGENTS.md", "AGENTS.override.md"):
        return "%s: 규칙 구역이 원본과 다름" % path
    return "%s: description 이 원본과 다름" % path


def check(book: Book, claude_dir: Optional[Path], codex_home: Optional[Path]) -> List[str]:
    targets, notes = _plan(book, claude_dir, codex_home)
    out = []  # type: List[str]
    for path, new in targets.items():
        old = _read(path)
        if old != new:
            out.append(_describe(path, old))
    return out + notes + _warnings(book)


def _atomic_write(path: Path, text: str) -> None:
    # 심볼릭 링크(dotfile 관리)면 링크를 살리고 가리키는 실제 파일에 쓴다. 임시 파일도 그 폴더에 만든다.
    real = Path(os.path.realpath(str(path)))
    tmp = real.with_name(".%s.%d.tmp" % (real.name, os.getpid()))
    try:
        real.parent.mkdir(parents=True, exist_ok=True)
        with open(str(tmp), "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.replace(str(tmp), str(real))
    except OSError as e:
        raise CopyIOError("%s: %s" % (path, e.strerror or e))
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def sync(book: Book, claude_dir: Optional[Path], codex_home: Optional[Path], backup_dir: Path,
         stamp: str) -> List[Path]:
    targets, _ = _plan(book, claude_dir, codex_home)  # 쓰기 전에 전부 계산·검사
    changed = []  # type: List[Path]
    for path, new in targets.items():
        old = _read(path)
        if old == new:
            continue
        if old is not None:
            backup_dir.mkdir(parents=True, exist_ok=True)
            dest = backup_dir / ("%s-%s" % (stamp, path.name))
            n = 1
            while dest.exists():  # 다른 프로젝트의 MEMORY.md 처럼 이름이 같은 파일
                n += 1
                dest = backup_dir / ("%s-%d-%s" % (stamp, n, path.name))
            try:
                shutil.copy2(str(path), str(dest))
            except OSError as e:
                raise CopyIOError("%s: 백업 실패: %s" % (path, e.strerror or e))
        _atomic_write(path, new)
        changed.append(path)
    return changed
