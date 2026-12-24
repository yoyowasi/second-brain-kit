"""세컨드 브레인 설치 — 한 곳에서 환경을 찾고, 몇 가지를 묻고, 바뀔 것을 보여 준 뒤 적용한다.
Python 3.9+, 표준 라이브러리만. install.ps1·install.sh 는 이 파일을 부르기만 한다.

  python tools/setup.py install [--yes] [--agents claude,codex] [--model-backend claude|codex] [--model NAME]
                                [--vault DIR] [--python CMD] [--home DIR] [--claude-dir DIR] [--codex-home DIR]
                                [--codex] [--antigravity] [--all]
  python tools/setup.py remove  [--home DIR] [--claude-dir DIR] [--codex-home DIR]
  python tools/setup.py token   요약에만 쓸 1년짜리 토큰(`claude setup-token`)을 받아 한 번 불러 확인하고 ~/.second-brain/claude-token 에 넣음

stdin 이 터미널이 아니거나 --yes 면 묻지 않는다(기본값: 이전 config.json 값 > 찾은 값, 플래그가 우선). 첫 질문에서 입력이
바로 끝나도(EOF — Windows 는 NUL 도 터미널로 본다) 묻지 않는 쪽으로 간다.
여러 번 실행해도 결과가 같다. 파일은 고치기 전에 `.bak-<날짜시각>` 으로 남긴다.
"""
import argparse
import contextlib
import dataclasses
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import time
from typing import Callable, Dict, List, Mapping, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_setup as cs  # noqa: E402
import codex_setup as cx  # noqa: E402

KIT = cs.KIT
SB = KIT / "skills" / "second-brain" / "scripts" / "sb.py"
REGION_START, REGION_END = "<!-- brain:rules:start -->", "<!-- brain:rules:end -->"
RULES_HEADING = "# 배운 규칙 (dream)"
RULE_LINE = re.compile(r"^- \[L\d+\] ")
SOURCE_DREAM = re.compile(r"(?m)^source:[ \t]*dream[ \t]*\r?$")
FEEDBACK = re.compile(r"(?m)^[ \t]*type:[ \t]*feedback[ \t]*\r?$")
DEFAULT_CLAUDE_MODEL = "haiku"
TOKEN_NAME = "claude-token"  # ~/.second-brain 아래. hooks/brain_common.py 의 TOKEN_FILE 과 같은 이름
FAIL = "실패: "  # apply 가 돌려주는 안내 줄 중 이 접두어로 시작하면 설치를 실패로 본다(main 이 종료 코드 3)
AGENT_NAMES = ("claude", "codex")
JOURNAL_DEFAULT = ["claude", "codex"]  # hooks/brain_common.journal_source_on 의 기본값(에이전트와 상관없음)
NONE_WORDS = ("없음", "(없음)", "none")  # 대화 출처 질문에서 '하나도 넣지 않음'
# 옛 스타터로 만든 볼트 AGENTS.md 의 고칠 문구(설치는 고치지 않고 줄만 보여 준다). tests/test_sb.py 가 새 스타터에 없는지 본다
OLD_VAULT_WORDING = ("Claude Code `/inbox`", "`/inbox`에서만", "메모리·지침 파일에 둔다", "규칙 반영(에이전트 지침 파일")


@dataclass
class Detected:
    os_name: str
    python: str
    claude: bool
    codex: bool
    codex_exe: Optional[str]
    codex_version: Optional[Tuple[int, int, int]]
    antigravity: bool
    vault: Optional[Path]
    legacy_rules: bool
    rules_file: Optional[Path]
    codex_models: List[str]
    # 아래는 경로 정보(apply 가 쓴다). 기본값을 두지 않아 손으로 만든 Detected 가 진짜 홈에 쓰지 못한다.
    home: Path
    claude_dir: Path
    codex_home: Path
    sb_home: Path
    codex_exe_bundled: bool = False  # PATH 가 아니라 앱 설치 폴더에서 찾았다
    claude_exe: Optional[str] = None  # 요약에 쓰는 claude CLI(hook 과 같은 곳에서 찾은 것)


@dataclass
class Answers:
    agents: List[str]
    vault: Optional[Path]
    model_backend: str
    model: str
    dream_sources: List[str]
    create_vault: bool = False  # vault 폴더를 스타터 볼트로 새로 만든다
    antigravity: bool = False
    # None 이면 이전 config.json 과 고른 에이전트로 정한다(_sources 규칙). dream_sources 를 따라가지 않는다
    journal_sources: Optional[List[str]] = None


# ---------------------------------------------------------------- 찾기

def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _sb_home(home: Path, env: Mapping[str, str]) -> Path:
    return Path(env.get("SECOND_BRAIN_HOME") or home / ".second-brain").expanduser()


def _hook_path(home: Path) -> str:
    """hook(brain_common)이 실행 파일을 찾는 PATH: ~/.local/bin·/opt/homebrew/bin·/usr/local/bin·/usr/bin·/bin 을 앞에 둔다
    (hook 과 떼어 낸 프로세스는 셸 설정을 읽지 않아 brain_common 이 이렇게 붙인다)."""
    extra = [str(home / ".local" / "bin")] + ([] if os.name == "nt" else ["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"])
    return os.pathsep.join(extra + [os.environ.get("PATH", "")])


def _which(name: str, home: Path) -> Optional[str]:
    """hook(brain_common._which)과 같은 곳에서 찾은 실행 파일. Windows 의 shutil.which 는 현재 폴더와 상대 PATH 항목도 봐서,
    설치 명령을 친 폴더(남의 저장소일 수 있다)에 든 codex.cmd 가 실행될 수 있다."""
    def full(path):
        return os.path.isabs(path) and bool(os.path.splitdrive(path)[0])
    found = shutil.which(name, path=_hook_path(home))
    if os.name != "nt" or not found or full(found):
        return found
    for folder in _hook_path(home).split(os.pathsep):
        for ext in os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD").split(os.pathsep):
            path = os.path.join(folder.strip('"'), name + ext)
            if full(path) and os.path.isfile(path):
                return path
    return None


def _find_codex(config: dict, env: Mapping[str, str], home: Optional[Path] = None) -> Tuple[Optional[str], bool]:
    """hook(brain_common.codex_exe)과 같은 순서: config codex_exe > PATH(hook 이 앞에 붙이는 폴더 포함) > Windows 앱 설치
    폴더의 최신. (경로, 앱 폴더에서 찾았나)"""
    configured = config.get("codex_exe")
    if configured and Path(str(configured)).expanduser().is_file():
        return str(Path(str(configured)).expanduser()), False
    found = _which("codex", home or Path.home())
    if found:
        return found, False
    local = env.get("LOCALAPPDATA")
    if os.name == "nt" and local:
        builds = sorted((Path(local) / "OpenAI" / "Codex" / "bin").glob("*/codex.exe"),
                        key=lambda p: p.stat().st_mtime, reverse=True)
        if builds:
            return str(builds[0]), True
    return None, False


def _find_claude(home: Path) -> Optional[str]:
    """hook(brain_common._ask_claude)과 같은 곳에서 claude CLI 를 찾는다(_hook_path)."""
    return _which("claude", home)


def _codex_models(codex_home: Path) -> List[str]:
    data = None
    try:
        data = json.loads((codex_home / "models_cache.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return []
    items = data.get("models") if isinstance(data, dict) else data
    names = []
    for item in items if isinstance(items, list) else []:
        if isinstance(item, str):
            names.append(item)
        elif isinstance(item, dict):
            name = item.get("slug") or item.get("id") or item.get("name")
            if isinstance(name, str) and name:
                names.append(name)
    return names


def _brain_block(text: str) -> str:
    s, e = text.find(cs.BLOCK_START), text.find(cs.BLOCK_END)
    return text[s:e] if 0 <= s < e else ""


def _legacy_rules(claude_dir: Path) -> bool:
    md = claude_dir / "CLAUDE.md"
    try:
        text = md.read_text(encoding="utf-8-sig", errors="replace") if md.is_file() else ""
    except OSError:
        text = ""
    if any(RULE_LINE.match(ln) for ln in _brain_block(text).splitlines()):
        return True
    for f in sorted((claude_dir / "projects").glob("*/memory/*.md")) if (claude_dir / "projects").is_dir() else []:
        try:
            if SOURCE_DREAM.search(f.read_text(encoding="utf-8-sig", errors="replace")[:1500]):
                return True
        except OSError:
            continue
    return False


def detect(home: Path, claude_dir: Path, codex_home: Path, env: Mapping[str, str]) -> Detected:
    sb_home = _sb_home(home, env)
    config = _read_json(sb_home / "config.json")
    exe, bundled = _find_codex(config, env, home)
    vault = None
    if isinstance(config.get("vault"), str) and config["vault"]:
        candidate = _vault_path(config["vault"])  # 옛 설치가 남긴 상대 경로도 절대 경로로 읽는다
        if candidate and candidate.is_dir():
            vault = candidate
    rules_file = vault / "99_System" / "배운 규칙.md" if vault else None
    claude_exe = _find_claude(home)
    return Detected(
        os_name=os.name, python=sys.executable,
        claude=bool(claude_exe) or claude_dir.exists(),
        codex=bool(exe) or codex_home.exists(), codex_exe=exe,
        codex_version=cx.codex_version(exe) if exe else None,
        antigravity=(home / ".gemini").exists(), vault=vault, legacy_rules=_legacy_rules(claude_dir),
        rules_file=rules_file if rules_file and rules_file.is_file() else None,
        codex_models=_codex_models(codex_home), home=home, claude_dir=claude_dir, codex_home=codex_home,
        sb_home=sb_home, codex_exe_bundled=bundled, claude_exe=claude_exe)


# ---------------------------------------------------------------- 묻기

def _yes(answer: str, default: bool = True) -> bool:
    answer = answer.strip().lower()
    return default if not answer else answer in ("y", "yes", "예", "네", "ㅇ")


def _agent_default(d: Detected) -> List[str]:
    return [n for n, on in (("claude", d.claude), ("codex", d.codex)) if on] or ["claude"]


def ask(d: Detected, reader: Callable[[str], str] = input, defaults: Optional[dict] = None) -> Answers:
    # defaults 없이 부르면 main() 과 같은 규칙으로 이전 config.json 과 찾은 값에서 만든다(플래그 없음)
    defaults = defaults or _defaults(d, _parse(["install"]), _read_json(d.sb_home / "config.json"))
    previous = defaults.get("previous") or {}
    # 1. 에이전트
    pre = defaults.get("agents") or _agent_default(d)
    agents = _ask_list(reader, "쓰는 에이전트(claude, codex 를 공백이나 쉼표로)", pre)
    # 2. 볼트
    vault, create = _ask_vault(d, reader, defaults.get("vault"))
    # 3. 요약 도구·모델: --yes 와 같은 규칙(_resolve_backend·_resolve_model)을 고른 에이전트로 다시 계산한다.
    #    플래그(--model-backend·--model)로 준 것은 그대로 쓰고 묻지 않는다
    backend = defaults.get("backend_flag")
    if backend:
        print(f"요약 도구: {backend} (--model-backend 로 정함)")
    else:
        backend = _resolve_backend(agents, previous, None)
        if "claude" in agents and "codex" in agents:
            raw = reader(f"일지·dream 요약에 쓸 도구(claude 또는 codex) [{backend}]: ").strip().lower()
            backend = raw if raw in AGENT_NAMES else backend
    model = _ask_model(d, reader, backend, _resolve_model(backend, previous, None), defaults.get("model_flag"))
    # 4. dream·일지에 넣을 대화(고른 에이전트 안에서만). 기본값은 고른 에이전트가 정해진 뒤에 --yes 와 같은 규칙으로 계산한다
    dream, journal = _ask_sources(reader, agents, _sources(previous, "dream_sources", agents),
                                  _sources(previous, "journal_sources", agents))
    answers = Answers(agents, vault, backend, model, dream, create, journal_sources=journal)
    if d.antigravity and _yes(reader("Antigravity 에도 second-brain 스킬을 복사할까요? [Y/n]: ")):
        answers.antigravity = True
    return answers


def _sources(previous: dict, key: str, agents: List[str]) -> List[str]:
    """이번 설치에서 dream_sources·journal_sources 가 뜻할 값(--yes 와 대화형 기본값이 같은 규칙을 쓴다).
    키가 없었으면(목록이 아니면) 고른 에이전트 전부. 있었으면 고른 에이전트 안으로 줄이고 이번에 새로 더한 에이전트만 덧붙인다
    (빈 목록도 그대로). '새로 더한' 은 그 키가 전에 실제로 덮던 에이전트 기준이다: agents 키가 있으면 그 목록, 없으면(Codex 지원
    전 config) dream 은 claude 만, 일지는 hook 기본값대로 claude·codex(그래서 옛 일지 끄기 ["claude"] 는 Codex 를 더해도 남는다)."""
    cur = previous.get(key)
    if not isinstance(cur, list):
        return list(agents)
    before = previous.get("agents")
    if not isinstance(before, list):
        before = ["claude"] if key == "dream_sources" else JOURNAL_DEFAULT
    kept = []  # type: List[str]
    for x in cur:
        if x in agents and x not in kept:
            kept.append(x)
    return kept + [x for x in agents if x not in before and x not in kept]


def _ask_sources(reader, agents: List[str], dream: List[str], journal: List[str]) -> Tuple[List[str], List[str]]:
    """dream·일지에 넣을 대화(고른 에이전트 안에서만). 두 기본값이 같으면 한 번, 다르면(예: 일지에서 Codex 를 뺀 config)
    따로 묻는다."""
    how = f"({', '.join(agents)} 중에서 공백이나 쉼표로, 하나도 넣지 않으려면 없음)"
    if set(dream) == set(journal):
        answer = _ask_list(reader, "dream·일지에 넣을 대화" + how, dream, allow_empty=True, allowed=agents)
        return (list(dream), list(journal)) if set(answer) == set(dream) else (answer, list(answer))
    print("dream 과 일지에 넣는 대화가 지금 서로 달라 따로 묻습니다.")
    return (_ask_list(reader, "dream 에 넣을 대화" + how, dream, allow_empty=True, allowed=agents),
            _ask_list(reader, "일지에 넣을 대화" + how, journal, allow_empty=True, allowed=agents))


def _ask_list(reader, label: str, default: List[str], allow_empty: bool = False,
              allowed: Tuple[str, ...] = AGENT_NAMES) -> List[str]:
    """allowed(기본 claude·codex) 안의 이름 목록을 묻는다. 모르는 이름, allowed 밖의 에이전트(이번에 고르지 않은 것), 이름 없는
    입력(쉼표만)이면 다시 묻고(최대 3번) 그래도 안 되면 기본값. allow_empty 면 없음·(없음)·none 으로 빈 목록을 고른다.
    같은 이름은 한 번만 두고, 기본값과 같은 집합이면 순서와 상관없이 기본값 그대로."""
    shown = ",".join(default) if default else "(없음)"
    hint = " 하나도 넣지 않으려면 없음." if allow_empty else ""
    names_text = ", ".join(allowed)
    for _ in range(3):
        raw = reader(f"{label} [{shown}]: ").strip()
        if not raw:
            return list(default)
        if allow_empty and raw.lower() in NONE_WORDS:
            return []
        names = _split(raw)
        unknown = [x for x in names if x not in AGENT_NAMES]
        outside = [x for x in names if x in AGENT_NAMES and x not in allowed]
        if not names:
            print(f"이름이 없습니다: {raw}. {names_text} 중에서 공백이나 쉼표로 적어 주세요.{hint}")
            continue
        if unknown:
            print(f"알 수 없는 이름: {', '.join(unknown)}. {names_text} 중에서 공백이나 쉼표로 적어 주세요.{hint}")
            continue
        if outside:
            print(f"고르지 않은 에이전트: {', '.join(outside)}. 이번에 고른 에이전트({names_text}) 안에서만 넣을 수 있습니다.{hint}")
            continue
        return list(default) if set(names) == set(default) else names
    print(f"3번 다 맞지 않아 기본값 [{shown}] 을 씁니다.")
    return list(default)


def _resolve_backend(agents: List[str], previous: dict, flag: Optional[str]) -> str:
    """요약 도구(--yes 와 대화형 기본값이 같은 규칙): 플래그 > 이전 model_backend(그 에이전트를 골랐을 때) > claude(골랐으면)
    > codex. 플래그는 고른 에이전트 밖이어도 그대로 쓴다(그 도구가 없으면 apply 가 실패로 알린다)."""
    if flag:
        return flag
    prev = previous.get("model_backend")
    if prev in AGENT_NAMES and prev in agents:
        return prev
    return "claude" if "claude" in agents else "codex"


def _resolve_model(backend: str, previous: dict, flag: Optional[str]) -> Optional[str]:
    """요약 모델: 플래그 > 이전 모델(요약 도구가 그대로일 때만) > claude 는 haiku, codex 는 없음(대화형은 묻고, --yes 는 exit 2)."""
    if flag:
        return flag
    model = previous.get("model")
    if previous.get("model_backend") == backend and isinstance(model, str) and model:
        return model
    return DEFAULT_CLAUDE_MODEL if backend == "claude" else None


def _vault_state(path: Path) -> str:
    """'ok' 노트가 있는 폴더, 'empty' 없거나 비어 있음(스타터 볼트를 만들 수 있다)."""
    try:
        return "ok" if path.is_dir() and any(path.rglob("*.md")) else "empty"
    except OSError:
        return "empty"


def _clean_vault(raw: Optional[str]) -> str:
    """볼트 경로 입력을 다듬는다. 감싼 따옴표 한 쌍("…"·'…' — 탐색기 '경로로 복사'·창에 끌어다 놓기)이나 셸이 남긴 앞뒤 " 하나
    (Windows 경로에는 " 를 못 쓴다)를 뗀다. Windows 에서 드라이브 이름만 남으면 X:\\ 로 둔다(X: 는 그 드라이브의 현재 폴더라는 뜻)."""
    value = (raw or "").strip()
    if len(value) >= 2 and value[0] == value[-1] == "'":
        value = value[1:-1]
    else:
        value = value[1:] if value.startswith('"') else value
        value = value[:-1] if value.endswith('"') else value
    value = value.strip()
    if os.name == "nt" and re.fullmatch(r"[A-Za-z]:\\*", value):
        value = value[:2] + "\\"
    return value


def _vault_path(raw: Optional[str]) -> Optional[Path]:
    """볼트 입력 -> 절대 경로(따옴표 떼기·~ 펼치기 뒤 지금 폴더 기준, sb.py display_path 처럼). 비면 None.
    hook 은 세션마다 다른 작업 폴더에서 돌아서 config.json 에 상대 경로를 적으면 볼트를 찾지 못한다."""
    value = _clean_vault(raw)
    return Path(os.path.abspath(Path(value).expanduser())) if value else None


def _ask_vault(d: Detected, reader, preset) -> Tuple[Optional[Path], bool]:
    current = preset or d.vault
    if current:
        raw = reader(f"볼트 폴더 [{current}] (바꾸려면 경로, 그대로면 엔터): ")
    else:
        raw = reader("볼트(Obsidian 폴더) 경로를 입력하세요(비우면 건너뜀): ")
    path = _vault_path(raw) or _vault_path(str(current) if current else None)
    if path is None:
        return None, False
    if _vault_state(path) == "ok":
        return path, False
    if _yes(reader(f"{path} 에 볼트(노트)가 없습니다. 스타터 볼트를 만들까요? [Y/n]: ")):
        return path, True
    print("볼트를 건너뜁니다(규칙 옮기기·맞추기 없음).")
    return None, False


def _ask_model(d: Detected, reader, backend: str, preset: Optional[str], fixed: Optional[str] = None) -> str:
    """요약 모델. fixed(--model)가 있으면 묻지 않는다. preset 은 _resolve_model 의 기본값(codex 는 없을 수 있다)."""
    if backend == "claude":
        print("요약은 claude CLI 로 돌립니다(대화 일부가 Anthropic 으로 갑니다).")
        if fixed:
            print(f"claude 요약 모델: {fixed} (--model 로 정함)")
            return fixed
        default = preset or DEFAULT_CLAUDE_MODEL
        return reader(f"claude 요약 모델 [{default}]: ").strip() or default
    print("요약은 codex exec 로 돌립니다(대화 일부가 OpenAI 로 갑니다).")
    if fixed:
        print(f"codex 요약 모델: {fixed} (--model 로 정함)")
        return fixed
    models = d.codex_models
    for i, name in enumerate(models, 1):
        print(f"  {i}. {name}")
    default = preset or (models[0] if models else "")
    for _ in range(3):
        label = f"codex 요약 모델 번호 또는 이름 [{default}]: " if default else "codex 요약 모델 이름: "
        raw = reader(label).strip()
        if raw.isdigit() and 1 <= int(raw) <= len(models):
            return models[int(raw) - 1]
        if raw:
            return raw
        if default:
            return default
    return ""


# ---------------------------------------------------------------- 보여 주기

def _names(items: List[str]) -> str:
    return ",".join(items) if items else "(없음)"


def _journal(sb_home: Path, a: Answers) -> List[str]:
    """일지에 넣을 대화. Answers 가 정하지 않았으면(None) 이전 config.json 과 고른 에이전트로(_sources 규칙, dream 과 따로)."""
    if a.journal_sources is not None:
        return list(a.journal_sources)
    return _sources(_read_json(sb_home / "config.json"), "journal_sources", a.agents)


def plan(d: Detected, a: Answers) -> List[str]:
    home, claude, codex = d.home, d.claude_dir or d.home / ".claude", d.codex_home or d.home / ".codex"
    sb_home = d.sb_home or d.home / ".second-brain"
    lines = [f"설정 {sb_home / 'config.json'} — agents={','.join(a.agents)}, 요약 {a.model_backend}/{a.model or '(미정)'}, "
             f"dream 대화 {_names(a.dream_sources)}, 일지 대화 {_names(_journal(sb_home, a))}"
             + (f", vault={a.vault}" if a.vault else "")]
    if a.create_vault and a.vault:
        lines.append(f"스타터 볼트 새로 만듦: {a.vault}")
    lines.append(f"hook 복사: {sb_home / 'hooks'} (brain_common.py, brain-*.py)")
    if "claude" in a.agents:
        lines += [f"Claude Code 스킬: {claude / 'skills'} (second-brain, inbox, init-project)",
                  f"Claude Code hook 등록: {claude / 'settings.json'} (고치기 전에 백업)",
                  f"전역 지침 brain 구역: {claude / 'CLAUDE.md'}"]
    if "codex" in a.agents:
        lines += [f"Codex 스킬: {home / '.agents' / 'skills'} (second-brain, inbox, init-project)",
                  f"Codex hook 등록: {codex / 'hooks.json'}",
                  f"Codex 전역 지침 brain 구역: {codex / 'AGENTS.md'}"]
    if a.antigravity:
        lines.append(f"Antigravity 스킬: {home / '.gemini' / 'config' / 'skills' / cs.SKILL}")
    stale = _stale_copies(d, a, claude)
    if stale:
        lines.append("이미 있는 second-brain 스킬 사본도 새로 복사(고르지 않은 에이전트 자리 — hook 이 어느 사본의 sb.py 를 "
                     f"쓰든 같은 버전이 되게): {', '.join(str(p) for p in stale)}")
    if a.vault:
        src = a.vault / "99_System" / "배운 규칙.md"
        if d.legacy_rules and not src.is_file():
            lines.append(f"옛 규칙을 볼트 원본으로 옮김: {src}")
        local = _local_only_rules(claude, src) if src.is_file() and "claude" in a.agents else []
        if local:
            lines.append(_local_note(sb_home, local))
        lines.append("규칙 사본을 원본대로 맞추고(백업 남김) 확인")
    else:
        lines.append("볼트 없음 — 규칙 옮기기·맞추기는 건너뜀")
    return lines


# ---------------------------------------------------------------- 적용

def _sb_env(d: Detected, a: Answers, vault: Optional[Path]) -> Dict[str, str]:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    env["SECOND_BRAIN_HOME"] = str(d.sb_home)
    env["CLAUDE_CONFIG_DIR"] = str(d.claude_dir)
    env["CODEX_HOME"] = str(d.codex_home)
    env.pop("SECOND_BRAIN", None)
    if vault:
        env["SECOND_BRAIN"] = str(vault)
    return env


def _run_sb(args: List[str], env: Dict[str, str]) -> subprocess.CompletedProcess:
    try:
        return subprocess.run([sys.executable, str(SB), *args], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", env=env, timeout=120)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, "", "sb.py 가 120초 안에 끝나지 않음")
    except OSError as e:
        return subprocess.CompletedProcess(args, 127, "", f"sb.py 를 실행하지 못함: {e}")


def _merge_config(d: Detected, a: Answers) -> None:
    path = d.sb_home / "config.json"
    raw = path.read_bytes() if path.exists() else None
    data = {}
    if raw is not None:
        try:
            data = json.loads(raw.decode("utf-8-sig"))
        except (UnicodeDecodeError, ValueError) as e:
            sys.exit(f"config.json 을 읽지 못해 고치지 않았습니다({e}): {path}\nJSON 형식을 고친 뒤 다시 실행하세요.")
        if not isinstance(data, dict):
            sys.exit(f"config.json 모양이 예상과 달라 고치지 않았습니다(객체가 아님): {path}")
    previous = dict(data)
    journal = list(a.journal_sources) if a.journal_sources is not None else _sources(previous, "journal_sources", a.agents)
    if a.vault:
        data["vault"] = str(a.vault)
    data.update({"agents": list(a.agents), "model_backend": a.model_backend, "model": a.model})
    # 키마다 hook 기본값과 다르거나(dream 은 agents, 일지는 에이전트와 상관없이 claude·codex) 키가 이미 있었을 때만 쓴다.
    # 집합으로 비교한다. 그래서 codex 만이면 일지 ["codex"] 를 적어 Claude 기록이 codex(OpenAI)로 요약되지 않는다
    for key, value, default in (("dream_sources", list(a.dream_sources), a.agents),
                                ("journal_sources", journal, JOURNAL_DEFAULT)):
        if isinstance(previous.get(key), list) or set(value) != set(default):
            data[key] = value
    if d.codex_exe and d.codex_exe_bundled:
        data["codex_exe"] = d.codex_exe
    cs.save(path, raw, cs.dump(data), "config.json")


def _short(path: Path, no: int, text: str) -> str:
    text = text.strip()
    return f"{path}:{no}  {text[:117] + '...' if len(text) > 120 else text}"


def _lines_with(path: Path, needles, skip=()) -> List[str]:
    """needles 중 하나가 든 줄(skip 중 하나가 든 줄은 뺀다)."""
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []
    return [_short(path, i, ln) for i, ln in enumerate(text.splitlines(), 1)
            if any(n in ln for n in needles) and not any(s in ln for s in skip)]


def _rules_region_span(lines: List[str]) -> Tuple[int, int]:
    """구역(시작 줄 인덱스, 끝 줄 인덱스 포함). 표식이 없으면 '# 배운 규칙 (dream)' 부터 다음 '# ' 또는 brain 끝까지."""
    start = next((i for i, ln in enumerate(lines) if ln.strip() == REGION_START), None)
    if start is not None:
        end = next((i for i in range(start, len(lines)) if lines[i].strip() == REGION_END), len(lines) - 1)
        return start, end
    start = next((i for i, ln in enumerate(lines) if ln.strip() == RULES_HEADING), None)
    if start is None:
        return -1, -2
    end = next((i - 1 for i in range(start + 1, len(lines))
                if lines[i].startswith("# ") or lines[i].strip() == cs.BLOCK_END), len(lines) - 1)
    return start, end


def _claude_md_lines(claude: Path) -> List[str]:
    try:
        return (claude / "CLAUDE.md").read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return []


def _local_only_rules(claude: Path, src: Path) -> List[str]:
    """옛 형식(규칙 구역 표식 없음) CLAUDE.md 에만 있고 원본에 없는 [Lnn] 줄. 표식이 있는 새 형식 구역은 원본에서 만든 사본이라
    원본에 없는 줄은 다른 PC 에서 뺀 규칙(또는 손으로 고친 사본)이다. 보여 주면 `sb rules add` 로 되살리게 되니 보지 않는다."""
    try:
        source = {ln.strip() for ln in src.read_text(encoding="utf-8-sig").splitlines()}
    except OSError:
        return []
    block = _brain_block("\n".join(_claude_md_lines(claude)))
    if REGION_START in block:
        return []
    # 규칙 절('# 배운 규칙 (dream)' 부터 다음 '# ' 앞까지)만 본다. 그 뒤 내 절은 설치가 글자 그대로 남기므로, 거기 있는
    # [Lnn] 모양 줄을 '빠진 규칙'으로 보여 주면 `sb rules add` 로 같은 줄을 한 번 더 넣게 된다
    lines = block.splitlines()
    start, end = _rules_region_span(lines)
    if start < 0:
        return []
    return [ln.strip() for ln in lines[start:end + 1] if RULE_LINE.match(ln) and ln.strip() not in source]


def _local_note(sb_home: Path, local: List[str]) -> str:
    return ("이 PC 에만 있던 규칙 — 원본에 없어 사본에서 빠짐(백업 있음: "
            f"{sb_home / 'state' / 'rules-backup'}): " + " / ".join(local))


def _had_codex_hooks(codex_home: Path) -> bool:
    groups = _read_json(codex_home / "hooks.json").get("hooks", {})
    groups = groups.get("SessionStart") if isinstance(groups, dict) else None
    return isinstance(groups, list) and bool(cx._our_commands(groups))


def _kit_template_lines() -> set:
    try:
        return {ln.strip() for ln in (KIT / "tools" / "brain-claude-md.md").read_text(encoding="utf-8").splitlines()}
    except OSError:
        return set()


def _unmigrated_feedback(claude: Path) -> List[Path]:
    found = []
    base = claude / "projects"
    for f in sorted(base.glob("*/memory/*.md")) if base.is_dir() else []:
        if f.name == "MEMORY.md":
            continue
        try:
            head = f.read_text(encoding="utf-8-sig", errors="replace")[:1500]
        except OSError:
            continue
        if FEEDBACK.search(head) and not SOURCE_DREAM.search(head):
            found.append(f)
    return found


def _ps_command(python: str) -> str:
    """PowerShell 에서 부를 Python 명령. 따옴표로 감싼 실행 파일 경로는 호출 연산자 & 가 있어야 명령으로 돈다."""
    py = cs.py_command(python)
    return f"& {py}" if py.startswith('"') else py


def _manual_command(python: str, hook_dir: Path, windows: Optional[bool] = None) -> List[str]:
    """세션 시작 hook 이 하는 일을 손으로 한 번(README 자동 기록의 '손으로 한 번 돌리기'와 같은 꼴). brain-dream.py 는 먼저
    입력을 끝까지 읽으므로 입력을 비워 넘긴다. PowerShell 은 DREAM_SYNC 를 그 창에 남기지 않게 끝에 지운다."""
    script = hook_dir / "brain-dream.py"
    windows = os.name == "nt" if windows is None else windows
    if windows:
        return [f'손으로 한 번 돌리기(PowerShell): $env:DREAM_SYNC=1; $null | {_ps_command(python)} "{script}"; '
                "Remove-Item Env:DREAM_SYNC"]
    return [f'손으로 한 번 돌리기(macOS·Linux): DREAM_SYNC=1 {cs.py_command(python)} "{script.as_posix()}" < /dev/null']


def apply(d: Detected, a: Answers, python: str) -> List[str]:
    home = d.home
    claude = d.claude_dir or home / ".claude"
    codex_home = d.codex_home or home / ".codex"
    d = dataclasses.replace(d, claude_dir=claude, codex_home=codex_home,
                            sb_home=d.sb_home or home / ".second-brain")
    hook_dir = d.sb_home / "hooks"
    notes = []  # type: List[str]
    vault = _vault_path(str(a.vault)) if a.vault else None  # config.json 에는 절대 경로만(hook 은 다른 작업 폴더에서 돈다)
    if a.create_vault and vault:
        r = _run_sb(["init", str(vault)], _sb_env(d, a, None))
        print((r.stdout or "").strip())
        if r.returncode != 0:
            notes.append(f"{FAIL}스타터 볼트를 만들지 못해 규칙 단계는 건너뜀({vault}): {(r.stdout + r.stderr).strip()[:200]}")
            vault = None
    a = dataclasses.replace(a, vault=vault)
    src = vault / "99_System" / "배운 규칙.md" if vault else None
    source_existed = bool(src and src.is_file())

    _merge_config(d, a)
    cs.copy_hooks(hook_dir)
    if "claude" in a.agents:
        cs.copy_skill(claude / "skills" / cs.SKILL)
        cs.copy_claude_skills(claude)
        cs.configure_settings(claude, python)
        cs.configure_claude_md(claude)
    if "codex" in a.agents:
        cx.copy_codex_skills(home)
        had_hooks = _had_codex_hooks(codex_home)
        changed = cx.configure_hooks(codex_home, cx.hook_python(python), hook_dir)
        cx.configure_agents_md(codex_home)
        notes.append("Codex hook 신뢰: 신뢰를 묻는 창이 저절로 뜨기를 기다리지 말고, Codex 데스크톱 앱에서 이 키트의 세션 시작 "
                     "hook 두 개(brain-lint-reminder.py·brain-dream.py)를 한 번 신뢰한다. 신뢰하기 전에는 Codex 세션에서 "
                     "일지·dream·[brain] 알림이 돌지 않는다(README 설치의 IMPORTANT)")
        if changed and had_hooks:  # 새로 등록한 것이 아니라 이전 brain 명령이 바뀐 경우만
            notes.append("Codex hook 명령이 바뀌었다: 전에 한 신뢰는 바뀐 명령에 맞지 않으니 Codex 데스크톱 앱에서 hook 을 다시 신뢰한다")
        notes += _codex_hooks_off(codex_home)
        if not d.codex_exe and a.model_backend != "codex":  # 요약 도구가 codex 면 아래에서 실패로 알린다
            notes.append("Codex 실행 파일을 PATH·앱 설치 폴더에서 찾지 못함(codex 를 설치하거나 config.json 의 codex_exe 를 지정)")
    if a.antigravity:
        cs.copy_skill(home / ".gemini" / "config" / "skills" / cs.SKILL)
    # hook 은 Claude 스킬 폴더의 sb.py 를 먼저 쓴다(brain_common.SB_CANDIDATES). 고르지 않은 에이전트 자리에 남은 옛 사본도
    # 새로 복사해 어느 사본이 쓰여도 같은 버전이 되게 한다(inbox·init-project 는 고른 에이전트에만)
    for copy in _stale_copies(d, a, claude):
        cs.copy_skill(copy)
    notes += _left_hooks(a, claude, codex_home)
    # 요약 도구는 고른 에이전트와 상관없이 hook 이 부른다(brain_common.ask_model). 실행 파일이 없으면 일지·dream 요약이 멈춘다
    if a.model_backend == "codex" and not d.codex_exe:
        notes.append(f"{FAIL}요약 도구가 codex 인데 Codex 실행 파일을 PATH·앱 설치 폴더에서 찾지 못함(codex 를 설치하거나 "
                     "config.json 의 codex_exe 를 지정) — 요약을 codex 로 돌릴 수 없다")
    if a.model_backend == "claude" and not d.claude_exe:
        notes.append(f"{FAIL}요약 도구가 claude 인데 claude CLI 를 PATH·~/.local/bin 에서 찾지 못함(Claude Code CLI 를 설치하거나 "
                     "PATH 에 넣는다) — 요약을 claude 로 돌릴 수 없다")

    if not cs.same_dir(d.sb_home, home / ".second-brain") and "claude" in a.agents:
        notes.append(f'주의: settings.json 의 hook 명령은 "$HOME/.second-brain/hooks/..." 를 가리키는데 hook 파일은 {hook_dir} 에 '
                     "복사했다(SECOND_BRAIN_HOME). 이 위치가 실제 홈의 ~/.second-brain 이 아니면 settings.json 의 경로를 직접 고친다")
    notes += _rules_step(d, a, src, source_existed, claude, python)
    notes += _manual_command(python, hook_dir)
    notes.append(_hook_check(a, vault, hook_dir))
    notes.append(_login_note(d, a, hook_dir))
    notes += _edit_yourself(d, a, claude, vault)
    if d.codex_exe and d.codex_version and d.codex_version < cx.MIN_CODEX:
        have, need = ".".join(map(str, d.codex_version)), ".".join(map(str, cx.MIN_CODEX))
        notes.append(f"경고: Codex 버전 {have} 은 최소 {need} 보다 낮아 hook 이 동작하지 않을 수 있다. Codex 를 업데이트한다")
    old = cs.old_hook_files(claude)
    if old:
        notes.append(f"옛 hook {claude / 'hooks'} 의 brain*.py 는 더 쓰지 않음, 지워도 된다(자동으로 지우지 않음)")
    return notes


def _skill_copies(d: Detected, a: Answers, claude: Path) -> List[Tuple[Path, bool]]:
    """키트가 아는 second-brain 스킬 사본 자리와, 이번에 그 에이전트를 골랐는지."""
    return [(claude / "skills" / cs.SKILL, "claude" in a.agents),
            (d.home / ".agents" / "skills" / cs.SKILL, "codex" in a.agents),
            (d.home / ".gemini" / "config" / "skills" / cs.SKILL, a.antigravity)]


def _stale_copies(d: Detected, a: Answers, claude: Path) -> List[Path]:
    """고르지 않은 에이전트 자리에 이미 있는 키트 사본(scripts/sb.py 가 있는 것 — 같은 이름의 다른 스킬은 건드리지 않는다)."""
    return [p for p, chosen in _skill_copies(d, a, claude) if not chosen and (p / "scripts" / "sb.py").is_file()]


def _had_claude_hooks(claude: Path) -> bool:
    hooks = _read_json(claude / "settings.json").get("hooks", {})
    return isinstance(hooks, dict) and any(isinstance(groups, list) and any(cs.has_brain(g) for g in groups)
                                           for groups in hooks.values())


def _left_hooks(a: Answers, claude: Path, codex_home: Path) -> List[str]:
    """이번에 고르지 않은 에이전트에 brain hook 등록이 남아 있으면 알린다(자동으로 빼지 않는다)."""
    how = ("빼려면 저장소 폴더에서 hook 등록 빼기(`install.ps1 -Remove`·`install.sh --remove`·`python tools/setup.py remove` — "
           "두 에이전트의 등록을 모두 뺀다)를 한 뒤 install 을 다시 실행한다(README 지우기)")
    notes = []  # type: List[str]
    for agent, name, on, target, copy in (
            ("claude", "Claude Code", _had_claude_hooks(claude), claude / "settings.json", claude / "CLAUDE.md"),
            ("codex", "Codex", _had_codex_hooks(codex_home), codex_home / "hooks.json", codex_home / "AGENTS.md")):
        if agent not in a.agents and on:
            notes.append(f"{name} 를 이번에 고르지 않았지만 {target} 의 brain hook 등록은 그대로 남는다({name} 세션을 열 때도 "
                         f"hook 이 돈다). 규칙 사본({copy})은 이제 맞추지 않는다. {how}")
    return notes


_TOML_TABLE = re.compile(r"^\s*\[\s*([^\[\]]+?)\s*\]\s*(?:#.*)?$")
_TOML_HOOKS_FALSE = re.compile(r'^\s*"?hooks"?\s*=\s*false\s*(?:#.*)?$')
_TOML_DOTTED_FALSE = re.compile(r'^\s*"?features"?\s*\.\s*"?hooks"?\s*=\s*false\s*(?:#.*)?$')
_TOML_INLINE_FALSE = re.compile(r'^\s*"?features"?\s*=\s*\{[^}]*\bhooks\s*=\s*false\b')


def _codex_hooks_off(codex_home: Path) -> List[str]:
    """~/.codex/config.toml 이 hook 을 끄는 줄(읽기만, 고치지 않는다): [features] 아래 hooks = false,
    맨 위의 features.hooks = false, features = { hooks = false }."""
    path = codex_home / "config.toml"
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []
    table = ""  # type: Optional[str]  # 지금 줄이 든 TOML 표 이름(맨 위는 "")
    hits = []  # type: List[str]
    for no, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("[["):  # 표 배열([[...]]) 안은 features 가 아니다
            table = None
            continue
        m = _TOML_TABLE.match(line)
        if m:
            table = re.sub(r'[\s"]', "", m.group(1))
            continue
        if (table == "features" and _TOML_HOOKS_FALSE.match(line)) or \
                (table == "" and (_TOML_DOTTED_FALSE.match(line) or _TOML_INLINE_FALSE.match(line))):
            hits.append(_short(path, no, line))
    if not hits:
        return []
    return ["주의: Codex hook 이 꺼져 있다. 아래 줄의 false 를 true 로 바꿔야 Codex 세션에서 일지·dream·[brain] 알림이 돈다"
            "(설치는 config.toml 을 고치지 않는다):\n    " + "\n    ".join(hits)]


def _hook_check(a: Answers, vault: Optional[Path], hook_dir: Path) -> str:
    journal = vault / "10_Daily" / "Journal" if vault else Path("<볼트>") / "10_Daily" / "Journal"
    when = []
    if "claude" in a.agents:
        when.append("Claude Code 는 새 세션을 끝내고 1분쯤 뒤")
    if "codex" in a.agents:
        when.append("Codex 는 대화하고 30분 넘게 지난 뒤 새 대화를 열면 1분쯤 뒤([codex·폴더] 줄)")
    text = (f"hook 이 도는지 확인: 설치 뒤 새로 연 세션으로 본다. {', '.join(when)} {journal} 의 '<오늘> 세션.md' 에 "
            f"줄이 생기면 된다(새 대화가 1KB 미만이면 남지 않는다). 생기지 않으면 {hook_dir} 의 brain-*.log 를 본다")
    if "codex" in a.agents:
        text += (". Codex 는 그날 처음 연 대화면 1분쯤 뒤 brain-dream.log 에 그날의 새 줄(daily: 등)이 생기는지로 더 빨리 "
                 "볼 수 있고, 아무 줄도 없으면 hook 신뢰부터 확인한다")
    return text


def _login_note(d: Detected, a: Answers, hook_dir: Path) -> str:
    logs = f"{hook_dir} 의 brain-journal.log·brain-dream.log"
    if a.model_backend == "claude":
        if _token_bytes(d.sb_home):
            return (f"요약에 쓰는 claude CLI 로그인: {d.sb_home / TOKEN_NAME} 의 토큰을 쓴다(만든 날부터 1년). "
                    "끝나기 며칠 전에 [brain] 줄이 알린다")
        return ("요약에 쓰는 claude CLI 로그인: 터미널에서 Claude Code 에 로그인해 쓰고 있으면 할 일이 없다. 데스크톱 앱·IDE 에서만 "
                "로그인했다면 터미널에서 `claude auth login` 을 한 번 한다(앱 로그인과 따로다). 이 로그인은 쓰고 있어도 정해진 날에 "
                "끝난다. 매번 다시 하지 않으려면 README 자동 기록의 '1년짜리 토큰' 을 둔다")
    if d.codex_exe and d.codex_exe_bundled:  # 터미널 codex 없이 Codex 앱만 쓰는 PC
        return (f"요약에 쓰는 codex 는 Codex 앱에 든 실행 파일이다({d.codex_exe}). 앱 로그인을 요약 실행이 같이 쓰는지는 "
                f"확인하지 못했다: 위 '손으로 한 번 돌리기' 뒤 {logs} 에 '로그인 필요' 가 나오면 PowerShell 에서 "
                f'`& "{d.codex_exe}" login` 을 한 번 한다')
    return (f"요약에 쓰는 codex CLI 로그인: 터미널이나 Codex 앱에서 로그인해 쓰고 있으면 대개 할 일이 없다. {logs} 에 "
            "'로그인 필요' 가 나오면 터미널에서 `codex login` 을 한 번 한다")


def _rules_step(d: Detected, a: Answers, src: Optional[Path], existed: bool, claude: Path,
                python: str = "python") -> List[str]:
    notes = []  # type: List[str]
    if not src or not a.vault:
        notes.append("볼트가 없어 규칙 옮기기·맞추기를 건너뜀: `python <키트>/skills/second-brain/scripts/sb.py init <폴더>` "
                     "또는 `setup <폴더>` 뒤 install 을 다시 실행한다")
        return notes
    env = _sb_env(d, a, a.vault)
    if existed:
        if "claude" in a.agents:
            local = _local_only_rules(claude, src)
            if local:
                notes.append(_local_note(d.sb_home, local))
    elif d.legacy_rules:
        r = _run_sb(["rules", "import"], env)
        print((r.stdout + r.stderr).strip())
        if r.returncode != 0:
            notes.append(f"{FAIL}규칙 옮기기(sb rules import, 종료 코드 {r.returncode}): {(r.stdout + r.stderr).strip()[:200]}")
            return notes
    if not src.is_file():
        sb = (claude if "claude" in a.agents else d.home / ".agents") / "skills" / cs.SKILL / "scripts" / "sb.py"
        run = f'{_ps_command(python)} "{sb}"' if os.name == "nt" else f'{cs.py_command(python)} "{sb.as_posix()}"'
        notes.append("배운 규칙 원본이 아직 없어 사본을 맞추지 않음(옮길 옛 규칙 없음). 원본이 없으면 `sb rules add` 가 멈추니, 첫 "
                     f"규칙을 넣기 전에 `{run} rules import` 로 빈 원본을 먼저 만든다(/inbox·$inbox·\"기억해\" 에서는 AI 가 "
                     "이렇게 한다). 같은 볼트를 쓰는 다른 PC 가 이미 만들었으면 볼트 동기화가 끝난 뒤에 한다")
        return notes
    r = _run_sb(["rules", "sync"], env)
    print((r.stdout + r.stderr).strip())
    if r.returncode != 0:
        notes.append(f"{FAIL}규칙 사본 맞추기(sb rules sync, 종료 코드 {r.returncode}): {(r.stdout + r.stderr).strip()[:200]}")
    r = _run_sb(["rules", "check"], env)
    out = (r.stdout + r.stderr).strip()
    print(out)
    if r.returncode == 0:
        notes.append("규칙 확인: 사본이 원본과 같다")
    elif r.returncode == 1 and not (r.stderr or "").strip():  # 다름은 stdout 에 줄로, 오류는 sys.exit 메시지(stderr)로 나온다
        notes.append(f"{FAIL}규칙 확인: 사본과 원본이 다르다 — {out[:200]}")
    else:
        notes.append(f"{FAIL}규칙 확인(sb rules check, 종료 코드 {r.returncode}): {out[:200]}")
    return notes


def _edit_yourself(d: Detected, a: Answers, claude: Path, vault: Optional[Path]) -> List[str]:
    notes = []  # type: List[str]
    if vault:
        # 옛 스타터 문구: /inbox 를 Claude Code 전용으로 말하는 줄, "기억하기" 2번(에이전트 메모리·지침 파일에 둔다),
        # "자동 기록과 승인"의 규칙 반영(에이전트 지침 파일 …). Codex $inbox 를 이미 같이 적은 줄은 맞는 줄이라 건너뛴다
        hits = _lines_with(vault / "AGENTS.md", OLD_VAULT_WORDING, skip=("$inbox",))
        if hits:
            notes.append("직접 고칠 줄(볼트 AGENTS.md — 스타터 AGENTS.md 처럼 dream 제안은 /inbox(Claude Code)·$inbox(Codex)로, "
                         "AI 작업 규칙은 원본 99_System/배운 규칙.md 에 `sb rules add` 로 가게 문구를 바꾼다):\n    "
                         + "\n    ".join(hits))
    if "claude" in a.agents:
        lines = _claude_md_lines(claude)
        s, e = _rules_region_span(lines)
        template = _kit_template_lines()
        hits = [_short(claude / "CLAUDE.md", i, ln) for i, ln in enumerate(lines, 1)
                if "기억해" in ln and not (s <= i - 1 <= e) and ln.strip() not in template]
        if hits:
            notes.append("직접 고칠 줄(전역 CLAUDE.md 규칙 구역 밖 — 기억해 는 `sb rules add` 로 가도록):\n    " + "\n    ".join(hits))
    if vault:
        judge = vault / "30_Areas" / "나의 판단 방식.md"
        if judge.is_file():
            hits = _lines_with(judge, ("기억해", "프로젝트 메모리"))
            if hits:
                notes.append("직접 고칠 줄(나의 판단 방식):\n    " + "\n    ".join(hits))
    feedback = _unmigrated_feedback(claude)
    if feedback:
        shown = "\n    ".join(str(p) for p in feedback[:10])
        more = f" 외 {len(feedback) - 10}개" if len(feedback) > 10 else ""
        keys = sorted({p.parent.parent.name for p in feedback[:10]})
        notes.append(f"source: dream 이 없는 feedback 메모리 {len(feedback)}개는 옮기지 않음{more}. 규칙으로 쓰려면 전역은 "
                     '`sb rules add --scope global "<규칙>"`, 프로젝트 규칙은 '
                     '`sb rules add --scope project --key <프로젝트 폴더 이름> --label <이름> "<규칙>"` 로 추가한다'
                     f"(폴더 이름: {', '.join(keys)}):\n    {shown}")
    return notes


# ---------------------------------------------------------------- 진입점

def _lower(value: str) -> str:
    return value.strip().lower()


def _parse(argv) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="세컨드 브레인 설치(대화형)")
    ap.add_argument("action", choices=("install", "remove", "token"))
    ap.add_argument("--yes", action="store_true", help="묻지 않고 기본값으로 진행")
    ap.add_argument("--agents", help="쉼표로: claude,codex")
    ap.add_argument("--model-backend", type=_lower, choices=AGENT_NAMES)  # --agents 처럼 대소문자를 가리지 않는다
    ap.add_argument("--model")
    ap.add_argument("--vault")
    ap.add_argument("--python", default="python", help="hook 을 돌릴 명령(기본 python)")
    ap.add_argument("--home", default=str(Path.home()))
    ap.add_argument("--claude-dir")
    ap.add_argument("--codex-home")
    ap.add_argument("--codex", action="store_true", help="Codex 부분도 설치(Codex 를 못 찾아도)")
    ap.add_argument("--antigravity", action="store_true")
    ap.add_argument("--all", action="store_true", help="--codex --antigravity")
    return ap.parse_args(argv)


def _split(value: Optional[str]) -> List[str]:
    """쉼표·공백으로 나눈 이름(소문자). 같은 이름은 처음 나온 자리에 한 번만(claude,Claude -> claude)."""
    return list(dict.fromkeys(x.lower() for x in re.split(r"[,\s]+", value or "") if x))


def _remove(home: Path, claude: Path, codex_home: Path) -> int:
    sb_home = _sb_home(home, os.environ)
    hook_dir = sb_home / "hooks"
    path = claude / "settings.json"
    raw, data = cs.load_settings(path)
    before = cs.dump(data)
    cs.strip_brain(data.get("hooks", {}))
    if raw is None or cs.dump(data) == before:
        print(f"settings.json: 변경 없음 — brain hook 등록 없음 ({path})")
    else:
        cs.save(path, raw, cs.dump(data), "settings.json")
    cx.remove_hooks(codex_home)
    token = sb_home / TOKEN_NAME
    print("남은 것(필요하면 직접 지운다, 자동으로 지우지 않음): "
          f"{hook_dir}, {sb_home / 'state'}, {sb_home / 'config.json'}, " + (f"{token}(요약용 토큰), " if token.exists() else "")
          + f"{claude / 'skills'} 의 second-brain·inbox·init-project, {home / '.agents' / 'skills'} 의 같은 스킬, "
          f"{claude / 'CLAUDE.md'}·{codex_home / 'AGENTS.md'} 의 {cs.BLOCK_START} ~ {cs.BLOCK_END} 구역")
    return 0


def _token_bytes(sb_home: Path) -> bytes:
    """토큰 파일의 내용(앞뒤 공백 뺌). 없거나 비었으면 b"" — hook 도 빈 파일은 없는 것으로 본다."""
    try:
        return (sb_home / TOKEN_NAME).read_bytes().strip()
    except OSError:
        return b""


def _write_token(path: Path, data: bytes, waits: Tuple[float, ...] = (0.2, 0.5, 1, 2)) -> None:
    """나만 읽게(macOS·Linux 0600) 임시 파일에 쓴 뒤 바꾼다. Windows 는 다른 프로그램이 잠깐 열고 있어도 막히므로 조금 기다려 본다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with os.fdopen(os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
            f.write(data)
        for wait in (*waits, None):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if wait is None:
                    raise
                time.sleep(wait)
    finally:
        if tmp.exists():
            tmp.unlink()


def _real_terminal() -> bool:
    """사람이 칠 수 있는 터미널인가. Windows 는 NUL 도 터미널이라고 답해서(AI 도구 셸) 콘솔인지 따로 묻는다."""
    if _stdin_state() != "tty":
        return False
    if os.name != "nt":
        return True
    import ctypes
    import msvcrt
    handle, mode = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdin.fileno())), ctypes.c_ulong()
    return bool(ctypes.windll.kernel32.GetConsoleMode(handle, ctypes.byref(mode)))


def _joined(lines) -> str:
    """붙여 넣은 줄에서 토큰을 잇는다: 터미널 폭에서 끊긴 토큰은 두 줄로 온다. `claude setup-token` 화면에는 토큰 위아래에 빈 줄을 두고
    안내문이 있어서, 토큰 앞의 빈 줄과 안내문은 건너뛰고 토큰 뒤의 빈 줄이나 안내문에서 끝낸다. 토큰이 나오지 않은 채 빈 줄이
    거듭되면 읽은 글을 돌려준다(토큰이 아니라고 알리게)."""
    text = other = ""
    blank = 0
    for line in lines:
        words = line.split()
        blank = 0 if words else blank + 1
        if len(words) == 1 and (text or len(words[0]) >= 20):
            text += words[0]
        elif text or blank > (1 if other else 2):
            break
        else:
            other += "".join(words)
    return text or other


def _console_lines(getwch):
    """Windows 콘솔 입력을 화면에 보이지 않게 한 줄씩."""
    line = last = ""
    while True:
        c = getwch()
        if c == "\x03":
            raise KeyboardInterrupt
        if c in "\r\n":
            if not (c == "\n" and last == "\r"):  # CRLF 는 한 줄
                yield line
                line = ""
        elif c == "\b":
            line = line[:-1]
        elif c in "\x00\xe0":  # 화살표·Insert·F 키는 두 글자로 온다
            getwch()
        elif c >= " ":  # Ctrl+V 처럼 글자가 아닌 키는 뺀다
            line += c
        last = c


@contextlib.contextmanager
def _hidden_input():
    """이 안에서 친 글은 화면에 보이지 않고, 읽지 않은 것은 끝날 때 버린다. 입력받을 때만 감싸면 확인하는 1분 사이에 한 번 더 붙여 넣은
    토큰이 셸로 넘어가 화면과 명령 기록에 남는다. getpass 를 줄마다 부르면 macOS·Linux 는 둘째 줄을 잃는다."""
    if os.name == "nt":
        import msvcrt
        try:
            yield
        finally:
            quiet = 0
            while quiet < 3:  # 뒤늦게 들어오는 글도 있어 잠잠해질 때까지
                if msvcrt.kbhit():
                    msvcrt.getwch()
                    quiet = 0
                else:
                    time.sleep(0.1)
                    quiet += 1
        return
    import termios
    fd = sys.stdin.fileno()  # 터미널인 것은 _real_terminal 이 봤다
    shown = termios.tcgetattr(fd)
    try:
        termios.tcsetattr(fd, termios.TCSAFLUSH, shown[:3] + [shown[3] & ~termios.ECHO] + shown[4:])
        yield
    finally:
        try:
            time.sleep(0.3)  # 뒤늦게 들어온 글까지 아래 TCSAFLUSH 가 버리게
        finally:
            termios.tcsetattr(fd, termios.TCSAFLUSH, shown)


def _read_secret(prompt: str) -> str:
    """붙여 넣은 토큰을 읽는다. _hidden_input 안에서만 부른다."""
    print(prompt, end="", flush=True)
    try:
        if os.name == "nt":
            import msvcrt
            return _joined(_console_lines(msvcrt.getwch))
        with open(sys.stdin.fileno(), "rb", buffering=0, closefd=False) as tty:
            return _joined(line.decode("utf-8", "replace") for line in iter(tty.readline, b""))
    finally:
        print()


# hook 과 똑같은 코드·설정으로 요약 모델을 한 번 부른다. 토큰은 아직 파일에 넣지 않고 환경 변수로 넘긴다. 값은 내지 않는다
_TRY_TOKEN = """import os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, sys.argv[1])
import brain_common as bc
token = os.environ.pop("BRAIN_TRY_TOKEN")
bc.claude_token = lambda: token
try:
    bc.ask_model("한 단어로만 답한다.", "안녕", timeout=60)
except bc.AuthError as e:
    print(e)
    sys.exit(3)
except bc.TransientError as e:
    print(e)
    sys.exit(4)
"""


def _try_token(sb_home: Path, token: str) -> Tuple[int, str]:
    """(0 됨 · 3 맞지 않음 · 4 지금은 모름 · 그 밖은 확인 코드가 깨짐, CLI 가 한 말)."""
    hooks = str(KIT / "hooks")
    env = dict(os.environ, SECOND_BRAIN_HOME=str(sb_home), BRAIN_TRY_TOKEN=token)
    try:
        # -I 와 cwd: 이 명령을 친 폴더(남의 저장소일 수 있다)에 든 json.py·taskkill.exe 같은 파일이 실행되지 않게
        r = subprocess.run([sys.executable, "-I", "-B", "-c", _TRY_TOKEN, hooks], cwd=hooks, env=env, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    except subprocess.TimeoutExpired:
        return 4, "시간 초과"
    return r.returncode, (r.stdout or r.stderr or "").strip()[-200:]


def _token(sb_home: Path, reader: Callable[[str], str] = _read_secret) -> int:
    """1년짜리 토큰을 받아 한 번 불러 보고, 맞을 때만 넣는다. 잘리거나 엉뚱한 글이 들어가면 멀쩡하던 요약까지 멈추므로 쓰던
    토큰은 확인이 끝난 뒤에 바꾼다. 사용량 한도처럼 지금 확인할 수 없을 때는 모양이 토큰 하나와 꼭 맞으면 넣는다(다시 볼 수 없다)."""
    path = sb_home / TOKEN_NAME
    if _read_json(sb_home / "config.json").get("model_backend") == "codex":
        print("요약 도구가 codex 라 이 토큰을 쓰지 않습니다. 아무것도 바꾸지 않았습니다.")
        return 2
    if not _real_terminal():
        print("터미널에서 직접 실행하세요(Windows 는 PowerShell. Git Bash 창에서는 받지 못합니다). 토큰은 비밀번호와 같으니 AI 대화나 다른 프로그램으로 넘기지 않습니다.")
        return 2
    try:
        with _hidden_input():
            token = reader("토큰을 붙여 넣고(Windows 는 오른쪽 클릭) Enter 를 두 번 누르세요. 화면에는 보이지 않습니다: ")
            if not token:
                print("받은 것이 없어 아무것도 바꾸지 않았습니다.")
                return 2
            if not re.fullmatch(r"[!-~]{40,}", token):
                print(f"토큰 모양이 아니라 아무것도 바꾸지 않았습니다(글자 {len(token)}개). `claude setup-token` 이 보여 준 토큰만 복사하세요.")
                return 2
            print("받았습니다. 이 토큰으로 요약 도구를 한 번 불러 확인합니다(1분 안). 다시 붙여 넣지 말고 기다리세요.", flush=True)
            code, said = _try_token(sb_home, token)
    except (EOFError, KeyboardInterrupt):
        print("취소했습니다. 아무것도 바꾸지 않았습니다.")
        return 2
    if code not in (0, 4):
        print(("맞지 않는 토큰이라" if code == 3 else "확인하는 코드가 실패해") + f" 아무것도 바꾸지 않았습니다: {said}")
        return 3
    if code and not re.fullmatch(r"sk-ant-(?!.*sk-ant-)[A-Za-z0-9_.-]{40,}", token):
        print(f"지금은 확인할 수 없고({said}) 모양도 토큰 하나와 달라 아무것도 바꾸지 않았습니다. 토큰만 복사해 다시 하세요.")
        return 3
    if _token_bytes(sb_home) != token.encode("ascii"):  # 끝나는 날은 파일 시각으로 센다. 같은 토큰을 다시 쓰면 그날이 뒤로 밀린다
        try:
            _write_token(path, (token + "\n").encode("ascii"))
        except OSError as e:
            print(f"토큰 파일에 쓰지 못했습니다({e.strerror or type(e).__name__}): {path}\n읽기 전용인지, 다른 프로그램이 열고 있는지 본 뒤 "
                  "다시 실행해 같은 토큰을 붙여 넣으세요.")
            return 3
    print(f"넣었지만 지금은 확인하지 못했습니다({said}). 다음 세션을 시작할 때 다시 부릅니다: {path}" if code
          else f"확인하고 넣었습니다: {path}")
    try:
        known = "TOKEN_FILE" in (sb_home / "hooks" / "brain_common.py").read_text(encoding="utf-8", errors="replace")
    except OSError:
        known = False
    print("일지·dream 요약이 이 토큰을 씁니다. 1년 뒤 끝나기 전에 [brain] 줄이 알려 줍니다. 그만 쓰려면 이 파일을 지웁니다." if known
          else "주의: 설치된 hook 이 아직 이 토큰을 모릅니다. 설치 스크립트를 다시 실행해야 일지·dream 요약이 이 토큰을 씁니다.")
    return 0


def _defaults(d: Detected, a: argparse.Namespace, previous: dict) -> dict:
    """플래그 > 이전 config.json > 찾은 값. 요약 도구·모델·대화 출처는 고른 에이전트에 맞게 다시 계산한다."""
    agents = _split(a.agents) or None
    unknown = [x for x in agents or [] if x not in AGENT_NAMES]
    if unknown:
        raise ValueError(f"알 수 없는 에이전트: {', '.join(unknown)} (claude, codex 만 쓸 수 있음)")
    legacy = bool(a.codex or a.all)  # 옛 플래그는 고른 에이전트에 Codex 를 더한다(플래그만이면 Claude 도 포함)
    if agents is None and legacy:
        agents = ["claude"]
    if agents is not None and legacy and "codex" not in agents:
        agents = agents + ["codex"]
    if agents is None:
        prev = previous.get("agents")
        agents = [x for x in prev if x in AGENT_NAMES] if isinstance(prev, list) else None
    agents = list(dict.fromkeys(x for x in (agents or _agent_default(d)) if x in AGENT_NAMES)) or ["claude"]
    # 요약 도구·모델은 대화형(ask)과 같은 함수로 정한다. 명시한 플래그는 따로 넘겨 대화형이 그 질문을 건너뛰게 한다
    backend = _resolve_backend(agents, previous, a.model_backend)
    return {"agents": agents, "model_backend": backend, "model": _resolve_model(backend, previous, a.model),
            "backend_flag": a.model_backend or None, "model_flag": a.model or None,
            "dream_sources": _sources(previous, "dream_sources", agents),
            "journal_sources": _sources(previous, "journal_sources", agents),
            "previous": previous, "vault": _vault_path(a.vault) or d.vault}


def _rerun_args(argv, shell: str = "posix") -> str:
    """다시 실행할 옵션(동작 install·remove 는 빼고, 안내가 앞에 install 을 붙인다). 파싱한 결과로 다시 만들어서 동작이 어디에
    있든, --opt=값·같은 옵션을 두 번 줘도 같은 설치가 된다. setup.py 자체 기본값과 같은 값만 뺀다: --python python,
    --home <이 PC 홈>, --claude-dir <--home>/.claude. 빈 값은 안 준 것과 같아 뺀다(--python·--home 은 빼면 뜻이 바뀌어 남김).
    --model 은 안내가 뒤에 --model <이름> 을 붙이므로 뺀다. 볼트는 절대 경로로(설치기가 config.json 에 적는 값). '-' 로 시작하는
    값은 --opt=값 으로 적는다(따로 적으면 argparse 가 옵션으로 읽는다). shell: posix(shlex.quote) 또는 powershell(5.1 에서도 그대로)."""
    a = _parse(list(argv))
    home = Path(a.home).expanduser()
    out = [f"--{name}" for name in ("yes", "codex", "antigravity", "all") if getattr(a, name)]

    def opt(name: str, value: str) -> List[str]:
        return [f"{name}={value}"] if value.startswith("-") else [name, value]

    if a.python != "python":
        out += opt("--python", a.python)
    if not cs.same_dir(home, Path.home()):
        out += opt("--home", a.home)
    if a.claude_dir and not cs.same_dir(a.claude_dir, home / ".claude"):
        out += opt("--claude-dir", a.claude_dir)
    if a.codex_home:
        out += opt("--codex-home", a.codex_home)
    if _vault_path(a.vault):
        out += opt("--vault", str(_vault_path(a.vault)))
    if _split(a.agents):
        out += ["--agents", ",".join(_split(a.agents))]
    if a.model_backend:
        out += ["--model-backend", a.model_backend]
    return " ".join(_quote(x, shell) for x in out)


def _quote(value: str, shell: str) -> str:
    if shell == "posix":
        return shlex.quote(value)
    # Windows PowerShell 5.1 은 '' 인자를 빼고 넘기고, 공백이 든 인자는 "..." 로 감싸기만 한다(끝의 \ 가 닫는 따옴표를
    # \" 로 먹어 뒤 인자까지 삼킨다). 그래서 빈 값은 '""', 공백이 든 값 끝의 \ 는 두 배로 적는다
    if value == "":
        return "'\"\"'"
    if re.fullmatch(r"[A-Za-z0-9_.,:/=\\-]+", value):
        return value
    if re.search(r"\s", value):
        value = re.sub(r"\\+$", lambda m: m.group(0) * 2, value)
    return "'" + value.replace("'", "''") + "'"


def _stdin_state() -> str:
    """'tty'(질문할 수 있음), 'closed'(0<&- 처럼 stdin 이 없음 — sys.stdin 이 None), 'pipe'(파일·파이프 등)."""
    if sys.stdin is None:
        return "closed"
    try:
        return "tty" if sys.stdin.isatty() else "pipe"
    except (ValueError, OSError):  # 닫힌 파일
        return "closed"


def main(argv=None) -> int:
    a = _parse(argv)
    # ~ 는 셸이 펼치지 않을 때도(PowerShell·cmd·CODEX_HOME 값) 홈으로 읽는다. 펼치지 않으면 현재 폴더의 ~ 폴더에 설치된다
    home = Path(a.home).expanduser()
    claude = Path(a.claude_dir).expanduser() if a.claude_dir else home / ".claude"
    codex_home = Path(a.codex_home or os.environ.get("CODEX_HOME") or home / ".codex").expanduser()
    if a.action == "remove":
        return _remove(home, claude, codex_home)
    if a.action == "token":
        return _token(_sb_home(home, os.environ))
    d = detect(home, claude, codex_home, os.environ)
    if a.codex or a.all:
        d = dataclasses.replace(d, codex=True)
    previous = _read_json(d.sb_home / "config.json")
    try:
        defaults = _defaults(d, a, previous)
    except ValueError as e:
        print(e)
        return 2
    stdin = _stdin_state()
    interactive = not a.yes and stdin == "tty"
    answers = None  # type: Optional[Answers]
    if not interactive:
        why = "--yes" if a.yes else ("입력(stdin)이 닫혀 있음" if stdin == "closed" else "입력이 터미널이 아님") \
            + " — 대화형 터미널에서 실행하면 질문이 나옵니다"
        print(f"묻지 않고 기본값으로 진행합니다({why}). 기본값: 플래그 > 이전 config.json > 찾은 값.")
    else:
        asked = []  # type: List[str]

        def reader(prompt: str) -> str:
            asked.append(prompt)
            return input(prompt)

        try:
            answers = ask(d, reader, defaults)
        except EOFError:
            print()
            if len(asked) > 1:  # 답을 받은 뒤 입력을 끝냈으면(Ctrl+Z·Ctrl+D) 기본값으로 설치하지 않는다
                print("입력이 끝나(EOF) 취소함. 아무것도 바꾸지 않았습니다.")
                return 0
            # 첫 질문부터 EOF: Windows 는 NUL(< NUL, Git Bash </dev/null, 에이전트 도구 셸)도 터미널로 본다
            print("입력을 읽을 수 없어(EOF) 묻지 않고 기본값으로 진행합니다 — 대화형 터미널에서 실행하면 질문이 나옵니다. "
                  "기본값: 플래그 > 이전 config.json > 찾은 값.")
            interactive = False
    if answers is None:
        vault = defaults["vault"]
        if vault and not vault.is_dir():
            print(f"볼트 폴더가 없어 규칙 옮기기·맞추기는 건너뜁니다: {vault} (폴더를 만들거나 `sb init` 후 다시 실행)")
            vault = None
        answers = Answers(defaults["agents"], vault, defaults["model_backend"], defaults["model"] or "",
                          defaults["dream_sources"], journal_sources=defaults["journal_sources"])
        answers.antigravity = d.antigravity
    if a.antigravity or a.all:
        answers.antigravity = True
    if answers.model_backend == "codex" and not answers.model:
        raw = argv if argv is not None else sys.argv[1:]
        print("model_backend 가 codex 인데 모델이 없습니다. 같은 명령 끝에 `--model <이름>` 을 붙여 다시 실행하세요"
              "(원래 옵션을 빼면 다른 도구로 저장될 수 있습니다):" + chr(10)
              + f"  python tools/setup.py install {_rerun_args(raw, 'posix')} --model <이름>" + chr(10)
              + f"  (PowerShell) python tools/setup.py install {_rerun_args(raw, 'powershell')} --model <이름>" + chr(10)
              + "  (install.sh 는 같은 옵션 뒤에 --model <이름>, install.ps1 은 -Model <이름>)")
        return 2
    print("바뀔 것:")
    for line in plan(d, answers):
        print(f"  - {line}")
    if interactive:
        try:
            go = _yes(input("진행할까요? [Y/n]: "))
        except EOFError:  # 확인을 받지 못했으면 바꾸지 않는다
            print()
            go = False
        if not go:
            print("취소함. 아무것도 바꾸지 않았습니다.")
            return 0
    notes = apply(d, answers, a.python)
    failures = [n for n in notes if n.startswith(FAIL)]
    print("\n마무리 안내:")
    for note in failures + [n for n in notes if not n.startswith(FAIL)]:
        print(f"  * {note}")
    if "claude" in answers.agents:
        active = os.environ.get("CLAUDE_CONFIG_DIR")
        if active and not cs.same_dir(claude, active):
            # 처음 준 옵션(--python 등)을 그대로 넣는다. 빼면 hook 이 기본 python 으로 다시 등록되고(macOS·Linux 에는 없을
            # 때가 많다) Codex hook 명령도 바뀌어 신뢰를 다시 눌러야 한다
            again = list(argv if argv is not None else sys.argv[1:]) + ["--claude-dir", active]
            print(f"주의: CLAUDE_CONFIG_DIR 이 {active} 라서 Claude Code 는 방금 설치한 {claude} 를 읽지 않습니다. "
                  "같은 옵션에 --claude-dir 만 바꿔 다시 설치하세요:" + chr(10)
                  + f"  {cs.py_command(a.python)} tools/setup.py install {_rerun_args(again, 'posix')}" + chr(10)
                  + f"  (PowerShell) {_ps_command(a.python)} tools/setup.py install {_rerun_args(again, 'powershell')}")
    if failures:
        print(f"\n설치는 끝났지만 {len(failures)}건이 실패했습니다(위 '{FAIL.strip()}' 줄). 고친 뒤 다시 실행하세요.")
        return 3
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
