# 세컨드 브레인 킷 Codex 지원 설계: Claude·Codex 어느 조합이든 같은 흐름

작성 2026-11-26 · 상태: 사용자 검토 대기(빌더 검토 1회 반영) · 다음 프로젝트: rsi-kit 범용화(9절)

## 1. 왜 하나

- **사용자 목적(2026-11-26):** 지인들이 이 킷을 설치해 쓴다. 지인마다 Claude Code만, Codex만, 둘 다 쓰는 경우가 섞여 있고 맥·Windows도 섞여 있다. 어느 조합이든 dream → `/inbox` → 규칙 흐름이 똑같이 돌아야 한다.
- 지금은 hook(일지·dream·알림), `/inbox`·`/init-project`, `CLAUDE.md` 수정이 **Claude Code 전용**이다. Codex에는 `second-brain` 스킬만 가고, Codex 대화는 다음 Claude Code 세션 시작 때 일지에만 들어간다(README 113·178줄). Codex만 쓰는 지인은 규칙이 생기지 않는다.
- 다음 프로젝트 rsi-kit(채택 규칙 효과 판정)이 Codex 대화도 판정하려면, 먼저 규칙이 Codex에도 들어가 있어야 한다. 그래서 이 킷이 먼저다.

## 2. 목표 · 비목표 · 반목표

**목표**
1. Claude Code만 / Codex만 / 둘 다, Windows·macOS 어느 조합에서도: 세션 일지, 하루 한 번 dream, 주간 정리 제안, 세션 시작 알림(`[brain]` 줄), `/inbox`(Codex는 `$inbox`), `/init-project`(Codex는 `$init-project`)가 동작한다.
2. dream은 설치된 에이전트의 대화를 **모두** 보고 제안 파일 하나로 낸다.
3. 채택한 규칙은 **볼트 안 원본 파일 하나**(`99_System/배운 규칙.md`)에 두고, 설치된 각 에이전트 지침 파일에 사본을 만든다. 두 에이전트가 같은 규칙을 쓰고, 같은 볼트를 쓰는 PC 여러 대도 같은 규칙을 쓴다. dream이 고른 규칙뿐 아니라 사용자가 "기억해"로 직접 준 작업 규칙도 이 원본에 들어간다.
4. 설치는 질문 단계를 거친다: 설치된 에이전트를 찾아 보여 주고, 어디에 설치할지·요약 모델·볼트 위치를 묻고, 바뀔 파일 목록을 보여 준 뒤 승인받고 백업한 다음 쓴다.
5. 지금 쓰는 사람(작성자)의 설치를 깨지 않고 옮긴다: 기존 `[L01]`~`[L24]`, `dream-last-id`, `source: dream` 메모리 5개, rsi-kit v1이 읽는 형식이 그대로 유지된다.

**비목표**
- Antigravity hook(지금처럼 스킬만 간다).
- 저장소 안 `AGENTS.md`·`.codex/` 쓰기(지인 저장소에 실수로 커밋될 수 있다).
- Codex 자체 메모리(`memories_v2`) 연동.
- rsi-kit 변경(9절 다음 프로젝트).
- Linux 공식 지원(install.sh로 될 수 있지만 시험 대상은 Windows·macOS).

**반목표 (이렇게 되면 실패)**
- 사용자가 직접 쓴 `CLAUDE.md`·`AGENTS.md` 내용, 다른 도구의 hook(예: 이 PC `~/.codex/hooks.json`의 Orca hook 9개)을 지우거나 덮어쓴다.
- 두 에이전트의 규칙이 말없이 어긋난다.
- hook이 실패해 세션 시작·종료를 막는다.
- 킷이 부른 요약 모델 실행(`claude -p`, `codex exec`)이 다시 대화로 수집돼 일지·dream에 들어간다(재귀).
- 비밀정보가 볼트(동기화됨)에 들어간다.

## 3. 제약

- **언어·의존성:** Python 3.9+ 표준 라이브러리만. `install.ps1`은 ASCII만(PowerShell 5.1이 BOM 없는 UTF-8 한글을 깬다).
- **Codex hook(공식 문서, 2026-11-26 확인. 대부분 문서 요약본 기준, 이 PC의 codex-cli 0.171.0-alpha와 버전 일치는 미확인):**
  - 위치 `$CODEX_HOME/hooks.json`(기본 `~/.codex/hooks.json`), 형식은 이벤트 → matcher 그룹 → handler(`type: command`, `command`, `timeout`, `async`, `commandWindows`).
  - 이벤트에 SessionStart·SessionEnd·PreToolUse·PostToolUse·Stop·UserPromptSubmit 등. SessionStart 입력 `source`(startup·resume·clear·compact·fork), stdout 평문은 developer context로 들어간다. `async: true`면 백그라운드(세션당 최대 8개, 세션 끝나면 취소).
  - SessionEnd timeout 기본 1초, 최대 3초.
  - **직접 등록하지 않은(관리되지 않는) hook은 사용자가 검토·신뢰해야 실행된다.** 지인이 처음 한 번 승인해야 한다.
  - `features.hooks` 설정 키가 있다(기본값은 문서로 확인 못 함). 이 PC 실측: `config.toml`에 `features.hooks` 줄이 없는데 `hooks.json` hook이 돌고, 신뢰 상태가 `config.toml`의 `[hooks.state.'<hooks.json 경로>:<이벤트>:<번호>:<번호>']`로 기록돼 있다 → 기본값이 켜짐으로 보인다(추정).
- **Codex 지침:** `CODEX_HOME`의 `AGENTS.override.md`가 있으면 그것, 없으면 `AGENTS.md`를 세션마다 읽는다. 크기 한도 `project_doc_max_bytes` 기본 32KiB. **import 문법 없음** → 규칙은 사본으로 넣어야 한다.
- **Codex 스킬:** 사용자 스킬 `~/.agents/skills/<이름>/SKILL.md`(frontmatter `name`·`description`), `$이름`으로 부른다. 자동 선택을 끄는 `allow_implicit_invocation: false`가 있다(위치는 `agents/openai.yaml`로 보이나 미확인).
- **Codex 대화 기록(실측, 문서에 없음):** `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl`. 1~2주 지나면 `.jsonl.zst`로 압축된다(이 PC: 압축 827개·비압축 23개, 비압축은 2026-11-20 이후만). Python 3.12 표준 라이브러리는 zstd를 못 푼다. dream·일지는 최근 7일만 보므로 압축 전에 읽는다. 기존 코드 `brain_common.codex_threads`(state_5.sqlite, 읽기 전용)와 `read_codex_rollout`이 있다.
- **`codex exec` 옵션(이 PC `--help` 실측):** `-m/--model`, `-s/--sandbox`, `-C/--cd`, `--skip-git-repo-check`, `--ephemeral`(rollout을 디스크에 남기지 않음), `--ignore-user-config`, `--ignore-rules`, `-o/--output-last-message`, `--json`. 기본 sandbox는 read-only. 시스템 프롬프트 옵션은 없다.
- **승인 경계:** 설치는 `settings.json`·`hooks.json`·`CLAUDE.md`·`AGENTS.md`를 바꾸므로 사용자가 직접 실행하거나 승인한다. 커밋·push는 요청할 때만.
- **요약 모델 노출:** Claude 쪽은 지금처럼 Anthropic(haiku), Codex 쪽 요약을 고르면 대화 발췌가 OpenAI로 간다. 설치 질문에서 알린다.

## 4. 방식 (Approaches)

| 방식 | 좋은 점 | 아쉬운 점 |
|---|---|---|
| **A. 원본 파일 하나 + 에이전트별 사본 (선택)** | 에이전트 조합과 상관없이 같은 방식. dream·`/inbox`·rsi-kit이 한 곳을 본다 | 사본 블록을 손으로 고치면 다음 동기화가 되돌린다. 기존 사용자는 한 번 옮겨야 한다 |
| B. 두 지침 파일에 직접 같이 쓰기 | 새 파일 없음, 지금과 가깝다 | 한쪽만 고치면 어긋나고 어느 쪽이 맞는지 모른다. 에이전트가 늘수록 고칠 곳이 는다 |
| C. 주 에이전트 파일을 원본으로(Claude 있으면 `CLAUDE.md`, 없으면 `AGENTS.md`) | 새 파일 없음 | 설치마다 원본 위치가 달라 dream·rsi-kit이 원본을 찾는 규칙이 복잡해진다 |

**사용자가 A를 골랐다(2026-11-26).** 이유: 지인마다 조합이 달라도 원본이 한 곳이어야 모든 도구가 같은 규칙을 본다.

**2026-11-27 재확인(사용자 질문 "Codex와 Claude가 AGENTS.md로 통합됐으면 그걸로"):** 공식 문서 기준 Claude Code(v2.1.277+)는 작업 폴더·상위 폴더의 `AGENTS.md`를 읽을 수 있지만 기본값은 `CLAUDE.md`만 읽고(설정 "Project instructions" = `claude-md-and-agents-md`로 바꿔야 둘 다), 사용자 전역 지침은 여전히 `~/.claude/CLAUDE.md`(+ `~/.claude/rules/`)다. `~/.claude/AGENTS.md` 전역 읽기는 문서에 없다. Codex 전역은 `CODEX_HOME`의 `AGENTS.override.md`/`AGENTS.md`뿐이고 import 문법이 없다. 그래서 두 에이전트가 함께 읽는 전역 파일 하나는 없다. 대안("Claude `CLAUDE.md`에 `@~/.codex/AGENTS.md`를 import해 사본을 하나로")은 Claude가 Codex 전용 지침까지 읽고 Claude만 쓰는 지인에게도 Codex 파일이 필요해져 이득이 없다. **사용자 결정: 지금 방식(원본 1개 + 사본 2개) 유지.** README에 그 이유를 한 단락 적는다.

## 5. 설계

### 5.1 규칙 원본 `<볼트>/99_System/배운 규칙.md`

- **위치는 볼트 안(사용자 결정, 2026-11-26).** 이유: 맥·Windows처럼 같은 볼트를 PC 여러 대에서 쓰면, PC마다 원본을 두는 방식은 PC A에서 승인한 규칙이 PC B에 영영 안 들어간다(B의 dream은 처리 결과를 보고 "이미 제안됨"으로 판단). 번호도 PC마다 겹친다. dream 제안·처리 결과가 이미 볼트에 있으므로 원본도 같이 움직이게 한다.
- 경로는 `sb where`의 vault로 찾는다(`sb rules path`가 알려 준다). 볼트를 못 찾으면 동기화하지 않고 알린다.
- 볼트 시스템 파일 관례를 따른다: frontmatter `type: system`·`tags: []`·`created`(Obsidian의 `updated` 플러그인이 frontmatter를 고쳐도 파서는 frontmatter를 무시한다). Obsidian에서 사람이 직접 고쳐도 된다(원본이므로). 고친 내용은 다음 동기화로 사본에 간다.
- 규칙은 비밀이 아니지만 볼트는 동기화되므로, `sb rules add`·`/inbox`는 쓰기 전에 비밀정보 거르기를 거친다(`sb lint` 비밀정보 검사와 같은 패턴).
- **PC 여러 대에서 생길 수 있는 것(설계자 판단):** 두 PC가 동기화 전에 각자 규칙을 더하면 같은 번호가 두 번 생길 수 있다. `sb rules check`가 중복 번호·같은 문구 두 줄을 찾아 `[brain]` 알림으로 알리고 고치지는 않는다(사용자가 `/inbox`나 Obsidian에서 정리). 볼트 동기화 도구의 충돌 사본(`… (conflict) ….md` 등)이 생기면 원본으로 읽지 않는다.
- 사람이 읽을 수 있는 Markdown, 기계가 읽는 줄 형식:

```markdown
---
type: system
tags: []
created: 2026-11-26T12:00
---
# 배운 규칙 (dream)
<!-- dream-last-id: 24 -->
<!-- dream-last-pid: 5 -->

## 전역
- [L01] 작업 후 보고에 수정·생성한 파일과 DB에 넣거나 바꾼 데이터를 모두 적는다.

## 프로젝트 fe-cf
<!-- key: C--cubecore-fe-cf -->
- [P01] 여러 항목을 고칠 때는 파트 단위로 나눠 하나씩 진행한다.
  - 이유: …
  - 적용: …
  - file: feedback-fix-by-part.md
```

- 전역은 지금처럼 최대 30줄, 번호는 `dream-last-id`를 이어 쓴다. 프로젝트 규칙은 새 번호 `[Pnn]`(`dream-last-pid`). 지운 번호는 다시 쓰지 않는다.
- 규칙마다 출처를 하위 줄로 둔다: `  - 출처: dream 2026-11-11` 또는 `  - 출처: 기억해 2026-11-26`. 번호 체계와 30줄 한도는 출처와 상관없이 같다.
- 프로젝트 키는 지금 `/inbox` 4절 4번과 같은 slug(실제 경로의 영문·숫자 아닌 글자를 `-`로)라서 Claude·Codex 대화가 같은 프로젝트를 같은 키로 본다(`brain_common.memory_key`).

### 5.2 사본 만들기 (동기화, 설계자 판단)

| 대상 | 사본 위치 | 내용 |
|---|---|---|
| Claude 전역 | `~/.claude/CLAUDE.md`의 `<!-- brain:start -->` 블록 안 **새 하위 표식** `<!-- brain:rules:start -->`~`<!-- brain:rules:end -->` | `# 배운 규칙 (dream)` 절, `- [Lnn] 문구` 줄, `<!-- dream-last-id: N -->` — 지금과 같은 모양이라 rsi-kit v1이 그대로 읽는다 |
| Claude 프로젝트 | `~/.claude/projects/<key>/memory/<file>` + 같은 폴더 `MEMORY.md` 포인터 | 지금 형식(`source: dream`, `description` = 규칙, 본문 규칙 + Why + How). `file:`이 있으면 **그 파일 이름을 그대로** 써서 기존 메모리 5개와 rsi-kit id가 바뀌지 않게, 없으면 `dream-Pnn.md` |
| Codex | `~/.codex/AGENTS.md`(또는 `AGENTS.override.md`가 있으면 그 파일)의 `<!-- brain:start -->` 블록 안 같은 하위 표식 | 전역 규칙 + `## 프로젝트별 규칙`(`- [P01] (fe-cf에서만) 문구`). Codex에는 프로젝트별로 따로 읽히는 곳이 없어 전역 블록에 이름표를 붙여 둔다 |

- **블록의 나머지(`# Second Brain` 안내)는 사용자 소유다.** 동기화는 하위 표식 안만 바꾼다. 작성자의 `CLAUDE.md`처럼 안내 부분을 손본 경우가 있어서다.
- 하위 표식 첫 줄에 `<!-- 이 구역은 볼트 99_System/배운 규칙.md 에서 만든 사본. 고치려면 /inbox($inbox), "기억해", 또는 그 파일 -->` 안내를 둔다.
- 각 PC의 사본(`CLAUDE.md`·`AGENTS.md`·메모리 파일)은 그 PC에만 있으므로, 다른 PC에서 원본이 바뀌면 이 PC의 다음 세션 시작 `check`가 맞춘다.
- 명령: `sb rules sync`(사본 다시 쓰기), `sb rules check`(사본이 원본과 같은지, 다르면 무엇이 다른지, 중복 번호), `sb rules path`, `sb rules add`("기억해", 5.5). `sb.py`에 넣는 이유: 두 에이전트에 이미 같이 설치되고 `/inbox`가 이미 쓴다.
- **손으로 고친 사본:** `check`가 다름을 찾으면 동기화 전에 그 사본을 `~/.second-brain/state/rules-backup/<날짜시각>-<대상>.md`로 복사하고 다시 쓴 뒤 `[brain]` 알림 한 줄을 낸다("사본을 원본대로 되돌림, 백업: …").
- **언제 동기화하나:** `/inbox`가 원본을 고친 직후(필수), 세션 시작 hook(두 에이전트, 하루 한 번 `check` → 다르면 `sync`), 설치 때.
- Codex `AGENTS.md`가 32KiB를 넘게 될 것 같으면 동기화를 멈추고 알린다.

### 5.3 hook (설계자 판단)

| 기능 | Claude Code (지금) | Codex (추가) |
|---|---|---|
| 세션 일지 | SessionEnd `brain-journal.py` + SessionStart 따라잡기 | SessionEnd는 쓰지 않는다(1~3초 제한). **SessionStart 따라잡기**가 Codex 스레드를 넣는다(지금 Claude SessionStart가 하는 일을 Codex SessionStart에서도 한다) |
| dream·주간 정리·색인 | SessionStart `brain-dream.py`(worker를 띄우고 바로 끝남) | 같은 스크립트를 Codex SessionStart에 `async: true`로 등록. 같은 잠금·상태라 하루 한 번만 돈다 |
| 알림 `[brain]` | SessionStart `brain-lint-reminder.py` | 같은 스크립트를 Codex SessionStart에 등록(stdout이 developer context가 된다) |
| 규칙 동기화 확인 | 세션 시작 때 `sb rules check` | 같음 |

- **hook 파일 위치는 `~/.second-brain/hooks/`로 옮긴다(계획 단계 설계자 판단).** Codex만 쓰는 지인은 `~/.claude`가 없기 때문이다. Claude `settings.json`·Codex `hooks.json` 모두 이 폴더를 가리킨다. Claude 쪽은 지금처럼 `$HOME/...` 표기, Codex 쪽은 설치 때 펼친 절대 경로(슬래시)를 쓴다. 옛 `~/.claude/hooks/brain-*.py`는 지우지 않고 "더 쓰지 않음"을 안내한다. hook이 `sb.py`를 찾는 순서는 `~/.claude/skills/second-brain/scripts/sb.py` > `~/.agents/skills/second-brain/scripts/sb.py`.
- 등록은 기존 `hooks.json` 내용에 **덧붙인다**(다른 도구의 그룹은 그대로). 우리 그룹은 명령 문자열의 스크립트 이름으로 알아본다(지금 `claude_setup.is_brain`과 같은 방식). 바뀔 때만 `.bak-<날짜시각>` 백업.
- 설치 끝에 "Codex를 다음에 열면 hook 신뢰 승인을 물어본다. 승인해야 일지·dream이 돈다"를 안내한다.
- **설치는 `~/.codex/config.toml`을 고치지 않는다(설계자 판단).** 신뢰 승인(`[hooks.state]`)은 사용자가 검토하는 보안 장치라 킷이 대신 쓰지 않는다. hook이 꺼져 있다고 보이면(`features.hooks = false` 줄이 있으면) 고칠 줄을 보여 주기만 한다. 표준 라이브러리에 TOML 쓰기가 없다는 점도 이유다.
- **Codex 최소 버전(설계자 판단):** 시험한 버전(이 PC 0.171.0-alpha) 이상을 권장으로 적고, `codex --version`이 그보다 낮으면 설치 질문에서 경고만 한다(막지 않는다).
- **hook이 끝내 안 돌 때(설계자 판단):** 다른 실행 경로를 만들지 않는다. 설치 끝과 README에 "hook이 도는지 확인하는 법"과 일지·dream을 손으로 한 번 돌리는 명령 하나를 안내한다(명령 이름은 빌더).

### 5.4 dream이 두 에이전트 대화를 본다

- `config.json`의 `"dream_sources"`(기본: 설치한 에이전트 전부, 예 `["claude", "codex"]`). 지금 일지용 `"journal_sources"`와 같은 모양.
- Codex 발췌는 `codex_threads` + `read_codex_rollout`으로 만들고 사용자 말·직전 답 끝 300자 형식을 Claude 발췌와 맞춘다. 발췌 머리 라벨에 에이전트를 붙인다(`[codex·fe-cf]`).
- 제안의 프로젝트 키는 5.1과 같은 slug. DREAM_SYSTEM의 "Claude"를 "AI 코딩 도우미(Claude·Codex)"로 바꾼다.
- 현재 규칙 목록은 `CLAUDE.md` 대신 원본 `배운 규칙.md`에서 읽는다("기억해" 규칙도 들어 있으므로 같은 뜻의 제안을 다시 내지 않는다).

### 5.5 `/inbox`를 두 에이전트에서

- `skills/inbox/SKILL.md`를 에이전트 중립으로 고친다: 규칙 반영은 `~/.claude/CLAUDE.md`를 직접 고치는 대신 **원본 `배운 규칙.md`를 Read/Edit로 고친 뒤 `sb rules sync`**. 프로젝트 반영도 원본의 `## 프로젝트` 절에 쓰고 동기화가 메모리 파일을 만든다(백업 규칙은 지금 4절 4번 그대로, 대상은 동기화가 지킨다).

**"기억해"로 준 작업 규칙 (사용자 결정, 2026-11-26)**

- 사용자가 대화 중 "기억해"로 AI 작업 방식에 대한 교정·규칙을 주면, 에이전트는 자기 메모리·지침 파일이 아니라 **원본에 바로 넣는다**. 사용자가 직접 말했으므로 `/inbox` 승인 없이 채택된 것으로 본다. 그래서 두 에이전트에 같이 들어간다.
- 명령 `sb rules add --scope global "<규칙>"` 또는 `sb rules add --scope project --key <slug> "<규칙>" [--why …] [--how …]`: 다음 번호를 매기고, 출처 `기억해 <날짜>`를 달고, 비밀정보를 거르고, 같은 뜻의 규칙이 이미 있으면 그 번호를 보여 주며 멈추고, 쓴 뒤 `sync`한다. 전역 30줄을 넘게 되면 멈추고 합칠 줄을 묻는다(지금 `/inbox` 4절 3번과 같다).
- 전역인지 프로젝트인지 애매하면 지금처럼 사용자에게 묻는다.
- 지식·사실·결정 "기억해"는 지금처럼 볼트 노트로 간다(바뀌지 않음).
- 고칠 문서: `second-brain` 스킬 3절 표의 "기억해" 줄, `brain-claude-md.md`·`brain-agents-md.md`의 "기억해" 줄, 스타터 볼트 `AGENTS.md`. **이미 만든 볼트의 `AGENTS.md`, 사용자가 손본 전역 `CLAUDE.md` 안내 줄, 사용자 개인 노트(예: 작성자의 `나의 판단 방식` 10번)는 킷이 고치지 않고 설치 끝에 바꿀 줄을 보여 준다.**
- 생성되는 프로젝트 메모리 파일은 출처와 상관없이 `source: dream`을 단다("킷이 관리하는 파일"이라는 표시로 쓰고, rsi-kit v1이 이 표시로 규칙을 찾기 때문이다). 출처는 원본과 파일 본문의 `출처:` 줄로 구분한다.
- Codex에는 `~/.agents/skills/inbox/`로 복사하고 `$inbox`로 부른다. 자동 선택은 끈다(Claude의 `disable-model-invocation: true`와 같은 뜻). `init-project`도 같다.
- 스타터 볼트 `AGENTS.md`의 "dream 제안은 Claude Code `/inbox`에서만" 문장을 "Claude Code `/inbox` 또는 Codex `$inbox`에서만"으로 바꾼다. **이미 만든 볼트(작성자 볼트 포함)의 `AGENTS.md`는 킷이 고치지 않는다**(사용자 노트). 설치 끝에 바꿀 줄을 보여 준다.
- `brain-claude-md.md`(Claude 블록 처음 내용)에 맞춰 Codex용 `brain-agents-md.md`를 둔다. "Claude"·"다음 Claude Code 세션" 같은 표현을 에이전트에 맞게 쓴다.

### 5.6 요약·제안 모델

- `config.json` `"model_backend": "claude" | "codex"`, `"model": "<이름>"`. 기본: Claude를 설치하면 `claude`·`haiku`(지금과 같음), Codex만이면 `codex`.
- `codex` 실행: `codex exec -m <모델> -s read-only --ephemeral --skip-git-repo-check -C <빈 임시 폴더> -o <임시 파일>` + 환경 변수 `BRAIN_JOURNAL=1`(우리 hook이 바로 끝나는 재귀 방지). 시스템 프롬프트 옵션이 없어 지시를 프롬프트 앞에 붙이고, **둘 다 표준 입력으로만 보낸다**(`--help` 실측: 프롬프트 인자가 없으면 stdin을 지시로 읽는다. 명령줄로 넘기면 Windows `codex.cmd` 래퍼가 줄바꿈·한글 따옴표를 깰 수 있다). 결과는 `-o` 파일에서 읽는다.
- Codex 모델 기본값은 정하지 않는다(PC마다 목록이 다르다. 이 PC `models_cache.json`: gpt-6.2-sol·gpt-6.2-astra·gpt-6.1-terra·gpt-6-luna 등). 설치 질문이 `models_cache.json` 목록을 보여 주고 고르게 하고, 질문 없는 설치는 `--model`을 요구한다.
- `--ephemeral`이라 기록이 남지 않아 수집 재귀가 없다. 그래도 남으면 `codex_threads`의 `source IN ('vscode','cli')` 조건과 `journal_exclude`로 걸러지는지 시험으로 확인한다.
- **Codex 데스크톱 앱(GUI)만 쓰는 지인도 대상이다(사용자 질문 2026-11-26 반영).** 요약·제안 모델은 `codex exec`로 부르는데, 앱이 CLI 실행 파일을 같이 깐다. 이 PC 실측: 앱 패키지 `OpenAI.Codex` 26.1120.6357.0, 실행 파일 `%LOCALAPPDATA%\OpenAI\Codex\bin\<버전 폴더>\codex.exe`, PATH의 `~/.local/bin/codex.cmd`는 그 최신 폴더를 고르는 래퍼였다(래퍼를 누가 만들었는지는 확인 못 함). 그래서 실행 파일 찾는 순서를 `config.json`의 `"codex_exe"` > PATH의 `codex` > 앱에 든 실행 파일(Windows는 위 폴더에서 가장 최근 것, macOS는 앱 번들 안 경로 — 미확인, 구현 때 실측)로 한다. 다 없으면 설치 질문이 Codex 앱 또는 CLI 설치를 안내하고 멈춘다. 데스크톱 앱·IDE 대화 수집은 그대로 된다: 이 PC `state_5.sqlite` 실측에서 스레드 source는 `vscode` 188, `cli` 2, `exec` 16, 나머지는 하위 에이전트였다(앱 대화가 `vscode`로 기록되는 것으로 보임, 추정). 수집 조건(`vscode`·`cli`)은 바꾸지 않는다.

### 5.7 설치 질문 (설계자 판단)

- `install.ps1`·`install.sh`는 Python을 찾아 `tools/setup.py`(지금 `claude_setup.py`를 넓힘)를 부르기만 한다. 질문은 Python 한 곳에서 해서 맥·Windows가 같다. 출력은 UTF-8로 맞춘다.
- 흐름:
  1. 알아내기(묻지 않음): 운영체제, Python 버전, Claude Code(`claude`가 PATH에 있거나 `~/.claude`), Codex(`codex`가 PATH에 있거나 `CODEX_HOME`), Antigravity, 기존 설치(`~/.second-brain/config.json`, 볼트의 `배운 규칙.md`, 블록 표식).
  2. 묻기: 설치할 에이전트(찾은 것을 미리 골라 둠) → 볼트 위치(있으면 확인, 없으면 스타터 볼트를 만들지) → 요약 모델(5.6 기본값, 바꿀 수 있음, 어디로 데이터가 가는지 한 줄) → 일지·dream에 넣을 대화(설치한 에이전트 전부가 기본).
  3. 보여 주기: 바뀔 파일과 바뀌는 내용 요약(덧붙이는 hook 그룹, 블록 추가/하위 표식 추가, `배운 규칙.md` 만들기/옮기기, 백업 위치, 사용자가 직접 고칠 줄).
  4. 승인(y/N) → 백업 → 쓰기 → `sb rules check`로 확인 → 다음 할 일(Obsidian 플러그인, Codex hook 신뢰 승인, 볼트 `AGENTS.md` 바꿀 줄).
- 질문 없이 쓰는 옵션을 둔다: 지금의 `-Codex`·`-All`·`--codex`·`--all`, 그리고 `--yes`, `--agents claude,codex`, `--model-backend`. 다시 설치할 때 이전 답(`config.json`)을 기본값으로 쓴다.

### 5.8 기존 설치 옮기기 (작성자 환경)

- 설치가 `CLAUDE.md` 블록의 `# 배운 규칙 (dream)` 절을 읽어 볼트 `99_System/배운 규칙.md`의 `## 전역`과 `dream-last-id`를 만들고, `source: dream` 메모리 파일을 읽어 `## 프로젝트` 항목(`file:` 포함)을 만든다. 출처는 dream 처리 결과에서 찾고, 못 찾으면 `출처: 옮김 <날짜>`. 옮기기 전 `CLAUDE.md`와 메모리 파일을 `~/.second-brain/state/rules-backup/`에 복사한다.
- 작성자 환경에는 "기억해"로 남긴 메모리 중 `source: dream`이 없는 것도 있다. 이것들은 **옮기지 않는다**(사용자·다른 세션이 쓴 메모리라 킷이 판단하지 않는다). 설치 끝에 목록만 보여 주고, 원본에 넣고 싶으면 `sb rules add`로 넣는 방법을 안내한다.
- `CLAUDE.md`에는 하위 표식을 넣고 그 안을 원본대로 다시 쓴다. 규칙 줄은 글자 하나 바뀌지 않아야 한다(rsi-kit `registry.json`이 문구 변경으로 보고 판정 기간을 새로 시작하지 않게). 시험으로 지킨다.
- 이미 볼트에 `배운 규칙.md`가 있으면(다른 PC에서 먼저 옮김) 옮기지 않고, 이 PC의 사본을 원본대로 맞춘다. 이 PC `CLAUDE.md`에만 있고 원본에 없는 규칙 줄이 있으면 덮어쓰기 전에 보여 주고 백업한다.
- **rsi-kit v1 호환(rsi-kit 저장소 README·코드 2026-11-26 확인):**
  - 읽는 것: `CLAUDE.md` brain 블록 안의 `- [Lnn] 문구` 줄, 그리고 `~/.claude/projects/*/memory/*.md` 중 앞 1500자 안에 `source: dream` 줄이 있는 파일. 메모리 규칙의 id는 `<프로젝트 폴더>/<파일>.md`, **문구는 frontmatter `description:` 값**이다. 문구가 바뀌면 그날부터 판정 기간을 새로 센다.
  - 쓰는 것: `~/.rsi-kit/`과 볼트 `00_Inbox/` 판정 파일뿐. `CLAUDE.md`·메모리 파일에는 쓰지 않는다.
  - 잠금 hook이 막는 것: `~/.rsi-kit/spec/` 아래와 `~/.claude/hooks/rsi*` 뿐. `배운 규칙.md`·`CLAUDE.md`·메모리 파일 편집과 `sb rules sync`는 막히지 않는다.
  - 그래서 지킬 것(설계자 판단): 옮길 때와 동기화 때 `[Lnn]` 줄과 기존 메모리 파일의 `description:` 줄은 바이트 그대로 둔다. 기존 메모리 파일은 규칙 문구가 바뀔 때만 `description:` 줄을 고치고 본문은 건드리지 않는다. `check`는 기존 파일에서 `description:`·`source: dream`만 비교해, 옮긴 직후 5개 파일을 "손으로 고침"으로 잡지 않는다.

### 5.9 시험과 검증

- 표준 `unittest`(지금 구조). 가짜 `claude`·`codex` 실행 파일(환경 변수로 경로 지정), 임시 `HOME`·`CODEX_HOME`.
- 꼭 넣을 시험: 다른 도구 hook이 있는 `hooks.json`에 덧붙이고 빼기, 사용자 안내 부분이 있는 `CLAUDE.md`·`AGENTS.md`에서 하위 표식 안만 바뀜, 옮기기 전후 규칙 줄 바이트 동일, 손으로 고친 사본 백업 후 복구, 32KiB 초과 멈춤, Codex 발췌 형식, `codex exec` 재귀 방지, 설치 질문 흐름(입력 대본).
- **macOS 검증은 GitHub Actions `macos-latest`를 CI에 더해서 한다**(작성자에게 맥이 없다. 공개 저장소라 무료). 실제 Codex·Claude 연동은 작성자 PC(Windows)에서 수동으로 한 번 확인한다.
- **구현 첫 단계에서 실측할 것(Codex 앱):** ① 데스크톱 앱 세션이 `~/.codex/hooks.json`의 SessionStart hook을 실행하는지(설치 전 시험용 hook은 사용자 승인 뒤 등록하고 끝나면 뺀다), ② 앱에서 `$inbox` 같은 사용자 스킬을 부를 수 있는지, ③ 앱 대화가 `state_5.sqlite`에 `vscode` source로 남는지. ①이 안 되면 앱만 쓰는 지인은 일지·dream이 자동으로 돌지 않으므로, 이 문서를 고쳐 다른 실행 방법(예: 정해진 시각 실행)을 사용자와 다시 정한다.
- **실측 결과(2026-11-26, Windows, Codex 데스크톱 앱 `OpenAI.Codex` 26.1120.6357.0):**
  - ① **신뢰 승인 뒤에는 돈다.** 처음 새 대화에서는 시험 hook이 돌지 않았다. `config.toml`에 그 hook의 신뢰 기록이 없었고, 신뢰를 묻는 창도 저절로 뜨지 않았다. 사용자가 앱에서 신뢰를 누른 뒤 연 새 대화에서는 SessionStart hook이 돌았다(입력 `source=startup`, `cwd`=프로젝트 폴더, `hook_event_name=SessionStart`).
  - 신뢰 기록 형식: `[hooks.state.'<hooks.json 경로>:<이벤트 snake_case>:<그룹 번호>:<handler 번호>']`, `trusted_hash = "sha256:…"`(handler 정의의 해시). 다른 도구(Orca) 기록에는 `enabled = true`도 있다. CLI에는 hook 관리 명령이 없고, 신뢰 기록을 건너뛰는 `--dangerously-bypass-hook-trust` 옵션만 있다(킷은 쓰지 않는다).
  - ② **`$스킬` 호출은 된다.** `$sb-probe` → 지정한 답. 자동 선택 끄기(`agents/openai.yaml`의 `policy:` 아래 `allow_implicit_invocation: false`, Codex 번들 플러그인과 같은 형식)도 이름 없이 비슷한 말을 했을 때 스킬을 부르지 않았다(한 번 시험).
  - ③ **앱 대화는 `state_5.sqlite`에 `source = 'vscode'`로 남는다.**
- **실측이 설계에 더한 것:**
  - 신뢰가 **순서 번호와 명령 해시**에 묶이므로, `configure_hooks`는 brain 그룹을 이벤트 목록 **끝에 덧붙이기만** 하고(다른 도구 그룹 앞에 넣지 않는다), 다시 설치해도 **명령 문자열을 바꾸지 않는다**(파이썬 경로·hook 폴더가 같으면 같은 문자열). 문자열이 바뀌면 설치 끝 안내에 "Codex에서 다시 신뢰 승인 필요"를 넣는다.
  - `remove_hooks`가 brain 그룹을 빼면 그 뒤에 있던 다른 도구 그룹의 번호가 당겨져 그 도구의 신뢰가 풀릴 수 있다. 제거 출력에 그 경고를 넣는다.
  - 설치 끝과 README에 "Codex 앱에서 hook 신뢰를 한 번 눌러야 일지·dream이 돈다. 누르기 전에는 조용히 안 돈다"와 누르는 위치를 적는다(위치는 사용자에게 확인해 적는다).

## 6. 정한 것

**사용자가 정함 (2026-11-26):** 범용(지인용, 세컨드 브레인 킷과 같이 쓰는 전제), Claude·Codex·맥·Windows 지원, 설치 때 묻는 단계, Codex에서도 dream·`/inbox`, 세컨드 브레인 킷을 rsi-kit보다 먼저, 규칙 원본은 파일 하나(A), 원본은 볼트 안(PC 여러 대 지원), "기억해" 작업 규칙도 원본에 넣어 두 에이전트에 같이.

**설계자 판단(고칠 수 있음):** 원본 파일 이름(`99_System/배운 규칙.md`)·형식·`[Pnn]` 번호·출처 줄, 중복 번호는 알리기만, 하위 표식으로 규칙 구역만 동기화, Codex 프로젝트 규칙은 전역 블록에 이름표, 기존 메모리 파일 이름 유지, 두 에이전트 같은 규칙, dream 제안 파일 하나, Codex 일지는 SessionEnd 대신 SessionStart 따라잡기, 알림·dream은 Codex SessionStart에 같은 스크립트, `$inbox` 자동 선택 끔, 질문은 Python 한 곳, 모델 기본값(Claude 있으면 haiku), macOS는 CI로 검증, `config.toml` 안 고침, Codex 최소 버전은 경고만, Codex 실행 파일은 설정 > PATH > 앱 번들 순으로 찾음, `source: dream`이 없는 기존 메모리는 옮기지 않음, 생성 메모리 파일은 출처와 상관없이 `source: dream`.

## 7. 빌더에게 맡김

- `배운 규칙.md` 파서·렌더러 세부, 줄 형식 오류 처리, 동기화 도구 충돌 사본 알아보기.
- Codex rollout → dream 발췌 변환 세부(`read_codex_rollout` 재사용 범위).
- `codex exec` 호출 세부(옵션 조합 실측, 출력 읽기, 시간 제한), Codex 기본 모델 이름 정하기(설치 질문 기본값).
- `hooks.json` 병합 구현, Codex 스킬 자동 선택 끄는 설정의 정확한 위치(`agents/openai.yaml` 여부 실측).
- 설치 질문 문구, 시험 구성, CI 설정.

## 8. 근거

- 이 저장소(2026-11-26 정적 확인): README 113·178줄, `tools/claude_setup.py`(HOOK_FILES·EVENTS·SKILLS·`is_brain`), `tools/brain-claude-md.md`, `hooks/brain-dream.py` 1~60줄(흐름·DREAM_SYSTEM), `hooks/brain-journal.py`, `hooks/brain_common.py`(`CODEX_HOME`·`codex_threads`·`read_codex_rollout`·`ask_model`), `skills/inbox/SKILL.md` 4절.
- Codex 공식 문서(2026-11-26, `developers.openai.com/codex/*` → `learn.chatgpt.com`으로 이동): hooks, agents-md, build-skills, config-reference, non-interactive-mode. hooks 페이지는 앞부분만 원문, 나머지는 요약으로 확인.
- 이 PC 실측: `~/.codex/hooks.json`(Orca hook 9개 이벤트), `~/.codex/AGENTS.md`(brain 블록 없음), `~/.codex/sessions`(압축 827·비압축 23), `codex exec --help`(0.171.0-alpha.13.2).

## 9. 다음 프로젝트: rsi-kit 범용화 (이 설계 승인 뒤 따로 설계)

- 규칙은 볼트 `99_System/배운 규칙.md`에서 읽는다(지금 `CLAUDE.md` 블록과 메모리 읽기를 바꿈). 프로젝트 규칙 id는 `file:` 덕에 그대로 이어진다. 출처(dream·기억해)별로 효과를 나눠 볼 수 있다.
- Codex 대화 수집(압축 전 매일), Codex SessionStart 등록, 잠금 hook을 Codex PreToolUse에도(셸은 `Bash`의 `tool_input.command`, 편집은 `apply_patch`의 패치 본문에서 경로를 찾는다).
- 판정은 에이전트별 문구 적용일을 따로 센다(Codex 사본에 규칙이 들어간 날부터).
- 설치 질문(이 설계 5.7과 같은 방식), README에 세컨드 브레인 킷 주소(https://github.com/yoyowasi/second-brain-kit)와 "같이 설치하는 전제"를 적는다.
