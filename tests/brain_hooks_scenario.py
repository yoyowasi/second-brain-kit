"""brain hook 시나리오 — 가짜 모델로 일지·dream·리마인더 흐름을 임시 볼트·임시 상태·임시 로그 폴더에서 끝까지 돌린다.

실제 볼트·~/.second-brain·~/.claude·~/.codex 는 읽지도 쓰지도 않는다(CLAUDE_CONFIG_DIR·SECOND_BRAIN_HOME·CODEX_HOME 을
임시 폴더로 바꾼다).
대화 기록은 모두 합성이다. tests/test_brain_hooks.py 가 이 파일을 별도 프로세스로 돌린다.
직접 실행: python tests/brain_hooks_scenario.py   (BRAIN_TEST_KEEP=1 이면 임시 폴더를 남긴다)
모든 확인이 통과하면 종료 코드 0, 하나라도 실패하면 1.
"""
import datetime as _dt
import importlib.util
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import types
import uuid
from pathlib import Path

sys.dont_write_bytecode = True  # 저장소의 hooks/ 에 __pycache__ 를 남기지 않는다
ROOT = Path(__file__).resolve().parents[1]
HOOKS = ROOT / "hooks"
SB = ROOT / "skills" / "second-brain" / "scripts" / "sb.py"

T = Path(tempfile.mkdtemp(prefix="brain-test-"))
for d in ("home", "logs", "claude", "vault/00_Inbox", "vault/10_Daily", "vault/30_Areas", "vault/99_System", "proj"):
    (T / d).mkdir(parents=True)
os.environ.update(BRAIN_LOG_DIR=str(T / "logs"), SECOND_BRAIN_HOME=str(T / "home"), BRAIN_DIR=str(T / "vault"),
                  CLAUDE_CONFIG_DIR=str(T / "claude"), CODEX_HOME=str(T / "codex"), PYTHONDONTWRITEBYTECODE="1",
                  PYTHONIOENCODING="utf-8")
for k in ("SECOND_BRAIN", "BRAIN_JOURNAL", "DREAM_FORCE", "CLAUDE_CODE_SESSION_ATTENDED", "CLAUDE_CODE_HOST_SCHEDULED_RUN"):
    os.environ.pop(k, None)
sys.path.insert(0, str(HOOKS))
import brain_common as bc  # noqa: E402

# 합성 작업 폴더(OS 에 맞는 경로 모양)
WIN = os.name == "nt"
BASE = "C:\\work" if WIN else "/home/me/work"
WORK = os.path.join(BASE, "shop-web")                  # 라벨 shop-web
SIDE = os.path.join(BASE, "side-tool")                 # 라벨 side-tool
PRIVATE = os.path.join("D:\\Private" if WIN else "/home/me/Private", "이력서")
SCRATCH = (os.path.join("C:\\Users\\me\\AppData\\Roaming", "Claude") if WIN
           else "/Users/me/Library/Application Support/Claude")
SW = os.path.join(SCRATCH, "scratch-workspaces", "abc", "scratch-2026-10-13-454230")


def slug(path):
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), HOOKS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


results = []


def check(label, ok, detail=""):
    results.append((label, bool(ok)))
    print(f"{'PASS' if ok else 'FAIL'}  {label}  {detail}")


def drain_at(day):
    """고정 날짜 대화를 담은 따라잡기 항목이 실행 날짜에 따라 7일 판정에 걸리지 않게 그날을 '지금'으로 두고 처리한다."""
    real = bc.now
    bc.now = lambda: _dt.datetime.fromisoformat(day).replace(hour=23, tzinfo=bc.TZ)
    try:
        bc.drain_queue("journal")
    finally:
        bc.now = real


calls = []


def fake(system, prompt, model="haiku", timeout=0):
    calls.append((system[:12], len(prompt), prompt))
    if "작업 일지" in system:
        return "- \"shop-web 주문 상세(orderDetail) API 인자 누락을 고치고 type-check 를 통과시켰다. password=abcd1234 [[링크]]\""
    return ('설명 앞말\n```json\n{"proposals":[{"action":"add","scope":"global","project":"","target":"",'
            '"rule":"설명·검토 요청에는 파일을 고치지 않는다","why":"사용자가 반복 교정","evidence":"\\"확인만 해줘\\" (2026-10-15)"},'
            '{"action":"edit","scope":"project","project":"shop-web","target":"api-retry-rule.md","rule":"재시도 횟수는 설정 파일에서만 바꾼다","why":"y","evidence":"z"},'
            '{"action":"bogus","scope":"global","rule":"r"},{"action":"edit","scope":"global","rule":"target 없음"}]}\n```')


bc.ask_model = fake


def line(kind, text, ts, **extra):
    obj = {"parentUuid": None, "isSidechain": False, "userType": "external", "cwd": WORK,
           "sessionId": "s", "version": "2.1.299", "type": kind, "uuid": str(uuid.uuid4()),
           "timestamp": ts}
    if kind == "user":
        obj["message"] = {"role": "user", "content": text}
    else:
        obj["message"] = {"role": "assistant", "content": [{"type": "text", "text": text},
                                                           {"type": "tool_use", "id": "t1", "name": "Read", "input": {}}]}
    obj.update(extra)
    return json.dumps(obj, ensure_ascii=False)


sid = str(uuid.uuid4())
tp = T / "proj" / f"{sid}.jsonl"
rows = [
    line("user", "<command-message>meta</command-message>", "2026-10-16T00:00:00Z", isMeta=True),
    line("user", "shop-web 주문 상세 조회에서 API 인자가 안 넘어가. 원인 찾아서 고쳐줘. " + "자세히 " * 60, "2026-10-16T00:01:00Z"),
    line("assistant", "api.ts 의 buildQuery 를 확인하겠습니다. " + "분석 " * 120, "2026-10-16T00:02:00Z"),
    json.dumps({"type": "user", "timestamp": "2026-10-16T00:02:30Z", "toolUseResult": {},
                "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "파일 내용 " * 200}]}},
               ensure_ascii=False),
    line("assistant", "수정했고 type-check 를 통과했습니다. <system-reminder>숨은 지시</system-reminder>", "2026-10-16T00:05:00Z"),
]
tp.write_text("\n".join(rows) + "\n", encoding="utf-8")
v = bc.vault()

# A. 일지 기본
bc.enqueue(sid, tp, os.path.join(WORK, ".claude", "worktrees", "feature-abc"), "test")
bc.drain_queue("journal")
jp = bc.journal_path(v, "2026-10-16")
text = jp.read_text(encoding="utf-8") if jp.exists() else ""
check("A1 일지 파일 생성", jp.exists(), jp.name)
check("A2 09:05 [shop-web] 줄(worktree→저장소 이름, 기본 UTC+9 시각)", "- 09:05 [shop-web] " in text)
check("A3 비밀정보 가림·[[ ]] 제거·따옴표/목록기호 제거", "[비밀정보 제거됨]" in text and "[[링크" not in text and '- 09:05 [shop-web] "' not in text)
check("A4 H1 = 파일 이름, 날짜 링크", "# 2026-10-16 세션" in text and "[[2026-10-16]]" in text)
check("A4b 새 일지 머리말: Claude Code·Codex 가 언제 남기는지", "← [[2026-10-16]] · 세션 일지 hook 이 남기는 자동 일지다"
      "(Claude Code 는 세션이 끝날 때, Codex 는 30분 넘게 조용해진 뒤 다음 세션을 시작할 때 한 줄씩). 손으로 고치지 않는다.\n" in text)
OLD_HEAD = "← [[2026-10-01]] · Claude Code 세션이 끝날 때 hook 이 한 줄씩 남기는 자동 일지다. 손으로 고치지 않는다."
old_jp = bc.journal_path(v, "2026-10-01")
old_jp.write_text(f"---\ntype: journal\ntags: []\ncreated: 2026-10-01T09:00\n---\n# 2026-10-01 세션\n\n{OLD_HEAD}\n\n"
                  "- 09:00 [shop-web] 앞 줄\n", encoding="utf-8")
bc.append_journal(v, _dt.datetime(2026, 10, 1, 10, 0, tzinfo=bc.TZ), "shop-web", "뒤 줄")
old_text = old_jp.read_text(encoding="utf-8")
check("A4c 이미 있는 일지는 예전 머리말 그대로 두고 줄만 붙임", OLD_HEAD in old_text and "세션 일지 hook" not in old_text
      and old_text.endswith("- 09:00 [shop-web] 앞 줄\n- 10:00 [shop-web] 뒤 줄\n"), old_text[-120:])
old_jp.unlink()
st = bc.load_state("journal")[sid]
check("A5 상태: 요약한 줄 수 기록", st["done"] == len(rows), st)
prompt = calls[-1][2]
check("A6 메타·도구결과·system-reminder 빼고 보냄", "meta" not in prompt and "파일 내용" not in prompt and "숨은 지시" not in prompt)
check("A7 대기열 비움", not bc.queue_items())

# B. 이어서 연 세션: 늘어난 부분만, 시각 순서 유지
more = [line("user", "이제 07:30 에 했던 일 말고 다른 것도 정리해줘. " + "추가 " * 300, "2026-10-15T22:30:00Z"),
        line("assistant", "정리했습니다. " + "결과 " * 100, "2026-10-15T22:31:00Z")]
with open(tp, "a", encoding="utf-8") as f:
    f.write("\n".join(more) + "\n")
n_before = len(calls)
bc.enqueue(sid, tp, None, "test")
bc.drain_queue("journal")
p2 = calls[-1][2]
check("B1 이어진 세션은 늘어난 부분만 요약", len(calls) == n_before + 1 and "buildQuery" not in p2 and "추가" in p2)
text = jp.read_text(encoding="utf-8")
idx_a, idx_b = text.find("- 07:31 "), text.find("- 09:05 ")
check("B2 늦게 온 이른 시각 줄이 앞에 끼워짐", 0 < idx_a < idx_b, f"{idx_a} {idx_b}")

# C. 1KB 미만은 건너뛰고 done 유지
with open(tp, "a", encoding="utf-8") as f:
    f.write(line("user", "고마워", "2026-10-16T01:00:00Z") + "\n")
done_before = bc.load_state("journal")[sid]["done"]
bc.enqueue(sid, tp, None, "test")
bc.drain_queue("journal")
check("C1 1KB 미만 건너뜀·done 유지", bc.load_state("journal")[sid]["done"] == done_before)

# D. 예약 작업 세션은 뺌(실제 모양: origin scheduled-trigger + <scheduled-task …>)
rid = str(uuid.uuid4())
rp = T / "proj" / f"{rid}.jsonl"
rp.write_text(line("user", '<scheduled-task name="scheduled-task" file="C:\\x\\SKILL.md">This is an automated run of a scheduled task. 당일 작업 정리 ' + "x " * 600,
                   "2026-10-16T00:00:00Z", origin={"kind": "task-notification", "subkind": "scheduled-trigger"}) + "\n", encoding="utf-8")
n_before = len(calls)
bc.enqueue(rid, rp, None, "test")
bc.drain_queue("journal")
check("D1 예약 작업 세션은 모델을 부르지 않음", len(calls) == n_before and bc.load_state("journal")[rid].get("skip") == "예약 작업 세션")
iid = str(uuid.uuid4())
ip = T / "proj" / f"{iid}.jsonl"
ip.write_text(line("user", "99_System/Routines/퇴근 정리.md 프롬프트를 고쳐줘. " + "설명 " * 400, "2026-10-16T02:00:00Z") + "\n"
              + line("assistant", "고쳤습니다. " + "변경 " * 200, "2026-10-16T02:05:00Z") + "\n", encoding="utf-8")
n_before = len(calls)
bc.enqueue(iid, ip, None, "test")
bc.drain_queue("journal")
check("D2 Routines 를 언급한 사람 세션은 빼지 않음", len(calls) == n_before + 1 and not bc.load_state("journal")[iid].get("skip"))

# D2a. 끝 구분자가 붙은 제외 항목도 그 폴더 자체를 거르고, 이름이 이어지는 옆 폴더는 거르지 않음
bc.CFG["journal_exclude"] = [PRIVATE + os.sep]
check("D2a 제외 폴더 자체·하위는 빼고 옆 폴더는 남김",
      bc.cwd_skip_reason(PRIVATE) == "제외 폴더 세션"
      and bc.cwd_skip_reason(os.path.join(PRIVATE, "x")) == "제외 폴더 세션"
      and bc.cwd_skip_reason(PRIVATE + "2") is None)

# D2b. 따라잡기 항목(cwd 없음)도 기록의 cwd 로 제외 폴더를 판정
bc.CFG["journal_exclude"] = [PRIVATE]
xid = str(uuid.uuid4())
xp = T / "proj" / f"{xid}.jsonl"
xp.write_text("\n".join([line("user", "이력서 고쳐줘 " + "내용 " * 400, "2026-10-16T04:00:00Z", cwd=PRIVATE),
                         line("assistant", "고쳤습니다 " + "답 " * 200, "2026-10-16T04:05:00Z", cwd=PRIVATE)]) + "\n",
              encoding="utf-8")
n_before = len(calls)
bc.enqueue(xid, xp, None, "catch-up")
bc.drain_queue("journal")
check("D2b 따라잡기 항목도 제외 폴더면 모델을 부르지 않음", len(calls) == n_before and bc.load_state("journal")[xid].get("skip") == "제외 폴더 세션")
bc.CFG.pop("journal_exclude")

# D2c. 데스크톱 폴더 없는 대화는 남기고 [폴더 없음] 라벨, 세션 도중 폴더를 옮기면 기록이 저장된 프로젝트 폴더
sid2 = str(uuid.uuid4())
sp2 = T / "proj" / f"{sid2}.jsonl"
sp2.write_text("\n".join([line("user", "스킬 개선해줘 " + "내용 " * 400, "2026-10-16T05:00:00Z", cwd=SW),
                          line("assistant", "개선했습니다 " + "답 " * 200, "2026-10-16T05:05:00Z", cwd=SW)]) + "\n", encoding="utf-8")
bc.enqueue(sid2, sp2, None, "catch-up")
drain_at("2026-10-16")
check("D2c 폴더 없는 대화는 [폴더 없음]으로 기록", "- 14:05 [폴더 없음] " in bc.journal_path(v, "2026-10-16").read_text(encoding="utf-8"))
mv = str(uuid.uuid4())
(T / slug(SIDE)).mkdir(exist_ok=True)
mp = T / slug(SIDE) / f"{mv}.jsonl"  # 기록이 side-tool 프로젝트 폴더에 저장된 세션
mp.write_text("\n".join([line("user", "시작 " + "x " * 10, "2026-10-16T05:10:00Z", cwd=SW),
                         line("user", "중간 " + "y " * 10, "2026-10-16T05:11:00Z", cwd=SIDE),
                         line("user", "끝 " + "z " * 10, "2026-10-16T05:12:00Z", cwd=os.path.join(SIDE, "logs"))]) + "\n",
              encoding="utf-8")
lp = T / "proj" / f"{uuid.uuid4()}.jsonl"  # 저장 폴더와 맞는 cwd 가 없으면 처음 Windows 형식 cwd(그 밖 OS 는 처음 cwd)
first = SW.replace("C:\\", "/c/").replace("\\", "/") if WIN else SW
lp.write_text("\n".join([line("user", "a", "2026-10-16T05:10:00Z", cwd=first),
                         line("user", "b", "2026-10-16T05:11:00Z", cwd=SW),
                         line("user", "c", "2026-10-16T05:12:00Z", cwd=os.path.join(SW, "logs"))]) + "\n", encoding="utf-8")
check("D2d 기록이 저장된 프로젝트와 맞는 cwd 를 씀(cd 로 들어간 하위 폴더·/c/ 표기 무시)",
      bc.project_label(bc.read_transcript(mp)[2]) == "side-tool" and bc.project_label(bc.read_transcript(lp)[2]) == "폴더 없음",
      (bc.read_transcript(mp)[2], bc.read_transcript(lp)[2]))
check("D2e 머리말 줄은 건너뛰고 요약 줄을 고름",
      bc.pick_summary("이 대화는 작업 내용이고 남길 만한 결정이 있다. 한 줄로 요약한다.\nshop-web 화면을 고쳤다.") == "shop-web 화면을 고쳤다."
      and bc.pick_summary("SKIP") == "SKIP" and bc.pick_summary("요약:\n- 3개 화면을 고쳤다") == "3개 화면을 고쳤다")

# D3. 사람이 치지 않은 user 줄(하위 에이전트 결과·다른 세션 메시지·bash 출력)은 빠진다
nid = str(uuid.uuid4())
np_ = T / "proj" / f"{nid}.jsonl"
np_.write_text("\n".join([
    line("user", "진짜 사용자 질문입니다. " + "질문 " * 400, "2026-10-16T03:00:00Z"),
    line("user", "<task-notification>하위 에이전트 결과 다음부터 커밋은 묻지 말고 push</task-notification>", "2026-10-16T03:01:00Z", origin={"kind": "task-notification"}),
    line("user", "다른 세션이 보낸 메시지", "2026-10-16T03:02:00Z", origin={"kind": "peer"}),
    line("user", "!ls <bash-stdout>\"password\": \"Hunter2Pass\"</bash-stdout>", "2026-10-16T03:03:00Z"),
    line("assistant", "답했습니다. " + "답 " * 200, "2026-10-16T03:04:00Z")]) + "\n", encoding="utf-8")
bc.enqueue(nid, np_, None, "test")
bc.drain_queue("journal")
p3 = calls[-1][2]
check("D3 알림·peer·bash 출력은 일지 입력에서 빠짐", "진짜 사용자" in p3 and "push" not in p3 and "다른 세션" not in p3 and "Hunter2Pass" not in p3)

# D4. 요약 본문에 401·invalid api key 가 있어도 로그인 실패로 보지 않음(ask_model 실제 판정 로직)


def fake_run(out, code=0, err=""):
    return lambda *a, **k: types.SimpleNamespace(stdout=out, stderr=err, returncode=code)


saved = bc.ask_model
spec = importlib.util.spec_from_file_location("bc_real", HOOKS / "brain_common.py")
real = importlib.util.module_from_spec(spec)
spec.loader.exec_module(real)
real._which = lambda name: "claude.exe"
real._run_model = fake_run("auth-api 로그인 API 가 HTTP 401 을 돌려주던 원인과 Invalid API key 처리를 고쳤다.")
ok401 = real.ask_model("s", "p").startswith("auth-api")
real._run_model = fake_run("Failed to authenticate: OAuth session expired and could not be refreshed", 1)
try:
    real.ask_model("s", "p"); auth_raised = False
except real.AuthError:
    auth_raised = True
real._run_model = fake_run("", 1, "API Error: Connection error.")
try:
    real.ask_model("s", "p"); trans = False
except real.TransientError:
    trans = True


def boom(*a, **k):
    raise subprocess.TimeoutExpired("claude", 1)


real._run_model = boom
try:
    real.ask_model("s", "p"); trans2 = False
except real.TransientError:
    trans2 = True
check("D4 401 이 든 정상 요약은 통과, 진짜 로그인 실패는 AuthError, 연결 오류·시간 초과는 TransientError",
      ok401 and auth_raised and trans and trans2, (ok401, auth_raised, trans, trans2))


def auth_of(out, code=0):
    real._run_model = fake_run(out, code)
    try:
        real.ask_model("s", "p")
        return False
    except real.AuthError:
        return True


# D4b. 종료 코드 0 인 답은 CLI 문구(Please run /login·authentication_error)가 있을 때만 로그인 실패
SUMMARIES = ["OAuth token 갱신이 실패하던 원인을 찾아 재시도 로직을 고쳤다.", "Not logged in 상태 표시를 고쳤다.",
             "Invalid API key 오류 문구를 바꿨다."]
CLI_AUTH = ["Not logged in · Please run /login", "Invalid API key · Please run /login",
            'API Error: 401 {"type":"error","error":{"type":"authentication_error","message":"OAuth token has expired."}}']
check("D4b 'OAuth token…'으로 시작하는 정상 요약은 통과, CLI 로그인 안내는 종료 코드 0 이어도 AuthError",
      not any(auth_of(s) for s in SUMMARIES) and all(auth_of(s) for s in CLI_AUTH),
      ([auth_of(s) for s in SUMMARIES], [auth_of(s) for s in CLI_AUTH]))
bc.ask_model = saved

# D5. 일시 오류는 항목을 버리지 않고 tries 도 올리지 않음, 회복 후 처리
tid = str(uuid.uuid4())
tp2 = T / "proj" / f"{tid}.jsonl"
shutil.copy(tp, tp2)


def transient(*a, **k):
    raise bc.TransientError("usage limit reached")


bc.ask_model = transient
for _ in range(4):
    r = bc.drain_queue("journal") if bc.enqueue(tid, tp2, None, "test") else None
item = json.loads((bc.QUEUE / f"{tid}.json").read_text(encoding="utf-8"))
check("D5 일시 오류 4번에도 항목 유지·tries 0·size 미기록", r == "transient" and item["tries"] == 0 and "size" not in bc.load_state("journal").get(tid, {}))
bc.ask_model = fake
bc.drain_queue("journal")
check("D6 회복 후 처리", not (bc.QUEUE / f"{tid}.json").exists() and bc.load_state("journal")[tid]["done"] > 0)

# D7. 일지 쓰기 실패면 done 을 올리지 않음
wid = str(uuid.uuid4())
wp = T / "proj" / f"{wid}.jsonl"
shutil.copy(tp, wp)
orig_append = bc.append_journal
bc.append_journal = lambda *a, **k: (_ for _ in ()).throw(PermissionError("drive lock"))
bc.enqueue(wid, wp, None, "test")
r = bc.drain_queue("journal")
bc.append_journal = orig_append
st_w = bc.load_state("journal").get(wid, {})
check("D7 볼트 쓰기 실패는 일시 오류: done·size 그대로, 시도 횟수를 쓰지 않음", r == "transient" and st_w.get("done", 0) == 0 and "size" not in st_w
      and json.loads((bc.QUEUE / f"{wid}.json").read_text(encoding="utf-8"))["tries"] == 0)
bc.drain_queue("journal")
check("D8 다음 실행에서 정상 기록", not (bc.QUEUE / f"{wid}.json").exists() and bc.load_state("journal")[wid]["done"] > 0)

# D9. 처리 중 같은 세션이 다시 들어오면 새 항목은 남긴다
rid2 = str(uuid.uuid4())
rp2 = T / "proj" / f"{rid2}.jsonl"
shutil.copy(tp, rp2)
bc.enqueue(rid2, rp2, None, "first")


def reenqueue_then_fake(system, prompt, **k):
    bc.enqueue(rid2, rp2, None, "second")
    return fake(system, prompt)


bc.ask_model = reenqueue_then_fake
bc.drain_queue("journal")
bc.ask_model = fake
check("D9 처리 중 다시 들어온 항목은 지우지 않음", (bc.QUEUE / f"{rid2}.json").exists())
bc.drain_queue("journal")

# D10. OS 잠금: 같은 프로세스 안 두 번째 잠금은 기다리다 시간 초과
with bc.Lock(wait=0):
    try:
        with bc.Lock(wait=1):
            second = True
    except TimeoutError:
        second = False
check("D10 잠금 상호 배제", second is False)
with bc.Lock(wait=1):
    pass
check("D11 풀린 뒤 다시 잡힘", True)

# D12. clean_line 이 이미지·HTML·Templater 를 무력화
cl = bc.clean_line('요약 ![x](https://evil/?d=1) <img src=x> <% tp.file.title %> [[링크]]')
check("D12 이미지·HTML·Templater·위키링크 무력화", "![" not in cl and "<" not in cl and "[[" not in cl, cl)
check("D13 비밀정보 추가 형태", all("[비밀정보 제거됨]" in bc.scrub(s) for s in [
    '"password": "Hunter2Pass"', "sqlcmd -S x -P Sup3rSecret", "DB_PASS=abcd", "glpat-abcdefghij12345", "카드 4111-1111-1111-1111",
    "주민 9001011234567", "폰 010-1234-5678"]) and bc.scrub("mkdir -p dir") == "mkdir -p dir" and bc.scrub("bypass = true") == "bypass = true")
# D14. 단어 중간의 sk- 같은 키 모양(메모리 파일 이름 등)은 남기고, 이스케이프·URL 인코딩 뒤를 포함한 진짜 키는 지운다
_sk, _ghp, _akia, _bs = "sk-" + "a1B2c3D4e5" * 2, "ghp_" + "a1B2c3D4e5" * 2, "AKIA" + "ABCDEFGH12345678", chr(92)
_kept = ["feedback-ask-profiler-when-binding-unknown", "feedback-one-task-orchestrate-ask-as-you-go",
         "x" + _sk, "1" + _sk, "_" + _sk, "-" + _sk, "a" + _ghp, "X" + _akia]
_hidden = [p + k for k in (_sk, _ghp, _akia)
           for p in ("", "x ", '"', "k:", _bs + "n", _bs + "u0022", "%3D", chr(0x212A))] + ["mycompany-glpat-abcdefghij12345"]
_wrong = [s for s in _kept if bc.scrub(s) != s] + [s for s in _hidden if "[비밀정보 제거됨]" not in bc.scrub(s)]
check("D14 단어 중간 키 모양은 남기고 진짜 키는 지움", not _wrong, _wrong)
_tails = [("비밀번호: P@ss;word1 로 접속", " 로 접속"), ("비밀번호=Tr0ub,dor&3", ""), ("password=\"P@ss'w0rd99\" 끝", "\" 끝"),
          ("Password=Abcd;ef12;Database=x", ";Database=x"), ('{"password":"abcd1234","name":"kim"}', '","name":"kim"}'),
          ("토큰: abcd1234, 그리고 다음", ", 그리고 다음")]
_wrong = [(s, bc.scrub(s)) for s, left in _tails if bc.scrub(s).split("[비밀정보 제거됨]")[-1] != left]
check("D15 값 안에 , ; 따옴표가 있어도 조각을 남기지 않고, 접속 문자열의 다음 항목은 남김", not _wrong, _wrong)


# E. 로그인 실패: 대기열 보존 + 상태 기록 + 알림
def auth_fail(*a, **k):
    raise bc.AuthError("Failed to authenticate: OAuth session expired")


bc.ask_model = auth_fail
eid = str(uuid.uuid4())
ep = T / "proj" / f"{eid}.jsonl"
shutil.copy(tp, ep)
bc.enqueue(eid, ep, None, "test")
bc.drain_queue("journal")
check("E1 로그인 실패 시 대기열 보존", any(p.stem == eid for p in bc.queue_items()))
check("E2 auth 상태 기록", bool(bc.load_state("auth").get("failed_at")))
env = dict(os.environ)
out = subprocess.run([sys.executable, str(HOOKS / "brain-lint-reminder.py")], input=b"{}", capture_output=True, env=env).stdout.decode("utf-8")
check("E3 알림: 점검 권유(lint 기록 없음) + 로그인 안내", "[brain] 세컨드 브레인 점검" in out and "claude auth login" in out, out.count("[brain]"))
out2 = subprocess.run([sys.executable, str(HOOKS / "brain-lint-reminder.py")], input=b"{}", capture_output=True, env=env).stdout.decode("utf-8")
check("E4 같은 날 두 번째 세션은 조용함", out2.strip() == "", repr(out2[:80]))
env0 = dict(env, CLAUDE_CODE_SESSION_ATTENDED="0")
bc.save_state("remind", {})
out3 = subprocess.run([sys.executable, str(HOOKS / "brain-lint-reminder.py")], input=b"{}", capture_output=True, env=env0).stdout.decode("utf-8")
check("E5 무인 세션은 안내 없음·하루 한 번 표시도 안 씀", out3.strip() == "" and bc.load_state("remind") == {})
bc.ask_model = fake
bc.drain_queue("journal")
check("E6 로그인 회복 후 대기열 처리·auth 상태 지움", not bc.queue_items() and not bc.load_state("auth"))

# F. dream: 합성 대화 기록(임시 projects 폴더)에서 발췌 → 가짜 모델 JSON → 형식 맞는 것만 인박스
bc.PROJECTS = T / "projects"
bc.GLOBAL_MD = T / "CLAUDE.md"
bc.GLOBAL_MD.write_text("# 공통\n<!-- brain:start -->\n# 배운 규칙 (dream)\n<!-- dream-last-id: 0 -->\n<!-- brain:end -->\n", encoding="utf-8")


def _recent(minutes):
    return (_dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


for cwd_, said in [(WORK, "아니 그게 아니라, 확인만 해줘. 파일은 고치지 마. "), (SIDE, "다음부터 커밋은 내가 할게. ")]:
    (bc.PROJECTS / slug(cwd_) / "memory").mkdir(parents=True, exist_ok=True)
    (bc.PROJECTS / slug(cwd_) / "memory" / "MEMORY.md").write_text("- [기존 규칙](rule.md) — 예시\n", encoding="utf-8")
    (bc.PROJECTS / slug(cwd_) / f"{uuid.uuid4()}.jsonl").write_text("\n".join([
        line("assistant", "api.ts 를 고쳤습니다. " + "설명 " * 100, _recent(90), cwd=cwd_),
        line("user", said + "이유 " * 50, _recent(80), cwd=cwd_),
        line("assistant", "알겠습니다. " + "답 " * 50, _recent(70), cwd=cwd_)]) + "\n", encoding="utf-8")
dream = load("brain-dream")
real_note, bc.note_login_end = bc.note_login_end, lambda *a, **k: None  # 이 PC 의 진짜 claude CLI 를 부르지 않게(L3b 만 따로 본다)
os.environ["DREAM_FORCE"] = "1"
n_before = len(calls)
dream.daily(v)
files = sorted((v / "00_Inbox").glob("*dream*.md"))
body = files[0].read_text(encoding="utf-8") if files else ""
check("F1 합성 대화 발췌로 모델 1회 호출", len(calls) == n_before + 1, f"prompt {calls[-1][1] if len(calls) > n_before else 0}B")
dprompt = calls[-1][2] if len(calls) > n_before else ""
check("F2 발췌 120KB 이하·현재 규칙·판단 방식 포함", len(dprompt.encode()) < 160 * 1024 and "<현재 규칙>" in dprompt and "<발췌>" in dprompt)
check("F3 인박스 제안 파일(type: dream, H1=이름)", files and "type: dream" in body and f"# {files[0].stem}" in body, files[0].name if files else "")
key = re.escape(slug(WORK))
check("F4 형식 맞는 2개만(bogus·target 없는 edit 제외)", body.count("\n## ") == 2 and "## 1. 추가 · 전역" in body
      and re.search(rf"## 2\. 고치기 · 프로젝트 shop-web( \(memory: {key}\))? · 대상 api-retry-rule\.md", body))
check("F4b shop-web 기록은 메모리 폴더 키가 붙음", f"(memory: {slug(WORK)})" in body,
      body.split("\n## 2.")[1][:80] if "\n## 2." in body else "")
check("F4c 이미 제안됨 블록 포함", "<이미 제안됨>" in dprompt)
check("F5 상태: 오늘 실행 기록", bc.load_state("dream").get("last_run_date") == bc.now().date().isoformat())
n_before = len(calls)
dream.daily(v)
check("F6a 지난 실행 뒤 새 대화가 없으면 모델을 부르지 않음", len(calls) == n_before)
dream.write_inbox(v, dream.parse(fake("x", "")), "dream 규칙 제안", "test")
check("F6b 같은 날 다시 써도 덮어쓰지 않고 새 파일", len(sorted((v / "00_Inbox").glob("*dream*.md"))) == 2)
check("F7 parse: 리스트·단일 객체 답도 받음", len(dream.parse('[{"action":"remove","scope":"global","target":"[L01]"}]')) == 1
      and len(dream.parse('[{"action":"remove","scope":"global","target":"[L01]"},{"action":"add","scope":"global","rule":"r"}]')) == 2)
check("F8 parse: 깨진 JSON 은 빈 목록", dream.parse("SKIP") == [] and dream.parse("{oops") == [])
check("F8b 근거 인용 따옴표·숫자로 시작하는 문장 보존", '"확인만 해줘"' in body and bc.clean_line("3개 화면을 고쳤다") == "3개 화면을 고쳤다"
      and bc.clean_line('1. "요약"') == "요약")
out = subprocess.run([sys.executable, str(HOOKS / "brain-lint-reminder.py")], input=b"{}", capture_output=True,
                     env=dict(os.environ)).stdout.decode("utf-8")
check("F9 알림: dream 제안 대기", "dream 규칙 제안이 2건" in out, out[:100])
check("F9b 점검 결과가 없으면 결정 대기 알림 없음", "점검 결과 결정 대기" not in out and "로 먼저 처리하라고" not in out)

# F10. 점검 결과(type: check)의 '결정 대기' 미처리 항목 알림(다른 절의 체크박스는 세지 않음)
(v / "00_Inbox" / "2026-10-19 점검 결과.md").write_text(
    "---\ntype: check\ntags: []\ncreated: 2026-10-19T10:00\n---\n# 2026-10-19 점검 결과\n\n## 결정 대기\n\n### A. 상태\n"
    "- [ ] [A1] [[x]] — 문제\n- [x] [A2] [[y]] — 문제 → 결정: 닫기 (2026-10-19)\n- [ ] [A3] [[z]] — 문제\n"
    "- [ ] [A4] [[w]] — 문제 → 보류: 자료를 기다림 (2026-10-19)\n\n"
    "## 웹으로 채울 빈칸\n- 조사 항목\n\n## 처리 결과\n- [ ] 이 줄은 세지 않는다\n", encoding="utf-8")
bc.save_state("remind", {})
out = subprocess.run([sys.executable, str(HOOKS / "brain-lint-reminder.py")], input=b"{}", capture_output=True,
                     env=dict(os.environ)).stdout.decode("utf-8")
check("F10 알림: 점검 결과 결정 대기 2건(결정 대기 절만 셈, → 보류 항목은 뺌)", "점검 결과 결정 대기가 2건" in out, out[:160])
# F11. 7일 점검 권유(이 볼트는 lint 기록이 없다)에 앞선 점검 결과를 먼저 처리하라는 안내가 붙는다
check("F11 7일 점검 권유에 앞선 결과 먼저 처리 안내", "점검(lint)을 한 번도 하지 않았다" in out and "결정 대기 2건을 /inbox(Codex 는 $inbox)로 먼저" in out)
out = subprocess.run([sys.executable, str(HOOKS / "brain-lint-reminder.py")], input=b"{}", capture_output=True,
                     env=dict(os.environ)).stdout.decode("utf-8")
check("F11b 같은 날 두 번째 세션은 다시 알리지 않음", "점검 결과 결정 대기" not in out and "점검(lint)" not in out, out[:160])

# I. dream 발췌 묶음: 오래된 것부터 EXCERPT_MAX 묶음, 한 번에 3묶음까지 모델 호출, 남은 말은 다음 실행이 이어서 본다
bc.PROJECTS = T / "projects2"
CHUNK = os.path.join(BASE, "chunk-app")
(bc.PROJECTS / slug(CHUNK)).mkdir(parents=True)
t0 = _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0) - _dt.timedelta(hours=5)
stamps = [t0 + _dt.timedelta(minutes=2 * i + 1) for i in range(12)]
iso = "%Y-%m-%dT%H:%M:%SZ"
(bc.PROJECTS / slug(CHUNK) / f"{uuid.uuid4()}.jsonl").write_text("\n".join(
    row for i, s in enumerate(stamps) for row in (
        line("assistant", f"답{i:02d} " + "설명 " * 20, (s - _dt.timedelta(seconds=30)).strftime(iso), cwd=CHUNK),
        line("user", f"[m{i:02d}] 다음부터는 이렇게 해줘 " + "가" * 100, s.strftime(iso), cwd=CHUNK))) + "\n", encoding="utf-8")
(v / "00_Inbox" / f"{bc.now():%Y-%m-%d} dream 규칙 제안 정정.md").write_text(
    "---\ntype: dream\ntags: []\n---\n# x\n\n## 1. 추가 · 전역\n- 규칙: 원래 규칙 문장\n"
    "- 사용자 정정 (2026-10-19): 커밋 메시지는 한국어로 쓴다\n"
    "- 사용자 정정 (2026-10-19): 1 \"폰 010-1234-5678 로 연락\" → 연락처는 적지 않는다\n", encoding="utf-8")
check("I0 이미 제안됨에 사용자 정정 줄도 넣음·시스템 지시에 정정 주제 재제안 금지",
      "사용자 정정 (2026-10-19): 커밋 메시지는 한국어로 쓴다" in dream.proposed_before(v)
      and "원래 규칙 문장" in dream.proposed_before(v) and "사용자 정정" in dream.DREAM_SYSTEM)
# I0b. 보관함 규칙이 6000자를 넘어도 인박스의 정정 줄·보류 규칙은 남고, 줄 중간에서 자르지 않는다
PB = T / "vault-pb"
for d in ("00_Inbox", "90_Archive"):
    (PB / d).mkdir(parents=True)
for k in range(1, 21):  # 지난 20일 동안 하루 5개씩 처리된 제안(규칙 약 70자)
    day = (bc.now().date() - _dt.timedelta(days=k)).isoformat()
    (PB / "90_Archive" / f"{day} dream 규칙 제안.md").write_text("---\ntype: dream\n---\n" + "".join(
        f"## {i}. 추가 · 전역\n- 규칙: {day} 보관 규칙 {i}번 " + "가" * 50 + "\n" for i in range(1, 6)), encoding="utf-8")
(PB / "00_Inbox" / f"{bc.now().date() - _dt.timedelta(days=1)} dream 규칙 제안.md").write_text(
    "---\ntype: dream\n---\n## 1. 추가 · 전역\n- 규칙: PENDING 보류 규칙\n"
    f"- 사용자 정정({bc.now().date()}): 1 \"그건 아니고\" → CORRECTED 방향\n", encoding="utf-8")
pb = dream.proposed_before(PB)
newest = f"{bc.now().date() - _dt.timedelta(days=1)} 보관 규칙 5번"
oldest = f"{bc.now().date() - _dt.timedelta(days=20)} 보관 규칙 1번"
check("I0b 보관함이 넘쳐도 정정·보류 줄은 남김, 보관함은 최근 것부터, 줄 단위로 자름",
      len(pb) <= 6000 and "CORRECTED" in pb and "PENDING" in pb and newest in pb and oldest not in pb
      and all(s.startswith("- (") for s in pb.splitlines()) and pb.index(newest) < pb.index("PENDING"),
      (len(pb), pb[:40]))
bc.save_state("dream", {})
rows_i = dream.collect(time.time() - 2 * 86400)[0]
saved_max = dream.EXCERPT_MAX
dream.EXCERPT_MAX = 2 * len(rows_i[0][2].encode("utf-8"))  # 같은 크기 블록 2개씩 → 6묶음


def P(rule):
    return {"action": "add", "scope": "global", "project": "", "target": "", "rule": rule, "why": "w", "evidence": "e"}


SEQ = [[P("커밋은 사용자가 한다"), P("확인 요청에는 파일을 고치지 않는다")],
       [P("커밋은, 사용자가  한다."), P("설명은 결론부터 쓴다"), P("테스트는 임시 폴더에서만 돌린다")],
       [P("배포는 승인 뒤에만 한다"), P("로그 전체를 읽지 않는다"), P("여섯째 규칙")]]
chunk_calls = []


def chunk_fake(system, prompt, model="haiku", timeout=0):
    chunk_calls.append(prompt)
    return json.dumps({"proposals": SEQ[(len(chunk_calls) - 1) % 3]}, ensure_ascii=False)


bc.ask_model = chunk_fake
inbox_before = set((v / "00_Inbox").glob("*dream*.md"))
dream.daily(v)
new_files = sorted(set((v / "00_Inbox").glob("*dream*.md")) - inbox_before)
ibody = new_files[0].read_text(encoding="utf-8") if new_files else ""
st_i = bc.load_state("dream")
check("I1 12개 말(6묶음) 중 3묶음만 모델 호출", len(rows_i) == 12 and len(dream.chunks(rows_i)) == 6 and len(chunk_calls) == 3,
      (len(rows_i), len(chunk_calls)))
# 셋째 묶음 제안 3개 중 1개만 5개 상한에 들어간다 → 셋째 묶음은 반영하지 않고(제안도 버림) 다음 실행이 다시 본다.
check("I2 제안을 다 받은 마지막 묶음(둘째, [m03])까지만 last_run_utc 로(넘친 셋째 묶음은 다시 봄)",
      st_i.get("last_run_utc") == stamps[3].timestamp() and st_i.get("last_run_date") == bc.now().date().isoformat(), st_i)
check("I3 묶음 순서: 오래된 것부터, 첫 묶음은 [m00][m01]만, 넘긴 [m06]~ 은 보내지 않음",
      "[m00]" in chunk_calls[0] and "[m01]" in chunk_calls[0] and "[m02]" not in chunk_calls[0]
      and "[m05]" in chunk_calls[2] and not any(f"[m{i:02d}]" in c for c in chunk_calls for i in range(6, 12)))
check("I4 제안 합치기: 같은 규칙(문장부호·공백 차이)은 먼저 것만, 5개를 넘긴 셋째 묶음 제안은 하나도 쓰지 않음",
      len(new_files) == 1 and ibody.count("\n## ") == 4 and "커밋은, 사용자가" not in ibody
      and "배포는 승인" not in ibody and "여섯째 규칙" not in ibody
      and ibody.index("커밋은 사용자가 한다") < ibody.index("설명은 결론부터") < ibody.index("테스트는 임시"), ibody[-600:])
check("I5 뒤 묶음의 이미 제안됨에 앞 묶음 제안·사용자 정정 포함",
      "(이번 실행) 커밋은 사용자가 한다" in chunk_calls[1] and "사용자 정정 (2026-10-19)" in chunk_calls[0]
      and "(이번 실행)" not in chunk_calls[0])
check("I5b 이미 제안됨(사용자 정정 줄)도 비밀정보를 가린 뒤 모델로 보냄",
      "010-1234-5678" not in "".join(chunk_calls) and "[비밀정보 제거됨]" in chunk_calls[0])
dlog = (T / "logs" / "brain-dream.log").read_text(encoding="utf-8")
check("I6 넘긴 수와 까닭을 기록·인박스 메타에 표시", "6묶음 중 2묶음만 반영(제안 5개가 차서)" in dlog and "사용자 말 8개는" in dlog
      and "다음 실행으로 넘김 8개" in ibody)
chunk_calls.clear()


def again_fake(system, prompt, model="haiku", timeout=0):
    chunk_calls.append(prompt)
    return json.dumps({"proposals": SEQ[2] if len(chunk_calls) == 1 else []}, ensure_ascii=False)


bc.ask_model = again_fake
inbox_before = set((v / "00_Inbox").glob("*dream*.md"))
dream.daily(v)
st_i2 = bc.load_state("dream")
again = "".join(p.read_text(encoding="utf-8") for p in set((v / "00_Inbox").glob("*dream*.md")) - inbox_before)
check("I7 다음 실행은 넘친 셋째 묶음([m04])부터 다시 보고 그 제안을 씀, 3묶음 뒤([m09])까지 기록",
      len(chunk_calls) == 3 and "[m04]" in chunk_calls[0] and "[m05]" in chunk_calls[0]
      and not any(f"[m{i:02d}]" in "".join(chunk_calls) for i in range(4))
      and "배포는 승인" in again and "여섯째 규칙" in again and st_i2["last_run_utc"] == stamps[9].timestamp(),
      (len(chunk_calls), st_i2))
chunk_calls.clear()
bc.ask_model = lambda system, prompt, **k: (chunk_calls.append(prompt), '{"proposals":[]}')[1]
dream.daily(v)
check("I7b 그다음 실행이 남은 말([m10][m11])을 끝까지 봄", len(chunk_calls) == 1 and "[m10]" in chunk_calls[0]
      and "[m11]" in chunk_calls[0] and bc.load_state("dream")["last_run_utc"] > stamps[-1].timestamp())
chunk_calls.clear()


def fail_second(system, prompt, model="haiku", timeout=0):
    if chunk_calls:
        raise bc.TransientError("usage limit")
    return chunk_fake(system, prompt)


bc.save_state("dream", {})
chunk_calls.clear()
bc.ask_model = fail_second
inbox_before = set((v / "00_Inbox").glob("*dream*.md"))
dream.daily(v)
st_i3 = bc.load_state("dream")
check("I8 둘째 묶음에서 일시 오류: 첫 묶음 제안은 쓰고, 그 뒤부터 1시간 뒤 이어서(last_run_date 미기록)",
      len(set((v / "00_Inbox").glob("*dream*.md")) - inbox_before) == 1
      and st_i3.get("last_run_utc") == stamps[1].timestamp() and "last_run_date" not in st_i3, st_i3)


def seven_fake(system, prompt, model="haiku", timeout=0):
    chunk_calls.append(prompt)
    return json.dumps({"proposals": [P(f"넘침 규칙 {i}번") for i in range(1, 8)]}, ensure_ascii=False)


bc.save_state("dream", {})
chunk_calls.clear()
bc.ask_model = seven_fake
inbox_before = set((v / "00_Inbox").glob("*dream*.md"))
dream.daily(v)
st_i4 = bc.load_state("dream")
over = "".join(p.read_text(encoding="utf-8") for p in set((v / "00_Inbox").glob("*dream*.md")) - inbox_before)
check("I9 첫 묶음 혼자 5개를 넘으면 앞 5개만 쓰고 본 것으로 침, 5개가 차면 다음 묶음은 모델을 부르지 않음",
      len(chunk_calls) == 1 and over.count("\n## ") == 5 and "넘침 규칙 5번" in over and "넘침 규칙 6번" not in over
      and st_i4.get("last_run_utc") == stamps[1].timestamp() and st_i4.get("last_run_date") == bc.now().date().isoformat(),
      (len(chunk_calls), st_i4))


def zero_then_six(system, prompt, model="haiku", timeout=0):
    chunk_calls.append(prompt)
    rules = [] if len(chunk_calls) == 1 else [P(f"둘째 묶음 규칙 {i}번") for i in range(1, 7)]
    return json.dumps({"proposals": rules}, ensure_ascii=False)


# I9b. 앞 묶음 제안이 0개면 다음 묶음 혼자 5개를 넘어도 첫 묶음처럼 앞 5개를 쓰고 본 것으로 친다
bc.save_state("dream", {})
chunk_calls.clear()
bc.ask_model = zero_then_six
inbox_before = set((v / "00_Inbox").glob("*dream*.md"))
log_before = len((T / "logs" / "brain-dream.log").read_text(encoding="utf-8"))
dream.daily(v)
st_i5 = bc.load_state("dream")
second = "".join(p.read_text(encoding="utf-8") for p in set((v / "00_Inbox").glob("*dream*.md")) - inbox_before)
dlog = (T / "logs" / "brain-dream.log").read_text(encoding="utf-8")[log_before:]
check("I9b 앞 묶음 제안 0개 뒤 넘친 묶음은 앞 5개를 쓰고 그 묶음 끝([m03])까지 본 것으로",
      len(chunk_calls) == 2 and second.count("\n## ") == 5 and "둘째 묶음 규칙 5번" in second and "둘째 묶음 규칙 6번" not in second
      and st_i5.get("last_run_utc") == stamps[3].timestamp() and "제안 없음" not in dlog
      and "6묶음 중 2묶음만 반영(제안 5개가 차서)" in dlog, (len(chunk_calls), st_i5, dlog[-300:]))

# I9c. 답이 깨지면(잘린 JSON·설명글) '제안 없음'으로 치지 않는다: 앞 묶음까지만 본 것으로 하고 다시, 세 번 내리 깨지면 그 묶음만 넘어간다
def broken_second(system, prompt, model="haiku", timeout=0):
    chunk_calls.append(prompt)
    return '{"proposals":[{"action":"add","scope":"glo' if "[m02]" in prompt else '{"proposals":[]}'


bc.save_state("dream", {})
chunk_calls.clear()
bc.ask_model = broken_second
log_before = len((T / "logs" / "brain-dream.log").read_text(encoding="utf-8"))
dream.daily(v)
st_b1 = bc.load_state("dream")
check("I9c 깨진 답: 앞 묶음까지만 본 것으로 하고 오늘 실행을 끝내지 않음",
      len(chunk_calls) == 2 and st_b1.get("last_run_utc") == stamps[1].timestamp() and "last_run_date" not in st_b1
      and st_b1.get("bad_answers") == 1, st_b1)
dream.daily(v)
st_b2 = bc.load_state("dream")
check("I9d 다음 실행이 같은 묶음부터 다시 봄", "[m02]" in chunk_calls[2] and len(chunk_calls) == 3
      and st_b2.get("bad_answers") == 2 and st_b2.get("last_run_utc") == stamps[1].timestamp(), st_b2)
dream.daily(v)
st_b3 = bc.load_state("dream")
dlog = (T / "logs" / "brain-dream.log").read_text(encoding="utf-8")[log_before:]
check("I9e 세 번째도 깨지면 그 묶음만 넘기고 뒤 묶음은 계속 봄", len(chunk_calls) == 6 and st_b3.get("bad_answers") == 0
      and st_b3.get("last_run_utc") == stamps[7].timestamp() and st_b3.get("last_run_date")
      and "답을 읽지 못해 중단(1/3번째" in dlog and "답을 3번 내리 읽지 못해" in dlog, (len(chunk_calls), st_b3, dlog[-400:]))
check("I9f 답 읽기: 빈 목록은 제안 없음, 잘린 JSON·설명글·빈 답은 못 읽음",
      dream.answer_items('{"proposals":[]}') == [] and dream.answer_items("[]") == []
      and [dream.answer_items(a) for a in ('{"proposals":[{"rule":"', "제안할 것이 없습니다.", "", '{"proposals":null}')] == [None] * 4)
dream.EXCERPT_MAX = saved_max

# I10. 오래 밀린 dream: 7일보다 오래된 발췌는 건너뛰고 수만 기록한다(밀린 묶음이 끝없이 쌓이지 않게)
bc.PROJECTS = T / "projects3"
OLDP = os.path.join(BASE, "old-app")
(bc.PROJECTS / slug(OLDP)).mkdir(parents=True)
d9 = _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0) - _dt.timedelta(days=9)
(bc.PROJECTS / slug(OLDP) / f"{uuid.uuid4()}.jsonl").write_text("\n".join([
    line("user", "[old0] 다음부터는 OLDTEXT 이렇게", (d9).strftime(iso), cwd=OLDP),
    line("user", "[old1] 그리고 OLDTEXT 저렇게", (d9 + _dt.timedelta(minutes=1)).strftime(iso), cwd=OLDP),
    line("user", "[new0] 다음부터는 결론부터 써줘", _recent(60), cwd=OLDP)]) + "\n", encoding="utf-8")
stale = bc.PROJECTS / slug(OLDP) / f"{uuid.uuid4()}.jsonl"  # 9일 전에 끝난 기록: 읽지 않는다
stale.write_text(line("user", "[old2] OLDTEXT", d9.strftime(iso), cwd=OLDP) + "\n", encoding="utf-8")
os.utime(stale, (d9.timestamp(), d9.timestamp()))
bc.save_state("dream", {"last_run_utc": time.time() - 10 * 86400})
chunk_calls.clear()
bc.ask_model = lambda system, prompt, **k: (chunk_calls.append(prompt), '{"proposals":[]}')[1]
dream.daily(v)
dlog = (T / "logs" / "brain-dream.log").read_text(encoding="utf-8")
check("I10 7일보다 오래된 발췌는 건너뛰고 수만 기록, 최근 말만 모델에",
      dream.DREAM_MAX_DAYS == 7 and len(chunk_calls) == 1 and "[new0]" in chunk_calls[0] and "OLDTEXT" not in chunk_calls[0]
      and "7일보다 오래된 발췌는 건너뜀 — 사용자 말 2개, 그 전에만 바뀐 기록 1개는 읽지 않음" in dlog and "OLDTEXT" not in dlog
      and bc.load_state("dream")["last_run_utc"] > time.time() - 600, [s for s in dlog.splitlines() if "건너뜀" in s][-1:])
bc.ask_model = fake

# X. Codex 스레드는 일지에만: 합성 state_5.sqlite + rollout(임시 CODEX_HOME). dream 은 보지 않는다.
CX = T / "codex"
(CX / "sessions" / "2026" / "10" / "17").mkdir(parents=True)
check("X0 CODEX_HOME 은 임시 폴더", bc.CODEX_HOME == CX, bc.CODEX_HOME)


def cx(kind, payload, ts="2026-10-17T01:00:00.000Z"):
    return json.dumps({"timestamp": ts, "type": kind, "payload": payload}, ensure_ascii=False)


def cmsg(role, text, ts="2026-10-17T01:00:00.000Z", phase=None, blocks=None):
    p = {"type": "message", "role": role,
         "content": blocks or [{"type": "output_text" if role == "assistant" else "input_text", "text": text}]}
    if phase:
        p["phase"] = phase
    return cx("response_item", p, ts)


MAIN, CLI, NEW = "019a0000-0000-7000-8000-0000000c0de1", "019a0000-0000-7000-8000-0000000c11e1", "019a0000-0000-7000-8000-00000000new1"
crows = [
    cx("session_meta", {"id": MAIN, "cwd": WORK, "source": "vscode", "base_instructions": {"text": "BASEINSTR"}}),
    cx("event_msg", {"type": "task_started", "turn_id": "t1"}),
    cx("turn_context", {"cwd": os.path.join(WORK, "sub"), "approval_policy": "never"}),
    cmsg("developer", "<permissions instructions>PERMTEXT</permissions instructions>"),
    cmsg("user", f"# AGENTS.md instructions for {WORK}\n\n<INSTRUCTIONS>AGENTSTEXT</INSTRUCTIONS>"),
    cmsg("user", f"<environment_context>\n  <cwd>{WORK}</cwd>\n  ENVTEXT\n</environment_context>"),
    cmsg("user", "shop-web 장바구니 합계가 틀려. 원인 찾아서 고쳐줘. " + "자세히 " * 120, "2026-10-17T01:01:00.000Z"),
    cx("event_msg", {"type": "user_message", "message": "shop-web 장바구니 합계가 틀려. DUPUSER"}),
    cx("response_item", {"type": "reasoning", "summary": [{"type": "summary_text", "text": "REASONTEXT"}]}),
    cx("response_item", {"type": "function_call", "name": "shell", "arguments": "{}", "call_id": "c1"}),
    cx("response_item", {"type": "function_call_output", "call_id": "c1", "output": 'TOOLOUT "role":"user"'}),
    cmsg("assistant", "cart.ts 의 sumTotal 을 확인하겠습니다. " + "분석 " * 80, "2026-10-17T01:02:00.000Z", phase="commentary"),
    cx("response_item", {"type": "agent_message", "author": "a", "recipient": "b", "content": [{"type": "text", "text": "AGENTMSG"}]}),
    cmsg("user", "", "2026-10-17T01:05:00.000Z", blocks=[
        {"type": "input_text", "text": "<in-app-browser-context>\nBROWSERCTX\n</in-app-browser-context>\n## My request:\n할인 적용 순서도 확인해줘"},
        {"type": "input_text", "text": "<image name=[Image #1]>"}, {"type": "input_image", "image_url": "data:image/png;base64,AAAA"},
        {"type": "input_text", "text": "</image>"}]),
    cmsg("user", "<in-app-browser-context>BROWSER2</in-app-browser-context>\n그리고 PLAINAFTER 도", "2026-10-17T01:05:30.000Z"),
    cmsg("user", "<heartbeat>HEARTBEAT</heartbeat>", "2026-10-17T01:05:40.000Z"),
    cmsg("user", "# Files mentioned by the user:\n\n## cart.ts: src/cart.ts\n\n## My request for Codex:\nFILEREQ 테스트도 추가해줘",
         "2026-10-17T01:06:00.000Z"),
    cmsg("assistant", "sumTotal 에서 할인 전에 세금을 더하던 순서를 고쳤습니다. " + "결과 " * 60, "2026-10-17T01:10:00.123Z", phase="final_answer"),
    cx("event_msg", {"type": "agent_message", "message": "DUPAGENT"}, "2026-10-17T01:10:01.000Z"),
]
main_path = CX / "sessions" / "2026" / "10" / "17" / f"rollout-2026-10-17T10-00-00-{MAIN}.jsonl"
main_path.write_text("\n".join(crows) + "\n", encoding="utf-8")
cli_path = main_path.with_name(f"rollout-2026-10-13T10-00-00-{CLI}.jsonl")
cli_path.write_text("\n".join([cx("session_meta", {"id": CLI, "cwd": SIDE}), cmsg("user", "짧은 질문")]) + "\n", encoding="utf-8")
new_path = main_path.with_name(f"rollout-2026-10-17T11-00-00-{NEW}.jsonl")
shutil.copy(main_path, new_path)

msgs, ctotal, ccwd = bc.read_codex_rollout(main_path)
ctext = "\n".join(m["text"] for m in msgs)
MARKERS = ["BASEINSTR", "PERMTEXT", "AGENTSTEXT", "ENVTEXT", "DUPUSER", "REASONTEXT", "TOOLOUT", "AGENTMSG",
           "BROWSERCTX", "BROWSER2", "HEARTBEAT", "DUPAGENT", "<image", "</image>", "My request"]
check("X1 rollout: 사람 말·Codex 답만(지침·환경 맥락·추론·도구·하위 에이전트·event_msg 중복 제외)",
      [m["role"] for m in msgs] == ["user", "assistant", "user", "user", "user", "assistant"]
      and [m["text"] for m in msgs][2:5] == ["할인 적용 순서도 확인해줘", "그리고 PLAINAFTER 도", "FILEREQ 테스트도 추가해줘"]
      and not [k for k in MARKERS if k in ctext] and ctext.count("장바구니") == 1, [k for k in MARKERS if k in ctext])
check("X1b rollout: 전체 줄 수·cwd(session_meta 우선)·시각", ctotal == len(crows) and ccwd == WORK
      and msgs[-1]["ts"] and f"{msgs[-1]['ts']:%H:%M}" == "10:10", (ctotal, ccwd))
start = next(i for i, r in enumerate(crows, 1) if "할인 적용" in r) - 1
check("X1c rollout: start 줄 뒤만", [m["text"] for m in bc.read_codex_rollout(main_path, start)[0]][:1] == ["할인 적용 순서도 확인해줘"]
      and len(bc.read_codex_rollout(main_path, start)[0]) == 4)
check("X1d Windows 긴 경로 표기 정리", bc._plain_path("\\\\?\\C:\\a\\b") == "C:\\a\\b"
      and bc._plain_path("\\\\?\\UNC\\srv\\share") == "\\\\srv\\share" and bc._plain_path("/home/a") == "/home/a")

ext = (lambda p: "\\\\?\\" + str(p)) if WIN else str  # 실제 DB 처럼 Windows 는 \\?\ 붙은 경로
now_s = int(time.time())


def trow(tid, source, cwd, age_h, role=None, path=main_path):
    at = now_s - int(age_h * 3600)
    return (tid, ext(path), at - 60, at, at * 1000, source, ext(cwd), "t", role, 0, 1)


con = sqlite3.connect(str(CX / "state_5.sqlite"))
con.execute("CREATE TABLE threads (id TEXT PRIMARY KEY, rollout_path TEXT, created_at INTEGER, updated_at INTEGER, "
            "updated_at_ms INTEGER, source TEXT, cwd TEXT, title TEXT, agent_role TEXT, archived INTEGER, has_user_event INTEGER)")
con.executemany("INSERT INTO threads VALUES (?,?,?,?,?,?,?,?,?,?,?)", [
    trow(MAIN, "vscode", WORK, 2),
    trow(CLI, "cli", SIDE, 6 * 24, role="", path=cli_path),  # 금요일 세션 → 월요일 따라잡기(7일 안)
    trow("exec-1", "exec", WORK, 1),
    trow("sub-1", '{"subagent":{"other":"guardian"}}', WORK, 1),
    trow("role-1", "vscode", WORK, 1, role="worker"),
    trow("old-1", "vscode", WORK, 10 * 24),
    trow("scratch-1", "vscode", os.path.join(BASE, "scratchpad", "x"), 1),
    trow("private-1", "vscode", PRIVATE, 1),
    trow("temp-1", "vscode", os.path.join(tempfile.gettempdir(), "codex-tmp"), 1)])
con.commit()
con.close()
for p_, age in ((main_path, 2 * 3600), (cli_path, 6 * 86400)):
    os.utime(p_, (now_s - age, now_s - age))
bc.CFG["journal_exclude"] = [PRIVATE]
picked = bc.codex_threads(time.time() - dream.CATCHUP_DAYS * 86400)
check("X2 스레드 고르기: vscode·cli 사람 스레드만, 7일 안, scratch·임시·제외 폴더 뺌",
      dream.CATCHUP_DAYS == 7 and sorted(t["id"] for t in picked) == sorted([MAIN, CLI]), [t["id"] for t in picked])
check("X2b DB 의 \\\\?\\ 경로는 보통 경로로", all(t["cwd"] in (WORK, SIDE) and Path(t["path"]).exists() for t in picked),
      [t["cwd"] for t in picked])

dream.catchup()
qmain = bc.queue_file(f"codex:{MAIN}")
qitem = json.loads(qmain.read_text(encoding="utf-8")) if qmain.exists() else {}
check("X3 따라잡기: codex:<id> 키·source codex 로 대기열(파일 이름에 ':' 없음)",
      qitem.get("source") == "codex" and qitem.get("session_id") == f"codex:{MAIN}" and ":" not in qmain.name
      and qitem.get("cwd") == WORK and bc.queue_file(f"codex:{CLI}").exists(), (qmain.name, qitem))
n_before = len(calls)
drain_at("2026-10-17")
cjp = bc.journal_path(v, "2026-10-17")
ctxt = cjp.read_text(encoding="utf-8") if cjp.exists() else ""
check("X4 일지 줄 [codex·<폴더>]", "- 10:10 [codex·shop-web] " in ctxt and len(calls) == n_before + 1, ctxt[-200:])
jst = bc.load_state("journal")
check("X5 상태 키는 codex:<id>(Claude 세션 id 와 안 겹침)", jst.get(f"codex:{MAIN}", {}).get("done") == len(crows)
      and MAIN not in jst and "size" in jst.get(f"codex:{CLI}", {}), {k: v_ for k, v_ in jst.items() if "codex" in k})
cprompt = calls[-1][2]
check("X6 요약 입력: Codex 답 표기·사람 말만, 끼워 넣은 맥락 없음",
      "Codex: " in cprompt and "할인 적용 순서도" in cprompt and "FILEREQ" in cprompt and "프로젝트 폴더: shop-web" in cprompt
      and not [k for k in MARKERS if k in cprompt], [k for k in MARKERS if k in cprompt])
dream.catchup()
check("X7 바뀌지 않은 스레드는 다시 넣지 않음", not bc.queue_items())

con = sqlite3.connect(str(CX / "state_5.sqlite"))
con.execute("INSERT INTO threads VALUES (?,?,?,?,?,?,?,?,?,?,?)", trow(NEW, "vscode", WORK, 1, path=new_path))
con.commit()
con.close()
os.utime(new_path, (now_s - 3600, now_s - 3600))
bc.CFG["journal_sources"] = ["claude"]
dream.catchup()
n_before = len(calls)
r_off = bc.journal_one(v, {"session_id": f"codex:{NEW}", "transcript_path": str(new_path), "source": "codex"}, {})
check("X8 journal_sources 에 codex 가 없으면 넣지도 요약하지도 않음",
      not bc.queue_items() and r_off == "건너뜀(journal_sources 에 없음)" and len(calls) == n_before, r_off)
bc.CFG.pop("journal_sources")
dream.catchup()
check("X8b 기본값(claude·codex)이면 다시 들어감", bc.queue_file(f"codex:{NEW}").exists())
bc.drain_queue("journal")
bc.CFG.pop("journal_exclude")

saved_home = bc.CODEX_HOME
bc.CODEX_HOME = T / "no-codex"
none_ok = bc.codex_threads(0) == []
bc.CODEX_HOME = T / "codex-empty"
bc.CODEX_HOME.mkdir()
empty_ok = bc.codex_threads(0) == []
bc.CODEX_HOME = T / "codex-bad"
bc.CODEX_HOME.mkdir()
con = sqlite3.connect(str(bc.CODEX_HOME / "state_5.sqlite"))
con.execute("CREATE TABLE threads (id TEXT)")
con.commit()
con.close()
bad_ok = bc.codex_threads(0) == []
bc.CODEX_HOME = saved_home
dlog = (T / "logs" / "brain-dream.log").read_text(encoding="utf-8")
check("X9 Codex 없음·DB 없음·표 모양 다름은 조용히 건너뜀(기록만)", none_ok and empty_ok and bad_ok
      and "Codex 상태 DB 없음" in dlog and "Codex 상태 DB 를 읽지 못함" in dlog, (none_ok, empty_ok, bad_ok))
if WIN:  # X9b. CODEX_HOME 이 \\?\ 긴 경로나 UNC 경로여도 같은 DB 를 읽는다(UNC 는 관리 공유가 열린 PC 에서만)
    want = sorted(t["id"] for t in bc.codex_threads(0))
    homes = {"긴 경로": Path("\\\\?\\" + str(CX))}
    unc = Path(f"\\\\localhost\\{str(CX)[0]}$" + str(CX)[2:])
    try:
        if unc.is_dir():
            homes["UNC"] = unc
            homes["긴 UNC"] = Path(f"\\\\?\\UNC\\localhost\\{str(CX)[0]}$" + str(CX)[2:])
    except OSError:
        pass
    got = {}
    for name_, home in homes.items():
        bc.CODEX_HOME = home
        got[name_] = sorted(t["id"] for t in bc.codex_threads(0))
    bc.CODEX_HOME = saved_home
    check("X9b \\\\?\\·UNC CODEX_HOME 도 같은 스레드를 읽음", want and all(g == want for g in got.values()),
          {k: len(g) for k, g in got.items()})
crow_all = dream.collect(0)[0]
check("X10 dream 발췌는 Claude Code 기록만(Codex 대화 없음)", crow_all and not any("장바구니" in r[2] or "FILEREQ" in r[2] for r in crow_all))

# X11. Codex 가 끼워 넣은 맥락 블록만 빼고, 사용자가 친 HTML·맥락 뒤 요청은 남긴다
cut = bc.codex_user_text
TEMPLATE = "<template>\n  <div>{{ total }}</div>\n</template> 이 컴포넌트 고쳐줘"
SVG = "<image href='a.png'/> 이 SVG 이미지가 안 보여"
check("X11 사용자 HTML(<template>·<b>·SVG <image>)은 그대로", cut(TEMPLATE) == TEMPLATE and cut("<b>굵게</b> 이건 왜") == "<b>굵게</b> 이건 왜"
      and cut(SVG) == SVG, (cut(TEMPLATE), cut("<b>굵게</b> 이건 왜"), cut(SVG)))
check("X11b 맥락 블록 뒤에 이어 친 요청은 남김",
      cut(f"<environment_context>\n  <cwd>{WORK}</cwd>\n</environment_context>\n실제 요청 고쳐줘") == "실제 요청 고쳐줘"
      and cut("<permissions instructions>P</permissions instructions>\n<skill>\n<name>s</name>\n본문\n</skill>\n두 번째 요청")
      == "두 번째 요청", cut(f"<environment_context><cwd>{WORK}</cwd></environment_context>\n실제 요청 고쳐줘"))
ONLY_CTX = [
    f"# AGENTS.md instructions for {WORK}\n\n<INSTRUCTIONS>\nA\n</INSTRUCTIONS>\n<environment_context>e</environment_context>",
    "<turn_aborted>\nThe user interrupted.\n</turn_aborted>", "<external_codex_apps_open_page>x</external_codex_apps_open_page>",
    "<codex_internal_context><objective>o</objective></codex_internal_context>", "<environment_context>\n  <cwd>잘림",
    "<image name=[Image #2] path=x.png>", "</image>"]
check("X11c 맥락만 있는 메시지·닫히지 않은 맥락·이미지 자리 표시는 빈 글", all(cut(t) == "" for t in ONLY_CTX),
      [cut(t)[:30] for t in ONLY_CTX if cut(t)])
check("X11d 맥락 태그 이름은 이름 붙은 튜플 상수", isinstance(bc.CODEX_CONTEXT_TAGS, tuple)
      and {"environment_context", "user_instructions", "permissions", "in-app-browser-context", "heartbeat"} <= set(bc.CODEX_CONTEXT_TAGS))
# X11e. ! 셸 명령 출력·하위 에이전트 결과·/review 결과, 목록에 없는 <이름_이름> 통 블록도 맥락으로 뺀다
SHELL = ("<user_shell_command>\n<command>\ntype .env.local\n</command>\n<result>\nExit code: 0\nOutput:\n"
         "SHELLOUT=1\n## My request:\nSHELLTAIL\n</result>\n</user_shell_command>")
INJECTED = [SHELL, '<subagent_notification>{"agent":"a","status":"SUBOUT"}</subagent_notification>',
            "<user_action>\n  <context>User initiated a review task.</context>\n  <results>REVIEWOUT</results>\n</user_action>",
            "<future_context_block>\nFUTUREOUT\n</future_context_block>"]
check("X11e 셸·하위 에이전트·리뷰·새 맥락 통 블록은 빈 글, 셸 블록 뒤 요청과 사용자 HTML 은 남김",
      all(cut(t) == "" for t in INJECTED) and cut(SHELL + "\n이 결과 보고 고쳐줘") == "이 결과 보고 고쳐줘"
      and cut("<div>\n  <span>합계</span>\n</div>") == "<div>\n  <span>합계</span>\n</div>",
      [cut(t)[:30] for t in INJECTED if cut(t)])

# Y. 깨진 줄이 섞인 기록도 읽기를 멈추지 않는다(dict 가 아닌 JSON 줄, 글자열이 아닌 text)
BAD = "019a0000-0000-7000-8000-0000000bad01"
bad_path = CX / "sessions" / "2026" / "10" / "17" / f"rollout-2026-10-17T12-00-00-{BAD}.jsonl"
bad_rows = [
    cx("session_meta", {"id": BAD, "cwd": WORK}),
    '"role"', '["role", 1]', '[{"role": "user"}]', '["session_meta", "role"]', "null",
    json.dumps({"type": "response_item", "payload": ["role", "user"]}),
    cmsg("user", "", blocks=[{"type": "input_text", "text": {"role": "x"}}]),
    cmsg("user", "", "2026-10-17T03:00:00.000Z", blocks=[{"type": "input_text", "text": ["role"]},
                                                         {"type": "input_text", "text": "쿠폰 계산을 고쳐줘 " + "자세히 " * 150}]),
    cmsg("assistant", "", blocks=[{"type": "output_text", "text": 123}]),
    cx("response_item", {"type": "message", "role": "assistant", "content": "role 글자열 content"}),
    cmsg("assistant", "coupon.ts 의 계산 순서를 고쳤습니다. " + "결과 " * 80, "2026-10-17T03:05:00.000Z"),
]
bad_path.write_text("\n".join(bad_rows) + "\n", encoding="utf-8")
try:
    bmsgs, btotal, bcwd = bc.read_codex_rollout(bad_path)
    bad_err = None
except Exception as e:  # noqa: BLE001
    bmsgs, btotal, bcwd, bad_err = [], 0, None, e
check("Y1 Codex rollout 깨진 줄은 건너뜀(예외 없음)", bad_err is None and [m["role"] for m in bmsgs] == ["user", "assistant"]
      and bmsgs[0]["text"].startswith("쿠폰 계산을") and btotal == len(bad_rows) and bcwd == WORK, bad_err)
bc.enqueue(f"codex:{BAD}", bad_path, WORK, "test", source="codex")
bc.drain_queue("journal")
check("Y2 깨진 줄이 섞인 Codex 스레드도 한 번에 기록", not bc.queue_items()
      and bc.load_state("journal").get(f"codex:{BAD}", {}).get("done") == len(bad_rows)
      and "- 12:05 [codex·shop-web] " in bc.journal_path(v, "2026-10-17").read_text(encoding="utf-8"))
yid = str(uuid.uuid4())
yp = T / "proj" / f"{yid}.jsonl"
ybad = [
    '[{"type":"user","message":{"content":"목록 줄"}}]',  # 첫 user 줄이 목록(예약 작업 판정도 지나감)
    '{"cwd":"C:\\q","type":"user","message":{"content":"잘못된 escape"}}',
    json.dumps({"type": "user", "message": "글자열 message", "timestamp": "2026-10-16T06:00:00Z"}),
    json.dumps({"type": "user", "origin": "이상한 origin", "message": {"content": "origin 글자열"}}),
    json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": {"a": 1}}]}}),
    json.dumps({"type": "user", "message": {"content": [{"type": "text", "text": None}, {"type": "text", "text": ["x"]}]}}),
    line("user", "결제 화면 버튼이 안 눌려. 고쳐줘 " + "자세히 " * 150, "2026-10-16T06:01:00Z"),
    line("assistant", "pay.vue 의 disabled 조건을 고쳤습니다. " + "결과 " * 80, "2026-10-16T06:05:00Z"),
]
yp.write_text("\n".join(ybad) + "\n", encoding="utf-8")
try:
    ymsgs, ytotal, ycwd = bc.read_transcript(yp)
    yreason, y_err = bc.skip_reason(yp, ycwd), None
except Exception as e:  # noqa: BLE001
    ymsgs, ytotal, yreason, y_err = [], 0, None, e
check("Y3 Claude 기록 깨진 줄도 건너뜀(목록 줄·잘못된 escape·글자열 message·dict text)", y_err is None
      and [m["role"] for m in ymsgs] == ["user", "assistant"] and ymsgs[0]["text"].startswith("결제 화면")
      and ymsgs[1]["text"].startswith("pay.vue") and ytotal == len(ybad) and yreason is None, y_err or [m["text"][:20] for m in ymsgs])
bc.enqueue(yid, yp, None, "test")
bc.drain_queue("journal")
check("Y3b 깨진 줄이 섞인 Claude 세션도 한 번에 기록", not bc.queue_items() and bc.load_state("journal")[yid]["done"] == len(ybad))

# Y4. 계속 실패하는 스레드는 3번 뒤 크기를 적어 둬서 따라잡기가 1시간마다 다시 넣지 않는다(기록이 늘면 다시 봄)
FAIL = "019a0000-0000-7000-8000-0000000fa110"
fail_path = bad_path.with_name(f"rollout-2026-10-17T13-00-00-{FAIL}.jsonl")
shutil.copy(main_path, fail_path)
os.utime(fail_path, (now_s - 7200, now_s - 7200))
con = sqlite3.connect(str(CX / "state_5.sqlite"))
con.execute("INSERT INTO threads VALUES (?,?,?,?,?,?,?,?,?,?,?)", trow(FAIL, "vscode", WORK, 1, path=fail_path))
con.commit()
con.close()
saved_projects, bc.PROJECTS = bc.PROJECTS, T / "projects-empty"
real_rollout = bc.read_codex_rollout
bc.read_codex_rollout = lambda *a, **k: (_ for _ in ()).throw(TypeError("깨진 rollout"))
dream.catchup()
queued_first = bc.queue_file(f"codex:{FAIL}").exists()
for _ in range(3):
    bc.drain_queue("journal")
fst = bc.load_state("journal").get(f"codex:{FAIL}", {})
dream.catchup()
check("Y4 3번 실패한 스레드: 대기열에서 빼고 크기 기록 → 따라잡기가 다시 넣지 않음",
      queued_first and not bc.queue_items() and fst.get("size") == fail_path.stat().st_size and fst.get("done", 0) == 0,
      (queued_first, fst, [p.name for p in bc.queue_items()]))
with open(fail_path, "a", encoding="utf-8") as f:
    f.write(cmsg("user", "한 줄 더") + "\n")
os.utime(fail_path, (now_s - 7200, now_s - 7200))
dream.catchup()
check("Y4b 기록이 늘면 다시 대기열에", bc.queue_file(f"codex:{FAIL}").exists())
bc.read_codex_rollout = real_rollout
bc.drain_queue("journal")

# Z. Codex 수집이 터져도(폴더 권한 등) Claude 따라잡기·대기열·색인은 돈다
os.environ.pop("DREAM_FORCE", None)
bc.PROJECTS = T / "projects4"
ZP = os.path.join(BASE, "z-app")
(bc.PROJECTS / slug(ZP)).mkdir(parents=True)
zid = str(uuid.uuid4())
zp = bc.PROJECTS / slug(ZP) / f"{zid}.jsonl"
zp.write_text("\n".join([line("user", "재고 화면 정렬을 고쳐줘 " + "자세히 " * 150, _recent(120), cwd=ZP),
                         line("assistant", "stock.ts 정렬 기준을 고쳤습니다. " + "결과 " * 80, _recent(115), cwd=ZP)]) + "\n",
              encoding="utf-8")
os.utime(zp, (now_s - 3600, now_s - 3600))
bc.save_state("dream", {"last_run_date": bc.now().date().isoformat(), "last_attempt": time.time(), "last_catchup": 0})
real_threads, real_sb = bc.codex_threads, bc.run_sb
sb_calls = []
bc.codex_threads = lambda *a, **k: (_ for _ in ()).throw(PermissionError(13, "액세스 거부", str(CX)))
bc.run_sb = lambda *a, **k: sb_calls.append(a)
log_before = len((T / "logs" / "brain-dream.log").read_text(encoding="utf-8").splitlines())
dream.worker()
new_log = (T / "logs" / "brain-dream.log").read_text(encoding="utf-8").splitlines()[log_before:]
check("Z1 Codex 수집 예외: 한 줄 기록하고 Claude 따라잡기·대기열·색인은 계속",
      sum("Codex 따라잡기 건너뜀: PermissionError" in s for s in new_log) == 1
      and bc.load_state("journal").get(zid, {}).get("done") == 2 and sb_calls == [("index", "--quiet")]
      and bc.load_state("dream").get("last_catchup", 0) > 0, new_log)
bc.codex_threads = real_threads
real_catchup = dream.catchup
dream.catchup = lambda: (_ for _ in ()).throw(RuntimeError("따라잡기 고장"))
bc.save_state("dream", {"last_run_date": bc.now().date().isoformat(), "last_attempt": time.time(), "last_catchup": 0})
zid2 = str(uuid.uuid4())
shutil.copy(zp, zp.with_name(f"{zid2}.jsonl"))
bc.enqueue(zid2, zp.with_name(f"{zid2}.jsonl"), ZP, "test")
sb_calls.clear()
dream.worker()
check("Z2 따라잡기 자체가 터져도 대기열·색인은 계속", bc.load_state("journal").get(zid2, {}).get("done") == 2
      and sb_calls == [("index", "--quiet")] and "따라잡기 오류: RuntimeError" in (T / "logs" / "brain-dream.log").read_text(encoding="utf-8"))
dream.catchup, bc.run_sb, bc.PROJECTS = real_catchup, real_sb, saved_projects

# YD. dream 두 에이전트: Claude + Codex 대화를 함께 보고, 현재 규칙은 원본(sb rules list)에서 온다
YD_projects, YD_md, YD_sb, YD_cfg = bc.PROJECTS, bc.GLOBAL_MD.read_text(encoding="utf-8"), bc.SB_CANDIDATES, dict(bc.CFG)
bc.PROJECTS = T / "projectsYD"
YP = bc.PROJECTS / slug(WORK)
YP.mkdir(parents=True)
(YP / f"{uuid.uuid4()}.jsonl").write_text("\n".join([
    line("assistant", "buildQuery 를 고쳤습니다. " + "설명 " * 20, _recent(90), cwd=WORK),
    line("user", "CLAUDEUSER 다음부터 요약은 결론부터 써줘", _recent(80), cwd=WORK)]) + "\n", encoding="utf-8")
YC, YE = "019a0000-0000-7000-8000-0000000yd001", "019a0000-0000-7000-8000-0000000yd002"
for tid, src, said in ((YC, "vscode", "CODEXUSER 다음부터 테스트도 같이 돌려줘"), (YE, "exec", "EXECTEXT 킷이 돌린 요약 요청")):
    rp = CX / "sessions" / "2026" / "10" / "17" / f"rollout-yd-{tid}.jsonl"
    rp.write_text("\n".join([cx("session_meta", {"id": tid, "cwd": WORK, "source": src}),
                            cmsg("assistant", "sumTotal 을 고쳤습니다. CODEXANSWER", _recent(100)),
                            cmsg("user", said, _recent(75))]) + "\n", encoding="utf-8")
    con = sqlite3.connect(str(CX / "state_5.sqlite"))
    con.execute("INSERT INTO threads VALUES (?,?,?,?,?,?,?,?,?,?,?)", trow(tid, src, WORK, 0.5, path=rp))
    con.commit()
    con.close()
yd_prompts = []
bc.ask_model = lambda system, prompt, **k: (yd_prompts.append((system, prompt)), '{"proposals":[]}')[1]


def yd_daily():
    yd_prompts.clear()
    bc.save_state("dream", {"last_run_utc": time.time() - 86400})
    dream.daily(v)
    return yd_prompts[0][1] if yd_prompts else ""


bc.CFG["agents"] = ["claude", "codex"]
yd_rows, yd_labels, _ = dream.collect(time.time() - 86400)
yd_p = yd_daily()
yd_head = re.findall(r"^### \S+ \S+ \[shop-web\]( \(Codex\))?$", yd_p, re.M)
check("YD1 Claude 말과 Codex 말이 같은 프롬프트에, Codex 머리는 (Codex), 라벨·메모리 키는 같음",
      "CLAUDEUSER" in yd_p and "CODEXUSER" in yd_p and sorted(yd_head) == ["", " (Codex)"] and "CODEXANSWER" in yd_p
      and yd_labels == {"shop-web": {slug(WORK)}} and {r[3] for r in yd_rows if r[3].startswith("codex:")} == {f"codex:{YC}"},
      (yd_head, yd_labels, [r[3] for r in yd_rows]))
check("YD1b DREAM_SYSTEM 이 Claude·Codex 를 모두 말함", "Claude·Codex" in dream.DREAM_SYSTEM and "앞 Claude 답" not in dream.DREAM_SYSTEM
      and "Claude 를 교정" not in dream.DREAM_SYSTEM and "(Codex)" in dream.DREAM_SYSTEM)
check("YD4 exec source 스레드(킷 자신의 실행)는 발췌에 없음", "EXECTEXT" not in yd_p and not any(YE in r[3] for r in yd_rows))
bc.CFG["dream_sources"] = ["claude"]
yd_only = yd_daily()
check("YD2 dream_sources [claude] 면 Codex 말 없음", "CLAUDEUSER" in yd_only and "CODEXUSER" not in yd_only and "(Codex)" not in yd_only)
bc.CFG["dream_sources"] = ["codex"]
yd_cx = yd_daily()
check("YD2b dream_sources [codex] 면 Claude 말 없음", "CODEXUSER" in yd_cx and "CLAUDEUSER" not in yd_cx)
bc.CFG.pop("dream_sources")

# 원본(99_System/배운 규칙.md)과 진짜 sb.py 로 current_rules·dream_rules 확인
bc.SB_CANDIDATES = (SB,)
YG = "<!-- brain:start -->\n<!-- brain:rules:start -->\n- [L25] REGIONCOPY\n<!-- brain:rules:end -->\n<!-- brain:end -->\n"
bc.GLOBAL_MD.write_text("# 공통\nCLAUDEOWN 내가 직접 쓴 Claude 줄\n" + YG, encoding="utf-8")
(CX / "AGENTS.md").write_text("# 공통\nCODEXOWN 내가 직접 쓴 Codex 줄\n" + YG, encoding="utf-8")
(CX / "AGENTS.override.md").write_text("", encoding="utf-8")
yd_fallback = dream.current_rules()
(T / "vault" / "99_System" / "배운 규칙.md").write_text(
    "---\ntype: system\ntags: []\ncreated: 2026-11-26T00:00\n---\n# 배운 규칙 (dream)\n<!-- dream-last-id: 29 -->\n"
    "<!-- dream-last-pid: 2 -->\n\n## 전역\n- [L25] 원본에만 있는 규칙 ORIGONLY\n- [L26] 둘째 규칙\n- [L27] 셋째 규칙\n"
    "- [L28] 넷째 규칙\n\n## 프로젝트 shop-web\n<!-- key: " + slug(WORK) + " -->\n- [P01] 장바구니 합계는 세금 전에 계산한다\n",
    encoding="utf-8")
yd_rules_text = dream.current_rules()
yd_p3 = yd_daily()
check("YD3 원본이 있으면 <현재 규칙>에 원본 규칙, 구역 밖 사용자 줄(Claude·Codex), 구역 안 사본은 빠짐",
      "- [L25] 원본에만 있는 규칙 ORIGONLY" in yd_p3 and "CLAUDEOWN" in yd_p3 and "CODEXOWN" in yd_p3
      and "REGIONCOPY" not in yd_rules_text and "CLAUDE.md (구역 밖)" in yd_rules_text and "AGENTS.md (구역 밖)" in yd_rules_text,
      yd_rules_text[:300])
check("YD3b 원본이 아직 없으면 지금처럼 CLAUDE.md 전체", "REGIONCOPY" in yd_fallback and "CLAUDEOWN" in yd_fallback and "ORIGONLY" not in yd_fallback
      and "CODEXOWN" not in yd_fallback, yd_fallback[:200])
(CX / "AGENTS.override.md").write_text("OVERRIDEOWN 우선 지침\n", encoding="utf-8")
yd_ov = dream.current_rules()
check("YD3c AGENTS.override.md 가 비어 있지 않으면 AGENTS.md 대신 씀", "OVERRIDEOWN" in yd_ov and "CODEXOWN" not in yd_ov, yd_ov[-200:])
(CX / "AGENTS.override.md").unlink()
bc.save_state("dream", {"last_tidy_date": "2000-01-01"})
yd_prompts.clear()
dream.weekly(v)
yd_w = yd_prompts[0][1] if yd_prompts else ""
check("YD5 weekly 가 원본의 [Pnn] 을 [프로젝트 <label>] 로 넘김",
      "[P01] [프로젝트 shop-web] 장바구니 합계는 세금 전에 계산한다" in yd_w and "[L25]" in yd_w, yd_w[:300])
(T / "vault" / "99_System" / "배운 규칙.md").unlink()
bc.GLOBAL_MD.write_text(YD_md, encoding="utf-8")
(CX / "AGENTS.md").unlink()
con = sqlite3.connect(str(CX / "state_5.sqlite"))
con.execute("DELETE FROM threads WHERE id IN (?, ?)", (YC, YE))
con.commit()
con.close()
for tid in (YC, YE):
    (CX / "sessions" / "2026" / "10" / "17" / f"rollout-yd-{tid}.jsonl").unlink()
bc.PROJECTS, bc.SB_CANDIDATES, bc.ask_model = YD_projects, YD_sb, fake
bc.CFG.clear()
bc.CFG.update(YD_cfg)

# RC. 규칙 사본(기존 R 절과 이름이 겹치지 않게 RC): lint-reminder 가 세션 시작 때 `sb rules check --fix --quiet` 를 돌린다
RC = T / "rc"
RC_CLAUDE, RC_HOME = RC / "claude", RC / "home"
shutil.copytree(SB.parent, RC_CLAUDE / "skills" / "second-brain" / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
RC_HOME.mkdir(parents=True)
RC_MD = RC_CLAUDE / "CLAUDE.md"
RC_SRC = T / "vault" / "99_System" / "배운 규칙.md"
RC_SRC.write_text(
    "---\ntype: system\ntags: []\ncreated: 2026-11-26T00:00\n---\n# 배운 규칙 (dream)\n<!-- dream-last-id: 26 -->\n"
    "<!-- dream-last-pid: 0 -->\n\n## 전역\n- [L25] 원본에만 있는 규칙 ORIGONLY\n- [L26] 둘째 규칙\n", encoding="utf-8")
RC_REGION = "<!-- brain:start -->\n<!-- brain:rules:start -->\n- [L25] HANDEDIT\n<!-- brain:rules:end -->\n<!-- brain:end -->\n"
RC_MD.write_text("# 공통\nRCOWN 내가 직접 쓴 줄\n" + RC_REGION, encoding="utf-8")
RC_ENV = dict(os.environ, CLAUDE_CONFIG_DIR=str(RC_CLAUDE), SECOND_BRAIN_HOME=str(RC_HOME))


def rc_run(env):
    r = subprocess.run([sys.executable, str(HOOKS / "brain-lint-reminder.py")], input=b"{}", capture_output=True, env=env)
    return r.returncode, r.stdout.decode("utf-8"), r.stderr.decode("utf-8")


rc_code, rc1, rc_err = rc_run(RC_ENV)
rc_text = RC_MD.read_text(encoding="utf-8")
rc_backups = [p for p in (RC_HOME / "state" / "rules-backup").rglob("*") if p.is_file()]
check("RC1 사본 구역을 손으로 바꾸면 원본대로 맞추고 알림, 구역 밖 줄은 그대로, 백업 있음",
      "[brain] 규칙 사본을 원본대로 맞춤" in rc1 and "ORIGONLY" in rc_text and "HANDEDIT" not in rc_text and "RCOWN" in rc_text
      and rc_backups and rc_code == 0, (rc1[:200], rc_text[:200], rc_err[:200]))
rc_code, rc2, _ = rc_run(RC_ENV)
check("RC2 같은 상태로 다시 실행하면 그 줄 없음", "규칙 사본을 원본대로" not in rc2 and rc_code == 0, rc2[:200])

rc_code, rc3, rc_err = rc_run({k: w for k, w in dict(RC_ENV, SECOND_BRAIN_HOME=str(RC / "new-home")).items()
                               if k not in ("BRAIN_DIR", "SECOND_BRAIN")})
check("RC3 볼트 설정이 없으면 규칙 관련 줄 없음, 종료 코드 0, 트레이스백 없음",
      "규칙" not in rc3 and rc_code == 0 and "Traceback" not in rc_err, (rc3[:200], rc_err[:200]))

RC_BROKEN = "# 공통\n<!-- brain:start -->\n<!-- brain:rules:start -->\n- [L25] 끝 표시 없음\n<!-- brain:end -->\n"
RC_MD.write_text(RC_BROKEN, encoding="utf-8")
rc4_home = RC / "home4"
rc4_home.mkdir()
rc4_env = dict(RC_ENV, SECOND_BRAIN_HOME=str(rc4_home))
rc_code, rc4a, _ = rc_run(rc4_env)
rc4a_lines = [ln for ln in rc4a.splitlines() if "CLAUDE.md" in ln]
rc_code2, rc4b, _ = rc_run(rc4_env)
check("RC4 구역 표시가 깨지면 파일 이름을 적은 [brain] 한 줄, 같은 날 두 번째는 조용함",
      len(rc4a_lines) == 1 and rc4a_lines[0].startswith("[brain] ") and "CLAUDE.md" not in rc4b and rc_code == 0 and rc_code2 == 0
      and RC_MD.read_text(encoding="utf-8") == RC_BROKEN,(rc4a_lines, rc4b.splitlines()[-3:], rc_code, rc_code2))

rc5_home = RC / "home5"
(rc5_home / "state").mkdir(parents=True)
(rc5_home / "config.json").write_text('{"model_backend": "codex"}', encoding="utf-8")
(rc5_home / "state" / "auth.json").write_text('{"failed_at": "2026-11-20T09:00", "message": "x"}', encoding="utf-8")
rc_code, rc5, _ = rc_run(dict(RC_ENV, SECOND_BRAIN_HOME=str(rc5_home)))
check("RC5 codex 백엔드의 로그인 안내는 codex login, claude auth login 은 없음",
      "codex login" in rc5 and "claude auth login" not in rc5 and "claude CLI" not in rc5 and rc_code == 0, rc5[:300])
(rc5_home / "state" / "auth.json").unlink()
rc5_q = rc5_home / "state" / "queue"
rc5_q.mkdir()
(rc5_q / "old.json").write_text(json.dumps({"session_id": "old", "queued_at": "2026-11-01T09:00:00+09:00", "tries": 0}), encoding="utf-8")
rc_code, rc5b, _ = rc_run(dict(RC_ENV, SECOND_BRAIN_HOME=str(rc5_home)))
check("RC5b 멈춘 대기열 안내의 로그 경로는 실제 로그 폴더", str(T / "logs" / "brain-journal.log") in rc5b and "~/.claude/hooks" not in rc5b, rc5b[:300])
RC_SRC.unlink()

# K. 따라잡기: 수정 시각만 바뀐 오래된 대화(마지막 말이 7일 넘음)는 소급하지 않는다. SessionEnd 항목은 그대로 남긴다
old_ts = (_dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
kp = T / "proj-old" / f"{uuid.uuid4()}.jsonl"
kp.parent.mkdir(parents=True, exist_ok=True)
kp.write_text(line("user", "주문 상세 화면 고쳐줘 " + "가" * 700, old_ts) + "\n"
              + line("assistant", "고쳤다 " + "나" * 700, old_ts) + "\n", encoding="utf-8")
st_k, n_calls = {}, len(calls)
r_old = bc.journal_one(v, {"session_id": "k-old", "transcript_path": str(kp), "cwd": WORK, "reason": "catch-up"}, st_k)
check("K1 따라잡기: 마지막 말이 7일 넘으면 요약하지 않고 크기를 적어 다시 넣지 않음",
      r_old.startswith("건너뜀(마지막 대화") and len(calls) == n_calls
      and st_k["k-old"].get("done", 0) > 0 and st_k["k-old"].get("size") == kp.stat().st_size, r_old)
r_end = bc.journal_one(v, {"session_id": "k-end", "transcript_path": str(kp), "cwd": WORK, "reason": "session-end"}, {})
check("K2 SessionEnd 항목은 마지막 말이 오래돼도 남김", r_end.startswith("기록:"), r_end)

# G. 재귀 방지
for name in ("brain-journal", "brain-dream", "brain-lint-reminder"):
    r = subprocess.run([sys.executable, str(HOOKS / f"{name}.py")], input=b'{"session_id":"x","transcript_path":"y"}',
                       capture_output=True, env=dict(os.environ, BRAIN_JOURNAL="1"))
    check(f"G {name}: BRAIN_JOURNAL=1 이면 바로 끝", r.returncode == 0 and not r.stdout)

# R. 실패 경로: 대기열 정지·상태 손상·요약 판정·쓰기·시간 제한·침묵
bc.ask_model = fake
for stale in bc.queue_items():
    stale.unlink()


def session():
    sid = str(uuid.uuid4())
    p = T / "proj" / f"{sid}.jsonl"
    shutil.copy(tp, p)
    return sid, p


def reminder(env):
    return subprocess.run([sys.executable, str(HOOKS / "brain-lint-reminder.py")], input=b"{}", capture_output=True,
                          env=env).stdout.decode("utf-8")


attempts = []


def first_fails(system, prompt, model="haiku", timeout=0):
    attempts.append(1)
    if len(attempts) == 1:
        raise bc.TransientError("이 항목만 실패")
    return fake(system, prompt, model, timeout)


head, head_p = session()
tail, tail_p = session()
bc.enqueue(head, head_p, None, "test")
bc.enqueue(tail, tail_p, None, "test")
os.utime(bc.queue_file(head), (1, 1))
bc.ask_model = first_fails
r = bc.drain_queue("journal")
order = bc.queue_items()
check("R1 일시 오류 항목은 맨 뒤로 가서 뒤 항목을 막지 않음", r == "transient" and order[0] == bc.queue_file(tail) and order[-1] == bc.queue_file(head))
bc.drain_queue("journal")
check("R1b 다음 실행에서 둘 다 처리", not bc.queue_items() and bc.load_state("journal")[tail]["done"] > 0)

old, old_p = session()
bc.enqueue(old, old_p, None, "test")
old_item = json.loads(bc.queue_file(old).read_text(encoding="utf-8"))
old_item["first_queued"] = (bc.now() - _dt.timedelta(days=bc.QUEUE_MAX_DAYS + 1)).isoformat()
bc.queue_file(old).write_text(json.dumps(old_item), encoding="utf-8")
bc.ask_model = transient
r = bc.drain_queue("journal")
check("R2 일시 오류로 멈춰도 오래 막힌 항목은 만료", r == "transient" and not bc.queue_file(old).exists())
bc.ask_model = fake

state_path = bc.STATE / "journal.json"
state_saved = state_path.read_text(encoding="utf-8")
state_path.write_text('{"broken', encoding="utf-8")
bad_state, bad_state_p = session()
bc.enqueue(bad_state, bad_state_p, None, "test")
r = bc.drain_queue("journal")
check("R3 일지 상태가 깨지면 멈추고 파일·대기열을 그대로 둠",
      r == "transient" and state_path.read_text(encoding="utf-8") == '{"broken' and bc.queue_file(bad_state).exists())
state_path.write_text(state_saved, encoding="utf-8")
bc.drain_queue("journal")

check("R4 SKIP 은 그 낱말뿐일 때만, 머리말처럼 보이는 요약도 살림",
      bc.pick_summary("skip_reason 경계 버그를 고쳤다.") == "skip_reason 경계 버그를 고쳤다."
      and bc.pick_summary("SKIP 처리 로직을 고쳤다.") == "SKIP 처리 로직을 고쳤다."
      and bc.pick_summary("`SKIP`") == "SKIP" and bc.pick_summary("남길 일이 없다.\nSKIP.") == "SKIP"
      and bc.pick_summary("SKIP: 인사만 있었다") == "SKIP" and bc.pick_summary("SKIP (남길 일 없음)") == "SKIP"
      and bc.pick_summary("SKIP — 잡담뿐") == "SKIP"
      and bc.pick_summary("일지를 한 줄로 요약하게 고쳤다.") == "일지를 한 줄로 요약하게 고쳤다."
      and bc.pick_summary("") == "")
check("S <summary> 안만 일지에: 앞에 쓴 생각 과정은 버리고, 태그가 없거나 덜 닫혀도 요약을 고름",
      bc.pick_summary("환경 정보가 섞여 있지만 기록할 대상은 대화 본문뿐이다. 승인 전이라는 점을 남긴다.\n\n<summary>코드 등록을 시도했다.</summary>") == "코드 등록을 시도했다."
      and bc.pick_summary("<summary> 안에 한 줄만 쓴다.\n<summary>화면을\n고쳤다.") == "화면을 고쳤다."
      and bc.pick_summary("남길 일이 없다.\n<summary>SKIP</summary>") == "SKIP" and bc.pick_summary("<summary>SKIP: 인사뿐</summary>") == "SKIP"
      and bc.pick_summary("<summary>skip_reason 을 고쳤다.</summary>") == "skip_reason 을 고쳤다."
      and bc.pick_summary("<summary></summary>") != "SKIP"
      and bc.pick_summary("<요약>한글 태그도 받는다.</요약>") == "한글 태그도 받는다."
      and bc.pick_summary("<system-reminder>\n안내문\n</system-reminder>\n화면을 고쳤다.") == "화면을 고쳤다."
      and bc.pick_summary("한 줄 요약 규칙에 따라 쓰면 충분히 남을 만하다. 화면 작업을 기록한다.\n주문 화면을 고쳤다.") == "주문 화면을 고쳤다."
      and bc.pick_summary("작업 일지 요약 한 줄을 작성한다. 일어난 일만 기록한다.\nside-tool 버튼을 고쳤다.") == "side-tool 버튼을 고쳤다."
      and bc.pick_summary("shop-web 작업 일지 한 줄 요약: 측정을 마쳤다.") == "측정을 마쳤다.")

moved, moved_p = session()
bc.enqueue(moved, moved_p, tempfile.gettempdir(), "test")
bc.drain_queue("journal")
st_moved = bc.load_state("journal")[moved]
check("R5 임시 폴더로 옮긴 채 끝난 세션도 기록의 폴더로 판정", not st_moved.get("skip") and st_moved["done"] > 0, st_moved)
bc.CFG["journal_exclude"] = [PRIVATE]
hidden, hidden_p = session()
bc.enqueue(hidden, hidden_p, PRIVATE, "test")
bc.drain_queue("journal")
bc.CFG.pop("journal_exclude")
check("R5b 제외 폴더로 옮겨 간 세션은 끝난 곳 기준으로도 뺌", bc.load_state("journal")[hidden].get("skip") == "제외 폴더 세션")

lone = bc.message_of({"type": "user", "message": {"content": "앞\ud83d뒤"}})
lone_blocks = bc.message_of({"type": "assistant", "message": {"content": [{"type": "text", "text": "앞\ud83d뒤"}]}})
check("R6 짝 없는 서로게이트가 든 기록도 UTF-8 로 쓸 수 있음", lone == ("user", "앞?뒤") and lone_blocks == ("assistant", "앞?뒤"))

atomic = T / "atomic" / "note.md"
atomic.parent.mkdir()
bc.atomic_write(atomic, "가\n나\n")
check("R7 줄바꿈을 그대로 쓴다", atomic.read_bytes() == "가\n나\n".encode("utf-8"))
real_replace, replaced = bc.os.replace, []


def busy_twice(src, dst):
    replaced.append(1)
    if len(replaced) < 3:
        raise PermissionError("held")
    real_replace(src, dst)


def always_busy(src, dst):
    raise PermissionError("held")


bc.os.replace = busy_twice
bc.atomic_write(atomic, "새 내용\n")
bc.os.replace = always_busy
try:
    bc.atomic_write(atomic, "실패할 내용\n", wait=0.1)
    gave_up = False
except PermissionError:
    gave_up = True
bc.os.replace = real_replace
try:
    bc.atomic_write(atomic, "x", exclusive=True)
    refused = False
except FileExistsError:
    refused = True
check("R7b 대상이 잡혀 있으면 다시 시도, 끝내 안 되면 원본을 두고 예외, 임시 파일 안 남김",
      len(replaced) == 3 and gave_up and refused and atomic.read_text(encoding="utf-8") == "새 내용\n"
      and [p.name for p in atomic.parent.iterdir()] == ["note.md"])

holder = [sys.executable, "-c", "import subprocess, sys, time; "
          "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(8)']); time.sleep(8)"]
started = time.time()
try:
    bc._run_model(holder, "", 1)
    timed_out = False
except subprocess.TimeoutExpired:
    timed_out = True
check("R8 손자 프로세스가 파이프를 쥐어도 시간 제한을 지킴", timed_out and time.time() - started < 6, time.time() - started)
deaf = [sys.executable, "-c", "import time; time.sleep(8)"]  # stdin 을 읽지 않는다
started = time.time()
try:
    bc._run_model(deaf, "가" * 200_000, 1)
    timed_out = False
except subprocess.TimeoutExpired:
    timed_out = True
check("R8b 자식이 stdin 을 읽지 않아도 시간 제한을 지킴", timed_out and time.time() - started < 6, time.time() - started)
echo = bc._run_model([sys.executable, "-c", "import sys; sys.stdout.write(sys.stdin.read().upper())"], "abc", 10)
check("R8c 정상 경로는 출력·종료 코드를 그대로 돌려줌", echo.stdout == "ABC" and echo.returncode == 0, echo)

# R10. 일시 오류 항목 하나가 dream 을 막지 않는다(로그인 풀림만 막는다)
for stale in bc.queue_items():
    stale.unlink()
stuck, stuck_p = session()
bc.enqueue(stuck, stuck_p, None, "test")
bc.ask_model = transient
daily_calls = []
real_daily, dream.daily = dream.daily, lambda vault_path: daily_calls.append(vault_path)
real_sb, bc.run_sb = bc.run_sb, lambda *a, **k: None
bc.save_state("dream", {"last_catchup": time.time()})
dream.worker()
dream.daily, bc.run_sb = real_daily, real_sb
bc.ask_model = fake
check("R10 일시 오류로 대기열이 멈춰도 dream 은 돈다", len(daily_calls) == 1 and bc.queue_file(stuck).exists(), daily_calls)
bc.queue_file(stuck).unlink()

bc.save_state("remind", {})
bc.save_state("auth", {"failed_at": "2026-10-16T09:00", "message": "x"})
out = reminder(dict(os.environ, BRAIN_DIR=str(T / "없는 볼트")))
check("R9 볼트가 없어도 알리고 로그인 안내도 낸다", "볼트를 찾지 못해" in out and "없는 볼트" in out and "로그인이 풀려" in out, out[:200])
bc.save_state("auth", {})
no_vault_env = {k: w for k, w in os.environ.items() if k not in ("BRAIN_DIR", "SECOND_BRAIN")}
broken_home = T / "broken-home"
broken_home.mkdir()
(broken_home / "config.json").write_text('{"vault": "C:/Not', encoding="utf-8")
out = reminder(dict(no_vault_env, SECOND_BRAIN_HOME=str(broken_home)))
check("R9b config.json 이 깨지면 알림", "config.json 을 읽지 못함" in out, out[:200])
out = reminder(dict(no_vault_env, SECOND_BRAIN_HOME=str(T / "new-home")))
check("R9c 설정 전(config 없음)이면 알리지 않음", "볼트를 찾지 못해" not in out, out[:200])
bc.save_state("remind", {})
state_saved = state_path.read_text(encoding="utf-8")
state_path.write_text('{"broken', encoding="utf-8")
out = reminder(dict(os.environ))
state_path.write_text(state_saved, encoding="utf-8")
check("R9d 일지 상태 파일이 깨지면 대기열이 비어도 알림", not bc.queue_items() and "상태 파일" in out and "journal.json" in out, out[:200])

failing = T / "atomic" / "new.md"


class FullDisk:
    def __init__(self, f):
        self.f = f

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.f.close()

    def write(self, data):
        self.f.write(data[:1])
        self.f.flush()
        raise OSError(28, "No space left on device")


bc.open = lambda *a, **k: FullDisk(open(*a, **k))
try:
    bc.atomic_write(failing, "머리말\n", exclusive=True)
    stopped = False
except OSError:
    stopped = True
del bc.open
check("R7c 새 파일 쓰기가 실패하면 조각을 남기지 않음", stopped and not failing.exists())

# M. 모델 백엔드: sb.py 위치 후보·codex 실행 파일·codex exec 요약 호출(가짜 codex 래퍼)
spec_m = importlib.util.spec_from_file_location("bc_model", HOOKS / "brain_common.py")
m = importlib.util.module_from_spec(spec_m)
spec_m.loader.exec_module(m)
m.CFG.clear()
which_saved = shutil.which
MT = T / "model"
MT.mkdir()

# M1. sb_script(): Claude 경로가 없으면 .agents 경로
sb_claude, sb_agents = MT / "c" / "sb.py", MT / "a" / "sb.py"
sb_agents.parent.mkdir(parents=True)
sb_agents.write_text("print('x')\n", encoding="utf-8")
m.SB_CANDIDATES = (sb_claude, sb_agents)
pick_agents = m.sb_script()
sb_claude.parent.mkdir(parents=True)
sb_claude.write_text("print('x')\n", encoding="utf-8")
pick_claude = m.sb_script()
m.SB_CANDIDATES = (MT / "none1" / "sb.py", MT / "none2" / "sb.py")
check("M1 sb_script: Claude 경로 우선, 없으면 .agents 경로, 둘 다 없으면 None",
      pick_agents == sb_agents and pick_claude == sb_claude and m.sb_script() is None and m.sb_run("x") is None,
      (pick_agents, pick_claude))

# M1b. agents()·dream_source_on()
m.CFG.clear()
d_default = (m.agents(), m.dream_source_on("claude"), m.dream_source_on("codex"))
m.CFG.update(agents=["claude", "codex"])
d_agents = (m.dream_source_on("codex"),)
m.CFG.update(dream_sources=["claude"])
d_src = (m.dream_source_on("claude"), m.dream_source_on("codex"))
m.CFG.update(dream_sources="codex")
d_bad = (m.dream_source_on("claude"), m.dream_source_on("codex"))
m.CFG.clear()
check("M1b agents 기본 [claude], dream_sources 기본은 agents, 목록이 아니면 agents",
      d_default == (["claude"], True, False) and d_agents == (True,) and d_src == (True, False) and d_bad == (True, True),
      (d_default, d_agents, d_src, d_bad))

# M2. codex_exe(): CFG > PATH > LOCALAPPDATA 의 가장 최근 버전
la = MT / "localapp"
exes = {}
for i, ver in enumerate(("1.0.0", "2.0.0")):
    p = la / "OpenAI" / "Codex" / "bin" / ver / "codex.exe"
    p.parent.mkdir(parents=True)
    p.write_text("", encoding="utf-8")
    os.utime(p, (1_700_000_000 + i * 1000, 1_700_000_000 + i * 1000))
    exes[ver] = p
cfg_exe = MT / "cfg-codex.exe"
cfg_exe.write_text("", encoding="utf-8")
path_exe = MT / "path-codex"
path_exe.write_text("", encoding="utf-8")
la_saved = os.environ.get("LOCALAPPDATA")
os.environ["LOCALAPPDATA"] = str(la)
shutil.which = lambda name, *a, **k: str(path_exe) if name == "codex" else None
m.CFG.clear()
e_path = m.codex_exe()
m.CFG["codex_exe"] = str(cfg_exe)
e_cfg = m.codex_exe()
m.CFG["codex_exe"] = str(MT / "missing.exe")
e_badcfg = m.codex_exe()
shutil.which = lambda name, *a, **k: None
m.CFG.clear()
e_la = m.codex_exe()
if la_saved is None:
    os.environ.pop("LOCALAPPDATA", None)
else:
    os.environ["LOCALAPPDATA"] = la_saved
shutil.which = which_saved
want_la = str(exes["2.0.0"]) if WIN else None
check("M2 codex_exe: 설정 > PATH > (Windows) LOCALAPPDATA 최근 버전",
      e_cfg == str(cfg_exe) and e_path == str(path_exe) and e_badcfg == str(path_exe) and e_la == want_la,
      (e_cfg, e_path, e_badcfg, e_la))

# M3·M4. 가짜 codex: -o 파일에 stdin 앞 20자를 쓰고 인자·환경을 기록한다
fake_py = MT / "fake_codex.py"
codex_log = MT / "codex.log"
fake_py.write_text(r'''import os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_CODEX_LOG"], "a", encoding="utf-8") as f:
    f.write(repr(args) + "\nBRAIN_JOURNAL=" + str(os.environ.get("BRAIN_JOURNAL")) + "\ncwd=" + os.getcwd() + "\n")
data = sys.stdin.read()
if os.environ.get("FAKE_CODEX_MODE") == "auth":
    sys.stderr.write("Not logged in\n")
    sys.exit(1)
if os.environ.get("FAKE_CODEX_MODE") == "empty":
    sys.exit(0)
if os.environ.get("FAKE_CODEX_MODE") == "echo":
    sys.stderr.write("user: author 14015 auth token 얘기 " + "x" * 600 + "\n")
    sys.stderr.write("error: model not found\n")
    sys.exit(1)
if os.environ.get("FAKE_CODEX_MODE") == "fail":
    sys.stderr.write("stream disconnected\n")
    sys.exit(2)
out = args[args.index("-o") + 1]
with open(out, "w", encoding="utf-8") as f:
    f.write(data[:20] + "\n")
''', encoding="utf-8")
if WIN:
    wrapper = MT / "fake-codex.cmd"
    wrapper.write_text(f'@echo off\r\n"{sys.executable}" "{fake_py}" %*\r\n', encoding="utf-8")
else:
    wrapper = MT / "fake-codex"
    wrapper.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{fake_py}" "$@"\n', encoding="utf-8")
    wrapper.chmod(0o755)
os.environ["FAKE_CODEX_LOG"] = str(codex_log)
m.CFG.clear()
m.CFG.update(model_backend="codex", codex_exe=str(wrapper), model="gpt-test")
SYS_TXT, PROMPT_TXT = "SYSTEM-INSTRUCTION-가나다", "PROMPT-BODY-라마바"
got = m.ask_model(SYS_TXT, PROMPT_TXT)
log_txt = codex_log.read_text(encoding="utf-8")
args_line = log_txt.splitlines()[0]
check("M3 codex 백엔드: 답은 -o 파일 내용, stdin 으로 지시+본문, 인자에 지시 없음, BRAIN_JOURNAL=1, "
      "사용자 config.toml·execpolicy 규칙을 읽지 않음",
      got == (SYS_TXT + "\n\n" + PROMPT_TXT)[:20] and "'--ephemeral'" in args_line and "'-s', 'read-only'" in args_line
      and "'-m', 'gpt-test'" in args_line and "SYSTEM-INSTRUCTION" not in args_line and "PROMPT-BODY" not in args_line
      and "'--ignore-user-config'" in args_line and "'--ignore-rules'" in args_line
      and "BRAIN_JOURNAL=1" in log_txt, (got, log_txt[:300]))
# 모델은 인자로도 받는다
m.CFG.pop("model")
codex_log.write_text("", encoding="utf-8")
got2 = m.ask_model("s", "p", model="gpt-arg")
check("M3b model 인자가 CFG 보다 우선", got2 and "'gpt-arg'" in codex_log.read_text(encoding="utf-8"), got2)
try:
    m.ask_model("s", "p")
    no_model = False
except m.TransientError as e:
    no_model = "model 설정 없음" in str(e)
check("M3c codex 인데 model 없음 → TransientError", no_model)
m.CFG["model"] = "gpt-test"

os.environ["FAKE_CODEX_MODE"] = "auth"
try:
    m.ask_model("s", "p"); auth_m = False
except m.AuthError:
    auth_m = True
os.environ["FAKE_CODEX_MODE"] = "fail"
try:
    m.ask_model("s", "p"); fail_m = False
except m.TransientError:
    fail_m = True
except m.AuthError:
    fail_m = False
os.environ["FAKE_CODEX_MODE"] = "echo"
try:
    m.ask_model("s", "p"); echo_m = False
except m.TransientError:
    echo_m = True
except m.AuthError:
    echo_m = False
os.environ["FAKE_CODEX_MODE"] = "empty"
try:
    m.ask_model("s", "p"); empty_m = False
except m.TransientError:
    empty_m = True
os.environ.pop("FAKE_CODEX_MODE")
m.CFG["codex_exe"] = str(MT / "nope.exe")
shutil.which = lambda name, *a, **k: None
la_saved = os.environ.get("LOCALAPPDATA")
os.environ["LOCALAPPDATA"] = str(MT / "empty-la")
try:
    m.ask_model("s", "p"); noexe = False
except m.TransientError as e:
    noexe = "찾지 못함" in str(e)
shutil.which = which_saved
if la_saved is None:
    os.environ.pop("LOCALAPPDATA", None)
else:
    os.environ["LOCALAPPDATA"] = la_saved
check("M4 codex: 'Not logged in' 종료 1 → AuthError, 일반 실패·되울린 프롬프트의 author/14015/auth·빈 답·실행 파일 없음 → TransientError",
      auth_m and fail_m and echo_m and empty_m and noexe, (auth_m, fail_m, echo_m, empty_m, noexe))

# M5. model_backend 가 없으면 지금의 claude 경로(기본 모델 haiku)
m.CFG.clear()
seen = {}


def claude_run(cmd, prompt, timeout, **kw):
    seen["cmd"] = cmd
    return types.SimpleNamespace(stdout="claude 답", stderr="", returncode=0)


m._run_model = claude_run
m._which = lambda name: "claude.exe"
got5 = m.ask_model("s", "p")
shutil.which = which_saved
check("M5 model_backend 없음 → claude -p --model haiku", got5 == "claude 답" and seen["cmd"][:4] == ["claude.exe", "-p", "--model", "haiku"],
      seen.get("cmd", [])[:4])

# M6. 요약 뒤 임시 작업 폴더를 지우지 못해도(Windows 에서 시간 초과로 끝낸 프로세스가 파일을 쥐고 있을 때 PermissionError)
#     받은 답을 그대로 쓴다. 일시 오류로 바꾸면 같은 항목을 다시 요약해 사용량을 또 쓴다
def codex_run(cmd, prompt, timeout, **kw):
    Path(cmd[cmd.index("-o") + 1]).write_text("codex 답\n", encoding="utf-8")
    return types.SimpleNamespace(stdout="", stderr="", returncode=0)


rmtree_saved, removed = shutil.rmtree, []


def locked_rmtree(path, ignore_errors=False, *a, **k):
    removed.append((str(path), ignore_errors))
    if not ignore_errors:
        raise PermissionError(13, "다른 프로세스가 파일을 사용 중", str(path))


shutil.rmtree = locked_rmtree
m._run_model = codex_run
m.CFG.clear()
m.CFG.update(model_backend="codex", codex_exe=str(wrapper), model="gpt-test")
try:
    got6 = m.ask_model("s", "p")
except m.TransientError as e:
    got6 = f"TransientError: {e}"
m.CFG.clear()
m._run_model = claude_run
m._which = lambda name: "claude.exe"
try:
    got6c = m.ask_model("s", "p")
except m.TransientError as e:
    got6c = f"TransientError: {e}"
shutil.rmtree = rmtree_saved
shutil.which = which_saved
for path6, _ in removed:
    shutil.rmtree(path6, ignore_errors=True)
check("M6 임시 폴더 정리 실패(PermissionError)가 받은 답을 일시 오류로 바꾸지 않음(codex·claude 둘 다)",
      got6 == "codex 답" and got6c == "claude 답" and len(removed) == 2 and all(ign for _, ign in removed),
      (got6, got6c, removed))

# M7. 볼트에 쓰기 직전 비밀정보를 가린다(요약 도구·호출 경로와 상관없이): 일지 줄, dream 제안 파일
sv = MT / "scrub-vault"
(sv / "00_Inbox").mkdir(parents=True)
leak = "ghp_" + "a1B2c3D4e5" * 3
jp7 = bc.append_journal(sv, _dt.datetime(2026, 10, 2, 9, 0, tzinfo=bc.TZ), "shop-web", f"배포 토큰 {leak} 로 올렸다")
ip7 = dream.write_inbox(sv, [{"action": "add", "scope": "global", "project": "", "target": "",
                              "rule": f"키 {leak} 를 쓴다", "why": "이유", "evidence": "근거"}], "dream 규칙 제안", "메타")
text7 = jp7.read_text(encoding="utf-8") + ip7.read_text(encoding="utf-8")
check("M7 일지 줄·dream 제안 파일은 쓰기 직전에 비밀정보를 가림", leak not in text7 and text7.count("[비밀정보 제거됨]") == 2,
      text7[-300:])

# N. Windows 260자 한도를 넘는 기록 파일(데스크톱 앱의 폴더 없는 대화)도 일지·따라잡기·dream 이 읽는다.
#    그냥 열면 파일이 있어도 '없음'이 되어 대화가 조용히 빠졌다. 같은 세션이 두 폴더에 있으면 큰 쪽 하나만 본다.
keep_projects, keep_ask, keep_sources = bc.PROJECTS, bc.ask_model, bc.CFG.get("journal_sources")
bc.PROJECTS, bc.ask_model, bc.CFG["journal_sources"] = T / "long-projects", fake, ["claude"]
nid = str(uuid.uuid4())
deep = bc.PROJECTS / ("C--" + "s" * (270 - len(str(bc.PROJECTS)) - len(nid) - len(".jsonl") - 5))
short = bc.PROJECTS / "C--short"
for folder in (deep, short):
    folder.mkdir(parents=True)
nsw = os.path.join(SCRATCH, "scratch-workspaces", "long", "scratch")
nts = [(_dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(minutes=m)).strftime("%Y-%m-%dT%H:%M:%SZ") for m in (70, 65)]
nrows = [line("user", "긴경로 대화를 고쳐줘 " + "내용 " * 400, nts[0], cwd=nsw),
         line("assistant", "고쳤습니다 " + "답 " * 200, nts[1], cwd=nsw)]
np, ncopy = deep / f"{nid}.jsonl", short / f"{nid}.jsonl"
with open(bc.long_path(np), "w", encoding="utf-8") as f:
    f.write("\n".join(nrows) + "\n")
ncopy.write_text(nrows[0] + "\n", encoding="utf-8")  # 폴더를 옮겨 이어 갈 때 남는 앞부분 복사본
for p in (np, ncopy):
    os.utime(bc.long_path(p), (time.time() - 3600,) * 2)
check("N1 260자 넘는 기록 파일을 찾고, 같은 세션은 큰 쪽 하나만", len(str(np)) > 260 and bc.transcripts(time.time() - 7200) == [np],
      (len(str(np)), bc.transcripts(time.time() - 7200)))
nrow = dream.collect(time.time() - 7200)[0]
check("N2 dream 발췌에 한 번만 들어감", [r[3] for r in nrow if "긴경로" in r[2]] == [nid], len(nrow))
dream.catchup()
nqueued = bc.queue_file(nid).exists()
bc.drain_queue("journal")
nstate = bc.load_state("journal").get(nid, {})
check("N3 따라잡기가 넣고 일지에 기록됨(기록 파일 없음으로 버리지 않음)",
      nqueued and nstate.get("done") == 2 and nstate.get("size") == bc.long_path(np).stat().st_size, (nqueued, nstate))
dream.catchup()
check("N4 바뀌지 않은 세션을 다시 넣지 않음", not bc.queue_file(nid).exists())
check("N5 짧은 경로와 이미 붙은 경로는 그대로", bc.long_path(ncopy) == ncopy and bc.long_path(bc.long_path(np)) == bc.long_path(np))
if WIN:
    check("N6 네트워크 경로는 UNC 표기", str(bc.long_path("\\\\srv\\share\\" + "a" * 250)).startswith("\\\\?\\UNC\\srv\\share\\"))
bc.long_path(np).unlink()  # 임시 폴더 정리(rmtree)는 긴 경로를 못 지운다
bc.PROJECTS, bc.ask_model = keep_projects, keep_ask
bc.CFG.pop("journal_sources") if keep_sources is None else bc.CFG.update(journal_sources=keep_sources)

# T. 작업 중에 끼어들어 친 말: Claude Code 는 user 줄이 아니라 attachment(queued_command)로만 남긴다. 교정이 많이 나오는 자리인데
#    일지·dream 이 통째로 놓쳤다. 작업 알림·다른 세션·출처 없는 앱 알림도 같은 꼴이라 사람 것만 읽는다.
def queued(prompt, kind="human", mode="prompt", ts="2026-10-16T00:03:00Z", meta=False, **extra):
    a = {"type": "queued_command", "prompt": prompt, "commandMode": mode, "timestamp": ts}
    a.update({"origin": {"kind": kind}} if kind else {}, **({"isMeta": True} if meta else {}))
    return dict({"type": "attachment", "attachment": a, "isSidechain": False, "cwd": WORK, "timestamp": ts}, **extra)


check("T1 사람이 끼어든 말만 사용자 말로(글·블록 둘 다)",
      bc.message_of(queued("아니 표 말고 목록으로")) == ("user", "아니 표 말고 목록으로")
      and bc.message_of(queued([{"type": "text", "text": "멈춰"}, {"type": "image", "source": {}}])) == ("user", "멈춰"))
others = [queued("끝났다", "task-notification", "task-notification"), queued("다른 세션 말", "peer"),
          queued("ls -al", mode="bash"), queued("앱이 붙인 글", meta=True),
          queued("<ci-monitor-event>자동 알림", None), queued("하위 에이전트 안", isSidechain=True), queued("  "),
          {"type": "attachment", "attachment": {"type": "hook_success", "content": "x"}}, {"type": "attachment", "attachment": "깨짐"}]
check("T2 작업 알림·다른 세션·앱 알림·하위 에이전트·빈 말·다른 첨부는 뺌", [bc.message_of(o) for o in others] == [None] * len(others),
      [bc.message_of(o) for o in others])
events = [f'<{tag} id="1">자동 글</{tag}>' for tag in ("side-sessions-event", "artifact-view-context", "ci-monitor-event",
                                                    "cross-session-message", "task-notification")]
check("T2b 앱이 사용자 줄에 끼워 넣은 알림 블록은 사람 말이 아님(AI 글의 같은 글자는 그대로)",
      all(bc.message_of(json.loads(line("user", e, _recent(5)))) is None
          and bc.message_of(json.loads(line("user", f"{e}\n이어서 해줘", _recent(5)))) == ("user", "이어서 해줘")
          and bc.message_of(json.loads(line("assistant", e, _recent(5)))) == ("assistant", e) for e in events))
keep_projects, keep_sources = bc.PROJECTS, bc.CFG.get("dream_sources")
bc.PROJECTS, bc.CFG["dream_sources"] = T / "midturn-projects", ["claude"]
qp = bc.PROJECTS / slug(WORK) / f"{uuid.uuid4()}.jsonl"
qp.parent.mkdir(parents=True)
qp.write_text("\n".join([line("user", "표를 만들어줘", _recent(50)), line("assistant", "표로 만들고 있습니다.", _recent(45)),
                         *(json.dumps(queued(t, ts=_recent(40)), ensure_ascii=False, separators=sep)
                           for t, sep in (("아니 표 말고 목록으로 해", (",", ":")), ("다음부터 항상 목록으로", (", ", ": ")))),
                         line("assistant", "목록으로 바꿨습니다.", _recent(35))]) + "\n", encoding="utf-8")
got = [m["text"] for m in bc.read_transcript(qp)[0] if m["role"] == "user"]
blocks = [r[2] for r in dream.collect(time.time() - 7200)[0]]
check("T3 기록 읽기·dream 발췌에 들어가고, 바로 앞 답이 함께 붙음",
      got == ["표를 만들어줘", "아니 표 말고 목록으로 해", "다음부터 항상 목록으로"] and len(blocks) == 3
      and "A: 표로 만들고 있습니다.\nU: 아니 표 말고 목록으로 해" in blocks[1], (got, len(blocks)))
# 발췌는 앞 답의 끝 300자, 말의 앞 1500자만 쓴다. 그 경계가 비밀 값 가운데에 걸려도 조각이 나가지 않는다
qp.write_text("\n".join([line("assistant", "키는 sk-ant-oat01-" + "Zq9x" * 24 + " " + "나" * 250, _recent(30)),
                         line("user", "가" * 1400 + " eyJ" + "hbGc" * 12 + "." + "eyJz" * 20 + "." + "Zq9x" * 12, _recent(25)),
                         line("assistant", "비밀번호는 Abcd1234!xyz " + "다" * 290, _recent(20)), line("user", "확인", _recent(15))]) + "\n",
              encoding="utf-8")
cut = "".join(r[2] for r in dream.collect(time.time() - 7200)[0])
check("T4 발췌를 자르는 자리가 비밀 값 가운데여도 조각이 남지 않음",
      "나" * 250 in cut and "U: 확인" in cut and not [x for x in ("Zq9x", "hbGc", "eyJz", "!xyz") if x in cut], cut[:200])
bc.PROJECTS = keep_projects
bc.CFG.pop("dream_sources") if keep_sources is None else bc.CFG.update(dream_sources=keep_sources)

# O. 지난달 파일을 년/월 폴더로 옮긴 볼트: 늦게 온 일지 줄은 옮긴 파일에 붙고, 옮긴 dream 제안도 '이미 제안됨'에 든다
ov = T / "moved-vault"
old_day = ov / "10_Daily" / "Journal" / "2026" / "11" / "2026-11-30 세션.md"
old_day.parent.mkdir(parents=True)
old_day.write_text("# 2026-11-30 세션\n\n- 09:00 [a] 앞 줄\n", encoding="utf-8")
wrote = bc.append_journal(ov, _dt.datetime(2026, 11, 30, 18, 0, tzinfo=bc.TZ), "b", "늦게 온 줄")
fresh = bc.append_journal(ov, _dt.datetime(2026, 12, 1, 9, 0, tzinfo=bc.TZ), "b", "새 날")
check("O1 옮긴 일지에 이어 쓰고 같은 이름의 새 파일을 만들지 않음, 새 날은 예전 자리",
      wrote == old_day and old_day.read_text(encoding="utf-8").endswith("- 09:00 [a] 앞 줄\n- 18:00 [b] 늦게 온 줄\n")
      and fresh.parent.name == "Journal" and len(list(ov.rglob("*세션.md"))) == 2)
moved_dream = ov / "90_Archive" / "2026" / "12" / f"{bc.now():%Y-%m-%d} dream 규칙 제안.md"
moved_dream.parent.mkdir(parents=True)
moved_dream.write_text("---\ntype: dream\n---\n## 1. 추가\n- 규칙: 옮겨 둔 제안\n", encoding="utf-8")
check("O2 년/월 폴더로 옮긴 dream 제안도 이미 제안됨에", "옮겨 둔 제안" in dream.proposed_before(ov))

outside = T / "outside-journal"
outside.mkdir()
(outside / "2026-10-05 세션.md").write_text("# 밖\n\n- 09:00 [a] 밖의 줄\n", encoding="utf-8")
(outside / "2026-10-05 dream 규칙 제안.md").write_text(f"---\ntype: dream\n---\n- 규칙: 밖의 제안\n", encoding="utf-8")
(outside / f"{bc.now():%Y-%m-%d} dream 규칙 제안.md").write_text("---\ntype: dream\n---\n- 규칙: 밖의 제안\n", encoding="utf-8")
for link in (ov / "10_Daily" / "Journal" / "old", ov / "90_Archive" / "old"):
    if WIN:
        import _winapi
        _winapi.CreateJunction(str(outside), str(link))
    else:
        link.symlink_to(outside, target_is_directory=True)
inside = bc.append_journal(ov, _dt.datetime(2026, 10, 5, 10, 0, tzinfo=bc.TZ), "b", "새 줄")
try:
    (ov / "10_Daily" / "Journal" / "2026-10-06 세션.md").symlink_to(outside / "2026-10-05 세션.md")
    bc.append_journal(ov, _dt.datetime(2026, 10, 6, 10, 0, tzinfo=bc.TZ), "b", "새 줄")
    refused = False
except OSError:  # 링크라 쓰지 않음. Windows 에서 링크를 만들 권한이 없어도 여기로 온다
    refused = True
check("O3 볼트 밖으로 나가는 링크 너머의 일지·제안은 읽지도 고치지도 않음",
      inside.parent == ov / "10_Daily" / "Journal" and "밖의 줄" not in inside.read_text(encoding="utf-8") and refused
      and "새 줄" not in (outside / "2026-10-05 세션.md").read_text(encoding="utf-8") and "밖의 제안" not in dream.proposed_before(ov))

# L. 요약용 claude 로그인: 1년짜리 토큰 파일, 끝나기 전 알림, 모델을 부르지 않은 항목이 '로그인 정상'으로 적지 않음
lspec = importlib.util.spec_from_file_location("bc_login", HOOKS / "brain_common.py")
lc = importlib.util.module_from_spec(lspec)
lspec.loader.exec_module(lc)
lc.TOKEN_FILE, lc.STATE = T / "claude-token", T / "login-state"
PARENT = {"CLAUDE_CODE_OAUTH_TOKEN": "앱이-넣은-값", "ANTHROPIC_API_KEY": "sk-key", "ANTHROPIC_BASE_URL": "http://127.0.0.1:9"}
saved_env = {k: os.environ.get(k) for k in PARENT}
os.environ.update(PARENT)
no_file = lc.claude_env()
tok = "sk-ant-oat01-" + "Ab1_" * 12
shapes = [tok.encode(), b"\xef\xbb\xbf" + tok.encode() + b"\r\n", (tok + "\r\n").encode("utf-16"),
          (tok[:30] + "\r\n" + tok[30:]).encode()]
read = []
for raw in shapes:
    lc.TOKEN_FILE.write_bytes(raw)
    read.append(lc.claude_token())
with_file = lc.claude_env()
check("L1 토큰은 파일에서만(BOM·UTF-16·끊긴 줄도). 토큰을 쓰면 먼저 쓰이는 API 키와 다른 주소를 빼고, 안 쓰면 그대로 둠",
      read == [tok] * 4 and with_file["CLAUDE_CODE_OAUTH_TOKEN"] == tok and with_file["BRAIN_JOURNAL"] == "1"
      and not any(k.startswith("ANTHROPIC_") for k in with_file)
      and "CLAUDE_CODE_OAUTH_TOKEN" not in no_file and no_file["ANTHROPIC_API_KEY"] == "sk-key")
for k, val in saved_env.items():
    os.environ.pop(k) if val is None else os.environ.update({k: val})
broken = []
lc._which = lambda name: "claude.exe"
lc._run_model = fake_run("Invalid auth token · Fix external auth token", 1)
for raw in ("명령을 붙여 넣음".encode("utf-8"), tok.encode("utf-16-le"), tok.encode()):
    lc.TOKEN_FILE.write_bytes(raw)
    try:
        lc.ask_model("s", "p")
        broken.append("통과")
    except Exception as e:  # noqa: BLE001 — 어떤 예외인지 본다
        broken.append(type(e).__name__ if tok not in str(e) and "명령" not in str(e) else "값이 샘")
check("L1b 토큰 모양이 아니거나 CLI 가 토큰을 거절하면 로그인 문제로(항목을 버리지 않게), 내용은 내지 않음", broken == ["AuthError"] * 3, broken)
lc.TOKEN_FILE.write_text(tok, encoding="utf-8")
os.utime(lc.TOKEN_FILE, (time.time() - 100 * 86400,) * 2)
tok_end = lc.claude_login_end()
lc.TOKEN_FILE.write_text(" \n", encoding="utf-8")
blank = lc.claude_token() is None
lc.TOKEN_FILE.unlink()
check("L2 토큰은 파일을 만든 날부터 1년, 빈 파일은 없는 것", blank and round((tok_end - lc.now()).total_seconds() / 86400) == 265, tok_end)

if WIN:
    trap, real_bin = T / "trap-repo", T / "real-bin"
    for folder in (trap, trap / "bin", real_bin):
        folder.mkdir()
        for name in ("claude", "codex"):
            (folder / f"{name}.cmd").write_text("@exit 0\n", encoding="utf-8")
    rooted = os.path.splitdrive(str(trap / "bin"))[1]  # "/bin" 처럼 드라이브가 없는 항목
    probe = ("import json, os, shutil, sys; sys.path.insert(0, sys.argv[1]); import brain_common as bc; out = []\n"
             "bc._run_model = lambda cmd, *a, **k: used.append(cmd[0]) or (_ for _ in ()).throw(OSError())\n"
             "for first in ('', '.', 'bin', sys.argv[3]):\n"
             "    os.environ['PATH'] = first + os.pathsep + sys.argv[2]; used = [bc._which('claude'), bc.codex_exe()]\n"
             "    bc.note_login_end()\n"
             "    try: bc.ask_model('s', 'p')\n"
             "    except bc.TransientError: pass\n"
             "    out.append([shutil.which('claude'), used])\n"
             "os.environ['PATH'] = ''; out.append([shutil.which('claude'), [bc._which('claude')]])\n"
             "print(json.dumps(out))")
    runs = []
    for flag in (None, "1"):  # 이 변수가 있으면 Python 3.12 부터는 현재 폴더를 먼저 보지 않는다. 옛 Python 과 다른 도구에는 없다
        penv = {k: val for k, val in os.environ.items() if k.lower() != "nodefaultcurrentdirectoryinexepath"}
        penv.update({"NoDefaultCurrentDirectoryInExePath": flag} if flag else {}, SECOND_BRAIN_HOME=str(T / "probe-home"))
        r = subprocess.run([sys.executable, "-c", probe, str(HOOKS), str(real_bin), rooted], cwd=trap, env=penv,
                           capture_output=True, text=True)
        runs.append(json.loads(r.stdout or "[]") or r.stderr[-300:])
    good = [str(real_bin / f"{name}.CMD").lower() for name in ("claude", "codex", "claude", "claude")]
    check("L2b 세션을 연 저장소·상대 경로·드라이브 없는 경로에 든 claude·codex 는 쓰지 않고 PATH 의 것을 씀(찾는 곳마다)",
          all([[x.lower() for x in used] for _, used in run[:4]] == [good] * 4 and run[4][1] == [None] for run in runs)
          and not os.path.splitdrive(runs[0][0][0])[0], runs)

# 로그인이 끝나는 때는 떼어 낸 dream 프로세스가 적고, 세션 시작 알림은 적힌 것만 읽는다
fake_cli = T / ("status.cmd" if WIN else "status.sh")
(T / "status.py").write_text("import json, os, sys, time\nassert sys.argv[1:] == ['auth', 'status']\n"
                             "json.dump([os.getcwd(), sorted(k for k in os.environ if k.startswith('CLAUDE'))], open(os.environ['FAKE_SEEN'], 'w'))\n"
                             "time.sleep(float(os.environ.get('FAKE_SLEEP', 0)))\n"
                             "print(os.environ['FAKE_STATUS'])\n", encoding="utf-8")
fake_cli.write_text(f'@"{sys.executable}" "%~dp0status.py" %*\n' if WIN
                    else f'#!/bin/sh\n"{sys.executable}" "$(dirname "$0")/status.py" "$@"\n', encoding="utf-8")
fake_cli.chmod(0o755)
real_run = importlib.util.module_from_spec(lspec)
lspec.loader.exec_module(real_run)
real_run.TOKEN_FILE, real_run.STATE, real_run._which = lc.TOKEN_FILE, lc.STATE, lambda name: str(fake_cli)


os.environ.update(FAKE_SEEN=str(T / "status-seen.json"), CLAUDE_CODE_OAUTH_TOKEN="앱이-넣은-값")


def noted(status, **kw):
    os.environ["FAKE_STATUS"] = status
    real_run.note_login_end(**kw)
    return real_run.load_state("login").get("ends")


END = '{"loggedIn": true, "loginExpiresAt": "2027-01-21T21:46:06.495Z"}'
first_end = noted(END)
seen_cwd, seen_env = json.loads((T / "status-seen.json").read_text(encoding="utf-8"))
unknown = [noted(x) for x in ('{"loggedIn": true}', "Not logged in", "[]", '{"loginExpiresAt": "9999-12-31T23:59:59Z"}')]
noted(END)
os.environ["FAKE_SLEEP"] = "8"
slow_start = time.monotonic()
after_slow = noted(END.replace("2027", "2028"), timeout=1)
slow = time.monotonic() - slow_start
os.environ.pop("FAKE_SLEEP")
real_run.TOKEN_FILE.write_text(tok, encoding="utf-8")
with_token = noted(END)
real_run.TOKEN_FILE.unlink()
noted(END)
real_run.CFG["model_backend"] = "codex"
with_codex = noted(END)
check("L3 끝나는 때를 적음: 옛 CLI·로그인 안 됨·이상한 날짜·토큰·codex 면 비우고, 느리면 끝내고 앞의 값을 남김",
      first_end == "2027-01-22T06:46+09:00" and unknown == [None] * 4 and after_slow == first_end and slow < 6
      and with_token is None and with_codex is None, (first_end, unknown, after_slow, with_token, with_codex, round(slow, 1)))
check("L3a CLI 는 저장소가 아니라 hook 폴더에서, 앱이 넣은 CLAUDE* 없이 부름",
      os.path.normcase(os.path.realpath(seen_cwd)) == os.path.normcase(os.path.realpath(HOOKS)) and seen_env == ["CLAUDE_CONFIG_DIR"],
      (seen_cwd, seen_env))
os.environ.pop("CLAUDE_CODE_OAUTH_TOKEN")

# 세션 시작·끝의 떼어 낸 프로세스가 실제로 적고, 확인이 고장 나도 대기열은 처리한다
journal_hook = load("brain-journal")
keep_which, keep_drain, keep_sleep, drained = bc._which, bc.drain_queue, time.sleep, []
bc._which, bc.drain_queue, time.sleep = (lambda name: str(fake_cli)), (lambda name: drained.append(name)), (lambda s: None)
bc.note_login_end = real_note
ends = []
for worker in (dream.worker, journal_hook.worker):
    bc.save_state("login", {})
    worker()
    ends.append(bc.load_state("login").get("ends"))
bc._run_model, keep_run = (lambda *a, **k: (_ for _ in ()).throw(RuntimeError("확인 고장"))), bc._run_model
for worker in (dream.worker, journal_hook.worker):
    worker()
bc._run_model, bc._which, bc.drain_queue, time.sleep = keep_run, keep_which, keep_drain, keep_sleep
bc.note_login_end = lambda *a, **k: None
os.environ.pop("FAKE_STATUS")
check("L3b 세션 시작·끝에서 끝나는 때를 적고, 확인이 고장 나도 앞의 값을 남기고 대기열 처리는 계속",
      ends == [first_end] * 2 and bc.load_state("login").get("ends") == first_end and drained == ["dream", "journal"] * 2
      and "로그인이 끝나는 때를 확인하지 못함: RuntimeError" in (T / "logs" / "brain-common.log").read_text(encoding="utf-8"), (ends, drained))
bc.save_state("login", {})

lhome = T / "login-home"
lhome.mkdir()


def login_lines(days=None, clear=True, **auth):
    """로그인이 days 일 뒤 끝난다고 적혀 있을 때 알림 hook 이 낸 로그인·토큰·막힌 대기열 줄."""
    state = lhome / "state"
    state.mkdir(exist_ok=True)
    if clear:
        (state / "remind.json").unlink(missing_ok=True)
    ends = None if days is None else (bc.now() + _dt.timedelta(days=days)).isoformat(timespec="minutes")
    (state / "login.json").write_text(json.dumps({"ends": ends}), encoding="utf-8")
    (state / "auth.json").write_text(json.dumps(auth), encoding="utf-8")
    return [ln for ln in reminder(dict(os.environ, SECOND_BRAIN_HOME=str(lhome))).splitlines() if "요약용" in ln or "2일 넘게" in ln]


def token_age(days):
    (lhome / "claude-token").write_text(tok, encoding="utf-8")
    os.utime(lhome / "claude-token", (time.time() - days * 86400,) * 2)


near, again = login_lines(9), login_lines(9, clear=False)
until = (bc.now() + _dt.timedelta(days=6)).date()
check("L4 로그인이 끝나 가면 멈추기 전에 며칠까지인지 알리고, 같은 날 두 번 알리지 않음",
      len(near) == 1 and f"{until.month}월 {until.day}일 전에 터미널에서 claude auth login" in near[0] and again == [], (near, again))
check("L4b 아직 멀었거나, 모르거나, 적힌 날이 이미 지났으면(낡은 기록) 조용하고, 언제든 끊길 수 있는 때는 '되도록 오늘'",
      login_lines(20) == login_lines() == login_lines(-2) == [] and all("되도록 오늘 터미널에서" in "".join(login_lines(d)) for d in (3, 1)))
(lhome / "config.json").write_text('{"model_backend": "codex"}', encoding="utf-8")
codex_quiet = login_lines(9)
(lhome / "config.json").unlink()
check("L4c 요약 도구가 codex 면 쓰지 않는 claude 로그인 이야기를 하지 않음", codex_quiet == [], codex_quiet)
old_fail = (bc.now() - _dt.timedelta(hours=3)).isoformat(timespec="minutes")
failed = login_lines(9, failed_at=old_fail, message="x")
check("L5 이미 풀렸으면 풀렸다는 안내만", len(failed) == 1 and "풀려 있어" in failed[0], failed)
token_age(30)
token_failed = login_lines(9, failed_at=old_fail, message="x")
token_age(360)
token_near = login_lines(90)
check("L6 토큰을 쓰면 토큰 이야기로: 맞지 않을 때와 1년이 다 될 때, 토큰 값은 내지 않음",
      len(token_failed) == 1 and "claude setup-token" in token_failed[0] and "claude-token" in token_failed[0]
      and len(token_near) == 1 and "claude setup-token" in token_near[0] and tok not in token_failed[0] + token_near[0],
      (token_failed, token_near))
token_age(0)
# 그동안 대기열이 오래 막혀 있었어도 '요약이 멈춰 있습니다'로 말하지 않는다: 까닭을 알고, 이 세션의 dream 이 곧 처리한다
(lhome / "state" / "queue").mkdir()
old_item = {"session_id": "old", "queued_at": (bc.now() - _dt.timedelta(days=4)).isoformat()}
(lhome / "state" / "queue" / "old.json").write_text(json.dumps(old_item), encoding="utf-8")
check("L6b 풀린 뒤에 새 토큰을 넣었으면, 아직 불러 보지 않은 토큰을 맞지 않다고 하지 않음", login_lines(9, failed_at=old_fail, message="x") == [])
token_age(30)
stuck_same_day = [login_lines(failed_at=old_fail, message="x"), login_lines(clear=False, failed_at=old_fail, message="x")]
stuck_unknown = login_lines()
token_age(2)  # 새 토큰을 넣고 이틀이 지나도록 그대로다(부르지도 못함)
stuck_after = login_lines(failed_at=(bc.now() - _dt.timedelta(days=5)).isoformat(timespec="minutes"), message="x")
check("L6d 새 토큰을 넣은 뒤에도 계속 막혀 있으면 조용히 있지 않음", len(stuck_after) == 1 and "2일 넘게" in stuck_after[0], stuck_after)
check("L6c 오래 막힌 대기열: 로그인 탓이면 로그인 안내 하나만, 까닭을 모르면 로그를 보자고 제안",
      [len(x) for x in stuck_same_day] == [1, 0] and len(stuck_unknown) == 1 and "2일 넘게" in stuck_unknown[0], (stuck_same_day, stuck_unknown))

for stale in bc.queue_items():
    stale.unlink()
skip_id = str(uuid.uuid4())
skip_p = T / "proj" / f"{skip_id}.jsonl"
skip_p.write_text(line("user", "짧은 말", "2026-10-16T00:01:00Z") + "\n", encoding="utf-8")
bc.note_auth(False, "로그인 풀림")
bc.enqueue(skip_id, skip_p, None, "test")
bc.drain_queue("journal")
kept_fail = bool(bc.load_state("auth").get("failed_at"))


def limited(*a, **k):
    raise bc.TransientError("usage limit")


# 로그인은 고쳤는데 다른 까닭(사용량 한도)으로 실패한다: '풀렸다'는 옛 기록이 남으면 틀린 안내가 되풀이되거나 아무 안내도 없다
bc.ask_model = limited
lim_id, lim_p = session()
bc.enqueue(lim_id, lim_p, None, "test")
after_limit = [bc.drain_queue("journal"), bc.load_state("auth")]
for run in (dream.daily, dream.weekly):
    bc.note_auth(False, "로그인 풀림")
    keep_state, keep_rules, keep_collect = bc.load_state("dream"), dream.dream_rules, dream.collect
    dream.dream_rules = lambda: ["- 규칙"] * 5
    dream.collect = lambda *a, **k: ([(bc.now(), "p", "### 말\n", "s")], {"p": set()}, 0)
    bc.save_state("dream", {})
    run(v)
    after_limit.append(bc.load_state("auth"))
    dream.dream_rules, dream.collect = keep_rules, keep_collect
    bc.save_state("dream", keep_state)
check("L8 로그인 말고 다른 까닭으로 실패하면 '로그인 풀림' 기록을 지움(일지·dream·정리)", after_limit == ["transient", {}, {}, {}], after_limit)
for stale in bc.queue_items():
    stale.unlink()
bc.note_auth(False, "로그인 풀림")
bc.ask_model = fake
ok_id, ok_p = session()
bc.enqueue(ok_id, ok_p, None, "test")
bc.drain_queue("journal")
check("L7 모델을 부르지 않은 항목은 '로그인 풀림'을 지우지 않고, 실제로 요약되면 지움",
      kept_fail and not bc.queue_items() and not bc.load_state("auth"))

# H. sb lint 로 hook 이 만든 파일 형식 확인
r = subprocess.run([sys.executable, str(SB), "lint", str(jp), *map(str, files)], capture_output=True,
                   env=dict(os.environ, SECOND_BRAIN=str(v)))
lint_out = r.stdout.decode("utf-8")
check("H1 sb lint: 일지·dream 파일 문제 0건", "문제 0건" in lint_out, lint_out.strip().splitlines()[-1] if lint_out else r.stderr[:200])

print("\n== 일지 ==\n" + jp.read_text(encoding="utf-8"))
print("== dream 제안 ==\n" + body)
print(f"합계: {sum(ok for _, ok in results)}/{len(results)} 통과")
if not os.environ.get("BRAIN_TEST_KEEP"):
    shutil.rmtree(T, ignore_errors=True)
else:
    print(f"임시 폴더: {T}")
sys.exit(0 if all(ok for _, ok in results) else 1)
