# AI와 함께 쓰기

`second-brain` 스킬을 설치하면 Claude Code나 Codex 같은 AI 에이전트가 어느 프로젝트 세션에서든 내 볼트를 읽고 쓴다. 스킬은 두 부분이다. AI가 읽는 작업 설명서(`SKILL.md`)와, 날짜 계산·템플릿 채우기·중복 확인·점검처럼 틀리기 쉬운 일을 맡는 보조 도구 `sb.py`다.

AI는 볼트 일을 시작할 때마다 이 순서를 따른다.

1. `sb.py where`로 볼트 위치를 확인한다.
2. `sb.py where`가 알려 주는 `local.md`(개인 설정, 기본 `~/.second-brain/local.md`)가 있으면 읽는다.
3. 볼트의 `AGENTS.md`(볼트 규칙의 단일 기준)를 읽는다.
4. 판단이 애매하면 `30_Areas/나의 판단 방식.md`를 기본값으로 쓴다.
5. 날짜는 `sb.py today`로 얻는다(머리로 계산하지 않는다).

규칙이 서로 다르면 **사용자의 그때그때 지시 > `AGENTS.md` > `local.md` > 나의 판단 방식 노트 > 스킬 기본값** 순으로 따른다.

볼트를 아직 만들지 않았다면 [세컨드 브레인 만들기](세컨드-브레인-만들기.md)부터 본다.

- [스킬 설치](#스킬-설치)
- [설치 확인](#설치-확인)
- [볼트 연결](#볼트-연결)
- [개인 설정: local.md와 config.json](#개인-설정-localmd와-configjson)
- [요청별로 AI가 실제로 하는 일](#요청별로-ai가-실제로-하는-일)
- [다른 프로젝트 작업 중에 쓰기](#다른-프로젝트-작업-중에-쓰기)
- [자동 루틴](#자동-루틴)
- [자동 기록 (hook)](#자동-기록-hook)
- [sb.py 명령 참고](#sbpy-명령-참고)
- [문제 해결](#문제-해결)

## 스킬 설치

저장소 폴더(`install.ps1`·`install.sh`가 있는 곳)에서 설치 스크립트를 실행한다. 저장소를 내려받고 그 폴더로 이동하는 방법은 [세컨드 브레인 만들기 > 2-2](세컨드-브레인-만들기.md#2-2-이-키트-설치)에 있다.

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy Bypass -File install.ps1
```

```bash
# macOS / Linux
bash install.sh
```

설치는 쓰는 에이전트(Claude Code·Codex), 볼트 위치, 일지·dream 요약에 쓸 도구와 모델, dream·일지에 넣을 대화를 차례로 묻고, 바뀔 파일을 보여 준 뒤 `진행할까요? [Y/n]`으로 승인을 받는다. 질문, 질문 없이 설치하는 옵션(`-Yes`·`--yes`, `-Agents`·`--agents` 등), 종료 코드는 [README의 설치](../README.md#설치)에 있다.

| 고른 에이전트 | 설치되는 것 |
|---|---|
| Claude Code | `~/.claude/skills/`의 `second-brain`·`inbox`·`init-project`, `~/.claude/settings.json`의 hook 등록, 전역 `~/.claude/CLAUDE.md`의 brain 구역 |
| Codex | `~/.agents/skills/`의 같은 세 스킬, `~/.codex/hooks.json`의 hook 등록, `~/.codex/AGENTS.md`의 brain 구역 |
| 공통 | hook 파일 `~/.second-brain/hooks/`, 설정 `~/.second-brain/config.json`, 볼트의 규칙 원본 `99_System/배운 규칙.md`(옛 규칙을 옮길 때) |
| Antigravity(`-Antigravity`·`--antigravity`, 또는 `~/.gemini`가 있으면 질문) | `~/.gemini/config/skills/second-brain`(스킬만) |

- Claude Code는 `~/.claude/skills/` 아래 스킬을 모든 프로젝트에서 쓴다.
- Codex는 사용자 스킬을 `~/.agents/skills/`에서 읽는다(Codex 공식 문서 기준). 예전 버전의 Codex나 이 키트의 예전 설치 스크립트는 `~/.codex/skills`를 썼을 수 있다. 설치 뒤 Codex의 스킬 목록에 보이지 않으면 Codex 공식 문서에서 지금 버전의 사용자 스킬 위치를 확인한다. `inbox`·`init-project`는 자동 선택을 꺼 두어(`agents/openai.yaml`) `$inbox`·`$init-project`로 부를 때만 돈다.
- Antigravity는 사용자 스킬을 `~/.gemini/config/skills/`에서 읽는다. 이 위치는 Windows에서 Antigravity에 들어 있는 `migrate-workflows` 스킬 문서(전역 스킬 위치 `~/.gemini/config/skills/<이름>/SKILL.md`)로 확인했다. 버전이 바뀌어 스킬 목록에 보이지 않으면 Antigravity 문서에서 지금 위치를 확인한다.
- Antigravity에는 `second-brain` 스킬만 복사한다. hook·`inbox`·`init-project`는 Claude Code와 Codex에 설치한다. 설치 질문 흐름은 자동 시험(가짜 홈 폴더)으로 확인하고, `install.sh`는 GitHub Actions의 Ubuntu·macOS에서 임시 홈 폴더 설치를 돌리도록 해 두었다. 실제 Mac에서 돌려 보지는 않았다.
- `-ExecutionPolicy Bypass`는 그 한 번의 실행에만 적용되고 PC의 실행 정책 설정은 바꾸지 않는다.
- 다시 실행해도 된다. 설치된 스킬·hook 파일을 새로 복사하고 이전 답(`config.json`)을 기본값으로 쓴다. `settings.json`·`hooks.json`·`CLAUDE.md`·`AGENTS.md`는 고칠 것이 있을 때만 백업을 남기고 고친다([설치가 바꾸는 파일](#설치가-바꾸는-파일과-확인)). 키트를 새 버전으로 바꿀 때는 저장소를 갱신(`git pull` 또는 새 ZIP)한 뒤 설치 스크립트를 다시 실행한다.
- **Codex는 hook을 신뢰해야 돈다.** 설치한 뒤 Codex 데스크톱 앱의 **설정 > Hooks**에서 이 키트의 세션 시작 hook 두 개(`brain-lint-reminder.py`·`brain-dream.py`)를 한 번 신뢰한다. 신뢰를 묻는 창이 저절로 뜨지 않을 수 있고, 신뢰하기 전에는 아무 알림 없이 건너뛴다. CLI만으로 신뢰하는 방법은 아직 확인하지 못했다([Codex 세션](#codex-세션)).
- **볼트 경로와 개인 설정은 한 곳에 있다.** `config.json`(볼트 경로)과 `local.md`(개인 설정)는 설치 위치와 관계없이 `~/.second-brain/`에 두고 Claude Code·Codex·Antigravity 설치가 함께 쓴다. 그래서 `init`이나 `setup`은 한 번만 하면 된다([개인 설정](#개인-설정-localmd와-configjson)).
- **예전 버전에서 바꿀 때**: 아주 예전 버전은 `config.json`·`local.md`를 설치된 스킬 폴더 안에 두었다. 지금 `sb.py`는 그 파일을 읽지 않으므로, 그 두 파일을 `~/.second-brain/`으로 옮기거나 `setup`을 다시 한 번 실행한다. hook을 `~/.claude/hooks/`에 두고 규칙을 전역 `CLAUDE.md`에 바로 쓰던 버전에서 바꾸면, 설치가 hook 등록을 `~/.second-brain/hooks/`로 옮기고 규칙을 볼트 원본으로 옮긴다([README의 배운 규칙 원본](../README.md#배운-규칙-원본)).

## 설치 확인

1. **파일이 있는지**

   ```powershell
   # Windows (PowerShell) — True가 나오면 된다
   Test-Path "$HOME\.second-brain\hooks\brain-dream.py"    # hook(공통)
   Test-Path "$HOME\.claude\skills\second-brain\SKILL.md"    # Claude Code에 설치했을 때
   Test-Path "$HOME\.agents\skills\second-brain\SKILL.md"    # Codex에 설치했을 때
   Test-Path "$HOME\.gemini\config\skills\second-brain\SKILL.md"    # Antigravity에 설치했을 때
   ```

   ```bash
   # macOS / Linux
   ls ~/.second-brain/hooks/brain-dream.py   # hook(공통)
   ls ~/.claude/skills/second-brain/SKILL.md   # Claude Code에 설치했을 때
   ls ~/.agents/skills/second-brain/SKILL.md   # Codex에 설치했을 때
   ls ~/.gemini/config/skills/second-brain/SKILL.md   # Antigravity에 설치했을 때
   ```

2. **보조 도구가 실행되는지** — Codex에만 설치했다면 경로의 `.claude`를 `.agents`로 바꾼다(이 문서의 다른 `sb.py` 명령도 같다).

   ```powershell
   # Windows (PowerShell)
   python "$HOME\.claude\skills\second-brain\scripts\sb.py" where
   ```

   ```bash
   # macOS / Linux (Windows Git Bash에서는 python3 대신 python)
   python3 ~/.claude/skills/second-brain/scripts/sb.py where
   ```

   볼트를 연결하기 전이라면 다음 안내가 나온다. 도구는 정상이고 볼트만 아직 없다는 뜻이다. `<sb.py 경로>` 자리에는 방금 실행한 `sb.py`의 절대 경로가 나오므로, 줄을 그대로 복사해 `<폴더>`만 바꿔 실행하면 된다(macOS·Linux에서는 `python` 대신 `python3`).

   ```text
   볼트 경로가 설정되지 않았습니다.
     새로 만들기: python "<sb.py 경로>" init <폴더>
     기존 볼트:   python "<sb.py 경로>" setup <폴더>   (또는 환경변수 SECOND_BRAIN)
   ```

3. **에이전트가 스킬을 보는지**
   - Claude Code: 새 세션에서 `/skills`를 실행하면 목록에 `second-brain`이 보인다. `/second-brain`으로 직접 부를 수도 있다. `/inbox`·`/init-project`도 같은 목록에 있다.
   - Codex: 버전에 따라 `/skills`로 목록을 보거나 `$`를 입력해 스킬을 고른다(`$inbox`, `$init-project`). 정확한 방법은 Codex 공식 문서를 따른다.
   - 어느 에이전트든(Antigravity 포함) "세컨드 브레인 볼트 위치 확인해줘"라고 말하면 AI가 `sb.py where`를 실행하고 결과를 알려 준다.

4. **hook이 등록되고 도는지**
   - Claude Code: `/hooks`에 `brain-lint-reminder.py`·`brain-dream.py`(SessionStart)와 `brain-journal.py`(SessionEnd)가 보인다.
   - Codex: `~/.codex/hooks.json`의 `SessionStart`에 `brain-lint-reminder.py`·`brain-dream.py`가 든 그룹이 있다. Codex 앱에서 이 hook들을 신뢰해야 돈다([Codex 세션](#codex-세션)). 신뢰했는지는 [README의 설치](../README.md#설치)에 있는 `config.toml` 확인 명령으로 본다.
   - 도는지는 일지로 본다([설치가 바꾸는 파일과 확인](#설치가-바꾸는-파일과-확인)의 **확인**). 안 돌면 손으로 한 번 돌려 본다: [README의 자동 기록](../README.md#자동-기록) "손으로 한 번 돌리기".
   - 규칙 사본: `sb.py rules check`가 종료 코드 0으로 끝나면 사본이 원본과 같다(다르면 그 파일을 한 줄씩 출력하고 1로 끝난다). 원본이 아직 없으면 `배운 규칙 원본이 없습니다`가 나온다(옮길 옛 규칙이 없는 첫 설치면 정상이다).

## 볼트 연결

볼트 위치는 **환경변수 `SECOND_BRAIN` → `~/.second-brain/config.json`의 `"vault"`** 순서로 찾는다. 설정 폴더 `~/.second-brain/`은 환경변수 `SECOND_BRAIN_HOME`으로 바꿀 수 있다([개인 설정](#개인-설정-localmd와-configjson)).

### 새 볼트를 만들 때

"세컨드 브레인 만들어줘" 또는 `sb.py init <새 폴더>`. 자세한 순서는 [세컨드 브레인 만들기](세컨드-브레인-만들기.md#3-볼트-만들기)에 있다.

### 이미 있는 볼트를 쓸 때

"기존 볼트 연결해줘"라고 하거나 직접 실행한다. 경로는 내 볼트 폴더로 바꾼다.

```powershell
# Windows (PowerShell)
python "$HOME\.claude\skills\second-brain\scripts\sb.py" setup "$HOME\Documents\SecondBrain"
```

```bash
# macOS / Linux (Windows Git Bash에서는 python3 대신 python)
python3 ~/.claude/skills/second-brain/scripts/sb.py setup ~/Documents/SecondBrain
```

- `setup`은 볼트의 노트를 바꾸지 않는다. 경로만 `~/.second-brain/config.json`에 저장하고, 볼트에 빠진 것이 있으면 `주의:`로 알려 준다.
- `AGENTS.md`와 템플릿이 둘 다 없는 볼트라면 이렇게 나온다. `<설치된 스킬 폴더>` 자리에는 실행한 스킬 폴더의 절대 경로가 내 운영체제의 경로 형식으로 나온다.

  ```text
  볼트 경로를 저장했습니다: <볼트 경로>
  주의: AGENTS.md(볼트 규칙)가 없습니다. <설치된 스킬 폴더>\assets\starter-vault\AGENTS.md 를 참고해 만들어 두세요.
  주의: 템플릿이 없어 'sb new daily' 등이 실패합니다: daily, weekly, project, fix, note, inbox
        <설치된 스킬 폴더>\assets\starter-vault\99_System\Templates 에서 복사하세요(Obsidian을 닫은 상태에서).
  ```

- 환경변수 `SECOND_BRAIN`이 설정되어 있으면 두 번째 줄에 `주의: 환경변수 SECOND_BRAIN(<경로>)이 설정되어 있어 그쪽 볼트가 계속 쓰입니다.`가 나온다. 저장한 경로보다 환경변수가 우선하므로, 이 볼트를 쓰려면 [환경변수를 지운다](#환경변수-second_brain).

`주의:`가 나왔으면 볼트에 다음을 준비한다. 아래 `assets/starter-vault/`는 설치된 스킬 폴더(예: `~/.claude/skills/second-brain/`) 안에 있다.

1. **`AGENTS.md`**: 메시지에 나온 `assets/starter-vault/AGENTS.md`를 볼트 맨 위에 복사해 내 볼트의 폴더 이름·형식에 맞게 고친다. AI에게 연결을 부탁했다면 AI가 예시를 보여 주고 넣을지 묻는다.
2. **템플릿**: `sb.py new`는 볼트의 `99_System/Templates/<이름>.md`를 템플릿으로 쓴다. 없으면 `템플릿이 없습니다` 오류로 멈춘다(`Resource`만 내장 기본 구조가 있다). 그래서 템플릿이 없는 볼트는 "오늘 노트 만들어줘"부터 실패한다.
   - **Obsidian을 닫고** `setup`이 알려 준 폴더(`assets/starter-vault/99_System/Templates/`)의 파일을 볼트의 `99_System/Templates/`로 복사한다. 폴더를 만들고 이미 있는 템플릿은 덮어쓰지 않는 복사 명령(PowerShell·bash)은 [README 빠른 시작 B](../README.md#빠른-시작)의 3번에 있다. Templater의 "새 파일 생성 시 실행"이 켜져 있으면 열려 있는 볼트에 들어온 템플릿 구문이 그 자리에서 실행되어 템플릿이 망가진다.
   - Obsidian을 다시 열고 Templater 설정의 템플릿 폴더를 `99_System/Templates`로 정한다.
   - `Fix.md`(해결 기록)는 `area: "[[업무]]"`가 기본값이다. 내 볼트에 `업무` 노트가 없으면 해결 기록마다 `lint`가 `깨진 링크 [[업무]]`로 알려 주므로, 볼트에 복사한 `Fix.md`에서 `업무`를 내 영역 노트 이름으로 바꾼다.
   - (선택) AI가 애매할 때 기본값으로 쓰는 `assets/starter-vault/30_Areas/나의 판단 방식.md`도 같은 방법으로 복사한다. 이 노트 끝의 영역 링크(`[[업무]]` 등)도 내 영역 노트 이름으로 고친다.

**확인**:

```powershell
# Windows (PowerShell)
python "$HOME\.claude\skills\second-brain\scripts\sb.py" where
python "$HOME\.claude\skills\second-brain\scripts\sb.py" render Daily --title 2026-10-15
```

```bash
# macOS / Linux (Windows Git Bash에서는 python3 대신 python)
python3 ~/.claude/skills/second-brain/scripts/sb.py where
python3 ~/.claude/skills/second-brain/scripts/sb.py render Daily --title 2026-10-15
```

- `where`에서 `vault:`가 그 폴더이고 `agents_md: ... exists=True`이면 된다.
- `render`가 날짜가 채워진 본문(`# 2026-10-15`, `← 어제: [[2026-10-14]]`)을 출력하면 템플릿이 준비된 것이다. 날짜는 아무 날이나 된다. `템플릿이 없습니다`가 나오면 복사 위치를 다시 본다. `render`는 출력만 하고 파일을 쓰지 않는다.
- 기존 볼트 전체를 `lint`하면 기존 노트마다 `frontmatter 없음`, `type 값 이상: ''`, `created 형식 이상: ''`, `제목(H1) '...' ≠ 파일 이름` 같은 줄이 나온다. 기존 노트가 이 키트의 노트 형식을 따르지 않아서 생기는 것이고 고장이 아니다. 기존 노트를 한꺼번에 고치지 말고, 새로 만들거나 고친 파일만 `lint "<파일 경로>"`로 점검한다(AI도 바꾼 파일만 점검한다).

### 환경변수 SECOND_BRAIN

`config.json`보다 우선한다. 잠깐 다른 볼트(연습용 등)를 가리킬 때 쓴다. 평소에는 `setup`으로 저장한 경로면 충분하다.

```powershell
# Windows: 지금 창에서만
$env:SECOND_BRAIN = "C:\Notes\Practice"
# Windows: 내 계정에 계속 (새 터미널부터 적용)
[Environment]::SetEnvironmentVariable("SECOND_BRAIN", "C:\Notes\Practice", "User")
```

```bash
# macOS / Linux: 지금 창에서만
export SECOND_BRAIN="$HOME/Documents/Practice"
# 계속 쓰려면 같은 줄을 ~/.bashrc 또는 ~/.zshrc에 추가한다
```

이 환경변수가 설정된 채로 `init`이나 `setup`을 실행하면, 경로는 `config.json`에 저장되지만 `주의: 환경변수 SECOND_BRAIN(<경로>)이 설정되어 있어 그쪽 볼트가 계속 쓰입니다.`가 나온다. 볼트를 옮겼는데 옛 경로를 계속 찾을 때도 이 환경변수가 옛 경로로 남아 있는지 먼저 본다. 저장한 경로를 쓰려면 환경변수를 지운다.

```powershell
# Windows: 지금 창에서만
Remove-Item Env:SECOND_BRAIN
# Windows: 내 계정에서 지우기 (새 터미널부터 적용)
[Environment]::SetEnvironmentVariable("SECOND_BRAIN", $null, "User")
```

```bash
# macOS / Linux: 지금 창에서만
unset SECOND_BRAIN
# ~/.bashrc 또는 ~/.zshrc에 넣어 둔 export SECOND_BRAIN=... 줄도 지운다
```

AI 에이전트는 실행될 때의 환경변수를 물려받으므로, 지운 뒤에는 새 터미널에서 에이전트를 다시 시작하고 `sb.py where`의 `vault:`를 확인한다.

### Obsidian 볼트 루트가 더 위에 있을 때

큰 Obsidian 볼트 안의 하위 폴더 하나를 세컨드 브레인으로 쓰는 경우다. `sb.py`는 `.obsidian` 폴더가 있는 가장 가까운 상위 폴더를 Obsidian 볼트 루트로 보고, 링크 해석과 백링크 검색을 그 기준으로 한다(`sb.py where`의 `obsidian_root`). 노트 생성은 여전히 세컨드 브레인 폴더 안에서만 한다. 이 구조라면 `local.md`의 "볼트" 절에 적어 둔다.

Dataview는 경로를 Obsidian 볼트 루트 기준으로 읽으므로, 스타터 볼트의 Dataview 경로 앞에 하위 폴더 이름을 붙여야 한다. 고칠 곳은 아래가 전부다. 하위 폴더가 `SecondBrain`이면 `FROM "00_Inbox"` → `FROM "SecondBrain/00_Inbox"`, `startswith(file.folder, "99_System")` → `startswith(file.folder, "SecondBrain/99_System")`처럼 바꾼다.

| 파일 | 고칠 곳 |
|---|---|
| `Home.md` | `FROM "00_Inbox"`, `FROM "20_Projects"`(두 곳), `FROM "10_Daily" OR "20_Projects"`, `FROM "50_Notes"` |
| `30_Areas/`의 영역 노트(`업무`·`학습`·`건강`·`재무`) | `FROM "20_Projects" AND [[]]`, `startswith(file.folder, "99_System")`(`업무`는 두 곳) |
| `99_System/Templates/Weekly.md` | `FROM "20_Projects" OR "30_Areas" OR "40_Resources" OR "50_Notes"`. 이 템플릿으로 이미 만든 주간 노트도 같다 |

`config.json`의 `folders`로 폴더 이름을 바꿀 때도 같은 파일의 해당 폴더 경로를 고친다.

`lint`는 Obsidian 루트 전체의 파일 이름을 색인하므로 상위 노트로 가는 정상 링크도 확인한다. 이때 상위 노트의 내용은 읽지 않으며, 제외 경로·비밀 이름·연결 폴더는 색인에서도 빠진다. 연결 파일은 실제 경로가 볼트나 `read_outside` 안에 있고 제외 대상이 아닐 때만 색인한다. 상위 노트의 내용을 `backlinks`로 검색하거나 `lint` 대상으로 직접 점검하려면 `config.json`의 `read_outside`에 해당 폴더를 넣는다(예: `"read_outside": ["../업무 일지"]`). `backlinks`의 `볼트 안`·`볼트 밖(고치지 말고 보고)` 표시는 실제 경로 기준이며, 같은 실제 파일은 한 번만 출력한다.

## 개인 설정: local.md와 config.json

둘 다 **`~/.second-brain/`** 폴더에 둔다. 스킬 설치 폴더 밖에 있어서 Claude Code와 Codex 설치가 같은 파일을 함께 쓴다. 설치 스크립트를 다시 실행해도 `local.md`는 건드리지 않고, `config.json`에는 설치 답(`vault`·`agents`·`model_backend`·`model`, 필요할 때 대화 출처 키·`codex_exe`)만 합친다(다른 키는 그대로, 고치기 전에 `.bak-<날짜시각>`을 남긴다). 개인 설정이라 공개 저장소에 올리지 않는다(실수로 저장소 안에 만들어도 올라가지 않게 `.gitignore`에 들어 있다).

| 파일 | 누가 읽나 | 무엇을 적나 |
|---|---|---|
| `local.md` | AI가 볼트 일을 시작할 때 | 다른 프로젝트 세션에서 볼트를 쓸 때 필요한 것: 태그 어휘, 기록 정책, 프로젝트 연결, 더 읽어도 되는 곳 |
| `config.json` | `sb.py`, 자동 기록 hook, 설치 | 볼트 경로, 폴더 이름, 열지 않을 폴더, 링크를 함께 찾을 볼트 밖 폴더, 외부 원본 경로, 시간대, 에이전트·요약 도구·대화 출처([아래 키 표](#configjson)) |

볼트 규칙 자체(폴더 구조, 노트 형식, 반복 작업 절차)는 볼트의 `AGENTS.md`에 둔다. `local.md`에 규칙을 복사하지 않는다.

`sb.py where`의 `config:`·`local_md:` 줄이 지금 쓰는 두 파일의 경로와 존재 여부를, `skill:` 줄이 지금 실행한 스킬 폴더를 보여 준다.

**설정 폴더 바꾸기**: 환경변수 `SECOND_BRAIN_HOME`에 폴더를 지정하면 `~/.second-brain/` 대신 그 폴더의 `config.json`·`local.md`를 쓴다(설정 방법은 위 [환경변수 SECOND_BRAIN](#환경변수-second_brain)과 같다). AI 에이전트도 같은 환경변수를 받아야 하므로, 바꿨다면 에이전트 세션 안에서 `sb.py where`로 경로를 확인한다.

### local.md

예시 파일을 `~/.second-brain/local.md`로 복사해 고친다. 폴더가 아직 없으면(`init`·`setup` 전) 함께 만든다.

```powershell
# Windows (PowerShell)
New-Item -ItemType Directory -Force "$HOME\.second-brain" | Out-Null
if (-not (Test-Path "$HOME\.second-brain\local.md")) { Copy-Item "$HOME\.claude\skills\second-brain\local.example.md" "$HOME\.second-brain\local.md" }
```

```bash
# macOS / Linux / Windows Git Bash
mkdir -p ~/.second-brain
[ -e ~/.second-brain/local.md ] || cp ~/.claude/skills/second-brain/local.example.md ~/.second-brain/local.md
```

`local.md`가 이미 있으면 복사하지 않으므로(덮어쓰지 않는다) 다시 실행해도 된다. 예시로 처음부터 다시 시작하고 싶으면 기존 `local.md`의 이름을 바꿔 둔 뒤 실행한다.

예시에 있는 절:

| 절 | 적는 것 |
|---|---|
| 볼트 | 볼트 위치, Obsidian 볼트 루트가 더 위인지, 동기화 방식(예: Git 플러그인 자동 push → AI는 commit·push 안 함) |
| 더 읽어도 되는 곳 | 내가 지정할 때만 읽을 볼트 밖 원본 폴더 |
| 열지 않는 곳 | AI가 열면 안 되는 폴더·파일 |
| 태그 어휘 | 쓰는 태그 목록. 목록 밖 태그는 만들기 전에 묻는다 |
| 기록 정책 | 다시 쓸 사실을 확인하면 바로 기록할지, 끝에 제안만 할지 |
| 프로젝트 연결 | 작업 폴더(저장소) → 기록할 프로젝트 노트 |
| 검증 범위 라벨 | 해결 기록의 "검증"에 쓸 표현 |
| 자동 루틴 | 돌리고 있는 루틴과 시각. 루틴이 쓰는 블록을 수동 작업에서 중복으로 만들지 않게 한다 |

**확인**: `sb.py where`의 `local_md: ... exists=True`.

### config.json

`init`·`setup`이 `"vault"`를 저장하며 `~/.second-brain/config.json`을 만든다. 설치 스크립트는 답한 값(`vault`·`agents`·`model_backend`·`model`, 필요할 때 `dream_sources`·`journal_sources`·`codex_exe`)을 같은 파일에 합친다. 나머지 키는 필요할 때 직접 넣는다.

- **인코딩**: UTF-8로 저장한다(메모장 등이 붙이는 BOM이 있어도 된다). UTF-16이나 ANSI(한국어 Windows의 CP949 등)로 저장하면 `sb.py`가 `설정 파일을 UTF-8로 다시 저장하세요(PowerShell Out-File·Set-Content 기본값은 UTF-8이 아님): <경로>`를 출력하고 멈춘다. 메시지에 나온 파일을 인코딩을 고를 수 있는 편집기로 열어 UTF-8로 다시 저장한다.
- **형식**: JSON 형식이 틀리면 `설정 파일 형식 오류: <경로> (<틀린 위치>)`를 출력하고 멈춘다. 쉼표·따옴표를 고친 뒤 다시 실행한다.

모든 키를 넣은 예:

```json
{
  "vault": "C:/Notes/SecondBrain",
  "folders": {
    "fix": "40_Resources/Troubleshooting",
    "resource": "40_Resources/Reference"
  },
  "exclude": ["40_Resources/개인 서류"],
  "read_outside": ["../업무 일지"],
  "today_sources": {
    "업무 일지": "../업무 일지/%Y-%m-%d.md"
  },
  "utc_offset": 9,
  "journal_exclude": ["D:/Private"],
  "agents": ["claude", "codex"],
  "dream_sources": ["claude", "codex"],
  "journal_sources": ["claude", "codex"],
  "model_backend": "claude",
  "model": "haiku",
  "codex_exe": "C:/Tools/codex/codex.exe"
}
```

| 키 | 뜻 |
|---|---|
| `vault` | 볼트 경로. Windows에서는 `/`를 써도 되고, `\`를 쓰려면 `\\`로 적는다 |
| `folders` | 노트 종류별 폴더(볼트 기준). 종류: `daily`, `weekly`, `project`, `fix`, `resource`, `note`, `inbox`, `repo`, `check`. 적지 않은 종류는 기본 폴더를 쓴다. `sb.py new`·`today`·`tasks`·`stale`에 적용되며, 실제 경로가 볼트 밖이거나 별칭·실제 경로가 제외 대상이면 거부한다 |
| `exclude` | `sb.py`가 열지 않을 폴더·파일. 볼트 기준 경로와 Obsidian 볼트 루트 기준 경로를 둘 다 받고, Windows에서는 대소문자를 가리지 않는다. 별칭과 실제 경로를 모두 검사하며, 비밀 이름 폴더도 같은 방식으로 제외한다. `lint`·`tags`·`backlinks`·`tasks`·`stale`와 `new`의 같은 이름 확인에서 빠진다 |
| `read_outside` | 내용 읽기를 허용한 볼트 밖 폴더(볼트 기준, 예: `"../업무 일지"`). `backlinks` 검색, 명시한 외부 파일의 `lint` 점검, 연결된 외부 공유 템플릿의 `render`에 쓰인다. Obsidian 루트의 파일 이름만 색인하는 작업에는 이 허용이 필요 없다. 별칭과 실제 경로 어느 쪽으로 지정해도 같은 읽기 경계를 적용한다([볼트 루트가 더 위에 있을 때](#obsidian-볼트-루트가-더-위에-있을-때)) |
| `today_sources` | `sb.py today`가 같이 보여 줄 외부 원본 파일. `"이름": "경로 패턴"` |
| `utc_offset` | UTC 기준 시차(시간). 기본 9(한국 시간). 오늘 날짜와 `created` 시각, hook이 쓰는 세션 일지의 날짜·시각에 쓴다 |
| `journal_exclude` | 세션 일지·dream에서 뺄 작업 폴더(경로 조각 목록). 그 폴더에서 연 Claude Code·Codex 세션은 요약하지도, 모델로 보내지도 않는다([자동 기록](#자동-기록-hook)) |
| `agents` | 이 PC에 설치한 에이전트(`claude`·`codex`, 설치가 적는다). 키가 없으면 `["claude"]`. `sb.py rules sync`가 사본을 쓸 지침 파일도 이 값으로 정한다 |
| `dream_sources` | dream이 볼 대화. 키가 없으면 `agents`와 같다. 설치는 고른 대화가 `agents`와 다를 때만 적는다(이미 적어 둔 목록은 아래 `journal_sources`처럼 유지된다) |
| `journal_sources` | 세션 일지에 남길 대화. 키가 없으면 `["claude", "codex"]`. 설치는 이 값과 다를 때만 적는다: Claude Code만 설치하면 `["claude"]`(Codex 세션은 일지에 들어가지 않는다), Codex만 설치하면 `["codex"]`(Claude Code 기록이 Codex 요약으로 가지 않게), 둘 다면 적지 않는다. `[]`이면 일지를 남기지 않는다. 이미 적어 둔 목록은 다시 설치해도 고른 에이전트 안에서 유지되고, 이번에 새로 고른 에이전트만 덧붙는다([Codex 세션](#codex-세션)) |
| `model_backend` | 일지·dream 요약에 쓸 도구: `claude`(기본, `claude -p`) 또는 `codex`(`codex exec`) |
| `model` | 요약 모델 이름. `claude`면 기본 `haiku`, `codex`면 기본값이 없어 설치 때 고른다(`~/.codex/models_cache.json` 목록) |
| `codex_exe` | `codex` 실행 파일 경로. 없으면 PATH의 `codex`, Windows는 Codex 앱 설치 폴더(`%LOCALAPPDATA%\OpenAI\Codex\bin\<버전>\codex.exe`)의 가장 최근 것을 쓴다. 설치가 앱 폴더에서 찾았을 때 적는다. macOS 앱 안의 실행 파일은 자동으로 찾지 않으니 터미널 `codex`가 없으면 직접 적는다 |

알아 둘 점:

- **`folders`를 바꾸면 볼트 쪽도 맞춘다.** 실제 폴더 이름, `AGENTS.md`의 폴더 표, Dataview 경로([고칠 파일 표](#obsidian-볼트-루트가-더-위에-있을-때))는 `sb.py`가 바꾸지 않는다. `daily`를 바꿔도 `weekly`는 따로 바꿔야 한다. 템플릿 폴더는 항상 `99_System/Templates`다.
- **`exclude`는 `sb.py`만 막는다.** AI가 그 폴더를 열지 않게 하려면 `AGENTS.md`의 "열지 않을 곳"에도 같은 경로를 적는다. `.obsidian`, `.trash`, `.git`과 이름에 토큰·비번·비밀번호·password·passwd·token·secret·credential이 든 파일, `.env`·`.pem`·`.key` 파일은 설정과 관계없이 항상 건너뛴다.
- **순회 중 발견한 연결 폴더는 따라가지 않는다.** 노트 조회·링크 점검·중복 확인은 symlink·junction을 건너뛴다. 볼트 자체나 `read_outside`에 직접 지정한 읽기 루트는 연결 경로여도 허용하지만, 실제 경로의 읽기 범위와 제외 규칙은 그대로 적용한다. `folders`로 직접 지정한 폴더 역시 별칭·실제 경로가 제외 대상이면 명령을 거부한다.
- **볼트의 이름과 상위 폴더 이름은 비밀 이름 검사에서 제외한다.** 볼트 안의 노트·하위 폴더와 별도로 허용한 외부 루트는 계속 검사한다. 볼트 루트가 `exclude`에 직접 걸리면 빈 목록을 반환하지 않고 이유를 출력하며 종료한다. 읽기 루트·제외 경계의 실제 경로는 명령 실행마다 한 번 계산하고, 해석할 수 없거나 순회 중 사라진 경로는 읽지 않는다.
- **허용된 외부 루트는 그 루트 기준으로 검사한다.** `read_outside` 아래의 후보는 내용 읽기와 이름 색인에 같은 비밀 이름 규칙을 적용하며, Obsidian 루트부터 상위 폴더 이름을 다시 검사하지 않는다.
- **Windows에서 끝이 점(`.`)이나 공백인 이름은 순회하지 않는다.** 일반 Win32 경로가 다른 폴더 이름으로 해석할 수 있기 때문이다. `init`·`setup`의 생성·저장·표시 경로는 대소문자를 보존하며, 소문자 정규화는 경로 비교에만 쓴다.
- **하드링크와 bind mount는 이 경로 검사로 구분할 수 없다.** 해당 방식으로 같은 데이터가 연결된 경우는 차단 범위 밖이다.
- **`today_sources`의 경로 패턴**은 Obsidian 볼트 루트(보통 볼트 폴더) 기준이고, 날짜는 Python `strftime` 기호로 쓴다: `%Y`(연도 4자리), `%m`(월 2자리), `%d`(일 2자리). 위 예에서 2026년 10월 15일이면 `../업무 일지/2026-10-15.md`를 가리킨다. `read_outside`는 볼트 기준이므로, Obsidian 볼트 루트가 볼트보다 위에 있으면 같은 폴더라도 두 키에 적는 경로가 달라진다. AI는 이 파일을 내가 "오늘 노트에 업무 일지 붙여줘"처럼 요청하고 `AGENTS.md`가 읽기를 허용할 때만 읽는다.

**확인**: `sb.py today`를 실행하면 설정이 반영된 경로가 보인다.

```text
date: 2026-10-15 (목)
now: 2026-10-15T09:42
iso_week: 2026-W42  start: 2026-10-12  end: 2026-10-18
prev: 2026-10-14  next: 2026-10-16
daily: C:\Notes\SecondBrain\10_Daily\2026-10-15.md  exists=False
weekly: C:\Notes\SecondBrain\10_Daily\Weekly\2026-W42.md  exists=False
업무 일지: C:\Notes\SecondBrain\..\업무 일지\2026-10-15.md  exists=True
```

## 요청별로 AI가 실제로 하는 일

아래 `sb`는 `python "<스킬 폴더>/scripts/sb.py"`를 줄인 것이다. "확인만", "찾아봐"라고 하면 AI는 아무것도 바꾸지 않고 찾아서 보고만 하고, 보고에 `볼트 변경: 없음(읽기 전용)`이라고 적는다.

| 이렇게 말하면 | AI가 하는 일 | 결과 |
|---|---|---|
| "세컨드 브레인 만들어줘" | 만들 위치를 묻는다(기본 제안 `~/Documents/SecondBrain`) → `sb init "<폴더>"` → Obsidian 설정(보관소로 열기, Dataview·Templater, 템플릿 폴더)을 안내한다 | 새 볼트 |
| "기존 볼트 연결해줘" | `sb setup "<폴더>"` → `AGENTS.md`가 없으면 스타터 예시를 보여 주고 고쳐 넣을지 묻는다. 템플릿이 없다는 경고가 나오면 Obsidian을 닫고 복사하라고 안내한다([이미 있는 볼트를 쓸 때](#이미-있는-볼트를-쓸-때)) | `~/.second-brain/config.json` |
| "오늘 노트 만들어줘" | `sb today` → 없으면 `sb new daily` → `sb tasks --older 2`로 이틀 넘은 미완료 할 일을 알린다(복사하지 않는다) | `10_Daily/YYYY-MM-DD.md` |
| "할 일 추가해줘: ○○ 금요일까지" | 오늘 끝낼 일은 오늘 노트 `## 할 일`에 `- [ ] ○○`로 적는다. 마감이 오늘이 아니거나 며칠 이어지는 일은 관련 진행 중(`status: active`) 프로젝트 노트 `## 할 일`에 `- [ ] ○○ 📅 YYYY-MM-DD`로 적는다(맞는 프로젝트가 없으면 오늘 노트에 📅와 함께). "금요일까지"는 `sb today --date`로 요일을 확인해 실제 날짜로 바꾸고, 해석한 날짜를 보고에 적는다. 미래 날짜의 일일 노트는 미리 만들지 않고, 같은 할 일을 두 곳에 적지 않는다(`sb tasks`로 먼저 확인) | 오늘 노트 또는 프로젝트 노트 |
| "볼트에 '○○' 프로젝트 만들어줘" | `sb new project "<이름>"` → `area`(예: `area: "[[업무]]"`)·`due`와 `## 목표 · 완료 조건`을 채운다. 며칠 이어지는 할 일은 이 노트 `## 할 일`에 둔다. 요청에 '볼트'를 넣어야 코드 프로젝트 만들기로 오해하지 않는다 | `20_Projects/` |
| "메모해 둬: ○○" | `sb new inbox "<짧은 제목>"`으로 만들고 한 말을 그대로 적는다. 분류는 하지 않는다 | `00_Inbox/` |
| "인박스 정리해줘" | 메모를 하나씩 읽고 분류 질문으로 옮긴다(지우고 새로 만들지 않고 이동). `type`·`area`·`tags`를 채우고 링크한다. 섞인 메모는 나누고, 같은 주제 노트가 있으면 합친다. 여러 노트로 나누거나 기존 노트에 합친 원본은 `90_Archive/`로 옮긴다. 애매하면 인박스에 두고 이유를 말한다 | "원래 이름 → 위치" 표 |
| "주간 리뷰 해줘" | `sb today`의 `iso_week`·`start`·`end`로 기간을 정한다 → 그 주 일일 노트·새 노트·진행 중 프로젝트를 읽는다 → `sb new weekly`(이미 있으면 빈 절만 채움) → 한 일·배운 것·막힌 것·다음 주 우선순위 3개 → `sb stale`로 2주 넘게 손대지 않은 프로젝트를 알린다(상태는 내가 정한다) | `10_Daily/Weekly/YYYY-Www.md` |
| "이거 해결 기록 남겨줘" | 증상과 원인 기제가 같은 기록이 있는지 먼저 찾는다 → 있으면 그 노트에 사례 추가, 없으면 `sb new fix "<증상 한 줄>"`. 증상이 비슷해도 원인이 다르면 새 노트를 만들고 서로 링크한다 → 현상·원인(확인/추정 구분)·변경·검증(어디까지 확인했는지)·출처. 제목에 비밀 파일 단어가 있으면 `sb new`가 거부하므로 다른 말로 짓는다(아래 주의) | `40_Resources/해결 기록/` |
| "참고 자료로 정리해줘" | `sb new resource "<주제>"` → 내 말로 요약, 원본 링크. 같은 주제가 있으면 합친다 | `40_Resources/참고 자료/` |
| "[[노트]]에서 노트 정제해줘" | 다시 쓸 생각 하나당 `sb new note "<한 문장 주장>"` → 본문 3~10줄, 출처 링크 필수, 추측은 `> 추측:` | `50_Notes/` |
| "볼트에서 ○○ 노트를 90_Archive로 옮겨줘" | 지우지 않고 `90_Archive/`로 옮긴다(옮기기만 하면 이름이 그대로라 링크는 깨지지 않는다). 이름까지 바꾸면 `sb backlinks "<옛 이름>"`으로 찾아 볼트 안 링크만 고친다 | `90_Archive/` |
| "볼트 기준으로 ○○ 알려줘" | 키워드 2~4개로 볼트 안에서만 찾는다(파일 이름 포함) → 걸린 부분과 링크 한 단계만 읽는다 → 결론과 근거 `[[노트]]`. 없으면 "볼트에 없음"이라고 먼저 말하고 일반 지식으로 보충한다 | 답변(읽기만) |
| "전에 이거 해결한 적 있나" | 해결 기록 → 참고 자료 → 프로젝트·보관 → 일일 노트 순으로 찾는다. 노트는 그 시점의 기록이라 지금과 다를 수 있다고 구분한다 | 답변(읽기만) |

쓰는 요청에는 공통으로 다음 순서를 지킨다.

1. **쓰기 전에 묻는다.** 기록할 대상(화면·파일·환경)이 정해지지 않았거나 찾은 증거가 내 말과 어긋나면, 후보 2~3개와 증거를 보여 주고 먼저 한 번 묻는다. 쓰고 나서 묻지 않는다.
2. **고치기 직전에 다시 읽는다.** 기존 노트는 고치기 바로 전에 다시 읽는다. 처음 읽은 뒤 파일이 바뀌었으면(Obsidian·다른 세션·자동 루틴) 편집만 다시 하지 않고 중복 확인·줄 상태·보고 내용을 처음부터 다시 판단한다. 지우기·덮어쓰기는 하지 않는다.
3. **실제 파일로 점검한다.** 쓴 파일을 다시 읽고 `sb lint "<절대 경로>" ...`로 점검한다. 출력의 `점검(지정한 파일) N개`가 바꾼 파일 수와 맞는지도 본다.
4. **점검한 뒤의 상태로 보고한다.** `파일(절대 경로) | 한 일(생성/추가/이동) | 연결한 노트` 표로 보고한다. 바꾼 파일에 원래 있던 문제는 기본으로 고치지 않고 목록으로 남기며, 확인한 것과 추정을 구분해 적는다.

## 다른 프로젝트 작업 중에 쓰기

스킬은 사용자 스킬 폴더에 설치되므로, 볼트와 상관없는 코드 저장소나 문서 폴더에서 일하는 세션에서도 쓸 수 있다. 이때 AI는 `sb where`로 얻은 **절대 경로**로 볼트 파일을 다룬다(상대 경로를 쓰면 지금 작업 폴더에 노트가 잘못 생긴다).

**문제를 해결한 직후**

1. 작업 세션에서 그대로 "이거 해결 기록 남겨줘"라고 한다.
2. AI가 대화에서 현상·원인·변경·검증을 모아 `40_Resources/해결 기록/<증상 한 줄>.md`를 쓰고, 관련 프로젝트나 영역 노트에 링크한다. `local.md`의 "프로젝트 연결" 표가 있으면 지금 작업 폴더에 맞는 프로젝트 노트를 쓴다.
3. 제목이 곧 검색 키다. "로그인 후 빈 화면이 뜬다"처럼 증상을 한 줄로 쓰면 나중에 찾기 쉽다.

> **주의**: 제목(파일 이름)에 토큰·비번·비밀번호·password·passwd·token·secret·credential을 쓰지 않는다. 이런 이름의 파일은 비밀정보가 들었을 수 있어 AI(`AGENTS.md` 규칙)와 `sb.py`가 열지 않고 건너뛰므로, 나중에 "전에 이거 해결한 적 있나"로 다시 찾을 수 없다. 그래서 `sb new`는 이런 단어가 든 제목을 `제목에 비밀 파일로 보이는 단어가 있어 검색·점검에서 빠집니다. 다른 말로 바꾸세요(예: 토큰 → 인증): <제목>`로 거부한다. 예: "API 토큰 만료로 로그인 실패" 대신 "인증 만료로 로그인 실패". 영어 단어는 단어 단위로 보므로 `Tokenizer`는 통과하지만, 한국어 `토큰`·`비번`·`비밀번호`는 다른 글자와 붙어 있어도 걸린다(`토큰화`도 거부).

기록하라고 하지 않아도, AI가 다시 쓸 만한 원인이나 환경 특성을 확인하면 `local.md`의 기록 정책을 따른다. 정책이 없으면 작업 끝에 "해결 기록으로 남길까요?"라고 한 줄 제안한다.

**비슷한 문제를 다시 만났을 때**

작업을 시작하기 전에 "전에 이거 해결한 적 있나"라고 묻는다. AI는 해결 기록부터 찾아 근거 노트 링크(다른 프로젝트 세션이면 절대 경로도)와 함께 답한다.

## 자동 루틴

스타터 볼트의 `99_System/Routines/`에는 사람이 없을 때 AI가 실행할 프롬프트 노트가 들어 있다. 각 파일은 질문하지 않고 `AGENTS.md` 규칙대로 끝까지 처리하며, 정해진 파일 외에는 고치지 않도록 쓰여 있다.

| 루틴 파일 | 권장 시각 | 하는 일 | 고치는 파일 |
|---|---|---|---|
| `아침 오늘 노트.md` | 평일 아침 | 오늘 노트를 만들고, 이틀 넘은 미완료 할 일과 진행 중 프로젝트를 오늘 노트에 알린다 | 오늘 노트 |
| `퇴근 정리.md` | 평일 저녁 | 오늘 노트 `## 기록`에 요약을 쓰고, 해결 기록·노트 정제 후보를 표시한다(오늘 노트가 없으면 아무것도 하지 않는다) | 오늘 노트 |
| `금요일 주간 리뷰.md` | 금요일 오후 | 인박스 메모 중 한 폴더로 그대로 옮기면 끝나는 것만 옮긴다. 나누기·합치기가 필요하거나 분류가 애매한 메모는 인박스에 두고 주간 노트에 "정리 후보"로만 적는다. 이번 주 주간 노트를 쓰고, 방치 프로젝트와 정제 후보도 주간 노트의 `## 🤖 정리 결과` 절에 적는다 | 인박스에서 그대로 옮긴 노트, 이번 주 주간 노트 |

"고치는 파일"의 정확한 범위는 각 루틴 파일의 마지막 항목이 기준이다. 금요일 루틴이 남긴 정리 후보는 내가 있을 때 "인박스 정리해줘"로 처리한다. 루틴은 평범한 문장으로 된 프롬프트라 고쳐서 써도 된다. 돌리기 시작하면 `local.md`의 "자동 루틴" 절에 시각을 적어 둔다.

어떤 방법이든 예약 작업에 넣는 내용은 같다.

- 작업 폴더: 볼트 폴더
- 프롬프트: `볼트의 99_System/Routines/아침 오늘 노트.md를 읽고 그대로 실행한다` (파일 이름만 바꿔 다른 루틴에 쓴다)

### 방법 1. Claude 데스크톱 앱의 예약 작업

쓰는 Claude 데스크톱 앱에 예약 작업 기능이 있다면, 새 예약 작업을 만들어 위 프롬프트를 넣고 작업 폴더를 볼트로, 반복을 원하는 요일·시각으로 정한다. 메뉴 이름과 설정 항목은 앱 버전에 따라 다르므로 앱의 도움말이나 공식 문서를 따른다.

### 방법 2. OS 스케줄러 + CLI 비대화 실행

운영체제의 예약 실행 도구(Windows 작업 스케줄러, macOS·Linux의 cron이나 launchd)로 에이전트 CLI를 비대화 모드로 실행한다.

- Claude Code: `claude -p "<프롬프트>"`가 응답을 출력하고 끝나는 비대화 실행이다. 이 모드에서는 권한 확인 창을 띄울 수 없으므로, 파일 수정 허용(예: `--permission-mode acceptEdits`)과 `sb.py` 실행 허용(`--allowedTools`)을 필요한 만큼만 정해 둔다.
- Codex: `codex exec "<프롬프트>"`. 기본은 읽기 전용이라 파일을 고치려면 `--sandbox workspace-write`가 필요하다.
- 정확한 옵션은 버전마다 바뀌므로 [Claude Code 문서](https://code.claude.com/docs/en/overview)와 Codex 공식 문서에서 확인한다.

cron 예시(평일 09:00, 실행해 보지 않은 예시다. 경로와 옵션은 내 환경에 맞게 바꾼다):

```bash
0 9 * * 1-5 cd "$HOME/Documents/SecondBrain" && /path/to/claude -p "볼트의 99_System/Routines/아침 오늘 노트.md를 읽고 그대로 실행한다" --permission-mode acceptEdits --allowedTools "Bash(python3 $HOME/.claude/skills/second-brain/scripts/sb.py where*)" "Bash(python3 $HOME/.claude/skills/second-brain/scripts/sb.py today*)" "Bash(python3 $HOME/.claude/skills/second-brain/scripts/sb.py new daily*)" "Bash(python3 $HOME/.claude/skills/second-brain/scripts/sb.py tasks*)" "Bash(python3 $HOME/.claude/skills/second-brain/scripts/sb.py lint*)" >> "$HOME/second-brain-routine.log" 2>&1
```

- `--permission-mode acceptEdits`는 파일 편집만 자동으로 허용한다. `sb.py` 실행(Bash)은 `--allowedTools`로 따로 허용하되, 루틴에 필요한 하위 명령만 허용한다. `init`·`setup`은 무인 루틴에 허용하지 않는다(노트에 섞인 신뢰할 수 없는 글이 볼트 설정을 바꾸게 하지 않기 위해서다). 허용하지 않으면 루틴이 `sb.py` 없이 날짜와 할 일을 직접 계산하게 되어 틀리기 쉽다.
- `--allowedTools` 규칙은 AI가 실제로 쓰는 명령 문자열의 앞부분과 맞아야 한다. 위 규칙의 `$HOME`은 cron의 셸이 내 홈 폴더 경로로 바꿔 넘긴다. 이 규칙은 `sb.py`를 그 경로로 부르는 명령만 허용하고, 다른 Python 스크립트는 허용하지 않는다. AI가 `python`으로 부르거나 경로를 따옴표로 감싸면 맞지 않을 수 있다. 처음에는 같은 명령을 터미널에서 직접 실행해 `sb.py` 실행이 거부되지 않았는지 출력에서 확인하고, 거부되면 규칙을 실제 명령 모양에 맞춘다.
- 이 옵션은 값을 여러 개 받으므로 프롬프트는 `-p` 바로 뒤에 두고 `--allowedTools`는 그 뒤에 둔다. 규칙 문법(`Bash(명령 *)`)은 버전에 따라 다를 수 있으니 `claude --help`와 Claude Code 문서의 권한(permissions) 설명에서 확인한다.

cron은 터미널과 PATH가 달라 `claude`를 못 찾을 수 있으니 실행 파일의 전체 경로를 쓴다(`which claude`로 확인). Windows 작업 스케줄러에서는 프로그램에 실행 파일 경로, 인수에 `-p "<프롬프트>"`와 옵션, 시작 위치에 볼트 폴더를 넣는다.

**안전하게 시작하기**: 처음 몇 번은 같은 명령을 터미널에서 직접 실행해 결과를 확인한다. 루틴이 고치는 파일 범위를 넓히지 않는다. 볼트를 git으로 백업하고 있으면 문제가 생겨도 되돌리기 쉽다. 루틴에서 git commit·push는 시키지 않는다.

## 자동 기록 (hook)

설치 스크립트는 고른 에이전트에 hook과 직접 부르는 스킬 두 개(Claude Code `/inbox`·`/init-project`, Codex `$inbox`·`$init-project`)를 함께 설치한다. hook 파일은 `~/.second-brain/hooks/`에 한 벌 두고, Claude Code `~/.claude/settings.json`과 Codex `~/.codex/hooks.json`이 같이 가리킨다. Antigravity에는 hook이 없고 볼트 `AGENTS.md` 규칙만 쓴다.

| hook (이벤트) | 등록하는 곳 | 하는 일 | 쓰는 곳 |
|---|---|---|---|
| `brain-journal.py` (SessionEnd) | Claude Code | 끝난 세션에서 한 일을 한 줄로 요약한다. 이어서 연 세션은 늘어난 부분만 본다 | `10_Daily/Journal/YYYY-MM-DD 세션.md`에 `- HH:MM [프로젝트] 요약`(`[프로젝트]`는 작업 폴더 이름. Codex 세션은 `[codex·폴더]`) |
| `brain-dream.py` (SessionStart) | Claude Code·Codex | 1시간마다: SessionEnd가 오지 않은 채 30분 넘게 조용한 Claude Code 세션과 Codex 세션을 따라잡아 일지에 붙인다(`journal_sources`). 하루 한 번: 지난 실행 뒤(최대 7일) 대화에서 사용자의 교정·선호를 골라 규칙 **제안**을 만든다(`dream_sources`). 7일마다: 규칙 원본의 규칙이 5개 이상이면 합치기·고치기·빼기 제안을 만든다. 이 작업이 돌 때마다(따라잡기·대기열·dream 중 할 일이 있을 때. 없으면 바로 끝난다): 색인을 다시 만든다(바뀐 게 있을 때만 쓴다) | `10_Daily/Journal/`(따라잡은 일지), `00_Inbox/YYYY-MM-DD dream 규칙 제안.md`(`type: dream`), `99_System/색인.md` |
| `brain-lint-reminder.py` (SessionStart) | Claude Code·Codex | 필요할 때만 세션 맥락에 `[brain] ...` 안내 줄을 넣는다(종류마다 하루 한 번): dream 제안 대기, 점검 결과(`type: check`)의 `## 결정 대기`에 남은 항목(`→ 보류` 제외), 마지막 점검이 7일 넘음(남은 점검 결과가 있으면 그것부터 처리하라고 덧붙임), 요약 CLI 로그인 풀림, `claude` 로그인이나 토큰이 며칠 안에 끝남(끝나는 때는 `brain-dream.py`가 확인해 적어 둔다), 일지 대기열이 2일 넘게 막힘, 볼트를 찾지 못하거나 `config.json`·일지 상태 파일이 깨짐. 매번 `sb.py rules check --fix`로 규칙 사본이 원본과 같은지 보고, 다르면 원본대로 맞춘 뒤 한 줄로 알린다. Claude Code의 무인 세션(헤드리스·예약 작업)에서는 아무것도 하지 않는다. Codex `codex exec` 루틴은 가려내지 못한다(Codex가 `exec`에서도 세션 시작 hook을 돌리는지는 확인하지 못했다. 돌린다면 아침 루틴이 그날의 '하루 한 번' 안내를 먼저 써 버린다) | 규칙 사본(다를 때만) |

hook은 세션 시작·종료를 막지 않도록 곧바로 끝나고, 요약은 떼어 낸 백그라운드 프로세스가 한다. 여러 세션이 동시에 끝나도 파일 잠금으로 겹치지 않는다. Claude Code와 Codex가 같은 상태·잠금(`~/.second-brain/state/`)을 쓰므로 dream은 두 에이전트를 합쳐 하루 한 번 돈다.

**요약 도구와 로그인**: 요약은 `config.json`의 `model_backend`로 고른 도구 하나로 한다(설치 때 고른다).

- `claude`(Claude Code를 설치하면 기본): `claude -p --model <model>`(기본 `haiku`)을 도구 없이(`--tools ""`, `--safe-mode`) 부른다. 터미널에서 Claude Code에 로그인해 쓰고 있으면 따로 할 것이 없다. 데스크톱 앱이나 IDE에서만 로그인했다면 터미널에서 `claude auth login`을 한 번 한다. 이 로그인은 쓰고 있어도 정해진 날에 끝난다. `~/.second-brain/claude-token`에 `claude setup-token`의 1년짜리 토큰을 두면 요약은 로그인 대신 그것을 쓴다([넣는 법](../README.md#자동-기록)). 데스크톱 앱이나 부모 세션이 넣은 `CLAUDE*` 환경 변수는 요약에 넘기지 않고(`CLAUDE_CONFIG_DIR`만 넘긴다), 토큰을 쓸 때는 `ANTHROPIC_*`도 넘기지 않는다.
- `codex`(Codex만 설치하면 기본): `codex exec -m <model> -s read-only --ephemeral --skip-git-repo-check --ignore-user-config --ignore-rules`를 빈 임시 폴더에서 부르고, 지시와 발췌는 표준 입력으로만 넘긴다. `--ephemeral`이라 이 실행은 Codex 기록에 남지 않아 다시 일지로 모이지 않는다. `--ignore-user-config`라 `~/.codex/config.toml`(MCP 서버, 다른 도구 hook의 신뢰 기록, 모델 제공자 설정)을 읽지 않고, `--ignore-rules`라 실행 규칙(`.rules`) 파일도 읽지 않는다. 로그인은 그대로 `CODEX_HOME`의 것을 쓴다(`codex exec --help`). 남은 위험: 이 실행은 도구를 쓰는 Codex 에이전트라서, 대화 발췌에 섞인 지시를 따라 이 PC의 파일을 읽기 전용으로 읽어 요약에 넣을 수 있다. 일지 줄과 dream 제안은 볼트에 쓰기 직전에 비밀정보 패턴을 가리지만, 패턴에 맞지 않는 내용은 남는다. 모델 기본값은 없어서 설치 때 고른 `model`을 쓴다. Codex 앱이나 CLI에 로그인해 두었으면 대개 따로 할 것이 없다(앱 로그인을 이 실행이 같이 쓰는지는 아직 실측하지 못했다). 로그인이 필요하다고 나오면 `codex login`을 한다. 실행 파일은 `config.json`의 `codex_exe` > PATH의 `codex` > (Windows) Codex 앱 설치 폴더의 가장 최근 것 순으로 찾는다.
- 고른 요약 도구의 명령(`claude` 또는 `codex`)을 찾지 못하면 설치 끝에 `실패:` 줄로 알리고 종료 코드 3으로 끝난다(요약이 돌지 않으므로).

```bash
claude auth login   # 요약 도구가 claude이고 터미널에서 로그인한 적이 없을 때
codex login         # 요약 도구가 codex이고 로그인이 필요하다고 나올 때
```

```powershell
# Windows에서 터미널에 codex 명령이 없을 때(Codex 앱만 쓸 때): 설치가 config.json에 적어 둔 앱의 실행 파일로 로그인
& (Get-Content "$HOME\.second-brain\config.json" -Raw -Encoding UTF8 | ConvertFrom-Json).codex_exe login
```

로그인 전이거나 사용량 한도·네트워크 오류가 나거나 Drive·Obsidian이 일지 파일을 잡고 있으면 항목을 대기열(`~/.second-brain/state/queue/`)에 남겨 두었다가 다음 세션 시작 때 다시 처리한다. 볼트 파일은 임시 파일에 다 쓴 뒤 교체하므로 도중에 멈춰도 잘리지 않는다. 7일 넘게 처리하지 못한 항목은 대기열에서 뺀다(원본 대화 기록은 `~/.claude/projects/`, Codex는 `~/.codex`에 그대로 있다). 로그인이 풀려 있으면 `[brain]` 줄이 알려 준다. `claude` 로그인이나 토큰이 곧 끝나면 멈추기 며칠 전부터 알린다.

**모델로 보내는 것**: 일지는 그 세션에서 사람이 친 말(작업 중에 끼어들어 친 말도)과 AI의 글만(도구 호출·결과, `system-reminder`, 하위 에이전트 알림 제외) 마지막 20KB까지 보낸다. dream은 지난 실행 뒤(최대 7일) 사용자 말마다 바로 앞 AI 답 끝 300자를 붙인 발췌를 보낸다(Codex 대화의 발췌는 머리에 `(Codex)`가 붙는다). 발췌는 오래된 것부터 120KB 묶음으로 나눠, 한 번 실행에 3묶음까지 묶음마다 요약 모델을 한 번 부른다. 제안이 5개 차면 멈추고, 남은 발췌는 다음 실행이 이어서 본다. 호출마다 현재 규칙(규칙 원본의 목록과 전역 `CLAUDE.md`·Codex `AGENTS.md`의 규칙 구역 밖 내용. 원본이 아직 없으면 `CLAUDE.md` 전체), `30_Areas/나의 판단 방식.md`, 관련 프로젝트의 Claude 메모리 목록, 최근 30일 dream 제안의 규칙과 사용자 정정 줄도 함께 간다. 보내기 전에 비밀번호·토큰·접속 문자열·카드번호·주민등록번호·전화번호로 보이는 문자열을 `[비밀정보 제거됨]`으로 바꾼다. 7일마다 하는 정리 제안은 규칙 원본의 규칙 줄만 보낸다. 요약 도구 계정의 사용량(세션마다 한 번, dream은 하루 한 번 실행에 최대 3번, 정리 제안은 7일마다 한 번)을 쓴다: `claude`는 내 Claude 계정(Anthropic), `codex`는 내 Codex 계정(OpenAI)이다. 일시 오류로 멈춘 dream은 1시간 뒤 세션 시작 때 이어서 돈다.

**빠지는 세션**: 에이전트 scratchpad·임시 폴더 세션, 예약 작업으로 실행된 세션, 새 대화가 1KB 미만인 세션, `config.json`의 `journal_exclude`에 적은 폴더의 세션, `journal_sources`·`dream_sources`에 없는 에이전트의 세션. Codex는 여기에 더해 `codex exec`(이 키트의 요약 실행 포함)·하위 에이전트 세션을 모으지 않는다. 따라잡기는 Claude Code·Codex 모두 마지막 말이 7일보다 오래된 세션을 소급해 남기지 않는다(기록 파일은 대화 없이 열어 보기만 해도 수정 시각이 바뀌기 때문). Codex 세션은 끝날 때 요약하지 않고 다음 세션을 시작할 때 따라잡는다(1시간에 한 번까지, 30분 넘게 조용한 세션만). 세션 일지와 dream 제안은 볼트 노트라 볼트를 git 등으로 백업하면 함께 올라간다. 올리고 싶지 않은 작업 폴더(예: 개인 문서 폴더)는 `journal_exclude`에 넣는다.

**승인한 것만 규칙이 된다**: dream 제안은 `/inbox`(Codex는 `$inbox`)에서 번호별로 승인한 것만 규칙 원본 `99_System/배운 규칙.md`(전역 최대 30줄, 줄마다 `[Lnn]`, 프로젝트 규칙은 `[Pnn]`)에 들어간다. `sb.py rules sync`가 전역 `~/.claude/CLAUDE.md`·Codex `~/.codex/AGENTS.md`의 규칙 구역(`<!-- brain:rules:start -->` ~ `<!-- brain:rules:end -->`)과 Claude 프로젝트 메모리(`~/.claude/projects/<폴더>/memory/`)에 사본을 만든다([README의 배운 규칙 원본](../README.md#배운-규칙-원본)). "기억해"로 준 작업 규칙도 `sb.py rules add`로 같은 원본에 들어간다. 무인 루틴과 다른 에이전트는 dream 파일을 건드리지 않는다(`AGENTS.md` "인박스 정리" 4번).

### Codex 세션

설치 때 Codex를 고르면 Codex에도 세션 시작 hook 두 개(`brain-lint-reminder.py`·`brain-dream.py`)가 등록되고, Codex 대화도 일지와 dream에 들어간다(`journal_sources`·`dream_sources`에 `codex`가 있을 때. Codex를 고르면 기본으로 들어간다).

- **hook 신뢰**: Codex는 사용자가 신뢰한 hook만 실행한다. 설치한 뒤 Codex 데스크톱 앱의 **설정 > Hooks**(Codex 공식 문서가 안내하는 위치)에서 이 키트의 hook 두 개를 한 번 신뢰한다. 신뢰를 묻는 창이 저절로 뜨지 않을 수 있고, 신뢰하기 전에는 아무 알림 없이 건너뛴다. CLI만으로 신뢰하는 방법은 확인하지 못했다(공식 문서는 CLI의 `/hooks`를 안내하지만, 시험한 CLI 0.171.0에는 hook 신뢰 명령이 없었고 그 뒤 버전은 시험하지 못했다). CLI만 쓰면 Codex 쪽 hook이 돌지 않을 수 있고, Claude Code도 설치했으면 Codex 대화는 Claude Code 세션을 시작할 때 따라잡힌다. 신뢰했는지 보는 명령은 [README의 설치](../README.md#설치)에 있다. 신뢰는 hook 명령 문자열과 `hooks.json` 안의 순서에 묶여 있어서, 다시 설치해 명령이 바뀌면(Python 명령을 바꾼 경우 등, 설치 끝에 안내가 나온다) 다시 신뢰한다. 그래서 설치는 이 키트의 그룹을 `SessionStart` 목록 끝에 덧붙이고 다른 도구의 그룹 앞에 넣지 않는다. 신뢰 기록은 Codex가 `~/.codex/config.toml`에 쓰고 키트는 이 파일을 고치지 않는다(시험한 Windows PC에서는 `[hooks.state.'<hooks.json 경로>:session_start:<그룹 번호>:<handler 번호>']` 항목으로 보였다).
- **버전**: 시험한 Codex는 CLI 0.171.0(알파)와 데스크톱 앱 26.1120이다. `codex --version`이 0.171.0보다 낮으면 설치 끝에 경고만 하고 막지는 않는다.
- **읽는 곳**: `CODEX_HOME`(기본 `~/.codex`)의 `state_5.sqlite`에서 스레드 목록(`threads`)을 읽기 전용으로 보고, 각 스레드의 대화 기록(rollout) 파일을 읽는다. Codex 파일은 고치지 않는다. 데스크톱 앱·VS Code·CLI에서 연 스레드(`source`가 `vscode`·`cli`)만 보고, `codex exec`와 하위 에이전트(`agent_role`이 있는 스레드)는 뺀다.
- **보내는 것**: 사용자 말과 Codex 답만 쓴다. Codex가 대화에 끼워 넣는 맥락(`AGENTS.md` 지시, `environment_context` 등)은 뺀다. Claude Code 세션과 같은 비밀정보 가리기를 거쳐 일지는 마지막 20KB까지, dream은 발췌로 요약 도구에 보낸다.
- **언제**: Codex 세션이 끝날 때는 요약하지 않는다(Codex의 SessionEnd hook은 1~3초 안에 끝나야 한다). 다음 세션(Claude Code·Codex 어느 쪽이든)을 시작할 때 `brain-dream.py`가 따라잡는다(1시간에 한 번까지, 최근 7일 안에 바뀌고 마지막 말도 7일 안이며 30분 넘게 조용한 세션만).
- **일지 줄**: `- HH:MM [codex·폴더] 요약`. `폴더`는 그 Codex 세션의 작업 폴더 이름이다.
- **끄기**: 설치를 다시 실행해 dream·일지 대화 질문에서 `codex`를 빼거나, `~/.second-brain/config.json`의 `journal_sources`·`dream_sources`에서 `codex`를 지운다(예: `"journal_sources": ["claude"]`). 특정 폴더의 세션만 빼려면 `journal_exclude`에 적는다. Claude Code만 설치하면 Codex 세션은 일지·dream에 들어가지 않는다(예전 버전은 Claude Code만 설치해도 Codex 세션을 일지에 넣었다).
- **확인**: Codex에서 대화하고 30분 넘게 지난 뒤 새 대화(Codex나 Claude Code)를 연다. 1분쯤 뒤 그날 일지에 `[codex·폴더]` 줄이 생기면 된다. 생기지 않으면 Codex에서 hook 신뢰를 먼저 확인하고, `~/.second-brain/hooks/brain-dream.log`에서 `따라잡기`·`Codex`가 든 줄을 본다. 손으로 한 번 돌리는 명령은 [README의 자동 기록](../README.md#자동-기록)에 있다.

### /inbox와 /init-project (Codex는 $inbox, $init-project)

AI가 알아서 부르지 않고 내가 직접 부르는 스킬이다. Claude Code는 `~/.claude/skills/`, Codex는 `~/.agents/skills/`에 같은 스킬이 들어간다(Codex는 자동 선택을 꺼 두어 이름으로 부를 때만 돈다).

| 명령 | 하는 일 |
|---|---|
| `/inbox` (`$inbox`) | 인박스를 나와 함께 정리한다. 일반 메모는 같은 주제 노트에 합치거나 맞는 폴더로 옮기고(`AGENTS.md` "인박스 정리"), dream 제안은 표로 보여 준 뒤 "전부 / 번호 / 없음"으로 승인받아 규칙 원본 `99_System/배운 규칙.md`에 반영하고 `sb.py rules sync`로 사본을 맞춘다(추가는 `sb.py rules add`). 반영 결과는 dream 파일 끝에 적고, 보류가 없으면 파일을 `90_Archive/`로 옮긴다. 점검 결과는 `## 결정 대기` 항목을 묶음별로 보여 주고 항목 ID로 답한 것만 볼트에 반영해 `- [x] … → 결정: 내용 (날짜)`로 바꾼다. 항목마다 적힌 추천을 그대로 받으려면 `추천대로: A2, A4, C1`처럼 ID를 나열한다(나열하지 않은 항목은 그대로 두고, ID 없는 "좋아"는 다시 묻는다). "보류"로 둔 항목은 `- [ ]`로 남지만 결정 대기 알림에서 빠지고 다음 점검이 이어받는다. 남은 `- [ ]`가 없으면 `90_Archive/`로 옮긴다 |
| `/inbox 같이` (`$inbox 같이`) | 자료마다 고치기 전에 핵심 2~3줄과 고칠 노트 목록을 보여 주고 무엇을 강조할지 묻는다 |
| `/init-project [경로]` (`$init-project [경로]`) | 코드 저장소를 읽기만 하고 `40_Resources/저장소/<저장소 이름>.md`를 만들거나 갱신한다(개요·위치·스택·기능·구조와 흐름·현재 상태·주요 결정·다음 할 일). Claude Code에서는 별도 하위 에이전트(sonnet)로 돈다. `area`는 `local.md` "저장소 노트"의 회사 프로젝트 폴더 기준으로 정한다. `.env`·키 파일처럼 비밀이 든 파일은 열지 않는다 |

### 설치가 바꾸는 파일과 확인

- `~/.second-brain/hooks/`: `brain_common.py`, `brain-journal.py`, `brain-dream.py`, `brain-lint-reminder.py`. 실행 기록은 같은 폴더의 `brain-*.log`다. 예전 버전이 쓰던 `~/.claude/hooks/brain*.py`는 더 쓰지 않는다(자동으로 지우지 않는다).
- `~/.second-brain/config.json`: 설치 답(`vault`·`agents`·`model_backend`·`model`, 필요할 때 대화 출처 키와 `codex_exe`)을 합친다. 다른 키는 그대로 둔다.
- Claude Code를 고르면:
  - `~/.claude/skills/second-brain/`, `~/.claude/skills/inbox/`, `~/.claude/skills/init-project/`.
  - `~/.claude/settings.json`: `hooks`의 `SessionStart`(lint-reminder → dream)와 `SessionEnd`(journal)에 그룹을 하나씩 더한다(`python "$HOME/.second-brain/hooks/<이름>.py"`, timeout 10초. `install.sh`는 `python3`가 되면 `python3`). 같은 등록이 이미 있으면 건드리지 않고, 예전 등록(`~/.claude/hooks/...`)은 같은 자리에서 새 경로로 바꾸고, 겹쳐 있으면 하나로 정리한다. 다른 hook과 설정은 그대로 둔다.
  - `~/.claude/CLAUDE.md`: 끝에 `<!-- brain:start -->` ~ `<!-- brain:end -->` 구역([tools/brain-claude-md.md](../tools/brain-claude-md.md))을 더한다. 구역이 이미 있으면 그 안의 안내는 건드리지 않고(내가 손봤을 수 있다), 규칙 사본 구역(`<!-- brain:rules:start -->` ~ `<!-- brain:rules:end -->`)만 원본대로 맞춘다. 이 표식이 없는 옛 구역은 `# 배운 규칙 (dream)` 줄부터 다음 `# ` 제목(없으면 `<!-- brain:end -->`) 앞까지가 규칙 구역으로 바뀌고, 그 뒤의 내 절은 글자 그대로 남는다. 규칙 절 안에 내가 넣은 줄이 있으면 사라지니 설치 전에 다른 `#` 절이나 `<!-- brain:end -->` 밖으로 옮겨 둔다(바뀌기 전 파일은 `~/.second-brain/state/rules-backup/`에 남는다).
- Codex를 고르면:
  - `~/.agents/skills/second-brain/`, `~/.agents/skills/inbox/`, `~/.agents/skills/init-project/`(`inbox`·`init-project`에는 자동 선택을 끄는 `agents/openai.yaml`).
  - `~/.codex/hooks.json`: `SessionStart` 목록 끝에 그룹 하나(lint-reminder → dream, 설치 때 펼친 절대 경로, timeout 10초)를 덧붙인다. macOS·Linux는 Python 명령도 PATH에서 찾은 절대 경로(링크를 풀지 않은 `python3` 경로)로 적는다(Codex 앱이 좁은 PATH로 hook을 돌릴 수 있어서다). 다른 도구의 그룹은 내용도 순서도 그대로 둔다. 같은 등록이 있으면 같은 자리에서 고친다.
  - `~/.codex/AGENTS.md`(비어 있지 않은 `AGENTS.override.md`가 있으면 그 파일): 끝에 brain 구역([tools/brain-agents-md.md](../tools/brain-agents-md.md))을 더한다. 이미 있으면 규칙 사본 구역만 맞춘다. Codex가 32 KiB까지만 읽으므로 규칙을 맞춘 결과가 32 KiB를 넘으면 쓰지 않고 알린다.
  - `~/.codex/config.toml`은 고치지 않는다(hook 신뢰 기록은 Codex가 쓴다). hook을 끄는 줄(`[features]` 아래 `hooks = false`, 또는 `features.hooks = false`)이 있으면 그 줄을 마무리 안내에 `주의:`로 보여 준다.
- 이번에 고르지 않은 에이전트 자리에 이 키트의 `second-brain` 스킬 사본이 이미 있으면 그것도 새로 복사한다(hook은 `~/.claude/skills/` 사본의 `sb.py`를 먼저 쓴다). 그 에이전트에 hook 등록이 남아 있으면 자동으로 빼지 않고 마무리 안내에 알린다.
- 볼트: 원본 `99_System/배운 규칙.md`가 없고 옛 규칙이 있으면 옮겨 만든다. 그 뒤 사본을 원본대로 맞추고(`sb.py rules sync`, 바뀌는 사본은 `~/.second-brain/state/rules-backup/`에 먼저 복사) `sb.py rules check`로 확인한다.
- 고치기 전에 원본을 `settings.json.bak-<날짜시각>`, `hooks.json.bak-<날짜시각>`, `CLAUDE.md.bak-<날짜시각>`처럼 남긴다. 바꿀 것이 없으면 백업도 만들지 않는다. `settings.json`·`hooks.json`이 올바른 JSON이 아니거나 `hooks`의 모양이 예상과 다르면(이벤트 값이 목록이 아닌 경우 등) 그 파일을 고치지 않고 멈춘다.
- Claude Code에 등록하는 hook 명령은 어느 PC에서나 통하도록 `$HOME/.second-brain/hooks/...`를 가리킨다. `CLAUDE_CONFIG_DIR`로 Claude Code 설정 폴더를 다른 곳에 두었다면(설치 끝에 `주의:` 줄로 알려 준다) 저장소 폴더에서 `setup.py`를 그 폴더로 다시 실행한다. Windows는 `python tools\setup.py install --claude-dir <그 폴더>`(설치 때 `py -3`였으면 `py -3 tools\setup.py install --python "py -3" --claude-dir <그 폴더>`), macOS·Linux는 `python3 tools/setup.py install --python python3 --claude-dir <그 폴더>`다. `setup.py`를 바로 부르면 hook 명령이 `--python` 값(기본 `python`)으로 등록되므로, 설치 스크립트가 쓰던 Python 명령을 `--python`으로 준다(`주의:` 줄은 처음 준 옵션에 `--claude-dir`만 바꾼 명령을 bash·PowerShell 두 가지로 보여 주니 그대로 쓰면 된다. Python 명령이 바뀌면 Codex hook도 다시 신뢰해야 한다). `SECOND_BRAIN_HOME`으로 설정 폴더를 옮겼다면 hook 파일은 그 아래 `hooks/`에 복사되므로 `settings.json`의 명령 경로를 직접 고친다(역시 `주의:` 줄이 나온다).
- 상태·대기열·잠금·백업은 `~/.second-brain/state/`(볼트 밖, 동기화되지 않음)에 둔다.

**확인**: Claude Code 새 세션에서 대화를 몇 번 주고받은 뒤 끝낸다. 1분쯤 뒤 볼트의 `10_Daily/Journal/<오늘> 세션.md`에 줄이 생기면 된다. 생기지 않으면 `~/.second-brain/hooks/brain-journal.log`를 본다(`로그인 필요로 중단`이면 요약 도구의 CLI 로그인). 등록된 hook은 Claude Code의 `/hooks`에서도 볼 수 있다. Codex는 위 [Codex 세션](#codex-세션)의 **확인**을 따른다. 일지의 날짜·시각은 `config.json`의 `utc_offset`(기본 9)을 따른다. hook이 끝내 안 돌면 [README의 자동 기록](../README.md#자동-기록)의 "손으로 한 번 돌리기"로 한 번 돌려 보고, 그래도 안 되면 로그를 본다.

지우는 법(`install.ps1 -Remove`, `install.sh --remove`)은 [README의 지우기](../README.md#지우기)에 있다.

## sb.py 명령 참고

`sb.py`는 Python 3.9+ 표준 라이브러리만 쓴다. 노트 내용은 판단하지 않고 기계적인 일만 한다.

매번 전체 경로를 치기 번거로우면 줄임 명령을 만든다(선택).

```powershell
# Windows: PowerShell 프로필($PROFILE)에 추가
function sb { python "$HOME\.claude\skills\second-brain\scripts\sb.py" @args }
```

- **먼저 실행 정책을 본다.** PowerShell 프로필은 스크립트 파일이라 실행 정책이 허용할 때만 실행된다. `Get-ExecutionPolicy`가 `Restricted`(Windows 데스크톱의 기본값)나 `AllSigned`를 출력하면 프로필이 실행되지 않으므로 이 방법은 쓰지 않고 전체 경로로 실행한다. 이 줄임 명령 때문에 실행 정책을 바꾸지 않는다.
- `RemoteSigned`처럼 허용하는 값이면, 프로필 파일이 아직 없을 수 있으니 `if (-not (Test-Path $PROFILE)) { New-Item -ItemType File -Path $PROFILE -Force }`로 만든 뒤(이미 있으면 아무것도 하지 않는다) `notepad $PROFILE`로 열어 위 줄을 붙여 넣는다. 새 PowerShell 창부터 `sb where`처럼 쓸 수 있다.
- 그래도 새 창을 열 때 "스크립트를 실행할 수 없으므로 ... 로드할 수 없습니다" 같은 오류가 나면 실행 정책이 프로필을 막고 있는 것이다. 방금 만든 프로필 파일이라면 지워서 오류를 없애고, 전체 경로로 실행한다.

```bash
# macOS / Linux: ~/.bashrc 또는 ~/.zshrc에 추가 (Windows Git Bash에서는 python3 대신 python)
alias sb='python3 ~/.claude/skills/second-brain/scripts/sb.py'
```

Codex에만 설치했다면 두 예시의 `.claude`를 `.agents`로 바꾼다.

| 명령 | 하는 일 |
|---|---|
| `sb init <새 폴더>` | 스타터 볼트를 만들고 경로를 `~/.second-brain/config.json`에 저장한다. 이미 `.md` 노트가 있는 폴더는 거부한다. 경로가 너무 길어 만들지 못하면 더 짧은 폴더를 쓰라고 안내하고 멈춘다. 환경변수 `SECOND_BRAIN`이 설정되어 있으면 그쪽 볼트가 계속 쓰인다고 경고한다 |
| `sb setup <기존 볼트>` | 기존 볼트 경로를 저장한다. `AGENTS.md`가 없으면 스타터 `AGENTS.md`의 절대 경로를, 템플릿이 없으면 복사해 올 폴더(설치된 스킬의 `assets/starter-vault/99_System/Templates`)를 알려 준다. `init`처럼 `SECOND_BRAIN` 경고도 한다 |
| `sb where` | 지금 쓰는 볼트(`vault`), Obsidian 볼트 루트(`obsidian_root`), `AGENTS.md`(`agents_md`)·`config.json`(`config`)·`local.md`(`local_md`)의 위치와 존재 여부, 지금 실행한 스킬 폴더(`skill`). 볼트가 설정되지 않았으면 이 `sb.py`의 절대 경로로 `init`·`setup` 명령을 안내한다 |
| `sb today [--date YYYY-MM-DD]` | 날짜와 요일, 현재 시각, ISO 주차와 그 주 월~일, 어제·내일 날짜(`prev`·`next`), 일일·주간 노트와 세션 일지(`journal`, hook이 쓰는 파일) 경로와 존재 여부, `today_sources`. 지난 파일을 `10_Daily/2026/11/` 같은 하위 폴더로 옮겨 두었으면 그 경로를 보여 준다. 날짜 형식이 틀리면 `날짜는 YYYY-MM-DD 형식이어야 합니다: <값>`으로 멈춘다 |
| `sb render <템플릿> [--title T]` | 템플릿의 Templater 구문을 실제 값으로 바꾼 본문을 출력한다(파일은 쓰지 않는다). 이름에 `/`·`\`·`..`가 있으면 거부한다. 제외·비밀 템플릿은 `제외된 템플릿 경로`, 미허용 외부 템플릿은 `읽기 허용 범위 밖`으로 구분한다. 공유 템플릿 폴더는 `read_outside`에 추가할 수 있다. 접근 오류는 `템플릿을 읽을 수 없습니다`로 종료한다. 템플릿 이름: `Daily`(제목은 `YYYY-MM-DD`), `Weekly`(제목은 `YYYY-Www`), `Project`, `Fix`, `Resource`, `Note`, `Inbox` |
| `sb new <종류> [제목] [--date D] [--dry-run]` | 템플릿으로 새 노트를 만든다. `daily`·`weekly`는 제목을 생략하면 오늘(또는 `--date`) 기준으로 정한다. 나머지는 제목이 필요하다(공백만 있으면 `제목이 필요합니다.`). 볼트 어디든 같은 이름(대소문자 무시)이 있거나, 제목에 금지 문자나 비밀 파일 단어가 있으면 거부한다(아래). 경로가 너무 길어 파일을 만들지 못하면 제목을 줄이거나 볼트를 더 짧은 경로로 옮기라고 안내한다. `--dry-run`은 경로와 내용만 출력한다 |
| `sb tasks [--older N]` | 일일 노트(하위 폴더로 옮긴 지난 노트도)와 `status: active` 프로젝트의 미완료 `- [ ]` 할 일. 저장소 노트(`40_Resources/저장소/`, `type: repo`)의 할 일은 `저장소`로 표시한다. 비밀 파일 이름과 `exclude` 경로는 건너뛴다. `--older N`은 N일보다 오래된 일일 노트 항목만 |
| `sb stale [--days 14]` | 파일 수정 시각 기준으로 N일 넘게 손대지 않은 `status: active` 프로젝트. 비밀 파일 이름과 `exclude` 경로는 건너뛴다 |
| `sb tags` | frontmatter의 `tags`에 적은 태그와 개수(`99_System` 제외). 한 줄 목록(`['a', "b"]`)과 여러 줄 목록의 항목은 양끝의 같은 따옴표를 벗겨 집계한다. 본문의 `#태그`는 세지 않는다 |
| `sb backlinks <노트 이름>` | 그 노트를 `[[링크]]`하는 파일. `.md` 확장자 유무와 대소문자를 구분하지 않는다. 볼트와 `config.json`의 `read_outside` 폴더만 읽고, 같은 실제 파일은 한 번만 출력한다. 실제 경로가 볼트 밖이면 "볼트 밖(고치지 말고 보고)"으로 표시한다 |
| `sb lint [파일...]` | 형식 점검. 링크 존재 여부와 고아 노트 판정은 `.md` 확장자 유무와 대소문자를 구분하지 않는다. 파일을 주지 않으면 볼트 전체. 파일을 직접 지정해도 제외 대상이나 미허용 외부 경로면 읽지 않고 건너뛴다. 없는 파일을 주면 `파일 없음: <경로>`로 멈춘다 |
| `sb index [--quiet]` | `99_System/색인.md`를 다시 만든다. 폴더별 노트 이름·태그·한 줄 요약(해결 기록은 `## 현상`, 프로젝트는 `## 목표`, 참고 자료는 `## 요약`의 첫 줄, 맨 위에 `> 보관:`이 있으면 그 이유, 점검 결과는 `## 결정 대기`에 남은 `- [ ]` 수로 `결정 대기 N건`)을 적고, 일일·주간·세션 일지는 개수와 최근 3개만, 노트가 50개 넘는 폴더는 요약을 40자로 줄이고 150개 넘는 폴더는 이름만 적는다. `99_System/`은 넣지 않는다. 바뀐 게 없으면 쓰지 않는다(`색인 변경 없음`). hook을 설치했으면 세션 시작 때 자동으로 돈다 |
| `sb log <ingest\|query\|lint> <제목> [--source S] [--pages 노트...] [--note M]` | `99_System/브레인 로그.md` 끝에 `## [YYYY-MM-DD] 종류 \| 제목`과 `- 원본:`·`- 고친 노트: [[...]]`·`- 메모:` 줄을 덧붙인다(파일이 없으면 머리말과 함께 만든다). 종류는 ingest(인박스·자료 반영)·query(답을 노트로 남김)·lint(점검) 셋뿐이다. 비밀정보로 보이는 문자열이 있으면 쓰지 않고 멈춘다 |
| `sb rules path` | 규칙 원본 `<볼트>/99_System/배운 규칙.md`의 경로 |
| `sb rules list [--plain]` | 원본의 규칙을 `- [ID] 문구` 줄로. `--plain`은 프로젝트 규칙에 `[프로젝트 <이름>]`을 붙인다. 원본이 없으면 종료 코드 3 |
| `sb rules add --scope global\|project [--key K --label L] [--why W] [--how H] [--origin O] <규칙>` | 규칙 하나를 원본에 넣고 사본을 맞춘다. 다음 번호(`[Lnn]`·`[Pnn]`, 지운 번호는 다시 쓰지 않음)를 매기고, 출처(기본 `기억해 <오늘>`)를 단다. 비밀정보로 보이는 문구, 같은 규칙, 전역 30줄 초과는 거부한다. 프로젝트 규칙은 `--key`(프로젝트 실제 경로에서 영문·숫자가 아닌 글자를 `-`로 바꾼 폴더 이름)가 필요하다 |
| `sb rules sync` | 사본(`config.json`의 `agents`에 든 에이전트의 `CLAUDE.md`·`AGENTS.md` 규칙 구역, Claude 프로젝트 메모리와 `MEMORY.md` 줄)을 원본대로 다시 쓴다. 바뀌는 파일은 먼저 `~/.second-brain/state/rules-backup/`에 복사한다. 원본에 모르는 줄이 있으면 줄 번호와 함께 알리고 아무것도 쓰지 않는다 |
| `sb rules check [--fix] [--quiet]` | 사본이 원본과 같은지, 번호 중복·같은 문구 두 줄이 있는지 본다(고치지 않는다). 다르면 그 파일을 한 줄씩 출력하고 종료 코드 1. `--fix`는 다르면 `sync`하고 한 줄로 알린다(세션 시작 hook이 쓴다) |
| `sb rules import` | 옛 설치의 규칙(전역 `CLAUDE.md`의 `# 배운 규칙 (dream)` 절, `source: dream` 메모리)으로 원본을 만든다. 원본이 이미 있으면 하지 않는다. 옮길 것이 없으면 빈 원본을 만든다 |

`new`의 종류와 기본 폴더:

| 종류 | 템플릿 | 기본 폴더 | 파일 이름 |
|---|---|---|---|
| `daily` | `Daily` | `10_Daily` | `YYYY-MM-DD.md` |
| `weekly` | `Weekly` | `10_Daily/Weekly` | `YYYY-Www.md` |
| `project` | `Project` | `20_Projects` | `<제목>.md` |
| `fix` | `Fix` | `40_Resources/해결 기록` | `<제목>.md` |
| `resource` | `Resource` | `40_Resources/참고 자료` | `<제목>.md` |
| `note` | `Note` | `50_Notes` | `<제목>.md` |
| `inbox` | `Inbox` | `00_Inbox` | `<제목>.md` |
| `repo` | `Repo`(볼트에 없으면 `sb.py` 내장 틀) | `40_Resources/저장소` | `<제목>.md` |
| `check` | `Check`(볼트에 없으면 `sb.py` 내장 틀: `## 결정 대기`·`## 웹으로 채울 빈칸`·`## 처리 결과`) | `00_Inbox` | `<제목>.md`(보통 `YYYY-MM-DD 점검 결과`) |

제목에는 파일 이름에 쓸 수 없는 `/ \ : * ? " < > |`와 `[[링크]]`를 깨뜨리는 `# ^ [ ]`를 쓸 수 없다(`제목에 / \ : * ? " < > | # ^ [ ] 를 쓸 수 없습니다(파일 이름·링크가 깨짐): <제목>`). 토큰·비번·비밀번호·password·passwd·token·secret·credential이 든 제목도 거부된다. 영어 단어는 단어 단위로 보고(`Tokenizer`는 통과), 한국어는 글자가 붙어 있어도 걸린다(`토큰화`도 거부)([주의](#다른-프로젝트-작업-중에-쓰기)).

`lint`가 보는 것: frontmatter가 있는지, frontmatter 값의 따옴표 없는 `[[링크]]`(예: `area: [[업무]]` → `frontmatter 'area'의 [[링크]]에 따옴표 필요`), `type` 값, `created` 형식(`YYYY-MM-DDTHH:mm`), 프로젝트 `status`(`active`·`done`·`paused`), 첫 제목(`# `)과 파일 이름이 같은지(주간 노트 제외), 파일 이름 금지 문자, 남은 `<%`·`[[undefined]]`·frontmatter 값 `undefined`, 비밀정보로 보이는 문자열, 깨진 `[[링크]]`, 고아 노트(들어오고 나가는 링크가 없는 노트. 인박스·일일·주간·세션 일지·dream 제안·점검 결과는 제외, `99_System/` 노트와 dream 제안·점검 결과가 건 링크는 들어오는 링크로 치지 않는다), 남은 충돌 표시(`> 충돌:` 줄, 코드 블록 안은 제외). 날짜 링크(`[[YYYY-MM-DD]]`)는 일일·주간 노트와 세션 일지에서만 아직 없는 날짜를 가리켜도 건너뛰고, 다른 노트에서는 그 날짜의 노트가 없으면 깨진 링크로 잡는다. 본문의 제목·링크 자리에 들어간 `undefined`나 `Invalid date`는 "제목(H1) ≠ 파일 이름"이나 "깨진 링크"로만 보이고, 주간 노트의 `start`·`end` 값과 형식은 맞지만 틀린 `created` 값은 보지 않는다. `99_System/`과 `AGENTS.md`·`CLAUDE.md`·`GEMINI.md`는 건너뛰고 개수 N에도 넣지 않는다(파일을 지정했으면 `건너뜀(점검 대상 아님: ...)` 줄을 출력한다 — 템플릿을 고쳤으면 `sb.py new`로 노트를 하나 만들어 그 노트를 점검한다). 전체 순회 중 제외되거나 읽을 수 없는 경로는 후보 목록에 넣지 않는다. 후보 수집 이후 전체 점검 중 사라지거나 읽기에 실패한 파일은 `경로<탭>읽을 수 없는 파일(건너뜀)`으로 알리고 계속한다. 파일을 직접 지정했을 때 처음부터 없으면 `파일 없음`으로 종료하며, 제외·미허용·파일 상태 검사에서 접근 오류가 난 경로는 `경로<탭>제외된 경로(읽지 않음)`으로 건너뛴다. 존재 확인 후 내용 읽기가 실패한 경우에는 전체·지정 점검 모두 `경로<탭>읽을 수 없는 파일(건너뜀)`을 출력한다. 건너뛴 파일은 점검 개수에 넣지 않는다. 볼트 루트 자체를 읽을 수 없으면 `볼트 폴더를 읽을 수 없습니다`로 종료한다. 문제마다 `경로<탭>내용`을 출력하고 마지막 줄에 `점검(볼트 전체) N개, 문제 M건`(파일을 지정했으면 `점검(지정한 파일) N개, 문제 M건`)을 쓴다. 문제가 있으면 종료 코드가 1이다.

**템플릿을 고칠 때**: `sb.py`가 바꿀 수 있는 Templater 구문은 다음뿐이다. 이 밖의 구문을 넣으면 `처리할 수 없는 Templater 구문`으로 멈추고 파일을 쓰지 않는다.

| 구문 | 값 |
|---|---|
| `tp.file.title` | 노트 제목 |
| `tp.date.now("FMT")` | 지금 시각 |
| `tp.date.now("FMT", N, tp.file.title, "YYYY-MM-DD")` | 제목 날짜에서 N일 뒤(음수면 앞) |
| `moment(tp.file.title, "GGGG-[W]WW", true).startOf("isoWeek").format("FMT")` | 제목 주차의 월요일(`endOf`면 일요일) |

`FMT`에는 `YYYY`, `MM`, `DD`, `HH`, `mm`과 `T`, `-`, `:`만 쓴다.

## 문제 해결

### 스킬이 불리지 않는다

- 설치 위치에 `SKILL.md`가 있는지 확인한다([설치 확인](#설치-확인)).
- 설치 전에 열어 둔 세션이라면 새 세션을 시작한다.
- 요청에 "세컨드 브레인", "볼트", "해결 기록", "오늘 노트"처럼 스킬이 알아듣는 말을 넣는다.
- 직접 부른다. Claude Code는 `/second-brain 오늘 노트 만들어줘`처럼 쓴다. Codex는 버전에 따라 `/skills`나 `$`로 스킬을 고른다(`$second-brain`, `$inbox`, `$init-project`).
- Codex에서만 안 보이면 `~/.agents/skills/second-brain/SKILL.md`가 있는지 확인하고(설치 때 Codex를 골랐는지, 또는 `-Codex`·`--codex`·`-All`·`--all`), Codex 공식 문서에서 지금 버전의 사용자 스킬 폴더를 확인한다([스킬 설치](#스킬-설치)).
- Antigravity에서만 안 보이면 `~/.gemini/config/skills/second-brain/SKILL.md`가 있는지 확인한다(설치 때 Antigravity에도 복사했는지, 또는 `-Antigravity`·`--antigravity`·`-All`·`--all`).

### 일지·dream이 생기지 않는다

- **Codex**: 이 키트의 hook을 Codex 데스크톱 앱의 **설정 > Hooks**에서 신뢰했는지 먼저 본다. 신뢰하기 전에는 아무 알림 없이 건너뛴다. 다시 설치해 hook 명령이 바뀌었으면 다시 신뢰한다([Codex 세션](#codex-세션)).
- **로그인**: `~/.second-brain/hooks/brain-journal.log`·`brain-dream.log`에 `로그인 필요`가 있으면 요약 도구의 CLI에 로그인한다(`claude auth login` 또는 `codex login`). `claude-token`을 쓰고 있으면 토큰을 새로 받아 바꾸거나 그 파일을 지운다.
- **요약 도구 `codex`**: `codex 실행 파일을 찾지 못함`이면 PATH에 `codex`를 두거나 `config.json`의 `codex_exe`에 경로를 적는다. `model 설정 없음`이면 설치를 다시 실행해 모델을 고른다.
- **대화 출처**: 그 에이전트가 `config.json`의 `journal_sources`·`dream_sources`에 들어 있는지 본다(Claude Code만 설치하면 Codex 세션은 들어가지 않는다).
- **손으로 한 번 돌리기**: [README의 자동 기록](../README.md#자동-기록)의 명령으로 돌려 본다. 손으로는 되는데 세션 시작 때 안 되면 hook 등록(Claude Code `/hooks`, Codex `~/.codex/hooks.json`)과 Codex 신뢰를 다시 본다.

### 볼트 경로·설정 오류

| 메시지·증상 | 원인과 해결 |
|---|---|
| `볼트 경로가 설정되지 않았습니다.` | `~/.second-brain/config.json`이 없거나 `"vault"`가 비어 있다. `init`이나 `setup`을 한 번 실행하거나 `SECOND_BRAIN`을 설정한다. 환경변수 `SECOND_BRAIN_HOME`을 설정했다면 `~/.second-brain/`이 아니라 그 폴더의 `config.json`을 읽으므로, 그 값이 맞는지도 본다 |
| `볼트 폴더가 없습니다: <경로>` | 볼트를 옮기거나 이름을 바꿨다. `setup`으로 새 경로를 저장한다. 환경변수 `SECOND_BRAIN`이 옛 경로를 가리키고 있지 않은지도 본다(환경변수가 우선한다) |
| `설정 파일 형식 오류: <경로> (...)` | `config.json`의 JSON 문법이 틀렸다(빠진 따옴표, 마지막 항목 뒤 쉼표 등). 괄호 안의 줄·칸 위치를 보고 고친다 |
| `설정 파일을 UTF-8로 다시 저장하세요(...): <경로>` | `config.json`이 UTF-16이나 ANSI(CP949 등)로 저장됐다. 그 파일을 인코딩을 고를 수 있는 편집기로 열어 UTF-8로 다시 저장한다(BOM은 있어도 된다) |
| `주의: 환경변수 SECOND_BRAIN(<경로>)이 설정되어 있어 그쪽 볼트가 계속 쓰입니다.` | `init`·`setup`으로 저장한 경로보다 환경변수가 우선한다. 저장한 볼트를 쓰려면 [환경변수를 지운다](#환경변수-second_brain) |
| `이미 노트가 있는 폴더입니다(덮어쓰지 않음)` | `init`은 빈 폴더에만 쓴다. 그 폴더를 쓰려면 `setup`을 쓴다 |
| `볼트를 만들지 못했습니다: ...` | Windows에서 전체 경로가 너무 길면 생긴다. `C:\Notes\SecondBrain`처럼 짧은 폴더로 다시 `init`한다. 실패한 폴더에 일부 폴더가 만들어졌을 수 있으니 확인하고 정리한다 |
| `템플릿이 없습니다: <경로>` | 볼트에 그 템플릿 파일이 없다. [이미 있는 볼트를 쓸 때](#이미-있는-볼트를-쓸-때)의 2번대로 Obsidian을 닫고 복사한다 |
| `제목에 / \ : * ? " < > \| # ^ [ ] 를 쓸 수 없습니다(...)` | 제목에서 그 기호를 빼거나 글자로 바꾼다(예: `C# 빌드 오류` → `CSharp 빌드 오류`) |
| `노트를 만들지 못했습니다: ...` | 대개 Windows에서 전체 경로가 너무 길 때다. 제목을 줄이거나 볼트를 더 짧은 경로로 옮긴다 |
| `날짜는 YYYY-MM-DD 형식이어야 합니다: <값>` | `--date`에 `2026-10-15`처럼 연-월-일을 넣는다 |
| `파일 없음: <경로>` | `lint`에 준 파일 경로가 틀렸다. 따옴표로 감싼 절대 경로로 다시 준다 |
| `can't open file '...~...sb.py'` (Windows) | Windows PowerShell은 `python`에 넘기는 `~`를 풀지 않는다. `~` 대신 `$HOME`을 쓴다 |
| 노트가 볼트가 아닌 작업 폴더에 생겼다 | AI가 상대 경로를 썼다. `sb where`의 경로(절대 경로)로 옮겨 달라고 하고, 잘못 생긴 파일을 볼트로 옮긴다 |
| `python`을 찾을 수 없다 | Windows는 `py`, macOS·Linux는 `python3`로 실행한다. 반대로 Windows Git Bash에서는 `python3`가 실행되지 않을 수 있으니 `python`을 쓴다. AI에게도 어떤 명령을 쓰는지 알려 준다 |

### 한글이 깨진다

- **터미널 출력이 깨질 때**: `sb.py`는 UTF-8로 출력한다. Windows 터미널에서 깨지면 PowerShell에서는 `[Console]::OutputEncoding = [System.Text.Encoding]::UTF8`, 명령 프롬프트(cmd)에서는 `chcp 65001`을 먼저 실행한다.
- **노트나 `config.json`이 깨질 때**: 파일이 UTF-8이 아닌 인코딩으로 저장된 것이다. Windows PowerShell 5.1의 `Set-Content`·`Out-File`·`>`는 기본 인코딩이 UTF-8(BOM 없음)이 아니므로 노트를 쓰는 데 쓰지 않는다. 깨진 파일은 인코딩을 고를 수 있는 편집기로 열어 BOM 없는 UTF-8로 다시 저장한다. `config.json`은 BOM이 붙은 UTF-8까지는 읽지만, UTF-16이나 ANSI로 저장되면 `sb.py`가 `설정 파일을 UTF-8로 다시 저장하세요(...): <경로>`를 출력하고 멈춘다. 그 경로의 파일을 UTF-8로 다시 저장한다.
