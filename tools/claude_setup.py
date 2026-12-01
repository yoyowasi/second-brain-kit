"""세컨드 브레인 설치 — second-brain 스킬 복사, hook(~/.second-brain/hooks)·Claude Code 전용 스킬 복사와 settings.json·전역 CLAUDE.md 고치기.
Python 3.9+, 표준 라이브러리만.

  python tools/claude_setup.py install [--python CMD] [--claude-dir DIR] [--home DIR] [--codex] [--antigravity] [--all]
      second-brain 스킬 복사(Claude Code, 옵션으로 Codex·Antigravity), hook·전용 스킬 복사,
      settings.json 에 hook 등록, CLAUDE.md 에 brain 구역 추가
  python tools/claude_setup.py remove [--claude-dir DIR] [--home DIR]
      settings.json 에서 brain hook 등록만 뺀다(파일·CLAUDE.md 는 그대로)

여러 번 실행해도 결과가 같다(멱등). 고칠 것이 있을 때만 원본을 `<파일>.bak-<날짜시각>` 으로 남기고 쓴다.
대상 폴더는 기본 ~/.claude 다. install.ps1·install.sh 가 --claude-dir·--home 을 넘겨 부른다.
Codex(~/.agents/skills)·Antigravity(~/.gemini/config/skills)에는 second-brain 스킬만 복사한다.
/inbox·/init-project·settings.json·CLAUDE.md 는 Claude Code 전용이다. hook 파일은 Codex 와 같이 쓰는
~/.second-brain/hooks(SECOND_BRAIN_HOME 이 있으면 그 아래)에 둔다.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import sys

KIT = Path(__file__).resolve().parents[1]
HOOK_FILES = ("brain_common.py", "brain-journal.py", "brain-dream.py", "brain-lint-reminder.py")
SKILLS = ("inbox", "init-project")
SKILL = "second-brain"
SKIP_NAMES = ("local.md", "config.json")  # 개인 설정은 ~/.second-brain 에 둔다. 키트 안에 실수로 있어도 복사하지 않는다
# 이벤트마다 hook 그룹 하나. 그룹 안 순서대로 돈다(안내 줄을 먼저 내고, 오래 걸리는 dream 은 떼어 낸 프로세스로).
EVENTS = {"SessionStart": ("brain-lint-reminder.py", "brain-dream.py"), "SessionEnd": ("brain-journal.py",)}
BLOCK_START, BLOCK_END = "<!-- brain:start -->", "<!-- brain:end -->"


def is_brain(hook):
    command = hook.get("command", "") if isinstance(hook, dict) else ""
    return any(name in command for names in EVENTS.values() for name in names)


def has_brain(group):
    inner = group.get("hooks") if isinstance(group, dict) else None
    return isinstance(inner, list) and any(is_brain(h) for h in inner)


def py_command(python):
    """실행 파일 경로(공백 가능)는 따옴표로 감싼다. python·python3·py -3 같은 이름은 그대로(codex_setup.command 와 같은 규칙)."""
    return f'"{python}"' if Path(python).is_file() else python


def canonical(python, names):
    py = py_command(python)
    return {"hooks": [{"type": "command", "command": f'{py} "$HOME/.second-brain/hooks/{name}"', "timeout": 10}
                      for name in names]}


def strip_brain(hooks):
    """brain hook 만 뺀다. 그 때문에 빈 그룹·빈 이벤트가 되면 그것도 뺀다(원래 비어 있던 것은 둔다)."""
    for event in list(hooks):
        groups = hooks[event]
        if not isinstance(groups, list):
            continue
        kept = []
        for group in groups:
            if not has_brain(group):
                kept.append(group)
                continue
            rest = [h for h in group["hooks"] if not is_brain(h)]
            if rest:
                kept.append(dict(group, hooks=rest))
        if kept or not groups:
            hooks[event] = kept
        else:
            del hooks[event]


def backup(path):
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    target, n = path.with_name(f"{path.name}.bak-{stamp}"), 2
    while target.exists():
        target, n = path.with_name(f"{path.name}.bak-{stamp}-{n}"), n + 1
    shutil.copy2(path, target)
    return target


def write_atomic(path, data):
    path = path.resolve()  # dotfile 관리처럼 심볼릭 링크면 링크를 살리고 원본에 쓴다
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def save(path, before, data, label):
    if before is not None and data == before:
        print(f"{label}: 변경 없음 ({path})")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    saved = backup(path) if path.exists() else None
    write_atomic(path, data)
    print(f"{label}: {'갱신' if saved else '만듦'} ({path})" + (f" — 백업 {saved.name}" if saved else ""))


def load_settings(path, label="settings.json"):
    if not path.exists():
        return None, {}
    raw = path.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as e:
        sys.exit(f"{label} 을 읽지 못해 고치지 않았습니다({e}): {path}\n"
                 "JSON 형식을 고친 뒤 다시 실행하세요.")
    if not isinstance(data, dict) or not isinstance(data.get("hooks", {}), dict):
        sys.exit(f"{label} 모양이 예상과 달라 고치지 않았습니다(최상위·hooks 가 객체가 아님): {path}")
    odd = [event for event, groups in data.get("hooks", {}).items() if not isinstance(groups, list)]
    if odd:  # 이벤트 값은 hook 그룹 목록이어야 한다. 아니면 어디에 넣을지 알 수 없으니 손대지 않는다.
        sys.exit(f"{label} 모양이 예상과 달라 고치지 않았습니다(hooks.{odd[0]} 이 목록이 아님): {path}")
    return raw, data


def dump(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def configure_settings(claude, python):
    path = claude / "settings.json"
    raw, data = load_settings(path)
    hooks = data.setdefault("hooks", {})
    wanted = {event: canonical(python, names) for event, names in EVENTS.items()}
    present = {event: [g for g in hooks.get(event, []) if has_brain(g)] if isinstance(hooks.get(event), list) else []
               for event in EVENTS}
    others = [g for event, groups in hooks.items() if event not in EVENTS and isinstance(groups, list)
              for g in groups if has_brain(g)]
    if not others and all(present[event] == [wanted[event]] for event in EVENTS):  # 이미 그대로면 순서도 건드리지 않는다
        print(f"settings.json: 변경 없음 ({path})")
        return
    spots = {}  # 옛 등록(~/.claude/hooks 포함)이 있던 자리. 그 자리에 새 그룹을 넣는다
    for event in EVENTS:
        groups = hooks.get(event)
        if isinstance(groups, list):
            at = next((i for i, g in enumerate(groups) if has_brain(g)), None)
            if at is not None:
                spots[event] = at + (1 if any(not is_brain(h) for h in groups[at]["hooks"]) else 0)
    strip_brain(hooks)
    for event, group in wanted.items():
        groups = hooks.setdefault(event, [])
        groups.insert(spots.get(event, len(groups)), group)
    save(path, raw, dump(data), "settings.json")


def configure_claude_md(claude):
    path = claude / "CLAUDE.md"
    block = (KIT / "tools" / "brain-claude-md.md").read_text(encoding="utf-8")
    raw = path.read_bytes() if path.exists() else None
    text = raw.decode("utf-8-sig", errors="replace") if raw is not None else ""
    if BLOCK_START in text:
        print(f"CLAUDE.md: 변경 없음 — brain 구역이 이미 있음 ({path})")
        return
    newline = "\r\n" if "\r\n" in text else "\n"
    if text and not text.endswith("\n"):
        text += newline
    text += (newline if text.strip() else "") + block.replace("\n", newline)
    head = b"\xef\xbb\xbf" if raw and raw.startswith(b"\xef\xbb\xbf") else b""  # BOM 이 있던 파일은 그대로
    save(path, raw, head + text.encode("utf-8"), "CLAUDE.md")


def copy_hooks(hook_dir):
    hook_dir.mkdir(parents=True, exist_ok=True)
    for name in HOOK_FILES:
        shutil.copyfile(KIT / "hooks" / name, hook_dir / name)
    print(f"Installed: {hook_dir} ({', '.join(HOOK_FILES)})")


def linked_to_kit(src, dst):
    """dst 가 킷 폴더 src 와 같은 곳(킷을 가리키는 심볼릭 링크·정션)이면 True. 복사하면 같은 파일이라 SameFileError 로 멈추고,
    복사할 필요도 없다(이미 킷의 최신 파일이다)."""
    if not same_dir(src, dst):
        return False
    print(f"건너뜀: {dst} 는 킷 폴더 {src} 를 가리키는 링크라 복사하지 않습니다(킷 파일을 그대로 씀)")
    return True


def copy_claude_skills(claude):
    for skill in SKILLS:
        dst = claude / "skills" / skill
        if linked_to_kit(KIT / "skills" / skill, dst):
            continue
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(KIT / "skills" / skill / "SKILL.md", dst / "SKILL.md")
        print(f"Installed: {dst}")


def old_hook_files(claude):
    folder = claude / "hooks"
    return sorted(p for p in folder.glob("brain*.py") if p.is_file()) if folder.is_dir() else []


def skill_targets(claude, home, codex=False, antigravity=False):
    targets = [claude / "skills" / SKILL]
    if codex:  # Codex 사용자 스킬 폴더
        targets.append(home / ".agents" / "skills" / SKILL)
    if antigravity:  # Antigravity 사용자 스킬 폴더
        targets.append(home / ".gemini" / "config" / "skills" / SKILL)
    return targets


def same_dir(a, b):
    try:
        return Path(a).expanduser().resolve() == Path(b).expanduser().resolve()
    except OSError:
        return False


def copy_skill(dst):
    src = KIT / "skills" / SKILL
    if linked_to_kit(src, dst):
        return
    for path in sorted(src.rglob("*")):
        rel = path.relative_to(src)
        if not path.is_file() or path.name in SKIP_NAMES or "__pycache__" in rel.parts:
            continue
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dst / rel)
    print(f"Installed: {dst}")


def main():
    ap = argparse.ArgumentParser(description="세컨드 브레인 설치(second-brain 스킬, Claude Code hook·전용 스킬·settings.json·CLAUDE.md)")
    ap.add_argument("action", choices=("install", "remove"))
    ap.add_argument("--python", default="python", help='hook 을 돌릴 명령(기본 python, macOS·Linux 는 보통 python3)')
    ap.add_argument("--claude-dir", default=str(Path.home() / ".claude"),
                    help="Claude Code 설정 폴더(기본 ~/.claude). 설치 스크립트는 $HOME/.claude 를 넘긴다")
    ap.add_argument("--home", default=str(Path.home()), help="Codex·Antigravity 스킬 폴더의 기준 홈 폴더(기본 ~)")
    ap.add_argument("--codex", action="store_true", help="second-brain 스킬을 ~/.agents/skills 에도 복사")
    ap.add_argument("--antigravity", action="store_true", help="second-brain 스킬을 ~/.gemini/config/skills 에도 복사")
    ap.add_argument("--all", action="store_true", help="--codex --antigravity 와 같다(Claude Code 는 늘 설치)")
    a = ap.parse_args()
    claude, home = Path(a.claude_dir), Path(a.home)
    sb_home = Path(os.environ.get("SECOND_BRAIN_HOME") or home / ".second-brain").expanduser()
    hook_dir = sb_home / "hooks"
    if a.action == "install":
        for dst in skill_targets(claude, home, a.codex or a.all, a.antigravity or a.all):
            copy_skill(dst)
        copy_hooks(hook_dir)
        copy_claude_skills(claude)
        configure_settings(claude, a.python)
        configure_claude_md(claude)
        old = old_hook_files(claude)
        if old:
            print(f"옛 hook 위치 {claude / 'hooks'} 의 brain*.py 는 더 이상 쓰지 않습니다. 지워도 됩니다(자동으로 지우지 않음).")
        if not same_dir(sb_home, Path.home() / ".second-brain"):  # 등록한 명령은 어느 PC 에서나 통하도록 $HOME/.second-brain/hooks 를 가리킨다
            print(f'주의: settings.json 의 hook 명령은 "$HOME/.second-brain/hooks/..." 를 가리키는데 hook 파일은 {hook_dir} 에 '
                  "복사했습니다. 이 위치가 실제 홈의 ~/.second-brain 이 아니면 settings.json 의 경로를 그 폴더로 직접 고치세요.")
        active = os.environ.get("CLAUDE_CONFIG_DIR")
        if active and not same_dir(claude, active):  # install 스크립트는 늘 ~/.claude 를 넘기므로 여기서 잡는다
            print(f"주의: CLAUDE_CONFIG_DIR 이 {active} 라서 Claude Code 는 방금 설치한 {claude} 를 읽지 않습니다. "
                  f'python tools/claude_setup.py install --claude-dir "{active}" 로 다시 설치하세요.')
        return
    path = claude / "settings.json"
    raw, data = load_settings(path)
    before = dump(data)
    strip_brain(data.get("hooks", {}))
    if raw is None or dump(data) == before:
        print(f"settings.json: 변경 없음 — brain hook 등록 없음 ({path})")
    else:
        save(path, raw, dump(data), "settings.json")
    print("남은 것(필요하면 직접 지운다): "
          f"{hook_dir}의 brain_common.py·brain-*.py·brain-*.log"
          + (f"(옛 위치 {claude / 'hooks'} 의 brain*.py 도)" if old_hook_files(claude) else "")
          + f", {claude / 'skills'}의 inbox·init-project, "
          f"{sb_home / 'state'}(대기열·상태), "
          f"{claude / 'CLAUDE.md'}의 {BLOCK_START} ~ {BLOCK_END} 구역(승인한 규칙이 들어 있어 자동으로 지우지 않는다)")
    copies = [str(p) for p in skill_targets(claude, home, True, True) if p.is_dir()]
    if copies:  # remove 는 hook 등록만 뺀다. 스킬 사본은 Codex·Antigravity 것도 직접 지운다
        print(f"second-brain 스킬 사본(스킬까지 모두 지울 때): {', '.join(copies)}")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    main()
