"""SessionStart hook — stdout 은 세션 맥락에 들어간다. 필요할 때만 `[brain] ...` 안내 줄을 낸다(종류마다 하루 한 번).

- 인박스에 dream 제안(type: dream)이 있으면 /inbox(Codex 는 $inbox)를 권한다.
- 인박스 점검 결과(type: check)의 `## 결정 대기`에 미처리 항목이 있으면 /inbox(Codex 는 $inbox)를 권한다(`→ 보류` 항목은 세지 않는다).
  이 hook 은 Claude Code·Codex 어느 쪽에서 도는지 모르므로 안내 문구에 두 이름을 같이 적는다.
- 99_System/브레인 로그.md 의 마지막 lint 가 7일을 넘었으면(한 번도 없었으면 포함) 점검을 권한다
  (앞선 점검 결과가 남아 있으면 그것부터 처리하라고 덧붙인다).
- 요약 도구(config "model_backend": claude·codex) 로그인이 풀려 일지·dream 이 멈춰 있거나, 대기열이 2일 넘게 막혀 있으면 알린다.
  claude 로그인(또는 claude-token 의 토큰)이 끝나 가면 멈추기 전에 미리 알린다(LOGIN_WARN_DAYS 전부터).
- 세션 시작 때 `sb rules check --fix --quiet` 로 규칙 사본을 원본대로 맞추고, 바꿨거나 문제가 있으면 알린다(문제는 하루 한 번).
- 볼트를 설정했는데 찾지 못하거나 config.json·일지 상태 파일이 깨졌으면 알린다(볼트가 없어도 로그인·대기열 안내는 낸다).
무인 세션(CLAUDE_CODE_SESSION_ATTENDED=0 — 헤드리스, CLAUDE_CODE_HOST_SCHEDULED_RUN=1 — 데스크톱 예약 작업)에서는
아무것도 내지 않고 '하루 한 번' 표시도 쓰지 않는다(아침 루틴이 사용자 몫의 알림을 먼저 써 버리지 않게).
"""
import os
import sys

if os.environ.get("BRAIN_JOURNAL"):
    sys.exit(0)

import datetime as dt  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402

import brain_common as bc  # noqa: E402

NAME = "lint-reminder"
LOG_NOTE = ("99_System", "브레인 로그.md")
LOGIN_WARN_DAYS = 7
NEW_TOKEN = "claude setup-token 으로 토큰을 새로 받아 키트 폴더의 python tools/setup.py token 으로 넣어"
LOGIN_EARLY_DAYS = 3  # 로그인은 적힌 때보다 사흘까지 일찍 끝날 수 있다(`claude auth status --text` 의 between … and …)


def dream_files(v):
    found = []
    for p in sorted((v / "00_Inbox").glob("*.md")):
        try:
            head = p.read_text(encoding="utf-8", errors="replace")[:300]
        except OSError:
            continue
        if re.search(r"^type:\s*dream\s*$", head, re.M):
            found.append(p.stem)
    return found


def check_pending(v):
    """인박스 점검 결과(type: check)의 `## 결정 대기` 절에 남은 `- [ ]` 항목 수와 파일 이름(`→ 보류` 항목은 세지 않음)."""
    files, count = [], 0
    for p in sorted((v / "00_Inbox").glob("*.md")):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if not re.search(r"^type:\s*check\s*$", text[:300], re.M):
            continue
        section = re.search(r"^## 결정 대기[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
        n = sum("→ 보류" not in s for s in re.findall(r"^- \[ \].*$", section[1], re.M)) if section else 0
        if n:
            files.append(p.stem)
            count += n
    return files, count


def last_lint(v):
    try:
        text = (v.joinpath(*LOG_NOTE)).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    dates = re.findall(r"^## \[(\d{4}-\d{2}-\d{2})\] lint\b", text, re.M)
    return dt.date.fromisoformat(max(dates)) if dates else None


def vault_notices(v, today, shown):
    lines = []
    dreams = dream_files(v)
    if dreams and shown.get("dream") != today.isoformat():
        lines.append(f'[brain] 인박스에 dream 규칙 제안 파일 {len(dreams)}개가 승인을 기다린다({", ".join(dreams[:3])}). '
                     f'첫 답 끝에 "dream 규칙 제안이 {len(dreams)}건 있습니다. /inbox(Codex 는 $inbox)로 볼까요?" 를 한 줄로 제안할 것.')
        shown["dream"] = today.isoformat()

    check_files, check_count = check_pending(v)
    if check_count and shown.get("check") != today.isoformat():
        lines.append(f'[brain] 인박스 점검 결과({", ".join(check_files[:2])})에 결정 대기 {check_count}건이 남아 있다. '
                     f'첫 답 끝에 "점검 결과 결정 대기가 {check_count}건 있습니다. /inbox(Codex 는 $inbox)로 볼까요?" 를 한 줄로 제안할 것.')
        shown["check"] = today.isoformat()

    last = last_lint(v)
    if (last is None or (today - last).days > 7) and shown.get("lint") != today.isoformat():
        since = "한 번도 하지 않았다" if last is None else f"마지막 점검 {last} ({(today - last).days}일 전)"
        first = f" 앞선 점검 결과의 결정 대기 {check_count}건을 /inbox(Codex 는 $inbox)로 먼저 처리하라고 함께 권할 것." if check_count else ""
        lines.append(f'[brain] 세컨드 브레인 점검(lint)을 {since}. '
                     f'첫 답 끝에 "세컨드 브레인 점검을 할까요?" 를 한 줄로 제안할 것.{first}')
        shown["lint"] = today.isoformat()
    return lines


def login_notice(today, shown):
    """요약용 claude 로그인이 곧 끝나면 안내 한 줄. 터미널 로그인은 쓰고 있어도 늘어나지 않아, 두면 그날부터 일지·dream 이 멈춘다."""
    end = None if bc.CFG.get("model_backend") == "codex" else bc.claude_login_end()
    if end and end < bc.now():  # 이미 다시 로그인했거나(적힌 것이 낡음), 정말 끝났으면 다음 요약이 실패해 '풀렸다'는 안내가 나온다
        end = None
    until = (end - dt.timedelta(days=LOGIN_EARLY_DAYS)).date() if end else None
    if not until or (until - today).days > LOGIN_WARN_DAYS or shown.get("login_end") == today.isoformat():
        return []
    shown["login_end"] = today.isoformat()
    what, how = ("토큰", NEW_TOKEN) if bc.claude_token() else ("로그인", "터미널에서 claude auth login 을 한 번 해")
    when = f"{until.month}월 {until.day}일 전에" if until > today else "되도록 오늘"
    return [f'[brain] 세션 일지·dream 요약용 claude {what}이 {until} 부터 {end:%Y-%m-%d} 사이에 끝난다(쓰고 있어도 늘어나지 않는다). '
            f'첫 답 끝에 "요약용 {what}이 곧 끝납니다. {when} {how} 주세요." 를 한 줄로 알릴 것.']


def rules_notices(today, shown):
    """`sb rules check --fix --quiet` — 사본이 원본과 달라졌으면 고치고 알린다. 실패해도 세션을 막지 않는다(로그만)."""
    r = bc.sb_run("rules", "check", "--fix", "--quiet", timeout=8)
    if r is None:
        return []
    out = [ln.strip() for text in (r.stdout, r.stderr) for ln in (text or "").splitlines() if ln.strip()]
    lines = [ln if ln.startswith("[brain] ") else f"[brain] {ln}" for ln in out][:3]
    if r.returncode != 0 and lines:
        bc.log(NAME, f"규칙 사본 확인 종료 코드 {r.returncode}: {' | '.join(lines)}")
        if shown.get("rules") == today.isoformat():
            return []
        shown["rules"] = today.isoformat()
    return lines


def main():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig") or "{}")
    except (OSError, ValueError):
        data = {}
    attended = os.environ.get("CLAUDE_CODE_SESSION_ATTENDED")
    scheduled = os.environ.get("CLAUDE_CODE_HOST_SCHEDULED_RUN")
    if attended == "0" or scheduled == "1":
        bc.log(NAME, f"무인 세션 — 안내 없음 (attended={attended} scheduled={scheduled} source={data.get('source')})")
        return
    today = bc.now().date()
    shown = bc.load_state("remind")
    lines = []

    problem = bc.vault_problem()
    if problem and shown.get("vault") != today.isoformat():
        lines.append(f'[brain] 세컨드 브레인 볼트를 찾지 못해 세션 일지·dream 이 멈춰 있다({problem}). '
                     f'첫 답 끝에 "세컨드 브레인 볼트를 찾지 못해 자동 기록이 멈춰 있습니다." 를 이유와 함께 한 줄로 알릴 것.')
        shown["vault"] = today.isoformat()

    try:
        bc.load_state("journal", strict=True)
    except ValueError as e:  # 깨진 파일은 그대로 두고 일지가 멈춘다. 대기열이 비어 있으면 아래 안내도 나오지 않는다
        if shown.get("state") != today.isoformat():
            lines.append(f'[brain] 세션 일지 상태 파일({bc.STATE / "journal.json"})이 깨져 세션 일지가 멈춰 있다({e}). '
                         f'첫 답 끝에 "세션 일지 상태 파일이 깨져 자동 기록이 멈춰 있습니다." 를 경로와 함께 한 줄로 알릴 것.')
            shown["state"] = today.isoformat()
    except OSError:
        pass  # 잠깐 잡혀 있는 것이다

    v = bc.vault()
    if v:
        lines += vault_notices(v, today, shown)

    auth = bc.load_state("auth")
    pending = len(bc.queue_items())
    codex = bc.CFG.get("model_backend") == "codex"
    failed = auth.get("failed_at") and not bc.token_changed_since(auth["failed_at"])
    # 새 토큰을 막 넣었다: 이 세션의 dream 이 곧 불러 본다. 하루가 지나도 그대로면 아래 '2일 넘게'로 알린다
    fresh = auth.get("failed_at") and bc.token_changed_since((bc.now() - dt.timedelta(days=1)).isoformat())
    if failed and shown.get("auth") != today.isoformat():
        if codex:
            lines.append(f'[brain] 세션 일지·dream 요약용 codex CLI 로그인이 풀려 있어(대기 {pending}건) 자동 기록이 멈춰 있다. '
                         f'첫 답 끝에 "터미널에서 codex login 을 한 번 하시거나 Codex 앱에서 다시 로그인해 주시면 세션 일지와 dream 이 다시 쌓입니다." 를 한 줄로 알릴 것.')
        elif bc.claude_token():  # 토큰이 저장된 로그인보다 먼저 쓰여서 claude auth login 만으로는 풀리지 않는다
            lines.append(f'[brain] 세션 일지·dream 요약용 토큰({bc.TOKEN_FILE})이 끝났거나 맞지 않아(대기 {pending}건) 자동 기록이 멈춰 있다. '
                         f'첫 답 끝에 "터미널에서 {NEW_TOKEN} 주시거나, 그 파일을 지우고 claude auth login 을 해 주시면 '
                         f'세션 일지와 dream 이 다시 쌓입니다." 를 한 줄로 알릴 것.')
        else:
            lines.append(f'[brain] 세션 일지·dream 요약용 claude CLI 로그인이 풀려 있어(대기 {pending}건) 자동 기록이 멈춰 있다. '
                         f'첫 답 끝에 "터미널에서 claude auth login 을 한 번 해 주시면 세션 일지와 dream 이 다시 쌓입니다'
                         f'(다시 끊기지 않게 하려면 키트 README 의 1년짜리 토큰)." 를 한 줄로 알릴 것.')
        shown["auth"] = today.isoformat()
    elif pending and not failed and not fresh and bc.oldest_queue_age_days() >= 2 and shown.get("stuck") != today.isoformat():
        lines.append(f'[brain] 세션 일지 대기열 {pending}건이 2일 넘게 처리되지 않았다. '
                     f'첫 답 끝에 "세션 일지 요약이 멈춰 있습니다. {bc.LOG_DIR / "brain-journal.log"} 를 확인할까요?" 를 한 줄로 제안할 것.')
        shown["stuck"] = today.isoformat()

    if not failed:
        lines += login_notice(today, shown)
    lines += rules_notices(today, shown)

    if lines:
        print("\n".join(lines))
        bc.save_state("remind", shown, wait=1)  # SessionStart hook 안이다: 오래 기다리지 않는다
        bc.log(NAME, f"안내 {len(lines)}줄 (attended={attended} scheduled={scheduled} source={data.get('source')})")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001 — hook 실패가 세션 시작을 방해하지 않게
        bc.log(NAME, f"오류: {type(e).__name__}: {e}")
    sys.exit(0)
