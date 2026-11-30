# 세컨드 브레인 킷 Codex 지원 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Claude Code만 / Codex만 / 둘 다, Windows·macOS 어느 조합에서도 일지·dream·`/inbox`(`$inbox`)·알림이 돌고, 채택 규칙은 볼트 원본 하나에서 두 에이전트 지침 파일로 동기화된다.

**Architecture:** 규칙 원본 파서·렌더러·동기화를 `sb.py` 옆 새 모듈 `sb_rules.py`에 두고 `sb rules …` 명령으로 연다. hook은 `~/.second-brain/hooks/`에 깔고 `sb.py`를 하위 프로세스로 불러 원본을 읽는다(지금 `run_sb("index")`와 같은 방식). 설치는 `tools/setup.py`가 환경을 찾고 묻고, Claude 부분은 `tools/claude_setup.py`, Codex 부분은 새 `tools/codex_setup.py`가 맡는다.

**Tech Stack:** Python 3.9+ 표준 라이브러리, `unittest`, 기존 시나리오 시험 `tests/brain_hooks_scenario.py`, GitHub Actions(windows·ubuntu·macos).

**Spec:** `docs/superpowers/specs/2026-11-26-codex-support-design.md`

## Global Constraints

- Python 3.9+ 표준 라이브러리만. `install.ps1`은 ASCII만.
- 규칙 원본: `<볼트>/99_System/배운 규칙.md`, frontmatter `type: system`·`tags: []`·`created`. 전역 규칙 최대 30줄, `[Lnn]`·`[Pnn]` 번호는 다시 쓰지 않는다.
- 사본 구역 표식: `<!-- brain:rules:start -->` ~ `<!-- brain:rules:end -->`(`<!-- brain:start -->` 블록 안). 구역 밖은 사용자 소유라 바꾸지 않는다.
- 기존 `- [Lnn] 문구` 줄과 기존 메모리 파일의 `description:` 줄은 바이트 그대로(rsi-kit v1이 이 두 가지로 규칙과 문구 변경을 읽는다).
- 생성하는 프로젝트 메모리 파일은 출처와 상관없이 `source: dream`.
- 다른 도구의 hook 그룹(예: Orca)은 그대로 둔다. 파일은 바뀔 때만 `<파일>.bak-<날짜시각>` 백업 후 원자적으로 쓴다. 기존 파일의 줄바꿈(CRLF/LF)과 BOM을 유지한다.
- `~/.codex/config.toml`은 쓰지 않는다(읽기만).
- Codex `AGENTS.md`가 32 KiB(32768바이트)를 넘게 되면 동기화를 멈추고 알린다.
- hook 파일 위치 `~/.second-brain/hooks/`. Claude 명령은 `"$HOME/.second-brain/hooks/<이름>"`, Codex 명령은 설치 때 펼친 절대 경로(슬래시).
- `codex exec` 호출: `-m <모델> -s read-only --ephemeral --skip-git-repo-check -C <빈 임시 폴더> -o <임시 파일>`, 지시+자료는 **stdin으로만**, 환경 변수 `BRAIN_JOURNAL=1`.
- **커밋·push는 사용자가 요청할 때만**(판단 방식 10번). 각 작업 끝은 "체크포인트"(`git add <바꾼 파일들>`만)다. `git add -A` 금지: 사용자의 미추적 파일 `docs/내가-쓰는-방법.md`가 있다. 작업 브랜치 `feat/codex-support`.
- 시험은 실제 `~/.claude`·`~/.codex`·`~/.second-brain`·볼트를 건드리지 않는다(`CLAUDE_CONFIG_DIR`·`CODEX_HOME`·`SECOND_BRAIN_HOME`·`BRAIN_DIR`·`--home`을 임시 폴더로).

## Review Focus

1. **사람이 Obsidian에서 원본을 고치다 형식을 깬 경우**(모르는 줄, `[L]` 번호 없는 규칙 줄, frontmatter에 `updated:`가 붙음): frontmatter는 무시하고, 규칙 형식이 깨진 줄이 있으면 `check`·`sync`가 줄 번호와 함께 알리고 **사본을 하나도 쓰지 않는다**. → Task 2 `test_parse_rejects_broken_rule_line`, Task 3 `test_sync_refuses_broken_book`.
2. **CRLF·BOM이 있는 `CLAUDE.md`/`AGENTS.md`**: 구역만 바뀌고 줄바꿈·BOM은 그대로. → Task 3 `test_replace_region_keeps_crlf_and_bom`.
3. **이미 깨진(JSON이 아닌) `hooks.json`/`settings.json`**: 덮어쓰지 않고 오류로 멈춘다. → Task 7 `test_invalid_hooks_json_untouched`.
4. **홈 경로에 공백·한글이 있는 Windows 사용자**(예 `C:\Users\홍 길동`): Codex hook 명령의 경로가 따옴표로 감싸지고 실제로 실행된다. → Task 7 `test_command_quotes_path_with_space_and_korean`.
5. **이 PC에서 볼트를 못 찾음**(설정 없음, 폴더 없음, 동기화 전): `sync`는 아무 파일도 쓰지 않고 한 줄로 알리며, 세션 시작 hook은 조용히 넘어간다. → Task 3 `test_sync_without_vault_writes_nothing`, Task 6 시나리오 `R3`.

---

### Task 1: Codex 데스크톱 앱 실측 (사용자 승인·조작 필요, 코드 없음)

**Files:**
- Modify: `docs/superpowers/specs/2026-11-26-codex-support-design.md` 5.9 "구현 첫 단계에서 실측할 것" 아래에 결과 줄 추가

**Interfaces:**
- Produces: 결과 세 가지(앱이 SessionStart hook을 실행하나 / `$스킬`을 부를 수 있나 / 앱 대화 source 값)와, 스킬 자동 선택을 끄는 설정의 실제 위치(`agents/openai.yaml`의 `allow_implicit_invocation: false` 동작 여부). Task 7·10이 이 값을 쓴다.

- [ ] **Step 1: 사용자에게 승인받기** — `~/.codex/hooks.json`에 시험용 SessionStart 그룹 하나(명령: 홈의 임시 파일 `~/.second-brain/state/probe-sessionstart.txt`에 시각을 한 줄 덧붙이는 Python 한 줄)와 `~/.agents/skills/sb-probe/SKILL.md`(이름을 부르면 "probe ok"만 답하라는 스킬, `agents/openai.yaml`에 `allow_implicit_invocation: false`)를 넣는다는 것과, 끝나면 둘 다 뺀다는 것을 보여 주고 승인을 받는다. 승인 전에는 아무것도 쓰지 않는다.
- [ ] **Step 2: 백업 후 등록** — `hooks.json`을 `.bak-<날짜시각>`으로 복사하고 그룹을 덧붙인다(Orca 그룹 9개 그대로인지 `json.load`로 확인).
- [ ] **Step 3: 사용자가 Codex 데스크톱 앱에서 새 대화를 열고, 신뢰 승인을 묻으면 승인하고, `$sb-probe`를 입력** — 결과 확인: probe 파일에 줄이 생겼는지, 답이 "probe ok"인지, 이름 없이 "probe" 비슷한 말을 했을 때 스킬이 저절로 뽑히지 않는지, `state_5.sqlite` 최신 스레드의 `source`.
- [ ] **Step 4: 원상 복구** — 시험 그룹과 `sb-probe` 폴더, probe 파일을 지우고 `hooks.json`이 백업과 같은지(시험 그룹만 빠졌는지) 비교. `config.toml`의 `[hooks.state]`에 남은 시험 항목은 고치지 않고 보고만 한다.
- [ ] **Step 5: 결과를 설계 문서 5.9에 적기** — 셋 중 SessionStart가 안 돌면 **여기서 멈추고** 사용자와 실행 방법을 다시 정한다(설계 문서 지시).

---

### Task 2: 규칙 원본 형식 — 파싱·렌더·추가·옛 형식 가져오기

**Files:**
- Create: `skills/second-brain/scripts/sb_rules.py`
- Test: `tests/test_rules.py`

**Interfaces:**
- Produces (모두 `sb_rules`):
  - `@dataclass Rule(id: str, text: str, scope: str, key: str = "", label: str = "", why: str = "", how: str = "", origin: str = "", file: str = "")` — `id`는 `"L01"`/`"P01"`, `scope`는 `"global"`/`"project"`, `key`는 프로젝트 slug(`brain_common.memory_key`와 같은 값).
  - `@dataclass Book(rules: List[Rule], last_id: int, last_pid: int, created: str)`
  - `class RulesError(ValueError)` — 메시지에 줄 번호.
  - `parse(text: str) -> Book`, `render(book: Book) -> str`(둘은 서로의 역: `parse(render(b)) == b`).
  - `add(book: Book, scope: str, text: str, key: str = "", label: str = "", why: str = "", how: str = "", origin: str = "") -> Rule` — 번호를 매겨 넣고 `last_id`/`last_pid`를 올린다. 전역이 30개면, 또는 같은 범위에 정규화한 문구(공백 접기·끝 마침표 제거)가 같은 규칙이 있으면 `RulesError`.
  - `import_legacy(claude_md: str, memories: List[Tuple[str, str, str]], origins: Dict[str, str], today: str) -> Book` — `memories`는 `(key, 파일 이름, 파일 텍스트)` 중 `source: dream`인 것만. `origins`는 `{"L06": "dream 2026-10-27", "<key>/<file>": "dream …"}`, 없으면 `"옮김 <today>"`.

원본 형식(설계 문서 5.1 예시 그대로): frontmatter → `# 배운 규칙 (dream)` → `<!-- dream-last-id: N -->`·`<!-- dream-last-pid: N -->` → `## 전역`의 `- [Lnn] 문구` → `## 프로젝트 <label>` + `<!-- key: <key> -->` + `- [Pnn] 문구` → 규칙 아래 두 칸 들여 쓴 하위 줄 `- 이유:`·`- 적용:`·`- 출처:`·`- file:`.

- [ ] **Step 1: 실패하는 시험 쓰기** (`tests/test_rules.py`, `sys.path`에 `skills/second-brain/scripts` 추가)

```python
def test_roundtrip(self):
    b = sb_rules.parse(SAMPLE)          # SAMPLE: 설계 5.1 예시 + 전역 2개 + 프로젝트 1개
    self.assertEqual(sb_rules.parse(sb_rules.render(b)), b)
    self.assertEqual((b.last_id, b.last_pid), (24, 5))
    self.assertEqual(b.rules[0], Rule("L01", "작업 후 보고에 …", "global", origin="dream 2026-10-27"))

def test_parse_ignores_frontmatter_updated(self):   # Obsidian 플러그인이 updated 를 더해도
    self.assertEqual(sb_rules.parse(SAMPLE.replace("tags: []", "tags: []\nupdated: 2026-11-27T09:00")).rules,
                     sb_rules.parse(SAMPLE).rules)

def test_parse_rejects_broken_rule_line(self):      # Review Focus 1
    with self.assertRaisesRegex(sb_rules.RulesError, r"줄 \d+"):
        sb_rules.parse(SAMPLE.replace("- [L01] ", "- L01 "))

def test_add_numbers_and_limits(self):
    b = sb_rules.parse(SAMPLE)
    r = sb_rules.add(b, "global", "새 규칙.", origin="기억해 2026-11-26")
    self.assertEqual((r.id, b.last_id), ("L25", 25))
    p = sb_rules.add(b, "project", "프로젝트 규칙", key="C--work-shop", label="shop", origin="기억해 2026-11-26")
    self.assertEqual(p.id, "P06")
    with self.assertRaises(sb_rules.RulesError):
        sb_rules.add(b, "global", "새  규칙")       # 정규화하면 같은 문구
    full = sb_rules.Book([Rule("L%02d" % i, "r%d" % i, "global") for i in range(1, 31)], 30, 0, "")
    with self.assertRaisesRegex(sb_rules.RulesError, "30"):
        sb_rules.add(full, "global", "하나 더")

def test_import_legacy_keeps_text_bytes(self):
    b = sb_rules.import_legacy(LEGACY_CLAUDE_MD, [("C--cubecore-fe-cf", "feedback-fix-by-part.md", MEM)],
                               {"L06": "dream 2026-10-27"}, "2026-11-26")
    lines = [l for l in LEGACY_CLAUDE_MD.splitlines() if l.startswith("- [L")]
    self.assertEqual(["- [%s] %s" % (r.id, r.text) for r in b.rules if r.scope == "global"], lines)
    self.assertEqual(b.last_id, 24)                  # LEGACY 의 <!-- dream-last-id: 24 -->
    p = [r for r in b.rules if r.scope == "project"][0]
    self.assertEqual((p.id, p.file, p.text), ("P01", "feedback-fix-by-part.md", MEM_DESCRIPTION))
    self.assertEqual(b.rules[0].origin, "옮김 2026-11-26")
```

- [ ] **Step 2: 실패 확인** — Run: `python -m unittest discover -s tests -p "test_rules.py" -v` · Expected: `ModuleNotFoundError: sb_rules`
- [ ] **Step 3: `sb_rules.py`에 위 인터페이스 구현** — 줄 단위 상태 기계로 파싱. 하위 줄 키는 `이유`·`적용`·`출처`·`file` 넷만, 모르는 하위 줄은 `RulesError`. 메모리 파일의 `why`/`how`는 본문 `**Why:**`·`**How to apply:**` 뒤 첫 문단.
- [ ] **Step 4: 통과 확인** — 같은 명령 · Expected: `OK`
- [ ] **Step 5: 체크포인트** — `git add skills/second-brain/scripts/sb_rules.py tests/test_rules.py`

---

### Task 3: 사본 렌더·확인·동기화와 `sb rules` 명령

**Files:**
- Modify: `skills/second-brain/scripts/sb_rules.py`
- Modify: `skills/second-brain/scripts/sb.py:948-` (`main`에 `rules` 하위 명령, `cmd_rules`)
- Test: `tests/test_rules.py`

**Interfaces:**
- Consumes: Task 2 전부.
- Produces:
  - 상수 `REGION_START = "<!-- brain:rules:start -->"`, `REGION_END = "<!-- brain:rules:end -->"`, `CODEX_MAX_BYTES = 32768`.
  - `claude_region(book) -> str` — 안내 주석 한 줄(설계 5.2 문구), `# 배운 규칙 (dream)`, 설명 한 줄, `<!-- dream-last-id: N -->`, 전역 `- [Lnn] 문구` 줄.
  - `codex_region(book) -> str` — 같은 안내·전역 줄 + `## 프로젝트별 규칙` 아래 `- [Pnn] (<label>에서만) 문구`.
  - `memory_text(rule, existing: Optional[str]) -> str` — `existing`이 있으면 `description:` 줄만 `rule.text`로 바꾼 텍스트(같으면 그대로), 없으면 새 파일(frontmatter `name`·`description`·`metadata: type: feedback`·`source: dream`, 본문 규칙 + `**Why:**` + `**How to apply:**` + `출처:` 줄).
  - `replace_region(doc: str, region: str) -> Tuple[str, str]` — 반환 두 번째 값 `"same" | "replaced" | "wrapped" | "added"`. `wrapped`: 표식은 없고 brain 블록 안에 `# 배운 규칙 (dream)` 절이 있으면 그 절(제목부터 `<!-- brain:end -->` 앞까지)을 표식으로 감싸 바꾼다. `added`: brain 블록은 있는데 절이 없으면 `<!-- brain:end -->` 앞에 넣는다. brain 블록이 없으면 `RulesError`.
  - `wanted(book, claude_dir: Optional[Path], codex_home: Optional[Path]) -> Dict[Path, str]` — 대상 파일 → 써야 할 전체 텍스트. Codex 대상은 `AGENTS.override.md`가 있고 비어 있지 않으면 그 파일, 아니면 `AGENTS.md`. 프로젝트 규칙 → `claude_dir/projects/<key>/memory/<file 또는 dream-Pnn.md>`와 같은 폴더 `MEMORY.md`(포인터 `- [<규칙 앞 40자>](<파일>) — dream 규칙` 줄이 없을 때만 덧붙임).
  - `check(book, claude_dir, codex_home) -> List[str]` — 다른 대상마다 `"<경로>: <무엇이 다른지 한 줄>"`, 중복 번호·같은 문구 두 줄 경고(고치지 않음).
  - `sync(book, claude_dir, codex_home, backup_dir: Path, stamp: str) -> List[Path]` — 다른 파일만 `backup_dir/<stamp>-<파일 이름>`에 복사 후 원자적으로 씀. 줄바꿈·BOM 유지. Codex 결과가 `CODEX_MAX_BYTES` 초과면 그 파일은 쓰지 않고 `RulesError`.
- CLI(`sb rules …`): `path` · `list [--plain]`(전역·프로젝트 규칙을 `- [ID] 문구` 줄로, `--plain`은 프로젝트에 `[프로젝트 <label>]`를 붙임) · `check [--fix] [--quiet]`(같으면 종료 0, 다르면 1, `--fix`면 `sync` 후 `[brain] 규칙 사본을 원본대로 맞춤: <파일들> (백업 <폴더>)` 한 줄) · `sync` · `add --scope global|project [--key K --label L] [--why W] [--how H] [--origin TEXT] RULE`(기본 origin `기억해 <오늘>`, 비밀정보 패턴 `SECRET`에 걸리면 거부) · `import`(원본이 이미 있으면 거부). 대상 에이전트는 `~/.second-brain/config.json`의 `"agents"`(기본 `["claude"]`), 경로는 `CLAUDE_CONFIG_DIR`·`CODEX_HOME` 환경 변수 > 기본값. 백업 폴더 `~/.second-brain/state/rules-backup/`.

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_replace_region_keeps_crlf_and_bom(self):        # Review Focus 2
    doc = "\ufeff# 내 지침\r\n<!-- brain:start -->\r\n# Second Brain\r\n- 안내\r\n\r\n# 배운 규칙 (dream)\r\n- [L01] a\r\n<!-- brain:end -->\r\n"
    new, how = sb_rules.replace_region(doc, sb_rules.claude_region(BOOK))
    self.assertEqual(how, "wrapped")
    self.assertTrue(new.startswith("\ufeff# 내 지침\r\n<!-- brain:start -->\r\n# Second Brain\r\n- 안내\r\n"))
    self.assertNotIn("\n", new.replace("\r\n", ""))
    self.assertEqual(sb_rules.replace_region(new, sb_rules.claude_region(BOOK)), (new, "same"))

def test_existing_memory_only_description_changes(self):
    old = MEM                                             # 본문에 사용자가 쓴 Why·How 가 있다
    self.assertEqual(sb_rules.memory_text(RULE_SAME_TEXT, old), old)
    new = sb_rules.memory_text(RULE_NEW_TEXT, old)
    self.assertEqual([l for l in new.splitlines() if not l.startswith("description:")],
                     [l for l in old.splitlines() if not l.startswith("description:")])

def test_sync_then_check_clean_and_idempotent(self):     # 임시 claude_dir·codex_home
    changed = sb_rules.sync(BOOK, self.claude, self.codex, self.backup, "20261126-1200")
    self.assertEqual(sb_rules.check(BOOK, self.claude, self.codex), [])
    self.assertEqual(sb_rules.sync(BOOK, self.claude, self.codex, self.backup, "20261126-1201"), [])
    self.assertIn("- [P01] (fe-cf에서만) ", (self.codex / "AGENTS.md").read_text(encoding="utf-8"))
    self.assertIn("ORCA 사용자 줄", (self.codex / "AGENTS.md").read_text(encoding="utf-8"))   # 구역 밖 유지

def test_hand_edited_copy_is_backed_up_and_restored(self):
    ...                                                   # 사본 구역의 L01 줄을 바꾼 뒤 check 가 그 경로를 내고, sync 가 백업 파일을 남기고 원래대로

def test_codex_over_32k_refused(self):
    ...                                                   # AGENTS.md 구역 밖에 32700바이트 → RulesError, 파일 바이트 그대로

def test_sync_refuses_broken_book(self):                 # Review Focus 1 (CLI)
    r = sb_cli("rules", "sync", vault_with=BROKEN)       # 시험 헬퍼 sb_cli: 임시 볼트·홈 환경으로 sb.py 를 하위 프로세스 실행
    self.assertNotEqual(r.returncode, 0); self.assertRegex(r.stdout + r.stderr, r"줄 \d+")
    self.assertFalse((self.claude / "CLAUDE.md").exists() and "brain:rules" in (self.claude / "CLAUDE.md").read_text(encoding="utf-8"))

def test_sync_without_vault_writes_nothing(self):        # Review Focus 5
    r = sb_cli("rules", "sync", vault_with=None)
    self.assertEqual(r.returncode, 1); self.assertIn("볼트", r.stdout + r.stderr)
    self.assertEqual(list(self.claude.rglob("*")), self.before)

def test_cli_add_rejects_secret_and_duplicate(self):
    self.assertNotEqual(sb_cli("rules", "add", "--scope", "global", "password=abc 를 쓴다").returncode, 0)
    sb_cli("rules", "add", "--scope", "global", "보고 전에 테스트를 돌린다")
    self.assertNotEqual(sb_cli("rules", "add", "--scope", "global", "보고 전에 테스트를 돌린다.").returncode, 0)
```

- [ ] **Step 2: 실패 확인** — `python -m unittest discover -s tests -p "test_rules.py" -v` · Expected: 새 시험들 FAIL(`AttributeError`)
- [ ] **Step 3: `sb_rules`에 렌더·`wanted`·`check`·`sync` 구현, `sb.py`에 `cmd_rules` 연결** — `sb.py`는 자기 폴더를 `sys.path`에 넣고 `import sb_rules`. 볼트는 기존 `resolve_vault()`.
- [ ] **Step 4: 통과 확인** — 같은 명령 + 기존 `python -m unittest discover -s tests -p "test_sb.py"` · Expected: 둘 다 `OK`
- [ ] **Step 5: 체크포인트** — `git add skills/second-brain/scripts/sb_rules.py skills/second-brain/scripts/sb.py tests/test_rules.py`

---

### Task 4: `brain_common` — 공용 위치, 설정 키, Codex 요약 모델

**Files:**
- Modify: `hooks/brain_common.py` (36-47 상수, 97-100 `journal_source_on` 옆, 643-667 `ask_model`, 953 `run_sb`)
- Test: `tests/brain_hooks_scenario.py`(새 절 `M. 모델 백엔드`)

**Interfaces:**
- Produces:
  - `SB_CANDIDATES = (CLAUDE_DIR/"skills"/"second-brain"/"scripts"/"sb.py", HOME/".agents"/"skills"/"second-brain"/"scripts"/"sb.py")`, `def sb_script() -> Optional[Path]`(첫 번째로 있는 것). `run_sb(*args, timeout=120)`이 이것을 쓴다(없으면 `None` 반환·로그).
  - `def agents() -> List[str]` — `CFG["agents"]`, 없으면 `["claude"]`.
  - `def dream_source_on(name: str) -> bool` — `CFG["dream_sources"]`, 없으면 `agents()`.
  - `def codex_exe() -> Optional[str]` — `CFG["codex_exe"]` > `shutil.which("codex")` > Windows `%LOCALAPPDATA%/OpenAI/Codex/bin/*/codex.exe` 중 수정 시각이 가장 최근 > macOS 후보(Task 1·11에서 확인한 경로, 확인 전이면 없음).
  - `ask_model(system, prompt, model=None, timeout=240)` — `CFG.get("model_backend", "claude")`로 나눈다. `"claude"`는 지금 본문 그대로(`model` 기본 `CFG.get("model") or "haiku"`). `"codex"`는 `_ask_codex(system, prompt, model, timeout)`: Global Constraints의 명령, stdin = `system + "\n\n" + prompt`, 결과는 `-o` 파일 내용. 실행 파일 없음 → `TransientError("codex 실행 파일을 찾지 못함")`, 종료 코드 ≠ 0이고 stderr에 `login|auth|401` → `AuthError`, 그 밖 실패·빈 답 → `TransientError`. `model`이 없으면 `TransientError("model_backend codex 인데 model 설정 없음")`.

- [ ] **Step 1: 시나리오에 실패하는 검사 쓰기** — `M1` `sb_script()`가 Claude 경로가 없을 때 `.agents` 경로를 고른다. `M2` `codex_exe()`가 `LOCALAPPDATA` 임시 폴더의 두 버전 폴더 중 최근 것을 고른다. `M3` 가짜 `codex`(시험이 만든 Python 스크립트, `-o` 파일에 stdin 앞 20자를 쓰고 받은 인자를 로그)로 `ask_model` → 답이 그 20자, 인자에 `--ephemeral`·`-s read-only`가 있고 **지시 문자열이 인자에 없다**, 환경에 `BRAIN_JOURNAL=1`. `M4` 가짜가 `exit 1` + stderr `Not logged in` → `AuthError`. `M5` `model_backend` 없을 때 기존 claude 경로(지금 시나리오의 가짜 claude) 그대로.
- [ ] **Step 2: 실패 확인** — Run: `python tests/brain_hooks_scenario.py` · Expected: `FAIL M1`…`FAIL M4`
- [ ] **Step 3: 위 인터페이스 구현** 
- [ ] **Step 4: 통과 확인** — 같은 명령 · Expected: `FAIL` 줄 없음, `합계:` 줄
- [ ] **Step 5: 체크포인트** — `git add hooks/brain_common.py tests/brain_hooks_scenario.py`

---

### Task 5: dream이 Codex 대화와 원본 규칙을 본다

**Files:**
- Modify: `hooks/brain-dream.py` (41-52 `DREAM_SYSTEM`, 163-193 `collect`, 309 `rules =`, 377-391 `dream_rules`)
- Test: `tests/brain_hooks_scenario.py`(새 절 `Y. dream 두 에이전트`)

**Interfaces:**
- Consumes: Task 4 `dream_source_on`, `run_sb`, 기존 `codex_threads(since_epoch, logname)`, `read_codex_rollout(path, start=0) -> (messages, total, cwd)`.
- Produces:
  - `collect(since, floor)` — 반환 모양은 그대로. `dream_source_on("claude")`면 지금 Claude 기록, `dream_source_on("codex")`면 `codex_threads(since, NAME)`의 rollout. Codex 블록 머리는 `### {시각} [{label}] (Codex)`, label·memory key는 Claude와 같은 `project_label(cwd)`·`memory_key(cwd)`. 네 번째 값(세션)은 `codex:<스레드 id>`.
  - `def current_rules() -> str` — `run_sb("rules", "list")` 결과 + `CLAUDE.md`·Codex 지침 파일의 brain 규칙 구역 **밖** 내용(각각 scrub, 12000자까지). 원본이 아직 없으면(옮기기 전) 지금처럼 `CLAUDE.md` 전체.
  - `dream_rules()` — `run_sb("rules", "list", "--plain")` 줄들, 원본이 없으면 지금 구현.
  - `DREAM_SYSTEM` 첫 줄·"Claude 답" 표현을 "AI 코딩 도우미(Claude·Codex)"로.

- [ ] **Step 1: 실패하는 검사 쓰기** — `Y1` Claude 대화 1개 + Codex rollout 1개(같은 cwd) → 모델에 간 프롬프트에 두 사용자 말이 다 있고 Codex 쪽 머리에 `(Codex)`, label이 같다. `Y2` `dream_sources: ["claude"]`면 Codex 말이 없다. `Y3` 원본이 있으면 `<현재 규칙>`에 `- [L25]`(원본에만 있는 규칙)가 있고, `CLAUDE.md` 구역 밖 사용자 줄도 있다. `Y4` `exec` source 스레드(킷 자신의 요약 실행)는 발췌에 없다. `Y5` weekly가 원본의 `[Pnn]`을 `[프로젝트 <label>]`로 넘긴다.
- [ ] **Step 2: 실패 확인** — `python tests/brain_hooks_scenario.py` · Expected: `FAIL Y1`…
- [ ] **Step 3: 구현**
- [ ] **Step 4: 통과 확인** — 같은 명령 · Expected: `FAIL` 없음
- [ ] **Step 5: 체크포인트** — `git add hooks/brain-dream.py tests/brain_hooks_scenario.py`

---

### Task 6: 세션 시작 때 사본 확인

**Files:**
- Modify: `hooks/brain-lint-reminder.py` (`main`, 91-137)
- Test: `tests/brain_hooks_scenario.py`(새 절 `R. 규칙 사본`)

**Interfaces:**
- Consumes: Task 3 CLI `rules check --fix --quiet`, Task 4 `run_sb`.
- Produces: 출력 줄에 `run_sb("rules", "check", "--fix", "--quiet", timeout=8)`가 낸 `[brain] …` 줄을 덧붙인다(빈 출력이면 아무것도 안 덧붙임). 실패·시간 초과는 로그만, 세션을 막지 않는다.

- [ ] **Step 1: 실패하는 검사 쓰기** — `R1` 사본 구역을 손으로 바꾼 뒤 lint-reminder 실행 → 출력에 `[brain] 규칙 사본을 원본대로 맞춤`, 파일이 원본대로, 백업 존재. `R2` 같은 상태로 다시 실행 → 그 줄 없음. `R3`(Review Focus 5) 볼트 설정 없음 → 출력에 규칙 관련 줄 없음, 종료 코드 0.
- [ ] **Step 2: 실패 확인** — `python tests/brain_hooks_scenario.py` · Expected: `FAIL R1`
- [ ] **Step 3: 구현**
- [ ] **Step 4: 통과 확인** — 같은 명령 · Expected: `FAIL` 없음
- [ ] **Step 5: 체크포인트** — `git add hooks/brain-lint-reminder.py tests/brain_hooks_scenario.py`

---

### Task 7: Codex 설치 부품

**Files:**
- Create: `tools/codex_setup.py`, `tools/brain-agents-md.md`
- Test: `tests/test_codex_setup.py`

**Interfaces:**
- Consumes: `claude_setup.backup`·`save`·`load_settings`·`dump`(같은 백업·원자 쓰기 규칙), Task 1 결과(스킬 자동 선택 끄는 설정 위치).
- Produces:
  - `CODEX_EVENTS = {"SessionStart": ("brain-lint-reminder.py", "brain-dream.py")}` (SessionEnd 없음).
  - `command(python: str, hook_dir: Path, name: str) -> str` — `'{python} "{hook_dir.as_posix()}/{name}"'`.
  - `configure_hooks(codex_home: Path, python: str, hook_dir: Path) -> bool` — `hooks.json`에 brain 그룹을 넣거나 같은 자리에서 고친다. **새로 넣을 때는 그 이벤트 목록 끝에 덧붙인다**(Codex 신뢰 기록이 `<이벤트>:<그룹 번호>:<handler 번호>`와 명령 해시에 묶여 있어, 다른 도구 그룹 앞에 넣으면 그 도구의 신뢰가 풀린다 — Task 1 실측). 다른 그룹 순서·내용 그대로. 이미 같으면 `hooks.json: 변경 없음`. 반환값은 brain handler 명령 문자열이 바뀌었는지(바뀌면 설치가 "Codex에서 다시 신뢰 승인 필요"를 안내). JSON이 아니면 `SystemExit`(메시지에 경로), 파일은 그대로.
  - `remove_hooks(codex_home: Path) -> None` — brain 그룹 뒤에 다른 도구 그룹이 있었으면 "그 도구의 Codex 신뢰 승인이 풀릴 수 있음" 경고를 출력.
  - `configure_agents_md(codex_home: Path) -> Path` — 대상(`AGENTS.override.md`가 비어 있지 않으면 그것, 아니면 `AGENTS.md`)에 brain 블록이 없으면 `brain-agents-md.md`를 끝에 덧붙이고 대상 경로를 돌려준다.
  - `copy_codex_skills(home: Path) -> None` — `~/.agents/skills/`에 `second-brain`(지금 `copy_skill`), `inbox`, `init-project`. `inbox`·`init-project`는 자동 선택을 끈다(Task 1에서 확인한 방식).
  - `codex_version(exe: str) -> Optional[Tuple[int, int, int]]`, `MIN_CODEX = (0, 171, 0)`.
  - `brain-agents-md.md`: `brain-claude-md.md`와 같은 구조에 하위 표식 `<!-- brain:rules:start -->`·`<!-- brain:rules:end -->`. "Claude"를 "에이전트", "/inbox"를 "`$inbox`", 일지 줄을 "세션을 시작할 때 hook이 지난 세션 일지를"로. "기억해" 줄은 설계 5.5대로(`sb rules add`).

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_merge_keeps_other_tools(self):
    write_json(self.codex / "hooks.json", ORCA_HOOKS)           # 9개 이벤트 Orca 그룹
    codex_setup.configure_hooks(self.codex, "python", self.hook_dir)
    data = read_json(self.codex / "hooks.json")
    self.assertEqual({e: g for e, g in data["hooks"].items() if e != "SessionStart"},
                     {e: g for e, g in ORCA_HOOKS["hooks"].items() if e != "SessionStart"})
    self.assertEqual(data["hooks"]["SessionStart"][0], ORCA_HOOKS["hooks"]["SessionStart"][0])
    self.assertIn("brain-dream.py", json.dumps(data["hooks"]["SessionStart"][1]))
    self.assertFalse(codex_setup.configure_hooks(self.codex, "python", self.hook_dir))  # 두 번째는 변경 없음
    self.assertEqual(len(list(self.codex.glob("hooks.json.bak-*"))), 1)
    self.assertTrue(codex_setup.configure_hooks(self.codex, "python3", self.hook_dir))  # 명령이 바뀌면 True
    self.assertEqual(json.dumps(read_json(self.codex / "hooks.json")["hooks"]["SessionStart"][0]),
                     json.dumps(ORCA_HOOKS["hooks"]["SessionStart"][0]))                 # Orca 는 계속 0번

def test_invalid_hooks_json_untouched(self):                      # Review Focus 3
    (self.codex / "hooks.json").write_text("{ not json", encoding="utf-8")
    with self.assertRaises(SystemExit):
        codex_setup.configure_hooks(self.codex, "python", self.hook_dir)
    self.assertEqual((self.codex / "hooks.json").read_text(encoding="utf-8"), "{ not json")

def test_command_quotes_path_with_space_and_korean(self):         # Review Focus 4
    d = Path(self.tmp) / "홍 길동" / ".second-brain" / "hooks"; d.mkdir(parents=True)
    (d / "brain-lint-reminder.py").write_text("print('ok')", encoding="utf-8")
    cmd = codex_setup.command(sys.executable, d, "brain-lint-reminder.py")
    self.assertIn('"', cmd)
    self.assertEqual(subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip(), "ok")

def test_agents_md_appended_once_and_override_respected(self):
    # 사용자 줄이 있는 AGENTS.md → 끝에 블록 1개, 두 번째 실행 변경 없음.
    # AGENTS.override.md 가 비어 있지 않으면 그 파일에 붙고 AGENTS.md 는 바이트 그대로.
def test_remove_strips_only_brain(self):
    # configure 후 remove → hooks.json 이 ORCA_HOOKS 와 같다(brain 그룹 때문에 생긴 빈 이벤트도 사라짐).
def test_skills_copied_with_implicit_off(self):
    # ~/.agents/skills/{second-brain,inbox,init-project}/SKILL.md 존재,
    # inbox·init-project 에 Task 1에서 확인한 자동 선택 끄기 설정이 있고 second-brain 에는 없다.
```

- [ ] **Step 2: 실패 확인** — `python -m unittest discover -s tests -p "test_codex_setup.py" -v` · Expected: `ModuleNotFoundError`
- [ ] **Step 3: 구현**
- [ ] **Step 4: 통과 확인** — 같은 명령 · Expected: `OK`
- [ ] **Step 5: 체크포인트** — `git add tools/codex_setup.py tools/brain-agents-md.md tests/test_codex_setup.py`

---

### Task 8: Claude 설치 변경 — hook 위치와 블록 서식

**Files:**
- Modify: `tools/claude_setup.py` (43-45 `canonical`, 149-159 `copy_files`, 133-146 `configure_claude_md`)
- Modify: `tools/brain-claude-md.md`
- Test: `tests/test_claude_setup.py`

**Interfaces:**
- Produces:
  - `copy_hooks(hook_dir: Path) -> None`(지금 `copy_files`의 hook 부분), `copy_claude_skills(claude: Path) -> None`(나머지).
  - `canonical(python, names)` 명령 → `'{python} "$HOME/.second-brain/hooks/{name}"'`. 옛 `~/.claude/hooks` 등록은 `is_brain`(스크립트 이름으로 찾음)이 그대로 잡아 같은 자리에서 새 경로로 바뀐다.
  - `brain-claude-md.md`: `# 배운 규칙 (dream)` 절을 하위 표식으로 감싸고, "기억해" 줄은 설계 5.5, 일지 줄은 "Codex 세션도 세션 시작 때".

- [ ] **Step 1: 시험 고치기·더하기** — 기존 시험의 `.claude/hooks/` 기대값을 `.second-brain/hooks/`로. 새 `test_old_registration_moved_in_place`(옛 경로 등록이 있는 `settings.json` → 같은 이벤트 같은 자리에 새 경로, 다른 hook 그대로), `test_template_has_rules_region`(템플릿에 두 표식이 하나씩, `brain:start` 안).
- [ ] **Step 2: 실패 확인** — `python -m unittest discover -s tests -p "test_claude_setup.py" -v` · Expected: FAIL
- [ ] **Step 3: 구현**
- [ ] **Step 4: 통과 확인** — 같은 명령 · Expected: `OK`
- [ ] **Step 5: 체크포인트** — `git add tools/claude_setup.py tools/brain-claude-md.md tests/test_claude_setup.py`

---

### Task 9: 설치 질문과 옮기기

**Files:**
- Create: `tools/setup.py`
- Modify: `install.ps1`, `install.sh`, `.github/workflows/tests.yml`(smoke 기대 경로)
- Test: `tests/test_setup_wizard.py`

**Interfaces:**
- Consumes: Task 3 CLI(`rules import`, `rules sync`), Task 7·8 함수.
- Produces:
  - `@dataclass Detected(os_name: str, python: str, claude: bool, codex: bool, codex_exe: Optional[str], codex_version: Optional[Tuple[int,int,int]], antigravity: bool, vault: Optional[Path], legacy_rules: bool, rules_file: Optional[Path], codex_models: List[str])` — `codex_models`는 `CODEX_HOME/models_cache.json`의 모델 이름(읽기만).
  - `detect(home: Path, claude_dir: Path, codex_home: Path, env: Mapping[str, str]) -> Detected`
  - `@dataclass Answers(agents: List[str], vault: Path, model_backend: str, model: str, dream_sources: List[str])`
  - `ask(d: Detected, reader: Callable[[str], str] = input) -> Answers` — 순서: 에이전트(찾은 것 미리 선택) → 볼트(있으면 확인, 없으면 경로를 묻고 스타터 볼트를 `sb init`으로 만들지) → 요약 모델(Claude 있으면 기본 `claude`/`haiku`, Codex만이면 `codex` + `codex_models` 번호 목록에서 고름, 데이터가 어디로 가는지 한 줄) → dream·일지에 넣을 대화(기본 선택한 에이전트 전부).
  - `plan(d, a) -> List[str]` — 바뀔 파일과 내용 줄(설계 5.7 3번).
  - `apply(d, a, python: str) -> List[str]` — 순서: config.json 병합(`vault`·`agents`·`dream_sources`·`journal_sources`·`model_backend`·`model`, 다른 키 유지, 백업) → hook 복사 → Claude 부분 → Codex 부분 → `legacy_rules and not rules_file`면 `sb rules import` → (원본이 이미 있었으면) 이 PC 사본에만 있고 원본에 없는 규칙 줄을 안내에 넣기 → `sb rules sync`(백업 남김) → `sb rules check`. 반환값은 마지막 안내 줄들: hook이 도는지 확인하는 법과 손으로 한 번 돌리는 명령(`DREAM_SYNC=1 <python> "<hook 폴더>/brain-dream.py"`, Windows는 `$env:DREAM_SYNC=1` 형태), Codex hook 신뢰 승인, 사용자가 직접 고칠 줄(볼트 `AGENTS.md`의 "Claude Code `/inbox`에서만" 줄, 전역 `CLAUDE.md` 구역 밖 "기억해" 줄, 볼트 `30_Areas/나의 판단 방식.md`가 있으면 그 안의 "기억해"·"프로젝트 메모리" 줄 — 파일 경로와 줄 번호), 옮기지 않은 `source: dream` 없는 메모리 목록, Codex 버전이 `MIN_CODEX` 미만이면 경고, 옛 `~/.claude/hooks/brain-*.py`는 더 쓰지 않음.
  - `main(argv=None) -> int` — `install|remove`, `--yes`, `--agents claude,codex`, `--model-backend`, `--model`, `--vault`, `--python`, `--home`, `--claude-dir`, `--codex-home`, 옛 `--codex`·`--antigravity`·`--all`(`--codex`·`--all`은 Codex를 찾지 못해도 Codex 부분을 설치). stdin이 TTY가 아니거나 `--yes`면 묻지 않고 기본값(이전 `config.json` 값 > 찾은 값). `model_backend codex`인데 `--model`도 이전 값도 없으면 종료 코드 2와 이유.
  - `install.ps1`·`install.sh`는 Python을 찾아 `tools/setup.py install`에 인자를 그대로 넘긴다(`-Yes`·`--yes` 추가). ps1은 ASCII.
- CI smoke: `HOME="$fake_home" bash install.sh --all --yes` 뒤 `test -f "$fake_home/.second-brain/hooks/brain_common.py"`, `grep -q brain-journal.py "$fake_home/.claude/settings.json"`, `grep -q brain-dream.py "$fake_home/.codex/hooks.json"`.

- [ ] **Step 1: 실패하는 시험 쓰기** — `test_detect_both_agents`(임시 홈에 `.claude`·`.codex`·가짜 `codex` 실행 파일·`models_cache.json`), `test_ask_scripted_codex_only`(reader가 답을 차례로 돌려줌 → `Answers(["codex"], …, "codex", "gpt-6-luna", ["codex"])`), `test_apply_migrates_author_layout`(아래), `test_noninteractive_codex_without_model_exits_2`, `test_reinstall_uses_previous_answers`, `test_config_merge_keeps_other_keys`.

```python
def test_apply_migrates_author_layout(self):
    # 작성자 PC 모양: CLAUDE.md 에 사용자 안내 줄 + [L01]~[L24](L10·L16 없음) + dream-last-id 24,
    # source: dream 메모리 5개, source 없는 메모리 1개, Orca hooks.json
    before_lines = rule_lines(self.claude / "CLAUDE.md")
    before_desc = {p: desc_line(p) for p in self.dream_memories}
    notes = setup.apply(setup.detect(...), ANSWERS_BOTH, sys.executable)
    self.assertEqual(rule_lines(self.claude / "CLAUDE.md"), before_lines)        # 바이트 그대로
    self.assertEqual({p: desc_line(p) for p in self.dream_memories}, before_desc)
    self.assertIn(USER_GUIDE_LINE, (self.claude / "CLAUDE.md").read_text(encoding="utf-8"))
    self.assertTrue((self.vault / "99_System" / "배운 규칙.md").exists())
    self.assertEqual(sb_cli("rules", "check").returncode, 0)
    self.assertTrue(any("source: dream" in n and "옮기지 않음" in n for n in notes))

def test_second_pc_shows_local_only_rules(self):
    # 볼트에 원본이 이미 있고(다른 PC가 옮김) 이 PC CLAUDE.md 구역에 원본에 없는 "- [L30] x" 줄이 있다
    notes = setup.apply(setup.detect(...), ANSWERS_BOTH, sys.executable)
    self.assertTrue(any("[L30]" in n for n in notes))                          # 덮어쓰기 전에 보여 준다
    self.assertTrue(any("[L30]" in p.read_text(encoding="utf-8") for p in self.backup_dir.glob("*CLAUDE.md")))
    self.assertNotIn("- [L30] x", (self.claude / "CLAUDE.md").read_text(encoding="utf-8"))
```

- [ ] **Step 2: 실패 확인** — `python -m unittest discover -s tests -p "test_setup_wizard.py" -v` · Expected: FAIL
- [ ] **Step 3: 구현**(`claude_setup.py`의 `main`은 그대로 두되 `setup.py`가 함수만 가져다 쓴다)
- [ ] **Step 4: 통과 확인** — `python -m unittest discover -s tests -v` 전체 · Expected: `OK`. `bash -n install.sh`
- [ ] **Step 5: 체크포인트** — `git add tools/setup.py install.ps1 install.sh .github/workflows/tests.yml tests/test_setup_wizard.py`

---

### Task 10: 스킬·템플릿·문서

**Files:**
- Modify: `skills/inbox/SKILL.md`(1·4·5절), `skills/init-project/SKILL.md`(Codex 호출 이름), `skills/second-brain/SKILL.md`(3절 표 "기억해" 줄, 0절 8번 자동 기록 설명), `skills/second-brain/assets/starter-vault/AGENTS.md`("Claude Code `/inbox`에서만" 줄들), `skills/second-brain/local.example.md`, `README.md`(설치 질문, Codex 지원·hook 신뢰 승인, hook이 안 돌 때 확인하는 법과 `DREAM_SYNC=1` 수동 실행, 규칙 원본과 옮기기, 맥, PC 여러 대, 제거)
- Test: `tests/test_sb.py`에 문서 일관성 검사 하나

**Interfaces:**
- Consumes: Task 3 CLI 이름, Task 7 `$inbox`, Task 9 옵션 이름.
- Produces: `/inbox` 4절 3·4번이 "원본 `99_System/배운 규칙.md`를 Read/Edit로 고치고 `sb rules sync`"로 바뀐다. 전역 30줄 한도·번호 규칙·백업 규칙(`~/.second-brain/state/removed-memory/`)은 유지. "기억해" 작업 규칙은 `sb rules add`.

- [ ] **Step 1: 실패하는 검사 쓰기** — `test_docs_no_claude_only_inbox`: 위 파일들에 `~/.claude/CLAUDE.md`를 직접 고치라는 문장(`CLAUDE.md`를 Read/Edit로 고친다)이 없고, `sb rules sync`·`$inbox`가 `skills/inbox/SKILL.md`에 있다. README에 `--yes`·`$inbox`·`99_System/배운 규칙.md`가 있다.
- [ ] **Step 2: 실패 확인** — `python -m unittest discover -s tests -p "test_sb.py" -v` · Expected: FAIL 하나
- [ ] **Step 3: 문서 고치기**
- [ ] **Step 4: 통과 확인** — 전체 `python -m unittest discover -s tests -v` · Expected: `OK`
- [ ] **Step 5: 체크포인트** — `git add skills/ README.md tests/test_sb.py`(`docs/내가-쓰는-방법.md`는 넣지 않는다)

---

### Task 11: 작성자 PC에서 실제 확인 (사용자 승인 필요)

**Files:** 없음(실제 환경). 결과는 보고와 설계 문서 5.9.

- [ ] **Step 1: 승인받기** — 실제로 바뀔 파일(`~/.claude/settings.json`, `~/.claude/CLAUDE.md`, `~/.codex/hooks.json`, `~/.codex/AGENTS.md`, `~/.second-brain/config.json`, 볼트 `99_System/배운 규칙.md` 생성, 메모리 5개는 바뀌지 않아야 함)과 백업 위치를 보여 주고 승인받는다. 설치는 사용자가 터미널에서 직접 실행해도 된다.
- [ ] **Step 2: 설치 전 기록** — `py -3 "$HOME\.claude\hooks\rsi.py" status` 출력, `CLAUDE.md`의 `- [L` 줄, 메모리 5개 `description:` 줄을 임시 파일로.
- [ ] **Step 3: 설치(질문 흐름)** — `powershell -ExecutionPolicy Bypass -File install.ps1`
- [ ] **Step 4: 확인** — Step 2와 비교해 `- [L` 줄·`description:` 줄 바이트 동일, `rsi.py status`의 규칙 목록 동일(`registry.json`의 `text_since`가 오늘로 바뀌지 않음), `sb rules check` 종료 0, Orca hook 9개 그대로.
- [ ] **Step 5: Codex에서 확인** — 사용자가 Codex 앱·VS Code에서 새 세션을 열고 hook 신뢰 승인 → `[brain]` 알림이 보이는지, 다음 날 일지에 `[codex·…]` 줄과 dream 제안에 Codex 대화가 섞이는지, `$inbox`가 열리는지.
- [ ] **Step 6: 보고** — 바꾼 파일·백업 경로, 확인한 것과 못 한 것(맥 실제 앱 경로 등)을 나눠 적는다. 커밋은 사용자 요청 때.
