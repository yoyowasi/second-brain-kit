"""세컨드 브레인 설치 — Codex 쪽 부품. ~/.codex/hooks.json 에 세션 시작 hook 등록, 전역 AGENTS.md 에 brain 구역 추가,
~/.agents/skills 에 스킬 복사. Python 3.9+, 표준 라이브러리만. 대화형 설치기가 이 함수들을 부른다.

Codex 는 hook 신뢰 기록을 config.toml 에 `<hooks.json 경로>:<이벤트>:<그룹 번호>:<handler 번호>` + 명령 해시로 묶어 둔다.
그래서 brain 그룹은 이벤트 목록 끝에 덧붙이고(다른 도구 그룹 번호를 밀지 않는다), 명령 문자열은 재설치해도 같게 유지한다.
"""
import copy
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_setup as cs  # noqa: E402

KIT = cs.KIT
CODEX_EVENTS = {"SessionStart": ("brain-lint-reminder.py", "brain-dream.py")}  # SessionEnd 는 Codex 에 쓰지 않는다
NAMES = ("brain-lint-reminder.py", "brain-dream.py", "brain-journal.py")
MIN_CODEX = (0, 171, 0)
AGENT_SKILLS = {"inbox": "세컨드 브레인 인박스 정리", "init-project": "저장소 노트 만들기"}


def hook_python(python: str, windows: Optional[bool] = None) -> str:
    """Codex hook 명령에 쓸 Python. macOS·Linux 의 Codex 데스크톱 앱은 hook 을 좁은 PATH 로 돌릴 수 있어 python3 같은 이름을
    지금 PATH 에서 찾은 절대 경로로 바꾼다. 심볼릭 링크는 풀지 않는다(/opt/homebrew/bin/python3 처럼 링크 경로를 그대로 두면
    Homebrew 가 Python 을 올려도 계속 맞다). Windows, 이미 경로인 값, 찾지 못한 이름, `py -3` 처럼 인자가 붙은 명령은 그대로."""
    windows = os.name == "nt" if windows is None else windows
    if windows or not python or Path(python).is_file() or any(c.isspace() for c in python):
        return python
    return shutil.which(python) or python


def command(python: str, hook_dir: Path, name: str) -> str:
    if Path(python).is_file():  # 실행 파일 경로(공백 가능)는 따옴표로 감싼다. python·python3·py -3 같은 이름은 그대로
        python = f'"{python}"'
    return f'{python} "{hook_dir.as_posix()}/{name}"'


def _is_ours_handler(h) -> bool:
    c = h.get("command") if isinstance(h, dict) else None
    return isinstance(c, str) and any(n in c for n in NAMES)


def _ours(group) -> bool:
    inner = group.get("hooks") if isinstance(group, dict) else None
    return isinstance(inner, list) and any(_is_ours_handler(h) for h in inner)


def _our_commands(groups):
    return [h["command"] for g in groups if _ours(g) for h in g["hooks"] if _is_ours_handler(h)]


def _encode(data, raw) -> bytes:
    """원본의 BOM·줄바꿈 방식을 살려 쓴다(들여쓰기는 2칸으로 다시 쓴다)."""
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if raw and b"\r\n" in raw:
        text = text.replace("\n", "\r\n")
    head = b"\xef\xbb\xbf" if raw and raw.startswith(b"\xef\xbb\xbf") else b""
    return head + text.encode("utf-8")


def configure_hooks(codex_home: Path, python: str, hook_dir: Path) -> bool:
    path = codex_home / "hooks.json"
    raw, data = cs.load_settings(path, "hooks.json")
    before = copy.deepcopy(data)
    hooks = data.setdefault("hooks", {})
    changed = False
    for event, names in CODEX_EVENTS.items():
        wanted = [{"type": "command", "command": command(python, hook_dir, n), "timeout": 10} for n in names]
        groups = hooks.setdefault(event, [])
        old = _our_commands(groups)
        idx = [i for i, g in enumerate(groups) if _ours(g)]
        if not idx:
            groups.append({"hooks": wanted})
        else:
            for k, i in enumerate(idx):  # 첫 그룹에 새 handler 를 두고 다른 brain handler 는 뺀다. 다른 도구 handler 는 그대로
                out, placed = [], False
                for h in groups[i]["hooks"]:
                    if not _is_ours_handler(h):
                        out.append(h)
                    elif k == 0 and not placed:
                        out.extend(wanted)
                        placed = True
                groups[i] = dict(groups[i], hooks=out)
            for i in reversed(idx[1:]):
                if not groups[i]["hooks"]:
                    del groups[i]
        changed = changed or old != _our_commands(groups)
    if raw is not None and data == before:
        print(f"hooks.json: 변경 없음 ({path})")
        return False
    cs.save(path, raw, _encode(data, raw), "hooks.json")
    return changed


def remove_hooks(codex_home: Path) -> None:
    path = codex_home / "hooks.json"
    raw, data = cs.load_settings(path, "hooks.json")
    before = copy.deepcopy(data)
    hooks = data.get("hooks", {})
    shifted = False
    for event in list(hooks):
        groups = hooks[event]
        kept, seen_ours = [], False
        for group in groups:
            if not _ours(group):
                shifted = shifted or seen_ours
                kept.append(group)
                continue
            seen_ours = True
            rest = [h for h in group["hooks"] if not _is_ours_handler(h)]
            if rest:
                kept.append(dict(group, hooks=rest))
        if kept or not groups:
            hooks[event] = kept
        else:
            del hooks[event]
    if raw is None or data == before:
        print(f"hooks.json: 변경 없음 — brain hook 등록 없음 ({path})")
        return
    cs.save(path, raw, _encode(data, raw), "hooks.json")
    if shifted:
        print("주의: brain 그룹 뒤에 있던 다른 도구의 hook 그룹 번호가 당겨졌습니다. "
              "그 도구들의 Codex 신뢰 승인이 풀릴 수 있으니 Codex 에서 다시 승인하세요.")


def configure_agents_md(codex_home: Path) -> Path:
    override = codex_home / "AGENTS.override.md"
    path = override if override.exists() and override.stat().st_size > 0 else codex_home / "AGENTS.md"
    block = (KIT / "tools" / "brain-agents-md.md").read_text(encoding="utf-8")
    raw = path.read_bytes() if path.exists() else None
    try:
        text = raw.decode("utf-8-sig") if raw is not None else ""
    except UnicodeDecodeError:
        sys.exit(f"{path.name} 이 UTF-8 이 아니라 고치지 않았습니다: {path}\nUTF-8 로 저장한 뒤 다시 실행하세요.")
    if cs.BLOCK_START in text:
        print(f"{path.name}: 변경 없음 — brain 구역이 이미 있음 ({path})")
        return path
    newline = "\r\n" if "\r\n" in text else "\n"
    if text and not text.endswith("\n"):
        text += newline
    text += (newline if text.strip() else "") + block.replace("\n", newline)
    head = b"\xef\xbb\xbf" if raw and raw.startswith(b"\xef\xbb\xbf") else b""
    cs.save(path, raw, head + text.encode("utf-8"), path.name)
    return path


def copy_codex_skills(home: Path) -> None:
    base = home / ".agents" / "skills"
    cs.copy_skill(base / cs.SKILL)
    for name, short in AGENT_SKILLS.items():
        dst = base / name
        if cs.linked_to_kit(KIT / "skills" / name, dst):  # 킷을 가리키는 링크에 쓰면 킷 저장소 안에 파일이 생긴다
            continue
        (dst / "agents").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(KIT / "skills" / name / "SKILL.md", dst / "SKILL.md")
        # 바이트로 쓴다: 어느 OS 에서나 LF(write_text 의 newline 인자는 Python 3.10+ 라 3.9 에서 TypeError)
        (dst / "agents" / "openai.yaml").write_bytes(
            f'interface:\n  short_description: "{short}"\n\npolicy:\n  allow_implicit_invocation: false\n'.encode("utf-8"))
        print(f"Installed: {dst}")


def codex_version(exe: str) -> Optional[Tuple[int, int, int]]:
    try:
        # 작업 폴더를 킷으로 둔다: npm 의 codex.cmd 는 node 를 현재 폴더(명령을 친 남의 저장소일 수 있다)에서 먼저 찾는다
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=15, cwd=str(KIT))
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", (out.stdout or "") + (out.stderr or ""))
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None
