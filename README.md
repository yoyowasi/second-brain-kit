# 세컨드 브레인 키트

> Build an Obsidian second brain (PARA + permanent notes) from scratch, and let AI agents like Claude Code and Codex read and write it through a `second-brain` skill.

메모·할 일·해결한 문제를 한곳에 모아 두고, AI 에이전트에게 말로 부탁해 적고 찾게 하는 키트다. 노트는 Obsidian 볼트(내 컴퓨터에 있는 평범한 Markdown 폴더)에 쌓여서 앱이나 서비스에 묶이지 않는다. Claude Code나 Codex에게 "메모해 둬", "오늘 노트 만들어줘", "전에 이거 해결한 적 있나"라고 하면 볼트 규칙대로 쓰고 찾는다. 세션마다 한 줄 일지가 저절로 남고, 하루 한 번 AI가 내 교정을 모아 작업 규칙을 제안한다. 내가 승인한 규칙만 볼트 안 [규칙 원본](#배운-규칙-원본) 하나에 모여 두 에이전트와 여러 PC가 같이 쓴다.

키트는 세 부분이다. 바로 쓸 수 있는 스타터 볼트, AI가 볼트 규칙을 지키며 일하게 하는 스킬(`second-brain`과 직접 부르는 `inbox`·`init-project`), 날짜 계산·템플릿 채우기·점검을 맡는 보조 도구 `sb.py`다. 설치하면 일지와 규칙 제안(dream)을 맡는 [자동 기록](#자동-기록) hook도 함께 들어간다.

설치를 마쳤으면 맨 아래 [사용하는 방법](#사용하는-방법)부터 본다. 상황별로 무엇을 말하고 무엇을 보면 되는지 정리해 두었다.

## 목차

- [이런 분께](#이런-분께)
- [무엇과 함께 쓰나](#무엇과-함께-쓰나)
- [흐름: 적고 → 분류하고 → 연결하고 → 다시 쓴다](#흐름-적고--분류하고--연결하고--다시-쓴다)
- [준비물](#준비물)
- [빠른 시작](#빠른-시작)
- [설치](#설치)
- [말로 부탁하기](#말로-부탁하기)
- [폴더 구조](#폴더-구조)
- [자동 기록](#자동-기록)
- [배운 규칙 원본](#배운-규칙-원본)
- [여러 PC와 macOS](#여러-pc와-macos)
- [함께 쓰는 키트: rsi-kit](#함께-쓰는-키트-rsi-kit)
- [지우기](#지우기)
- [안전 원칙](#안전-원칙)
- [저장소 구성](#저장소-구성)
- [라이선스](#라이선스)
- [사용하는 방법](#사용하는-방법): 설치한 뒤 상황별로 따라 하기

## 이런 분께

- 메모가 여기저기 흩어져 있어 필요할 때 다시 찾지 못하는 분
- 일하다 해결한 문제를 기록해 두었다가 다음에 같은 문제를 만나면 바로 꺼내 쓰고 싶은 분
- Obsidian을 처음 쓰거나, 폴더를 어떻게 나눌지 정하지 못해 시작을 미루고 있는 분
- AI 에이전트가 내 노트를 근거로 답하고, 정리도 대신 해 주기를 바라는 분
- Claude Code나 Codex를 쓰면서 같은 지적을 되풀이하지 않게 AI에게 내 작업 규칙을 가르치고 싶은 분

개발자가 아니어도 된다. 터미널에 명령을 붙여 넣고, 묻는 말에 엔터로 답할 수 있으면 설치할 수 있다.

## 무엇과 함께 쓰나

Claude Code와 Codex 중 하나만 써도, 둘 다 써도 된다. 설치할 때 쓰는 에이전트를 고른다.

| 대상 | 이 키트가 넣는 것 | 확인한 범위 |
|---|---|---|
| Claude Code | 스킬 `second-brain`·`inbox`·`init-project`(`~/.claude/skills/`), 세션 시작·끝 hook(`~/.claude/settings.json`), 전역 `~/.claude/CLAUDE.md`의 안내·규칙 사본 구역 | Windows에서 설치해 돌려 봤다 |
| Codex(CLI·데스크톱 앱) | 같은 세 스킬(`~/.agents/skills/`), 세션 시작 hook(`~/.codex/hooks.json`), 전역 `~/.codex/AGENTS.md`의 같은 구역. hook은 앱의 **설정 > Hooks**에서 한 번 신뢰해야 돈다([설치](#설치)의 IMPORTANT) | 시험한 버전은 CLI 0.171.0, 데스크톱 앱 26.1120 |
| Antigravity(선택) | `second-brain` 스킬만(`~/.gemini/config/skills/`) | 스킬 위치만 확인했다 |
| Windows | 설치 스크립트 `install.ps1` | 실제 PC에서 설치해 돌려 봤다 |
| macOS | 설치 스크립트 `install.sh` | GitHub Actions(`macos-latest`)의 시험과 임시 홈 폴더 설치만. 실제 Mac에서는 돌려 보지 않았다([여러 PC와 macOS](#여러-pc와-macos)) |
| Linux | 설치 스크립트 `install.sh` | GitHub Actions(Ubuntu)의 시험과 임시 홈 폴더 설치만 |

노트는 [Obsidian](https://obsidian.md)으로 보고 쓴다. 스타터 볼트는 Obsidian 커뮤니티 플러그인 Dataview·Templater를 쓴다.

## 흐름: 적고 → 분류하고 → 연결하고 → 다시 쓴다

| 단계 | 하는 일 | 이 키트에서는 |
|---|---|---|
| 적는다 | 떠오른 것을 분류하지 않고 일단 적는다 | `00_Inbox/`, 오늘 일일 노트 |
| 분류한다 | 끝나는 일인지, 계속 관리할 일인지, 자료인지, 내 생각인지 나눈다 | "인박스 정리해줘" → PARA 폴더로 이동 |
| 연결한다 | 관련 노트를 `[[노트 이름]]`으로 잇는다 | 새 노트는 적어도 하나의 기존 노트에 연결 |
| 다시 쓴다 | 기록을 근거로 답하고, 생각을 영구 노트로 다듬는다 | "볼트 기준으로 ○○ 알려줘", "노트 정제해줘" |

## 준비물

| 준비물 | 용도 | 확인 |
|---|---|---|
| [Obsidian](https://obsidian.md) | 노트를 보고 쓰는 앱 | 앱이 열린다 |
| Claude Code 또는 Codex | 말로 부탁하는 AI 에이전트. 둘 다 써도 된다(Codex는 CLI·데스크톱 앱 모두. 다만 Codex hook 신뢰는 데스크톱 앱의 **설정 > Hooks**에서 한다: [설치](#설치)의 IMPORTANT). 자동 기록(일지·dream) 요약에는 터미널 명령이 필요하다: 요약 도구가 `claude`면 `claude`(Claude Code CLI, PATH나 `~/.local/bin`), `codex`면 `codex`(Windows는 Codex 앱에 든 실행 파일도 찾는다). 없으면 설치 끝에 `실패:`가 나온다 | 실행된다. 요약 도구의 명령은 `claude --version`·`codex --version`(Windows에서 Codex 앱만 쓰면 `codex`는 없어도 된다) |
| [Python](https://www.python.org/downloads/) 3.9 이상 | 보조 도구 `sb.py`와 자동 기록 hook 실행(표준 라이브러리만 쓴다) | `python --version`(macOS·Linux는 `python3 --version`. Windows Git Bash에서는 bash 예시의 `python3` 대신 `python`). Windows에서 `python --version`은 안 되고 `py -3 --version`이 되면 그대로 설치해도 된다(설치 스크립트가 `py -3`를 찾는다). 이 문서의 `python` 명령은 `py -3`로 바꿔 쓴다 |
| Git(선택) | 이 저장소 내려받기, 볼트 백업 | `git --version` |
| [ripgrep](https://github.com/BurntSushi/ripgrep)(선택) | 볼트 검색 `rg`. Grep 도구가 있는 에이전트(Claude Code)에는 없어도 된다 | `rg --version` |

## 빠른 시작

처음이면 A, 이미 Obsidian 볼트가 있으면 B를 따른다. 둘 다 위 [준비물](#준비물)을 먼저 설치한다.

**A. 세컨드 브레인이 아직 없다** (설치하면서 스타터 볼트를 만든다)

1. 이 저장소를 내려받는다(`git clone <저장소 주소>` 또는 저장소 페이지의 ZIP). 터미널에서 그 폴더(`install.ps1`·`install.sh`가 있는 곳)로 이동한다. 이 폴더는 설치한 뒤에도 지우지 않고 둔다.
2. 설치 스크립트를 실행한다. Windows(PowerShell)는 `powershell -ExecutionPolicy Bypass -File install.ps1`, macOS·Linux는 `bash install.sh`다. 질문에는 이렇게 답한다.
   - `쓰는 에이전트(claude, codex 를 공백이나 쉼표로) [...]`: 엔터. 이 PC에서 찾은 에이전트가 미리 골라져 있다. 둘 다 쓰면 `claude codex`.
   - `볼트(Obsidian 폴더) 경로를 입력하세요(비우면 건너뜀)`: 새로 만들 폴더(예: `C:\Notes\SecondBrain`, `~/Documents/SecondBrain`).
   - `<경로> 에 볼트(노트)가 없습니다. 스타터 볼트를 만들까요? [Y/n]`: 엔터.
   - 요약 도구·모델, `dream·일지에 넣을 대화`: 엔터. Codex만 골랐으면 모델 목록에서 번호를 고른다(엔터면 목록의 첫 모델. 목록이 없으면 [설치](#설치)의 묻는 것 3번).
   - `진행할까요? [Y/n]`: 엔터.

   **결과**: `볼트를 만들었습니다: <경로>`가 나오고, 맨 끝 `마무리 안내:` 아래에 `실패:`로 시작하는 줄이 없으면 된다.
3. Obsidian에서 **폴더를 보관소로 열기**로 그 폴더를 연다. 커뮤니티 플러그인 Dataview·Templater를 설치해 켜고, Templater 설정의 템플릿 폴더를 `99_System/Templates`로 정한다([docs/세컨드-브레인-만들기.md](docs/세컨드-브레인-만들기.md)의 4장). **결과**: 왼쪽에 `00_Inbox`부터 `99_System`까지의 폴더와 `Home.md`가 보인다.
4. Codex를 골랐으면 Codex 데스크톱 앱의 **설정 > Hooks**에서 이 키트의 hook 두 개(`brain-lint-reminder.py`·`brain-dream.py`)를 신뢰한다([설치](#설치)의 IMPORTANT). Claude Code만 골랐으면 건너뛴다.
5. AI 에이전트에서 **새** 세션을 열고 "오늘 노트 만들어줘"라고 한다. **결과**: 볼트에 `10_Daily/<오늘 날짜>.md`가 생기고 Obsidian에 보인다. 대화를 몇 번 더 주고받고 Claude Code 세션을 끝내면 1분쯤 뒤 `10_Daily/Journal/<오늘 날짜> 세션.md`에 한 줄 일지가 생긴다(Codex는 대화하고 30분 넘게 지난 뒤 새 대화를 열면 붙는다).

이어서 [사용하는 방법](#사용하는-방법)의 "설치한 첫날"을 본다. 준비물 설치부터 Obsidian 화면까지 하나씩 보며 따라 하려면 [docs/세컨드-브레인-만들기.md](docs/세컨드-브레인-만들기.md)를 처음부터 본다.

**B. 이미 Obsidian 볼트가 있다**

1. 아래 [설치](#설치)로 스킬을 설치한다. 설치가 볼트 위치를 물으면 내 볼트 폴더를 적는다.
2. AI에게 "기존 볼트 연결해줘"라고 하거나 직접 경로를 저장한다. 설치 때 볼트를 적었어도 한 번 실행해 두면 3번의 빠진 것을 알려 준다. 경로는 내 볼트 폴더로 바꾼다. Codex에만 설치했다면 명령의 `.claude`를 `.agents`로 바꾼다(`~/.agents/skills/second-brain/scripts/sb.py`).

   ```powershell
   # Windows (PowerShell) — $HOME은 내 사용자 폴더(C:\Users\<사용자>)다
   python "$HOME\.claude\skills\second-brain\scripts\sb.py" setup "$HOME\Documents\SecondBrain"
   ```

   ```bash
   # macOS / Linux (Windows Git Bash에서는 python3 대신 python)
   python3 ~/.claude/skills/second-brain/scripts/sb.py setup ~/Documents/SecondBrain
   ```

   `볼트 경로를 저장했습니다: <경로>`가 나오면 경로가 `~/.second-brain/config.json`에 저장된 것이다. `setup`은 볼트의 노트를 바꾸지 않는다.
3. `setup`이 `주의:`로 알려 주는 것을 채운다.
   - `AGENTS.md(볼트 규칙)가 없습니다. <스타터 AGENTS.md 경로> 를 참고해 만들어 두세요.`: 메시지에 나온 파일(스타터 볼트의 [AGENTS.md](skills/second-brain/assets/starter-vault/AGENTS.md))을 볼트 맨 위에 넣고 내 볼트의 폴더 이름과 규칙에 맞게 고친다. 폴더 이름이 다르면 `sb.py` 설정에서도 바꾼다([docs/AI와-함께-쓰기.md](docs/AI와-함께-쓰기.md#개인-설정-localmd와-configjson)).
   - `템플릿이 없어 'sb new daily' 등이 실패합니다`: 템플릿이 없으면 첫 요청인 "오늘 노트 만들어줘"부터 `템플릿이 없습니다` 오류로 멈춘다. **Obsidian을 닫은 상태에서** 아래 명령으로 스타터 템플릿을 볼트의 `99_System/Templates/`로 복사한다. 폴더가 없으면 만들고, 볼트에 이미 있는 같은 이름의 템플릿은 덮어쓰지 않는다. `$vault`(bash는 `vault`)는 내 볼트 폴더로 바꾼다(Codex에만 설치했다면 `src`의 `.claude`도 `.agents`로). 복사한 뒤 Obsidian을 열고 Templater 설정의 템플릿 폴더를 `99_System/Templates`로 정한다. 스타터 템플릿과 `Home.md`는 Templater·Dataview 커뮤니티 플러그인을 쓴다. 볼트에 없으면 먼저 설치하고 켠다([docs/세컨드-브레인-만들기.md](docs/세컨드-브레인-만들기.md)의 4-2).

     ```powershell
     # Windows (PowerShell) — Obsidian을 닫고 실행한다
     $vault = "$HOME\Documents\SecondBrain"
     $src = "$HOME\.claude\skills\second-brain\assets\starter-vault\99_System\Templates"
     New-Item -ItemType Directory -Force "$vault\99_System\Templates" | Out-Null
     Get-ChildItem "$src\*.md" | ForEach-Object {
       $dst = "$vault\99_System\Templates\$($_.Name)"
       if (-not (Test-Path $dst)) { Copy-Item $_.FullName $dst }   # 이미 있으면 건너뛴다
     }
     ```

     ```bash
     # macOS / Linux / Windows Git Bash — Obsidian을 닫고 실행한다
     vault="$HOME/Documents/SecondBrain"
     src="$HOME/.claude/skills/second-brain/assets/starter-vault/99_System/Templates"
     mkdir -p "$vault/99_System/Templates"
     for f in "$src"/*.md; do
       dst="$vault/99_System/Templates/${f##*/}"
       [ -e "$dst" ] || cp "$f" "$dst"   # 이미 있으면 건너뛴다
     done
     ```

   - `환경변수 SECOND_BRAIN(...)이 설정되어 있어 그쪽 볼트가 계속 쓰입니다`: 저장한 경로보다 환경변수가 우선한다. 이 볼트를 쓰려면 환경변수를 지운다([docs/AI와-함께-쓰기.md](docs/AI와-함께-쓰기.md#환경변수-second_brain)).
4. (선택) AI가 판단이 애매할 때 기본값으로 쓰는 `나의 판단 방식.md`를 설치된 스킬의 `assets/starter-vault/30_Areas/`에서 볼트의 `30_Areas/`로 복사한다(볼트에 같은 이름의 노트가 있으면 복사하지 않는다). 이 노트 끝의 `[[업무]] · [[학습]] · [[건강]] · [[재무]]`는 내 영역 노트 이름으로 고친다.
5. 첫 점검(`sb.py lint`)에서 문제가 많이 나와도 고장이 아니다. 기존 노트는 이 키트의 노트 형식(frontmatter의 `type`·`created`, 첫 제목 = 파일 이름)을 따르지 않으므로 노트마다 `frontmatter 없음`, `type 값 이상: ''`, `created 형식 이상: ''`, `제목(H1) '...' ≠ 파일 이름` 같은 줄이 나온다. 기존 노트를 한꺼번에 고치지 않아도 된다.
   - 해결 기록 템플릿 `Fix.md`는 `area: "[[업무]]"`가 기본값이라, 볼트에 `업무` 노트가 없으면 해결 기록마다 `깨진 링크 [[업무]]`가 나온다. 볼트의 `99_System/Templates/Fix.md`에서 `업무`를 내 영역 노트 이름으로 바꾼다.
   - 점검은 새로 만들거나 고친 파일만 지정해서 한다: `sb.py lint "<파일 경로>"`. 마지막 줄이 `점검(지정한 파일) 1개, 문제 0건`이면 그 파일은 깨끗하다. AI도 바꾼 파일만 이렇게 점검한다.

> [!WARNING]
> **Templater 함정**: Templater의 "새 파일 생성 시 실행"(Trigger Templater on new file creation)이 켜진 볼트를 Obsidian이 열고 있는 동안 템플릿 파일을 밖에서 복사해 넣으면, 템플릿 안의 `<% ... %>` 구문이 그 자리에서 실행되어 템플릿이 `undefined` 같은 값으로 망가진다. 템플릿은 반드시 Obsidian을 닫고 복사한다.

확인 방법과 자세한 내용은 [docs/AI와-함께-쓰기.md](docs/AI와-함께-쓰기.md#이미-있는-볼트를-쓸-때)에 있다.

## 설치

1. 저장소를 내려받는다. Git이 있으면 `git clone <저장소 주소>`, 없으면 저장소 페이지에서 ZIP으로 내려받아 압축을 푼다. 저장소 폴더는 설치한 뒤에도 지우지 말고 둔다. 다시 설치·새 버전으로 바꾸기·[지우기](#지우기)를 이 폴더에서 한다(지워도 이미 설치한 hook·스킬은 복사본이라 계속 돈다).
2. 터미널에서 저장소 폴더(이 README와 `install.ps1`·`install.sh`가 있는 곳)로 이동해 설치 스크립트를 실행한다. 몇 가지를 묻고, 바뀔 파일을 보여 준 뒤 승인을 받고 설치한다.

```powershell
# Windows (PowerShell)
cd "<저장소 폴더>"
powershell -ExecutionPolicy Bypass -File install.ps1
```

```bash
# macOS / Linux
cd "<저장소 폴더>"
bash install.sh
```

설치 스크립트는 Python 3.9 이상을 찾아 [tools/setup.py](tools/setup.py)를 실행하기만 한다. 질문과 설치는 모두 `setup.py`가 하므로 Windows와 macOS가 같다. `-ExecutionPolicy Bypass`는 그 한 번의 실행에만 적용된다. PC의 실행 정책 설정은 바꾸지 않는다. 회사 PC처럼 그룹 정책이 스크립트 실행을 막아 `install.ps1`이 돌지 않으면 저장소 폴더에서 `setup.py`를 바로 실행한다: `python tools\setup.py install`(`py -3`만 되면 `py -3 tools\setup.py install --python "py -3"`. `--python`에 준 명령으로 hook이 돈다). 옵션은 아래 표의 bash 표기(`--yes`, `--agents` 등)를 쓴다. 다만 hook 등록 빼기는 옵션(`--remove`)이 아니라 `install` 자리에 `remove`를 쓴다: `python tools\setup.py remove`(`py -3 tools\setup.py remove`).

**묻는 것**: 대괄호 안이 기본값이고, 엔터만 치면 기본값으로 간다.

| 순서 | 질문 | 기본값 |
|---|---|---|
| 1 | 쓰는 에이전트(`claude`, `codex`를 공백이나 쉼표로) | 이 PC에서 찾은 것(`claude` 명령이나 `~/.claude`, `codex` 명령·Codex 앱이나 `~/.codex`) |
| 2 | 볼트(Obsidian 폴더) 경로. 노트가 없는 폴더면 스타터 볼트를 만들지 묻는다 | 저장해 둔 볼트. 없으면 비워서 건너뛸 수 있다(규칙 옮기기·맞추기도 건너뜀) |
| 3 | 일지·dream 요약에 쓸 도구(`claude`·`codex`, 둘 다 골랐을 때만 묻는다)와 모델 | Claude Code를 고르면 `claude`·`haiku`. Codex만이면 `codex`이고 모델은 `~/.codex/models_cache.json`의 목록에서 번호나 이름으로 고른다. 엔터만 치면 목록의 첫 모델이 된다. 요약은 짧은 일이라 작고 빠른 모델을 권한다(요약은 세션마다, dream은 하루 최대 3번 내 Codex 계정 사용량을 쓴다). 목록이 나오지 않으면(`models_cache.json`이 아직 없으면) Codex(앱이나 CLI)를 한 번 열어 로그인한 뒤 다시 설치하거나 모델 이름을 직접 적는다. 세 번 비우면 설치하지 않고 멈춘다(종료 코드 `2`) |
| 4 | dream·일지에 넣을 대화(`없음`이면 하나도 넣지 않는다. 지금 dream과 일지가 서로 다르면 따로 묻는다) | 고른 에이전트 전부(다시 설치할 때는 이전에 고른 것) |
| 5 | Antigravity에도 `second-brain` 스킬을 복사할지(`~/.gemini`가 있을 때만) | 예 |

이어서 `바뀔 것:` 목록(설정 파일, hook 복사·등록, 스킬, 지침 파일 구역, 규칙 옮기기, 백업)을 보여 주고 `진행할까요? [Y/n]`을 묻는다. `n`이면 아무것도 바꾸지 않는다. 다시 설치하면 이전 답(`~/.second-brain/config.json`)이 기본값이 된다. 요약 도구를 고르면 대화 일부가 그 회사로 간다: `claude`는 Anthropic(내 Claude 계정), `codex`는 OpenAI(내 Codex 계정)다.

**질문 없이 설치하기**: `-Yes`(bash는 `--yes`)를 주거나 대화형 터미널이 아닌 곳(에이전트의 도구 셸, 예약 작업)에서 실행하면 묻지 않는다. 값은 옵션 > 이전 `config.json` > 이 PC에서 찾은 값 순으로 정한다. 질문 없이 설치하면 스타터 볼트를 만들지 않는다. `-Vault`·`--vault`에는 이미 있는 볼트 폴더를 준다. 없는 폴더를 주면 볼트를 건너뛰고(규칙 옮기기·맞추기 없음) `config.json`에도 적지 않으며, 노트가 없는 빈 폴더는 그대로 볼트로 적는다. 새 볼트는 질문에 답하는 설치로 만들거나 먼저 `sb init <폴더>`로 만든다([AI와 함께 쓰기의 새 볼트를 만들 때](docs/AI와-함께-쓰기.md#새-볼트를-만들-때)).

| PowerShell (`install.ps1`) | bash (`install.sh`) | 뜻 |
|---|---|---|
| `-Yes` | `--yes` | 묻지 않고 설치 |
| `-Agents claude,codex` | `--agents claude,codex` | 설치할 에이전트 |
| `-ModelBackend codex` | `--model-backend codex` | 요약 도구(`claude`·`codex`) |
| `-Model <이름>` | `--model <이름>` | 요약 모델. `codex`면 대화형 설치가 보여 주는 목록의 이름(`~/.codex/models_cache.json`의 `slug`)을 그대로 적는다. 요약 도구가 `codex`인데 모델이 정해지지 않으면 설치하지 않고 멈춘다 |
| `-Vault 'C:\Notes\SecondBrain'` | `--vault ~/Documents/SecondBrain` | 이미 있는 볼트 폴더(질문 없이 설치할 때는 스타터 볼트를 만들지 않는다) |
| `-Codex` | `--codex` | Claude Code와 Codex 둘 다(Codex를 찾지 못해도 Codex 부분까지) |
| `-Antigravity` | `--antigravity` | Antigravity에도 `second-brain` 스킬 복사 |
| `-All` | `--all` | `-Codex -Antigravity`와 같다 |
| `-Remove` | `--remove` | hook 등록만 뺀다([지우기](#지우기)). `setup.py`를 바로 실행할 때는 옵션이 아니라 `python tools/setup.py remove`다 |

예: `powershell -ExecutionPolicy Bypass -File install.ps1 -Yes -Agents codex -Model <모델 이름> -Vault 'C:\Notes\SecondBrain'`

- **`-Vault` 경로 끝에 `\`를 붙이지 않는다.** `-Vault 'C:\My Vault'`처럼 쓴다. `"C:\My Vault\"`처럼 닫는 따옴표 바로 앞에 `\`가 있으면 바깥 셸이 따옴표를 글자로 읽어 뒤의 옵션까지 경로로 삼키고, 설치가 `unrecognized arguments`로 멈춘다.
- **끝난 결과**는 종료 코드로도 알 수 있다. `setup.py`·`install.sh`·`install.ps1`은 `0` 설치함(또는 취소함), `2` 입력 오류(모르는 에이전트 이름, 모델이 없는 `codex` 요약 등 — 아무것도 바꾸지 않는다. 모델이 없을 때는 다시 실행할 명령을 보여 준다), `3` 일부 단계 실패(나머지는 설치된 상태다. `마무리 안내:`의 `실패:` 줄을 보고 고친 뒤 다시 실행)로 끝난다. `install.ps1`은 `setup.py`의 종료 코드를 그대로 돌려주고 PowerShell 오류 줄을 따로 붙이지 않는다.
- 종료 코드 `1`은 그 밖의 멈춤이다: 옵션 이름이 틀렸을 때(`install.sh`의 `Unknown option`·`Missing value`, `install.ps1`의 매개변수 오류), Python 3.9 이상을 찾지 못했을 때, `settings.json`·`hooks.json`·`config.json`이 깨져 있을 때. 깨진 파일은 고치지 않고 메시지와 함께 멈추는데, 그 앞 단계(`config.json` 합치기, hook·스킬 복사 등)는 이미 적용됐을 수 있다. 그 파일을 고친 뒤 다시 실행한다.

**설치가 하는 일**

- 공통: hook 파일(`brain_common.py`, `brain-journal.py`, `brain-dream.py`, `brain-lint-reminder.py`)을 `~/.second-brain/hooks/`에 복사하고, 답을 `~/.second-brain/config.json`에 합친다(다른 키는 그대로).
- Claude Code를 고르면: `second-brain`·`inbox`·`init-project` 스킬을 `~/.claude/skills/`에 복사하고, `~/.claude/settings.json`에 hook을 등록하고(`python "$HOME/.second-brain/hooks/<이름>"`), 전역 `~/.claude/CLAUDE.md` 끝에 `<!-- brain:start -->` 구역을 더한다. 그 안의 `<!-- brain:rules:start -->` ~ `<!-- brain:rules:end -->`가 규칙 사본 구역이다.
- Codex를 고르면: 같은 세 스킬을 `~/.agents/skills/`에 복사하고(`inbox`·`init-project`는 `$inbox`·`$init-project`로 부를 때만 돈다), `~/.codex/hooks.json`의 세션 시작(SessionStart)에 hook 그룹을 덧붙이고, `~/.codex/AGENTS.md`(비어 있지 않은 `AGENTS.override.md`가 있으면 그 파일) 끝에 같은 구역을 더한다. 다른 도구의 hook 그룹은 내용도 순서도 그대로 둔다. `~/.codex/config.toml`은 고치지 않는다(hook을 끄는 `hooks = false` 줄이 있으면 고칠 줄만 보여 준다).
- 이번에 고르지 않은 에이전트 자리에 이 키트의 `second-brain` 스킬 사본(`scripts/sb.py`가 든 것)이 이미 있으면 그것도 새로 복사한다(`~/.claude/skills/`·`~/.agents/skills/`·`~/.gemini/config/skills/`). hook은 `~/.claude/skills/` 사본의 `sb.py`를 먼저 쓰므로, Claude Code로 설치한 뒤 Codex만 골라 다시 설치해도 옛 `sb.py`가 남지 않게 한다. `inbox`·`init-project`, hook 등록, 지침 파일은 고른 에이전트에만 한다. 고르지 않은 에이전트에 hook 등록이 남아 있으면 마무리 안내에 알려 주고 자동으로 빼지 않는다(빼는 법은 [지우기](#지우기)).
- 볼트가 있으면: 규칙 원본 `99_System/배운 규칙.md`를 만들고(옛 규칙을 옮길 때) 사본을 원본대로 맞춘 뒤 `sb rules check`로 확인한다([배운 규칙 원본](#배운-규칙-원본)).
- 설정·지침 파일(`config.json`·`settings.json`·`hooks.json`·`CLAUDE.md`·`AGENTS.md`)은 고칠 것이 있을 때만 원본을 `<파일>.bak-<날짜시각>`으로 남기고 고친다. 스킬·hook 파일은 백업 없이 새로 복사한다. 설치된 스킬 폴더에서 고친 내용은 다시 설치할 때 사라지고, `~/.claude/skills/`·`~/.agents/skills/`에 같은 이름(`second-brain`·`inbox`·`init-project`)의 다른 스킬이 있으면 그 `SKILL.md`를 덮어쓴다. 그런 스킬이 있으면 설치 전에 다른 곳으로 옮긴다.
- 다시 실행해도 된다: 스킬·hook 파일을 새로 복사하고, hook 등록과 구역은 이미 있으면 그대로 둔다(중복으로 더하지 않는다). 개인 설정 `local.md`는 건드리지 않는다.
- 예전 버전이 hook을 두던 `~/.claude/hooks/brain*.py`는 더 쓰지 않는다. 자동으로 지우지 않으니 설치 끝 안내를 보고 지운다([지우기](#지우기)).

**확인**: 끝의 `마무리 안내:` 아래에 남은 할 일이 나온다(CLI 로그인, Codex hook 신뢰, hook이 도는지 확인하는 법과 손으로 한 번 돌리는 명령, 직접 고칠 줄). `실패:`로 시작하는 줄이 없으면 설치가 끝난 것이다. 자세한 확인 방법은 [docs/AI와-함께-쓰기.md](docs/AI와-함께-쓰기.md#설치-확인)에 있다. 안내 중 몇 가지는 이렇게 따른다.

- **손으로 한 번 돌리기**: 나온 명령을 그대로 붙여 넣는다. 아래 [자동 기록](#자동-기록)의 "손으로 한 번 돌리기"와 같은 꼴이다(입력을 비워 넘기고, PowerShell은 끝에 `DREAM_SYNC`를 지운다).
- **Codex hook 신뢰**: 신뢰를 묻는 창이 저절로 뜨기를 기다리지 않는다. Codex 데스크톱 앱의 **설정 > Hooks**에서 이 키트의 hook 두 개를 한 번 신뢰하고 아래 IMPORTANT대로 확인한다. `~/.codex/config.toml`에 hook을 끄는 줄이 있으면 그 줄(파일 경로와 줄 번호)이 `주의:`로 나온다. `false`를 `true`로 고친다.
- **hook이 도는지 확인**: 새로 연 세션으로 본다. Claude Code는 세션을 끝내고, Codex는 대화하고 30분 넘게 지난 뒤 새 대화를 열면, 1분쯤 뒤 그날 일지(`10_Daily/Journal/<오늘> 세션.md`)에 줄이 생긴다([자동 기록](#자동-기록)).
- **로그인**: 요약 도구에 이미 로그인해 쓰고 있으면 따로 할 것이 없다([자동 기록](#자동-기록)의 첫 항목). Windows에서 Codex 앱만 쓰면(터미널 `codex` 없음) 안내에 앱의 실행 파일 경로와 로그인 명령이 나온다. 앱 로그인을 요약 실행이 같이 쓰는지는 아직 확인하지 못했으니, 손으로 한 번 돌린 뒤 `brain-dream.log`·`brain-journal.log`에 `로그인 필요`가 있을 때만 그 명령을 실행한다.
- **고르지 않은 에이전트**: 전에 설치한 에이전트를 이번에 빼면 그 에이전트의 hook 등록은 남고(그 에이전트 세션을 열 때도 hook이 돈다) 규칙 사본은 더 맞추지 않는다고 안내가 나온다. hook까지 빼려면 [지우기](#지우기)의 hook 등록 빼기(두 에이전트를 모두 뺀다)를 한 뒤 쓸 에이전트로 다시 설치한다.
- **직접 고칠 줄**: 옛 스타터로 만든 볼트 `AGENTS.md`의 고칠 줄이 나온다. Codex `$inbox`가 이미 같이 적힌 줄은 나오지 않는다([기존 설치 옮기기](#배운-규칙-원본)).
- **첫 규칙**: 옮길 옛 규칙이 없으면 원본이 아직 없어서 `sb rules add`가 `배운 규칙 원본이 없습니다`로 멈춘다. 안내에 나온 `… rules import` 명령으로 빈 원본부터 만든다([배운 규칙 원본](#배운-규칙-원본)).

> [!IMPORTANT]
> **Codex는 내가 신뢰한 hook만 실행한다.** 설치한 뒤 Codex 데스크톱 앱의 **설정 > Hooks**(영어 화면은 Settings > Hooks)에서 이 키트의 hook(명령에 `brain-lint-reminder.py`·`brain-dream.py`가 든 세션 시작 hook 두 개)을 한 번 신뢰해야 Codex 세션에서 일지·dream·`[brain]` 알림이 돈다. 신뢰를 묻는 창이 저절로 뜨지 않을 수 있고, 신뢰하기 전에는 아무 알림 없이 건너뛴다. 다시 설치해 hook 명령이 바뀌면(설치 끝에 안내가 나온다) 다시 신뢰해야 한다. 키트는 신뢰 기록(`~/.codex/config.toml`)을 대신 쓰지 않는다.
>
> 메뉴 위치는 Codex 공식 문서(Hooks)를 따랐다. CLI만으로 신뢰하는 방법은 확인하지 못했다. 공식 문서는 CLI에서 `/hooks`를 열라고 안내하지만, 시험한 CLI 0.171.0에는 hook 신뢰 명령이 없었고 그 뒤 버전은 시험하지 못했다. CLI만 쓰면 Codex 쪽 hook이 돌지 않을 수 있다. Claude Code도 설치했으면 Codex 대화는 Claude Code 세션을 시작할 때 일지에 따라잡히고 dream에도 들어간다(dream·일지에 넣을 대화로 `codex`를 골랐을 때).

**Codex hook을 신뢰했는지 보기**: Codex가 신뢰 기록을 남기는 `~/.codex/config.toml`에서 찾는다(시험한 Windows PC에서 본 형식이다).

```powershell
# Windows (PowerShell) — 줄이 나오면 신뢰 기록이 있다
Select-String -Path "$HOME\.codex\config.toml" -Pattern 'hooks.json:session_start'
```

```bash
# macOS / Linux
grep -n 'hooks.json:session_start' ~/.codex/config.toml
```

줄 끝은 `:<그룹 번호>:<handler 번호>']`다. 그룹 번호는 `~/.codex/hooks.json`의 `SessionStart` 목록에서 이 키트 그룹의 순서다(0부터 센다. 다른 도구의 hook이 없으면 0). 그 번호의 `:0`(`brain-lint-reminder.py`)·`:1`(`brain-dream.py`) 두 줄이 없으면 아직 신뢰하지 않은 것이다. 신뢰는 hook 명령 내용에도 묶여 있어서, 다시 설치해 명령이 바뀌었으면 줄이 있어도 다시 신뢰한다.

## 말로 부탁하기

AI 에이전트(스킬을 설치한 Claude Code나 Codex)에게 이렇게 말한다. 아래 폴더는 기본값이다.

| 이렇게 말하면 | AI가 하는 일 | 결과가 놓이는 곳 |
|---|---|---|
| "세컨드 브레인 만들어줘" | 만들 위치를 묻고 `sb init`으로 스타터 볼트를 만든 뒤, Obsidian 설정을 안내한다 | 지정한 폴더(기본 제안 `~/Documents/SecondBrain`) |
| "기존 볼트 연결해줘" | `sb setup`으로 볼트 경로를 저장한다. `AGENTS.md`가 없으면 예시를 보여 주고 넣을지 묻는다 | `~/.second-brain/config.json` |
| "오늘 노트 만들어줘" | 오늘 일일 노트가 없으면 템플릿으로 만들고, 이틀 넘게 남은 할 일을 알려 준다(복사하지 않는다) | `10_Daily/YYYY-MM-DD.md` |
| "할 일 추가해줘: ○○ 금요일까지" | 오늘 끝낼 일은 오늘 노트에 적는다. 마감이 오늘이 아니거나 며칠 걸리는 일은 관련 진행 중(`status: active`) 프로젝트 노트에 `- [ ] ○○ 📅 날짜`로 적는다(맞는 프로젝트가 없으면 오늘 노트에 📅와 함께) | 오늘 일일 노트 또는 `20_Projects/` |
| "볼트에 '○○' 프로젝트 만들어줘" | 프로젝트 노트를 만들고 목표·완료 조건, 영역(`area: "[[업무]]"` 형식), 마감(`due`)을 채운다 | `20_Projects/` |
| "메모해 둬: ○○" | 분류하지 않고 인박스에 새 노트로 적는다 | `00_Inbox/` |
| "인박스 정리해줘" | 메모를 하나씩 분류해 옮기고 연결한 뒤, "원래 이름 → 위치" 표로 보고한다 | 각 PARA 폴더. 여러 노트로 나누거나 기존 노트에 합친 원본은 `90_Archive/` |
| "주간 리뷰 해줘" | 이번 주(ISO 주차, 월~일) 일일 노트·새 노트·진행 중 프로젝트를 읽고 주간 노트를 쓴다. 2주 넘게 손대지 않은 프로젝트를 알려 준다 | `10_Daily/Weekly/YYYY-Www.md` |
| "이거 해결 기록 남겨줘" | 현상 → 원인 → 변경 → 검증 → 출처 순으로 쓴다. 증상과 원인 기제가 같은 기록에 사례를 더하고, 원인이 다르면 새 노트를 만들어 서로 링크한다 | `40_Resources/해결 기록/` |
| "참고 자료로 정리해줘" | 내 말로 요약하고 원본 링크를 단다 | `40_Resources/참고 자료/` |
| "[[노트]]에서 노트 정제해줘" | 다시 쓸 생각 하나당 영구 노트 하나를 만든다. 제목은 한 문장 주장, 출처 링크 필수 | `50_Notes/` |
| "볼트에서 ○○ 노트를 90_Archive로 옮겨줘" | 지우지 않고 보관 폴더로 옮긴다 | `90_Archive/` |
| "볼트 기준으로 ○○ 알려줘" | 볼트에서 찾아 근거 노트 링크와 함께 답한다. 없으면 "볼트에 없음"이라고 먼저 말한다 | (읽기만) |
| "전에 이거 해결한 적 있나" | 해결 기록부터 찾아 답한다 | (읽기만) |
| "기억해: ○○", "브레인에 넣어" | 지식·사실·결정이면 같은 주제 노트를 찾아 고치거나 맞는 폴더에 새로 쓴다. AI의 작업 방식에 대한 교정·규칙이면 `sb rules add`로 규칙 원본에 넣는다(Claude Code·Codex 지침 파일에 사본이 같이 들어간다) | 해당 노트, `99_System/브레인 로그.md`. 작업 규칙은 `99_System/배운 규칙.md` |
| (분석·비교·웹 조사 답 끝의) "브레인에 남길까요?"에 "응" | 같은 주제 노트를 찾아 고치거나 새로 쓰고 출처를 단다 | 해당 노트, `99_System/브레인 로그.md` |
| "세컨드 브레인 점검" | 색인을 다시 만들고 `sb lint`로 깨진 링크·고아·비밀정보·남은 `> 충돌:`을 찾아 형식 문제는 고친다. 낡은 내용·방치 프로젝트처럼 내가 정할 것은 고치지 않고 `00_Inbox/YYYY-MM-DD 점검 결과.md` 체크리스트로 남긴다 | `99_System/색인.md`, `99_System/브레인 로그.md`, `00_Inbox/` |
| `/inbox`, `/inbox 같이` (Claude Code) · `$inbox`, `$inbox 같이` (Codex) | 인박스를 나와 함께 정리하고, dream 규칙 제안은 번호별로 승인받아 반영하고, 점검 결과는 항목 ID별로 결정받아 볼트에 반영한다. `[brain]` 안내나 dream 제안 파일이 `/inbox`라고 해도 Codex에서는 `$inbox`로 부른다 | 각 폴더. 규칙은 `99_System/배운 규칙.md`(사본: 전역 `CLAUDE.md`·Codex `AGENTS.md`·프로젝트 메모리) |
| `/init-project [경로]` (Claude Code) · `$init-project [경로]` (Codex) | 코드 저장소를 읽기만 하고 저장소 노트를 만들거나 갱신한다 | `40_Resources/저장소/` |

AI는 매번 볼트의 `AGENTS.md`를 먼저 읽고 그 규칙을 따른다. 규칙이 서로 다르면 **사용자의 그때그때 지시 > `AGENTS.md` > `local.md` > 나의 판단 방식 노트 > 스킬 기본값** 순으로 따른다. 기록할 대상이 애매하면 쓰기 전에 먼저 묻고, 쓴 뒤에는 바꾼 파일을 점검한 실제 결과로 보고한다. 읽기만 했으면 `볼트 변경: 없음(읽기 전용)`이라고 적는다. 자세한 동작은 [docs/AI와-함께-쓰기.md](docs/AI와-함께-쓰기.md#요청별로-ai가-실제로-하는-일)에 있다.

## 폴더 구조

PARA(Tiago Forte의 분류법)에 영구 노트 폴더를 더한 구조다.

| 폴더 | 넣는 것 | 나가는 곳 |
|---|---|---|
| `00_Inbox/` | 빠르게 적은 메모, 링크, 생각. 분류 전 상태 | 정리 후 아래 폴더로 |
| `10_Daily/` | 일일 노트 `YYYY-MM-DD.md` | 그대로 보관 |
| `10_Daily/Weekly/` | 주간 리뷰 `YYYY-Www.md`(예: `2026-W42.md`) | 그대로 보관 |
| `10_Daily/Journal/` | 세션 일지 `YYYY-MM-DD 세션.md`(자동 기록 hook이 Claude Code·Codex 세션을 쓴다) | 그대로 보관 |
| `20_Projects/` | 끝나는 날이나 완료 조건이 있는 일 | 끝나면 `90_Archive/` |
| `30_Areas/` | 계속 관리하는 책임 영역(업무, 학습, 건강, 재무 등)과 `나의 판단 방식` | 그대로 유지 |
| `40_Resources/해결 기록/` | 해결한 문제의 현상·원인·변경·검증 | 그대로 유지 |
| `40_Resources/참고 자료/` | 주제별 참고 자료, 요약, 스니펫 | 그대로 유지 |
| `40_Resources/저장소/` | 코드 저장소 하나당 노트 하나(`/init-project`·`$init-project`) | 그대로 유지 |
| `50_Notes/` | 내 말로 정리한 생각 하나짜리 영구 노트 | 그대로 유지 |
| `90_Archive/` | 끝난 프로젝트, 쓰지 않는 노트, 정리가 끝난 인박스 원본 | — |
| `99_System/` | `Templates/`(노트 틀), `Routines/`(예약 실행용 프롬프트), `색인.md`(자동 생성 목록), `브레인 로그.md`(작업 기록), `배운 규칙.md`(AI 작업 규칙 원본) | — |

## 자동 기록

설치한 에이전트(Claude Code·Codex)에 hook이 등록되어 볼트에 기록을 쌓는다. hook 파일은 `~/.second-brain/hooks/`에 한 벌 있고 두 에이전트가 같이 쓴다. 저절로 쌓이는 것은 아래 셋뿐이고, 규칙은 내가 승인한 것만 들어간다.

| 언제 | 무엇을 | 어디에 |
|---|---|---|
| Claude Code 세션이 끝날 때. Codex 세션은 30분 넘게 조용해진 뒤 다음 세션(Claude Code·Codex)을 시작할 때 | 그 세션에서 한 일을 한 줄로 요약(`- HH:MM [프로젝트] 요약`, Codex 세션은 `[codex·폴더]`) | `10_Daily/Journal/YYYY-MM-DD 세션.md` |
| 하루 한 번(세션 시작 때). 7일마다 한 번 정리 제안도 | 대화에서 내가 AI를 교정하거나 선호를 밝힌 대목을 골라 규칙 **제안**(고를 것이 없으면 파일을 만들지 않는다). 규칙이 5개 이상이면 7일마다 합치기·고치기·빼기 **제안**(규칙 수는 Claude Code의 규칙 사본으로 센다) | `00_Inbox/YYYY-MM-DD dream 규칙 제안.md`, `00_Inbox/YYYY-MM-DD dream 규칙 정리 제안.md` → `/inbox`(`$inbox`)에서 승인한 것만 [규칙 원본](#배운-규칙-원본)으로 |
| 세션 시작 때 | 규칙 사본이 원본과 다르면 맞추고, dream 제안 대기·점검 결과 결정 대기·점검 7일 경과·요약용 로그인이 풀렸거나 곧 끝남을 하루 한 번 알림. 볼트 색인은 일지 따라잡기·대기열·dream 중 할 일이 있을 때(대개 1시간에 한 번) 다시 만든다 | `99_System/색인.md`, 세션 맥락의 `[brain]` 줄 |

- **요약 도구의 CLI와 로그인이 필요하다.** 요약 도구가 `claude`면 `claude -p --model haiku`(도구 없음)로 하므로 `claude` 명령(Claude Code CLI, PATH나 `~/.local/bin`)이 있어야 한다. 터미널에서 Claude Code에 로그인해 쓰고 있으면 따로 할 것이 없다. 데스크톱 앱이나 IDE에서만 로그인했다면 터미널에서 `claude auth login`을 한 번 한다(앱 로그인과는 따로다). 이 로그인은 쓰고 있어도 정해진 날에 끝난다(`claude auth status --text`의 `Sign-in ends`). 끝나기 며칠 전부터 `[brain]` 줄이 알려 주고, 매번 다시 하지 않으려면 아래 1년짜리 토큰을 둔다. `codex`면 `codex exec`(읽기 전용, 실행 기록을 남기지 않음, `~/.codex/config.toml`과 실행 규칙 파일은 읽지 않음)로 하므로 `codex` 명령(Windows는 Codex 앱에 든 실행 파일도 찾는다)이 있어야 한다. 로그인은 그대로 쓰지만 `config.toml`에서 바꾼 설정(MCP 서버, 다른 모델 제공자 등)은 요약에 쓰이지 않는다. Codex 앱이나 CLI에 로그인해 두었으면 대개 따로 할 것이 없다(앱 로그인을 요약 실행이 같이 쓰는지는 아직 실측하지 못했다). 로그인이 필요하다고 나오면 터미널에서 `codex login`을 한다. 터미널에 `codex`가 없으면(Windows에서 Codex 앱만 쓸 때) 설치가 `config.json`에 적어 둔 앱의 실행 파일로 한다.

  ```powershell
  # Windows (PowerShell) — 터미널에 codex 명령이 없을 때
  & (Get-Content "$HOME\.second-brain\config.json" -Raw -Encoding UTF8 | ConvertFrom-Json).codex_exe login
  ```

  **1년짜리 토큰(선택, 요약 도구가 `claude`일 때)**: 저장소 폴더의 터미널에서 아래 두 명령을 차례로 한다(Claude 유료 요금제 필요). 첫 명령이 토큰을 보여 주고, 두 번째 명령이 붙여 넣기를 기다린다. 위에 나온 토큰을 복사해 붙여 넣고 Enter를 두 번 누르면 한 번 불러 확인한 뒤 `~/.second-brain/claude-token`에 넣는다. 맞지 않으면 아무것도 바꾸지 않는다. 예전 버전을 쓰고 있었다면 [새 버전으로 올리기](#새-버전으로-올리기)부터 한다(예전 hook은 이 토큰을 모른다).

  ```text
  claude setup-token
  python tools/setup.py token
  ```

  Python 명령은 설치 때 쓴 것(`python`·`python3`·`py -3`)으로 바꾼다. 일지·dream 요약만 이 토큰을 쓰고, 토큰이 있으면 `ANTHROPIC_*` 환경 변수(API 키, 다른 주소)는 요약에 넘기지 않는다. 토큰은 비밀번호와 같으니 대화나 노트에 붙여 넣지 않는다. 새어 나갔으면 `claude setup-token`이 토큰과 함께 보여 준 주소에서 취소하고 새로 받는다. 환경 변수 `CLAUDE_CODE_OAUTH_TOKEN`은 hook이 쓰지 않는다(데스크톱 앱이 넣은 값과 가릴 수 없다). 그만 쓰려면 파일을 지운다. 그러면 터미널 로그인으로 돌아간다.

  요약 도구의 명령을 찾지 못하면 설치가 `실패:` 줄과 종료 코드 `3`으로 끝난다(나머지는 설치된 상태다). 그 명령을 설치해 PATH(`claude`는 `~/.local/bin`도 된다)에 두고 다시 설치하거나, 다른 에이전트도 쓰면 요약 도구를 그쪽으로 골라 다시 설치한다(예: `-ModelBackend codex -Model <이름>`, bash는 `--model-backend codex --model <이름>`). 로그인 전에는 대기열에 쌓였다가 로그인 뒤 처리되고, 로그인이 풀리면 `[brain]` 줄이 알려 준다.
- **대화 일부가 요약 모델로 간다.** 사람이 친 말과 AI의 글(도구 결과 제외)이 비밀정보 패턴을 가린 뒤 요약 도구의 계정으로 간다(`claude`는 Anthropic, `codex`는 OpenAI). 사용량도 그 계정에서 쓴다. 볼트에 쓰기 직전에 요약과 dream 제안에서도 비밀정보 패턴을 한 번 더 가린다. 남은 위험: `codex exec`는 도구를 쓰는 Codex 에이전트라서 대화 발췌에 섞인 지시를 따라 이 PC의 파일을 읽어(쓰기는 못 한다) 요약에 넣을 수 있고, 패턴에 맞지 않는 내용은 그대로 볼트에 남는다(`claude`는 도구 없이 돈다). 일지·dream 파일은 볼트 노트라 볼트를 백업하면 함께 올라간다. 빼고 싶은 작업 폴더는 `~/.second-brain/config.json`의 `journal_exclude`에 적는다.
- **어느 대화가 들어가나**: 설치 때 고른 대로다(`config.json`의 `dream_sources`·`journal_sources`). 기본은 설치한 에이전트 전부라서 Claude Code만 설치하면 Claude Code 대화만, Codex만 설치하면 Codex 대화만, 둘 다면 둘 다 일지·dream에 들어간다. 예전 버전은 Claude Code만 설치해도 Codex 세션을 일지에 넣었다. 지금은 Claude Code만 다시 설치하면 Codex 세션이 일지에서 빠지니, Codex 세션도 남기려면 설치할 때 Codex도 고른다. Codex 기록은 `~/.codex`에서 읽기만 한다.
- **hook이 도는지 확인**: 설치한 뒤 새로 연 세션으로 본다(설치 전부터 열려 있던 세션은 시작할 때 읽은 예전 hook 설정을 쓴다). 대화는 몇 번 주고받는다(새 대화가 1KB 미만인 세션은 일지에 남지 않는다). Claude Code는 `/hooks`에서 등록을 보고, 그 세션을 끝낸 뒤 1분쯤 지나 `10_Daily/Journal/<오늘> 세션.md`에 줄이 생기면 된다. Codex는 hook이 도는지(신뢰했는지)부터 빨리 볼 수 있다: 그날 dream이 아직 돌지 않았으면(그 PC에서 그날 처음 연 세션이면) Codex에서 새 대화를 열고 1분쯤 뒤 `~/.second-brain/hooks/brain-dream.log`에 그날의 새 줄(`daily:` 등)이 생긴다. 일지 줄은 대화하고 30분 넘게 지난 뒤 Codex에서 새 대화를 열면 1분쯤 뒤 그날 일지에 `[codex·폴더]`로 붙는다(따라잡기는 1시간에 한 번까지라, 방금 다른 세션을 열었으면 다음 기회에 붙는다). 생기지 않으면 `~/.second-brain/hooks/`의 `brain-journal.log`·`brain-dream.log`를 보고(`로그인 필요`면 CLI 로그인), Codex면 hook 신뢰부터 확인한다.
- **손으로 한 번 돌리기**: hook이 끝내 안 돌 때나 바로 확인하고 싶을 때, 세션 시작 hook이 하는 일(일지 따라잡기와 대기열 요약, 하루 한 번 dream, 색인)을 기다렸다가 끝까지 한다. 할 일이 없으면(오늘 dream이 이미 돌았고, 1시간 안에 따라잡기를 했고, 대기열도 비어 있으면) 바로 끝난다. Python 명령은 설치 때 쓴 것(`python`·`python3`·`py -3`)으로 바꾼다.

  ```bash
  # macOS / Linux / Windows Git Bash (Windows Git Bash에서는 python3 대신 python)
  DREAM_SYNC=1 python3 ~/.second-brain/hooks/brain-dream.py < /dev/null
  ```

  ```powershell
  # Windows (PowerShell) — 끝나면 DREAM_SYNC 를 지운다
  $env:DREAM_SYNC=1; $null | python "$HOME\.second-brain\hooks\brain-dream.py"; Remove-Item Env:DREAM_SYNC
  ```

  입력을 비워(`< /dev/null`, `$null |`) 넘기지 않으면 hook이 입력을 기다리며 멈춰 있다. PowerShell 창에 `DREAM_SYNC`가 남아 있으면 그 창에서 연 Claude Code·Codex의 세션 시작이 hook을 기다리느라 늦어진다. 결과는 볼트와 `~/.second-brain/hooks/brain-dream.log`에서 본다. 손으로 돌려서 되면 hook 실행(등록, Codex 신뢰)을 다시 본다.
- 자세한 동작·보내는 내용·바뀌는 파일은 [docs/AI와-함께-쓰기.md](docs/AI와-함께-쓰기.md#자동-기록-hook)에 있다.

## 배운 규칙 원본

AI 작업 규칙은 볼트 안 파일 하나 `99_System/배운 규칙.md`에 모은다. dream 제안을 `/inbox`(Codex는 `$inbox`)에서 승인한 것과, 대화 중에 "기억해"로 직접 준 작업 규칙이 여기에 들어간다. 설치한 에이전트의 지침 파일에는 사본이 들어가서 Claude Code와 Codex가 같은 규칙을 쓰고, 같은 볼트를 쓰는 다른 PC도 같은 규칙을 쓴다.

**왜 원본 하나 + 사본 두 개인가**(공용 `AGENTS.md` 하나로 합치지 않는 이유): 두 에이전트가 함께 읽는 전역 지침 파일이 없어서다. Claude Code는 `AGENTS.md`를 프로젝트(작업 폴더)에서만, 그것도 설정의 "Project instructions"로 켰을 때만 읽는다(Claude Code 문서의 CLAUDE.md와 AGENTS.md 설명). 모든 프로젝트에 통하는 Claude Code 전역 지침은 그대로 `~/.claude/CLAUDE.md`다. Codex의 전역 지침은 `CODEX_HOME`(기본 `~/.codex`)의 `AGENTS.md`(비어 있지 않은 `AGENTS.override.md`가 있으면 그 파일) 하나이고, 다른 파일을 불러오는 문법이 없다. 이 키트는 프로젝트 폴더의 파일은 건드리지 않고 두 전역 파일만 고친다. 그래서 규칙은 볼트의 원본 하나에 모으고, 두 전역 파일에는 같은 내용의 사본을 넣는다.

| 사본 | 위치 | 내용 |
|---|---|---|
| Claude Code 전역 | `~/.claude/CLAUDE.md`의 `<!-- brain:rules:start -->` ~ `<!-- brain:rules:end -->` | 전역 규칙 `- [Lnn] 문구` |
| Claude Code 프로젝트 | `~/.claude/projects/<폴더>/memory/`의 메모리 파일(`source: dream`)과 같은 폴더 `MEMORY.md`의 한 줄 | 프로젝트 규칙 `[Pnn]` |
| Codex | `~/.codex/AGENTS.md`(비어 있지 않은 `AGENTS.override.md`가 있으면 그 파일)의 같은 구역 | 전역 규칙과 `## 프로젝트별 규칙`(`- [P01] (shop-web에서만) 문구`) |

- **사본은 고치지 않는다.** 구역 안을 손으로 고치면 다음 세션 시작 때 원본대로 되돌아간다(고친 사본은 `~/.second-brain/state/rules-backup/`에 남는다). 구역 밖(`# Second Brain` 안내 등)은 내 것이라 키트가 건드리지 않는다. 다만 표식이 없는 옛 `CLAUDE.md`는 처음 옮길 때 규칙 구역이 넓게 잡힌다(아래 기존 설치 옮기기).
- **원본은 Obsidian에서 고쳐도 된다.** 형식을 지킨다: `## 전역` 아래 `- [L01] 문구`, `## 프로젝트 <이름>` 아래 `<!-- key: <폴더> -->`와 `- [P01] 문구`. 규칙 아래 하위 줄은 들여쓴(스페이스 두 칸 이상이나 Tab 하나 — Obsidian은 목록을 Tab 키로 들여쓰면 탭을 넣는다) `- 이유:`·`- 적용:`·`- 출처:`·`- file:` 넷만 쓴다(키트가 원본을 다시 쓸 때는 스페이스 두 칸으로 맞춘다). 절 제목(`## 전역`, `## 프로젝트 <이름>`)과 맨 위 `# 배운 규칙 (dream)`·`<!-- dream-last-id: N -->`·`<!-- dream-last-pid: N -->` 줄은 글자 그대로 두고 끝에 공백도 붙이지 않는다. frontmatter(Obsidian이 더한 `updated`·`aliases` 등)는 키트가 원본을 다시 써도 그대로 남는다. 모르는 줄이 있으면 `sb rules check`·`sync`가 줄 번호와 함께 `알 수 없는 줄`로 알리고 사본을 하나도 쓰지 않는다. 전역 규칙은 30줄까지이고, 지운 번호는 다시 쓰지 않는다.
- 처음 쓰는데 옮길 옛 규칙도 없으면 원본이 아직 없어서 `sb rules add`가 `배운 규칙 원본이 없습니다`로 멈춘다. `sb rules import`를 한 번 실행해 빈 원본을 만든 뒤 다시 넣는다(`/inbox`(`$inbox`)·"기억해"에서는 AI가 이렇게 한다). 같은 볼트를 쓰는 다른 PC가 이미 원본을 만들었는데 볼트 동기화가 아직이면 만들지 말고 동기화가 끝난 뒤에 넣는다(두 원본이 부딪혀 충돌 사본이 생긴다).

**명령**(`sb` = `python <스킬 폴더>/scripts/sb.py`):

| 명령 | 하는 일 |
|---|---|
| `sb rules path` | 원본 경로 |
| `sb rules list` | 규칙 목록(`- [ID] 문구`) |
| `sb rules add --scope global "<규칙>"` | 전역 규칙 추가("기억해"가 쓰는 명령). 프로젝트 규칙은 `--scope project --key <폴더> --label <이름>`(아래). 번호·출처를 달고 비밀정보·같은 규칙을 거른 뒤 사본까지 맞춘다 |
| `sb rules sync` | 사본을 원본대로 다시 쓴다(바뀌는 파일은 먼저 백업) |
| `sb rules check` | 사본이 원본과 같은지, 번호가 겹치거나 같은 문구가 두 줄인지 본다(고치지 않는다. 다르면 종료 코드 1) |
| `sb rules import` | 옛 설치의 규칙을 원본으로 옮긴다(원본이 이미 있으면 하지 않는다). 옮길 것이 없으면 빈 원본을 만든다 |

- **프로젝트 규칙의 `--key`**: `<폴더>`는 경로가 아니라 `~/.claude/projects/` 아래 그 프로젝트의 폴더 이름이다. 프로젝트 실제 경로에서 영문·숫자가 아닌 글자를 모두 `-`로 바꾼 것이다(예: `C:\work\shop-web` → `C--work-shop-web`). Codex만 써서 그 폴더가 없어도 같은 규칙으로 만든 이름을 쓴다(나중에 Claude Code를 더해도 맞는다). 경로(`\`·`/`·`:`가 든 값)를 넣으면 `sb rules add`가 원본에 쓰기 전에 멈춘다(종료 코드 1, 설치한 에이전트와 상관없이). Obsidian에서 원본을 고치다 `<!-- key: … -->` 줄에 경로를 넣으면 Claude Code 사본 맞추기와 세션 시작 때 확인이 멈추니, 그 줄을 폴더 이름으로 고친 뒤 `sb rules sync`를 한다.
- **프로젝트 규칙의 `--label`**: 원본에 그 key의 절(`<!-- key: <폴더> -->`가 있는 `## 프로젝트 <이름>`)이 이미 있으면 그 이름을 그대로 쓴다(옛 규칙을 옮긴 절은 이름이 key와 같다. `sb rules list --plain`이 `[프로젝트 <이름>]`으로 보여 준다). 다른 이름을 주면 같은 프로젝트 절이 둘 생기고 Codex 사본에 한 프로젝트가 두 이름으로 나온다.

**기존 설치 옮기기**: 예전 버전은 규칙을 전역 `CLAUDE.md`의 `# 배운 규칙 (dream)` 절과 `source: dream` 프로젝트 메모리에 바로 썼다. 저장소를 새 버전으로 바꾼 뒤(`git pull` 또는 새 ZIP) 설치 스크립트를 다시 실행하면 원본으로 옮긴다. 에이전트의 도구 셸에서 실행하면 묻지 않고 바로 옮기니, 대화형 터미널에서 실행해 `바뀔 것:`을 보고 승인한다.

- 볼트에 원본이 없으면 `CLAUDE.md`의 `[Lnn]` 줄과 `dream-last-id`, `source: dream` 메모리 파일(파일 이름은 그대로)을 원본에 옮기고 사본을 원본대로 맞춘다. `[Lnn]` 줄과 메모리 파일의 `description:` 줄은 글자 하나 바뀌지 않는다(규칙 효과를 판정하는 도구가 이 두 가지를 읽는다).
- **`# 배운 규칙 (dream)` 절은 통째로 규칙 구역이 된다.** 표식(`<!-- brain:rules:start -->`)이 없는 옛 `CLAUDE.md`는 `# 배운 규칙 (dream)` 줄부터 다음 `# ` 제목(없으면 `<!-- brain:end -->`) 앞까지가 규칙 구역으로 바뀐다. 그 뒤의 내 절(예: `# 내 메모`)은 글자 그대로 남는다. 그 절 안, 곧 제목과 다음 `# ` 제목 사이에 규칙 말고 내가 넣은 줄(메모)이 있으면 사라지니, 설치 전에 다른 `#` 절이나 `<!-- brain:end -->` 밖으로 옮겨 둔다.
- **바뀌기 전 파일**은 `~/.second-brain/state/rules-backup/`에 `<날짜시각>-CLAUDE.md`처럼 남는다(설정 파일의 `.bak-<날짜시각>`과 따로다). 옮기기 전으로 되돌릴 때 쓰니 지우지 않는다([지우기](#지우기)).
- 같은 볼트를 쓰는 다른 PC가 이미 옮겼으면 옮기지 않고 이 PC의 사본을 원본대로 맞춘다. 이 PC의 옛 형식(표식 없는) `CLAUDE.md`에만 있고 원본에 없는 규칙 줄은 바꾸기 전에 `바뀔 것:`과 `마무리 안내:`에 보여 주고 백업을 남긴다. 계속 쓸 규칙이면 `sb rules add`로 원본에 넣는다. 이미 표식이 있는 사본에만 있는 줄은 다른 PC에서 뺀 규칙이거나 손으로 고친 사본이라 보여 주지 않고 원본대로 맞춘다(백업은 남는다). 이 PC에만 있던 `source: dream` 프로젝트 메모리는 원본으로 옮기지도, 목록으로 보여 주지도 않는다(지우지 않으니 이 PC의 Claude Code만 계속 읽는다). 다른 PC에서도 쓸 규칙이면 `sb rules add --scope project …`로 원본에 넣는다.
- `source: dream`이 없는 feedback 메모리("기억해"로 직접 남겼던 것 등)는 옮기지 않는다. 설치 끝에 목록과 원본에 넣는 `sb rules add` 명령을 보여 준다.
- 내가 쓴 파일은 고치지 않고 바꿀 줄만 `직접 고칠 줄`로 보여 준다(파일 경로와 줄 번호): 볼트 `AGENTS.md`의 옛 스타터 문구(`/inbox`를 Claude Code 전용으로 말하는 줄, "기억하기" 2번, "자동 기록과 승인"의 규칙 반영 줄), 전역 `CLAUDE.md` 규칙 구역 밖에서 "기억해"를 다루는 줄, 볼트 `30_Areas/나의 판단 방식.md`의 "기억해"·"프로젝트 메모리" 줄. 편집기로 열어 지금 방식(규칙은 원본, "기억해"는 `sb rules add`)에 맞게 고친다.
  - 볼트 `AGENTS.md`는 [스타터 AGENTS.md](skills/second-brain/assets/starter-vault/AGENTS.md)처럼 `/inbox`(Claude Code)·`$inbox`(Codex)로 고친다. 줄에 `$inbox`가 이미 같이 적혀 있으면(`Claude Code /inbox 또는 Codex $inbox`) 맞는 줄로 보고 보여 주지 않는다.
  - "기억하기" 2번이 "그 에이전트의 메모리·지침 파일에 둔다"이면 스타터 AGENTS.md의 "기억하기" 2번 문구(규칙 원본 `99_System/배운 규칙.md`에 `sb rules add`로 넣는다)로 바꾼다. 볼트 `AGENTS.md`가 스킬보다 우선하므로, 그대로 두면 "기억해"로 준 작업 규칙이 원본이 아니라 그 에이전트의 메모리·지침 파일로 가서 다른 에이전트·다른 PC에 들어가지 않는다. 같은 파일 "자동 기록과 승인"의 `규칙 반영(에이전트 지침 파일·이 파일, …)`도 스타터처럼 규칙 원본을 가리키게 바꾼다.
  - 전역 `CLAUDE.md`의 `# Second Brain` 안내(구역 밖)는 "기억해" 줄만 보여 준다. 옛 안내의 `(Codex 세션은 다음 Claude Code 세션을 시작할 때)`나 `/inbox`만 말하는 줄은 [tools/brain-claude-md.md](tools/brain-claude-md.md)와 비교해 고친다.

## 여러 PC와 macOS

**PC 여러 대에서 볼트 하나를 쓸 때**(Obsidian Sync·Git·클라우드 폴더로 볼트를 맞춰 두는 경우)

- PC마다 키트를 설치하고 같은 볼트를 고른다. 볼트 경로는 PC마다 달라도 된다(각 PC의 `~/.second-brain/config.json`에 있다). hook·상태·대기열(`~/.second-brain/`)과 에이전트 지침 파일은 PC마다 따로다.
- **모든 PC를 같은 버전으로 올린다.** 옛 버전이 남은 PC의 `/inbox`는 승인한 규칙을 원본이 아니라 그 PC의 `CLAUDE.md`(프로젝트 규칙은 그 PC의 프로젝트 메모리)에만 쓴다. 그 PC를 나중에 새 버전으로 설치하면 그 규칙은 '이 PC에만 있던 규칙'으로 빠진다(설치 끝에 보여 준다. 계속 쓸 규칙이면 `sb rules add`로 원본에 넣는다).
- 규칙 원본이 볼트에 있어서 PC A에서 승인한 전역 규칙(`[Lnn]`)이 PC B에도 들어간다. B는 다음 세션을 시작할 때 B의 사본을 원본대로 맞춘다. Codex 사본에는 프로젝트 규칙(`[Pnn]`)도 그대로 들어간다.
- **프로젝트 규칙(`[Pnn]`)은 Claude Code에서는 프로젝트 경로에 묶인다.** Claude Code 사본은 `~/.claude/projects/<key>/memory/`에 쓰고, key는 프로젝트의 실제 경로로 만든 폴더 이름이다. PC마다 저장소 경로가 다르면(사용자 폴더 이름이 다를 때, Windows와 macOS 사이) 다른 PC에서는 Claude Code가 읽지 않는 폴더에 메모리가 생기고 그 규칙은 들어가지 않는다. 그 PC에서도 쓰려면 그 PC의 폴더 이름으로 한 번 더 넣는다: `sb rules add --scope project --key <그 PC의 폴더 이름> --label <같은 이름> "<규칙>"`(Codex 사본에는 같은 규칙이 두 줄로 보인다).
- 두 PC가 볼트를 맞추기 전에 각자 규칙을 더하면 같은 번호가 두 번 생길 수 있다. 세션 시작 때 `[brain] 규칙 번호 중복`·`같은 규칙 두 줄`로 알리기만 하고 고치지는 않으니, Obsidian에서 원본을 고친 뒤 `sb rules sync`를 한다. 동기화 도구가 만든 충돌 사본(이름에 `conflict` 등이 붙은 파일)은 원본으로 읽지 않으니, 내용을 원본에 합친 뒤 지운다. Git으로 맞추다 원본에 충돌 표시(`<<<<<<<` 줄)가 남으면, 지울 때까지 `sb rules check`가 오류를 내고 사본을 맞추지 않는다.
- 일지(`10_Daily/Journal/<날짜> 세션.md`)·dream 제안(`00_Inbox/<날짜> dream 규칙 제안.md`)·색인(`99_System/색인.md`)도 두 PC가 같은 파일에 쓴다. 볼트를 맞추기 전에 두 PC가 쓰면 이 파일들에도 충돌 사본(Git이면 충돌 표시)이 생길 수 있다. 내용을 합친 뒤 충돌 사본은 지운다. 색인은 합치지 않아도 된다: 세션 시작 hook이 할 일이 있을 때(대개 1시간에 한 번) 다시 만들고, 바로 고치려면 `sb index`로 다시 만든다.
- 옛 설치를 옮길 때는 한 PC에서 먼저 설치해 원본을 만들고, 볼트가 다른 PC에 맞춰진 뒤 그 PC에 설치한다.

**macOS**

- `bash install.sh`로 설치한다. 질문과 옵션은 Windows와 같다(`--yes`, `--agents claude,codex` 등). Python은 `python3`를 쓰고 hook도 `python3`로 돈다. Codex hook 명령에는 설치 때 PATH에서 찾은 `python3`의 절대 경로(예: `/opt/homebrew/bin/python3`, 링크를 풀지 않은 경로라 Homebrew가 Python을 올려도 맞다)를 적는다. Codex 데스크톱 앱은 터미널보다 좁은 PATH로 hook을 돌릴 수 있어서다. 예전 버전으로 설치했던 Mac은 다시 설치하면 명령이 바뀌어 Codex hook을 다시 신뢰한다.
- 처음 쓰는 Mac에서 `python3 --version`이 명령어 라인 개발자 도구 설치 창을 띄우면, 설치를 마친 뒤 `bash install.sh`를 다시 실행한다(그 전에는 설치 스크립트가 `Python 3.9+ not found as python`처럼 엉뚱한 이름으로 멈출 수 있다).
- 볼트를 `~/Documents`·`~/Desktop`·iCloud Drive 같은 곳에 두면 macOS가 터미널(과 그 아래에서 도는 hook)의 폴더 접근을 물을 수 있다. 허용해야 hook이 볼트에 쓴다(시스템 설정 > 개인정보 보호 및 보안 > 파일 및 폴더). 실제 Mac에서는 확인하지 못했다.
- Codex 데스크톱 앱만 쓰고 터미널 `codex` 명령이 없으면 요약 도구 `codex`가 실행 파일을 찾지 못한다(macOS 앱 안의 실행 파일 위치는 아직 확인하지 못해 자동으로 찾지 않는다). `codex`를 PATH에 두거나 `~/.second-brain/config.json`의 `"codex_exe"`에 실행 파일 경로를 적고 설치를 다시 실행한다. Windows는 Codex 앱 설치 폴더(`%LOCALAPPDATA%\OpenAI\Codex\bin\`)에서 가장 최근 것을 찾는다.
- macOS는 GitHub Actions(`macos-latest`)가 시험과 임시 홈 폴더 설치(`install.sh --all --yes`)를 돌리도록 해 두었다. 실제 Mac에서 Claude Code·Codex와 함께 돌려 보지는 않았다.

## 함께 쓰는 키트: rsi-kit

[rsi-kit](https://github.com/yoyowasi/rsi-kit)은 내가 승인한 작업 규칙이 같은 교정을 실제로 줄였는지 재는 평가 도구다. 이 키트 위에 더 설치해 쓴다.

- **이 키트를 먼저 설치하고 볼트를 연결한다.** rsi-kit은 이 키트의 규칙 원본(`99_System/배운 규칙.md`)과 dream → `/inbox`(Codex는 `$inbox`) 흐름을 그대로 쓴다.
- 판정 결과는 볼트 인박스에 `<날짜> dream 규칙 효과 판정.md`로 들어오고, dream 제안처럼 `/inbox`(`$inbox`)에서 본다. 번호가 붙은 `빼기` 제안만 승인받아 규칙 원본에 반영하고, 나머지 절은 보여 주기만 한다.
- 설치·사용법은 rsi-kit 저장소의 README를 따른다.

## 지우기

자동 기록을 끄려면 저장소 폴더에서 hook 등록을 뺀다(저장소 폴더가 없으면 다시 내려받아 그 폴더에서 실행한다). Claude Code `settings.json`과 Codex `hooks.json`에서 이 키트의 hook만 빼고, 다른 설정과 다른 도구의 hook은 그대로 둔다. 바꾸기 전 원본은 `.bak-<날짜시각>`으로 남고, 파일은 지우지 않는다.

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy Bypass -File install.ps1 -Remove
```

```bash
# macOS / Linux
bash install.sh --remove
```

- Codex `hooks.json`에서 이 키트 그룹 뒤에 다른 도구의 hook 그룹이 있었으면 번호가 당겨져 그 도구의 Codex 신뢰가 풀릴 수 있다. 출력에 `주의:`가 나오면 Codex에서 그 도구의 hook을 다시 신뢰한다.
- 끝에 `남은 것`으로 직접 지울 위치가 나온다. hook 등록을 뺀 뒤에 지운다(먼저 지우면 세션 시작 때 없는 파일을 실행하려 한다). 같은 이름의 다른 스킬을 쓰고 있지 않은지 먼저 확인하고, 설치한 에이전트의 줄만 실행한다.
- **`~/.second-brain/state/`는 지우기 전에 안을 본다.** 아직 요약하지 못한 일지 대기열과 함께 규칙 사본 백업(`rules-backup/`, 옛 설치를 옮기기 전 `CLAUDE.md` 등)과 `/inbox`(`$inbox`)가 빼면서 옮겨 둔 메모리(`removed-memory/`)가 있다. 여기 있는 것이 유일한 사본일 수 있으니, 필요하면 다른 곳으로 옮긴 뒤 지운다. 아래 명령은 state를 따로 한 줄로 두었다.

```powershell
# Windows (PowerShell)
Remove-Item -Recurse "$HOME\.second-brain\hooks"
# 1년짜리 토큰을 넣어 두었을 때(파일을 지워도 토큰은 살아 있다. 더 쓰지 않으면 claude setup-token이 보여 준 주소에서 취소한다)
Remove-Item "$HOME\.second-brain\claude-token"
# 대기열·규칙 백업(rules-backup)·옮긴 메모리(removed-memory)까지 지울 때만(필요한 것을 옮긴 뒤에)
Remove-Item -Recurse "$HOME\.second-brain\state"
# Claude Code에 설치했을 때
Remove-Item -Recurse "$HOME\.claude\skills\inbox", "$HOME\.claude\skills\init-project"
Remove-Item -Recurse "$HOME\.claude\skills\second-brain"   # 스킬까지 모두 지울 때
# Codex에 설치했을 때
Remove-Item -Recurse "$HOME\.agents\skills\inbox", "$HOME\.agents\skills\init-project"
Remove-Item -Recurse "$HOME\.agents\skills\second-brain"   # 스킬까지 모두 지울 때
# 예전 버전이 hook을 두던 곳(있을 때만)
Remove-Item "$HOME\.claude\hooks\brain_common.py", "$HOME\.claude\hooks\brain-*.py", "$HOME\.claude\hooks\brain-*.log"
```

```bash
# macOS / Linux / Windows Git Bash
rm -rf ~/.second-brain/hooks
# 1년짜리 토큰을 넣어 두었을 때(파일을 지워도 토큰은 살아 있다. 더 쓰지 않으면 claude setup-token이 보여 준 주소에서 취소한다)
rm -f ~/.second-brain/claude-token
# 대기열·규칙 백업(rules-backup)·옮긴 메모리(removed-memory)까지 지울 때만(필요한 것을 옮긴 뒤에)
rm -rf ~/.second-brain/state
# Claude Code에 설치했을 때
rm -rf ~/.claude/skills/inbox ~/.claude/skills/init-project
rm -rf ~/.claude/skills/second-brain   # 스킬까지 모두 지울 때
# Codex에 설치했을 때
rm -rf ~/.agents/skills/inbox ~/.agents/skills/init-project
rm -rf ~/.agents/skills/second-brain   # 스킬까지 모두 지울 때
# 예전 버전이 hook을 두던 곳(있을 때만)
rm -f ~/.claude/hooks/brain_common.py ~/.claude/hooks/brain-*.py ~/.claude/hooks/brain-*.log
```

- 전역 `~/.claude/CLAUDE.md`와 Codex `~/.codex/AGENTS.md`(`AGENTS.override.md`에 넣었으면 그 파일)의 `<!-- brain:start -->` ~ `<!-- brain:end -->` 구역은 내가 손본 안내와 규칙 사본이 들어 있어 자동으로 지우지 않는다. 필요 없으면 편집기로 그 구역을 지운다. 규칙 원본 `99_System/배운 규칙.md`는 볼트 노트라 그대로 남는다.
- `~/.second-brain/`의 `config.json`·`local.md`(볼트 경로·개인 설정)와 볼트의 노트(세션 일지·dream 제안 포함)는 지우지 않는다. Antigravity에 설치했다면 `~/.gemini/config/skills/second-brain`도 지운다.

## 안전 원칙

- **비밀정보를 적지 않는다.** 비밀번호·토큰·API 키·개인 식별번호는 노트에 쓰지 않는다. AI는 쓰기 전에 걸러 `[비밀정보 제거됨]`으로 바꾸고, `sb lint`가 의심 문자열을 찾아 준다. 규칙 원본에 넣는 `sb rules add`도 같은 검사로 거부한다.
- **노트 제목에 비밀 파일 단어를 쓰지 않는다.** 이름에 토큰·비번·비밀번호·password·passwd·token·secret·credential이 든 파일은 비밀정보가 들었을 수 있어 AI와 `sb.py`가 열지 않고 건너뛴다. 그래서 `sb new`는 이런 단어가 든 제목을 거부하고 다른 말을 쓰라고 알려 준다(예: `토큰` → `인증`). 영어 단어는 단어 단위로 본다(`API token`은 거부, `Tokenizer`는 통과). 한국어는 글자가 붙어 있어도 걸린다(`토큰화`도 거부).
- **백업 저장소는 private으로.** 볼트를 git으로 백업하면 쓴 내용이 그대로 원격으로 나간다. 볼트 백업 저장소는 반드시 private으로 만들고, 공개 저장소인 이 키트와 섞지 않는다.
- **노트는 지우지 않고 보관한다.** 필요 없어진 노트는 `90_Archive/`로 옮긴다. `sb new`는 같은 이름의 노트가 볼트 어디에든 있으면 만들지 않는다(덮어쓰기 없음). 대소문자만 다른 이름도 같은 이름으로 본다.
- **AI는 볼트 안에서만 쓴다.** 볼트 밖 폴더의 내용은 내가 허용하고 지정할 때만 읽는다. `sb.py`는 내용 읽기를 볼트와 `read_outside`로 제한하며, `lint`의 링크 확인에는 상위 Obsidian 노트의 이름만 색인한다. 순회 중 연결 폴더는 건너뛰고 제외 규칙은 별칭·실제 경로에 모두 적용한다. 하드링크·bind mount는 경로로 구분할 수 없어 차단 범위 밖이다. 볼트의 git commit·push는 내가 요청할 때만 한다.
- **남의 설정은 덧붙이기만 한다.** 설치는 `settings.json`·`hooks.json`에 이 키트의 hook만 더하고(다른 도구의 hook은 내용·순서 그대로), `CLAUDE.md`·`AGENTS.md`에는 `<!-- brain:start -->` 구역을 한 번 더한 뒤로는 그 안의 규칙 사본 구역만 다시 쓴다. Codex `config.toml`(hook 신뢰 기록)은 고치지 않는다.
- **개인 설정은 저장소 밖에 둔다.** `config.json`(볼트 경로)과 `local.md`(개인 설정)는 `~/.second-brain/`에 있고 Claude Code·Codex 설치가 함께 쓴다. 이 키트 저장소의 `.gitignore`는 실수로 저장소 안에 만든 `config.json`·`local.md`와 `.claude/`·`.obsidian/`·`.trash/`·`.env*`·`*.pem`·`*.key`·`*.log`가 올라가지 않게 막는다. 볼트를 git으로 백업할 때는 볼트 저장소의 `.gitignore`를 따로 만든다.

## 저장소 구성

| 경로 | 내용 |
|---|---|
| `README.md` | 이 문서 |
| `docs/세컨드-브레인-만들기.md` | 입문 가이드: 준비물부터 첫 주 리듬까지 |
| `docs/AI와-함께-쓰기.md` | 스킬 설치·연결·개인 설정, 요청별 동작, 자동 루틴, 자동 기록, `sb.py` 명령 참고 |
| `install.ps1`, `install.sh` | 설치 스크립트(Windows / macOS·Linux): Python을 찾아 `tools/setup.py`를 실행한다 |
| `skills/second-brain/SKILL.md` | AI 에이전트가 읽는 스킬 본문 |
| `skills/second-brain/references/` | 기록하기(`capture.md`)·찾기(`search.md`) 세부 절차 |
| `skills/second-brain/scripts/sb.py`, `sb_rules.py` | 보조 도구: 볼트 만들기·연결, 날짜, 템플릿 채우기, 할 일·태그·링크 점검, 규칙 원본과 사본(`sb rules`) |
| `skills/second-brain/local.example.md` | 개인 설정 `local.md`의 예시. `~/.second-brain/local.md`로 복사해 쓴다 |
| `skills/second-brain/assets/starter-vault/` | 스타터 볼트: `AGENTS.md`, `Home.md`, 템플릿, 루틴 프롬프트 |
| `skills/inbox/`, `skills/init-project/` | 직접 부르는 스킬: 인박스·dream 제안 승인·점검 결과 결정(Claude Code `/inbox`, Codex `$inbox`), 저장소 노트(`/init-project`, `$init-project`) |
| `hooks/` | 자동 기록 hook(Claude Code·Codex 공용): 세션 일지(`brain-journal.py`), dream·일지 따라잡기·색인(`brain-dream.py`), 안내 줄·규칙 사본 확인(`brain-lint-reminder.py`), 공용 코드(`brain_common.py`) |
| `tools/setup.py` | 설치 질문·바뀔 것 보여 주기·적용·옛 규칙 옮기기·제거(설치 스크립트가 부른다) |
| `tools/claude_setup.py`, `tools/brain-claude-md.md` | Claude Code 쪽 설치 부품(스킬·hook 복사, `settings.json`·`CLAUDE.md` 고치기)과 `CLAUDE.md`에 더하는 구역 |
| `tools/codex_setup.py`, `tools/brain-agents-md.md` | Codex 쪽 설치 부품(`~/.agents/skills` 복사, `hooks.json`·`AGENTS.md` 고치기)과 `AGENTS.md`에 더하는 구역 |
| `LICENSE` | MIT 라이선스 |

테스트: 저장소 루트에서 `python -m unittest discover -s tests -v`를 실행한다(표준 라이브러리만 사용, macOS·Linux는 `python3`). `sb.py`·규칙 원본 시험, 설치 시험(임시 폴더의 가짜 `~/.claude`·`~/.codex`, 질문 흐름), hook 시나리오(`tests/brain_hooks_scenario.py`를 별도 프로세스로, 가짜 모델·합성 대화 기록·임시 볼트)가 함께 돈다. 실제 `~/.claude`·`~/.codex`·`~/.second-brain`·볼트는 건드리지 않는다. GitHub Actions(`.github/workflows/tests.yml`)가 Windows·Ubuntu·macOS와 Python 3.9·3.13에서 같은 시험을 돌리고, Windows가 아닌 곳에서는 임시 홈 폴더에 `install.sh --all --yes`도 실행해 본다(`install.ps1`은 옵션 전달·`py -3` 대체·종료 코드만 시험한다).

성능 비교: `python tests/benchmark_sb.py`는 격리된 임시 볼트에 노트 2,000개와 첨부 1,000개를 만들어 `origin/main`과 현재 작업 트리를 비교한다. 다른 버전은 `--refs REF worktree`로 지정하며, 결과 JSON의 임시 경로는 `<tmp>`로 표시한다.

## 라이선스

[MIT](LICENSE)

## 사용하는 방법

설치를 마친 뒤 상황별로 따라 하는 안내다. 자세한 설명은 위의 각 절에 있고, 여기서는 링크로 잇는다. 따옴표 안의 말("오늘 노트 만들어줘" 등)은 Claude Code나 Codex 대화창에 그대로 치면 된다. 어느 프로젝트 폴더에서 일하고 있든 같다.

### 설치한 첫날

**저절로 되는 것**(따로 할 일이 없다)

- 세션을 시작할 때마다 hook이 돈다. 규칙 사본이 원본과 다르면 맞추고, 할 일이 있으면 볼트 색인 `99_System/색인.md`를 다시 만든다.
- Claude Code 세션을 끝내면 1분쯤 뒤 그 세션의 한 줄 요약이 `10_Daily/Journal/<날짜> 세션.md`에 붙는다. Codex 세션은 30분 넘게 조용해진 뒤 다음 세션을 시작할 때 붙는다.
- 그날 처음 연 세션에서 dream이 돈다. 대화에서 내가 AI를 교정한 대목이 있으면 `00_Inbox/<날짜> dream 규칙 제안.md`를 만든다. 제안일 뿐이라 내가 승인하기 전에는 규칙이 되지 않는다.
- 알릴 것이 있으면 AI가 첫 답 끝에 한 줄로 말한다(`[brain]` 알림, 종류마다 하루 한 번). 예를 들면 "dream 규칙 제안이 2건 있습니다. /inbox(Codex 는 $inbox)로 볼까요?"다. 점검 결과 결정 대기, 점검한 지 7일 넘음, 요약 도구 로그인 풀림, 볼트를 찾지 못함도 이렇게 알린다.

**한 번 해 둘 것**

1. 스타터 볼트를 만들었으면 Obsidian 설정을 마친다([빠른 시작](#빠른-시작) A의 3번).
2. Codex를 골랐으면 Codex 데스크톱 앱의 **설정 > Hooks**에서 이 키트의 hook 두 개를 신뢰한다. 신뢰했는지는 [설치](#설치)의 "Codex hook을 신뢰했는지 보기" 명령으로 본다.
3. 새 세션에서 대화를 몇 번 주고받고 끝낸 뒤 일지 줄이 생기는지 본다([자동 기록](#자동-기록)의 "hook이 도는지 확인"). 생기지 않으면 아래 [뭔가 이상할 때](#뭔가-이상할-때)를 본다.
4. (선택) 볼트의 `30_Areas/나의 판단 방식.md`에 내 판단 기준을 적는다. AI가 방식이 애매할 때 이 노트를 기본값으로 쓴다([나의 판단 방식 노트 채우기](docs/세컨드-브레인-만들기.md#나의-판단-방식-노트-채우기)).
5. (선택) 볼트를 백업한다. Git으로 백업하면 저장소는 반드시 private으로 만든다([Git 플러그인으로 private 백업](docs/세컨드-브레인-만들기.md#4-5-선택-git-플러그인으로-private-백업)).

### 평소에: 이렇게 말한다

| 이렇게 말한다 | 무엇이 되나 |
|---|---|
| "오늘 노트 만들어줘" | `10_Daily/<오늘 날짜>.md`가 생긴다. 이틀 넘게 남은 할 일이 있으면 알려 준다 |
| "메모해 둬: 회의에서 나온 ○○ 아이디어" | 분류하지 않고 `00_Inbox/`에 새 노트로 적는다. 나중에 인박스 정리 때 옮긴다 |
| "할 일 추가해줘: 보고서 금요일까지" | 오늘 끝낼 일은 오늘 노트에, 마감이 다른 날이면 관련 진행 중 프로젝트 노트에 `📅 날짜`와 함께 적는다 |
| "기억해: 답은 결론부터 써" | AI가 일하는 방식에 대한 규칙이라 규칙 원본 `99_System/배운 규칙.md`에 `[L01]`처럼 번호를 달아 넣는다. 전역 `CLAUDE.md`·Codex `AGENTS.md`의 사본도 같이 바뀌어 다음 세션부터 두 에이전트가 따른다 |
| "기억해: 우리 팀 배포는 화요일에 한다" | 사실·결정이라 같은 주제 노트를 찾아 고치거나 맞는 폴더에 새로 쓴다 |
| "브레인에 넣어" | 방금 대화에서 나온 지식을 "기억해"와 같은 방식으로 볼트에 넣는다 |
| "이거 해결 기록 남겨줘" | 현상 → 원인 → 변경 → 검증 → 출처 순으로 `40_Resources/해결 기록/`에 쓴다 |
| "볼트 기준으로 ○○ 알려줘", "전에 이거 해결한 적 있나" | 볼트에서 찾아 근거 노트 링크와 함께 답한다. 볼트는 바꾸지 않는다 |
| 답 끝의 "브레인에 남길까요?"에 "응" | 그 답을 출처와 함께 볼트 노트로 남긴다 |

- 규칙이 모든 프로젝트에 통하는지 한 프로젝트에만 쓰는지 애매하면 AI가 묻는다. 한 프로젝트 것이면 "이 프로젝트에서만"이라고 덧붙인다.
- AI는 볼트에 쓴 뒤 바꾼 파일과 점검 결과로 보고한다. 읽기만 했으면 `볼트 변경: 없음(읽기 전용)`이라고 적는다.
- 전체 목록(프로젝트 만들기, 참고 자료 정리, 보관하기 등)은 [말로 부탁하기](#말로-부탁하기)에 있다.

### 하루를 마칠 때·한 주에 한 번·가끔

**dream 규칙 제안 승인하기**(`[brain]` 알림이 dream 제안을 알려 줄 때)

1. Claude Code는 `/inbox`, Codex는 `$inbox`를 친다.
2. AI가 제안을 `번호 | 종류(추가·고치기·빼기) | 위치(전역 / 프로젝트) | 규칙 | 근거` 표로 보여 주고 무엇을 반영할지 묻는다. 답하기 전에는 아무것도 바꾸지 않는다.
3. `전부`, `1,3`처럼 번호, 또는 `없음`으로 답한다.
4. 승인한 규칙만 원본 `99_System/배운 규칙.md`에 들어가고 사본이 맞춰진다. 처리한 제안 파일은 `90_Archive/`로 옮겨진다(보류한 번호가 있으면 인박스에 남는다).

7일마다 오는 `dream 규칙 정리 제안`(합치기·고치기·빼기)도 같은 방법으로 처리한다.

**인박스 정리**(메모가 쌓였을 때)

- "인박스 정리해줘"라고 하면 AI가 메모를 분류해 옮기고 "원래 이름 → 위치" 표로 보고한다.
- 하나씩 같이 보며 정하고 싶으면 `/inbox 같이`(Codex는 `$inbox 같이`)를 친다. 자료마다 고치기 전에 핵심과 고칠 노트를 보여 주고 무엇을 강조할지 묻는다.

**한 주에 한 번: 주간 리뷰**

- "주간 리뷰 해줘"라고 하면 이번 주(월~일) 일일 노트·새 노트·진행 중 프로젝트를 읽고 `10_Daily/Weekly/YYYY-Www.md`를 쓴다. 2주 넘게 손대지 않은 프로젝트도 알려 준다.

**가끔: 점검**(마지막 점검이 7일 넘으면 `[brain]` 알림이 권한다)

1. "세컨드 브레인 점검"이라고 한다. AI가 색인을 다시 만들고 깨진 링크 같은 형식 문제를 고친다.
2. 내가 정해야 할 것(낡은 내용, 방치한 프로젝트 등)은 `00_Inbox/<날짜> 점검 결과.md`에 `A1`, `B2` 같은 항목 ID가 붙은 체크리스트로 남는다.
3. `/inbox`(`$inbox`)를 치고 항목 ID로 답한다. 예: `A1 그 문장 빼고 다시 써`, `B4 업무로`, `추천대로: A2, A4`. ID 없이 "좋아"라고만 하면 어느 항목인지 다시 묻는다.

**가끔: 생각 다듬기·저장소 노트·예약 실행**

- "[[노트 이름]]에서 노트 정제해줘"라고 하면 다시 쓸 생각 하나당 영구 노트 하나를 `50_Notes/`에 만든다.
- 코드 저장소에서 `/init-project`(Codex는 `$init-project`)를 치면 저장소를 읽기만 하고 `40_Resources/저장소/`에 저장소 노트를 만든다.
- 아침마다 오늘 노트를 만드는 식으로 예약해 돌리려면 볼트 `99_System/Routines/`의 프롬프트를 쓴다([자동 루틴](docs/AI와-함께-쓰기.md#자동-루틴)).

### Claude Code와 Codex에서 다른 점

말로 하는 부탁("오늘 노트 만들어줘" 등)은 둘이 같다. 다른 것은 아래뿐이다.

| | Claude Code | Codex |
|---|---|---|
| 인박스·dream 제안·점검 결과 처리 | `/inbox`, `/inbox 같이` | `$inbox`, `$inbox 같이` |
| 저장소 노트 | `/init-project [경로]` | `$init-project [경로]` |
| 세션 일지가 붙는 때 | 세션을 끝내고 1분쯤 뒤 | 30분 넘게 조용해진 뒤 다음 세션(Claude Code·Codex)을 시작할 때 |
| hook | `~/.claude/settings.json`에 등록된다. `/hooks`에서 볼 수 있다 | `~/.codex/hooks.json`에 등록된다. 앱의 **설정 > Hooks**에서 한 번 신뢰해야 돈다 |
| 스킬 위치 | `~/.claude/skills/` | `~/.agents/skills/` |
| 규칙 사본 | 전역 `~/.claude/CLAUDE.md`의 구역, 프로젝트 규칙은 프로젝트 메모리 | `~/.codex/AGENTS.md`의 구역(프로젝트 규칙도 여기에) |

`[brain]` 알림이나 dream 제안 파일이 `/inbox`라고 해도 Codex에서는 `$inbox`로 부른다.

### 이럴 때는 이렇게

**AI에게 작업 규칙 하나를 가르치고 싶다**

1. "기억해: <규칙>"이라고 한다. 한 프로젝트에서만 쓸 규칙이면 "이 프로젝트에서만"을 덧붙인다.
2. AI가 `sb rules add`로 규칙을 넣고, 번호를 단 결과(`추가: [L01] …`)를 알린다. 처음이라 원본이 없으면 AI가 `sb rules import`로 빈 원본부터 만든다.
3. 지금 규칙 목록은 `sb rules list`로 본다(아래 [직접 쓰는 sb 명령](#직접-쓰는-sb-명령)).

**잘못 들어간 규칙을 고치거나 빼고 싶다**

1. Obsidian에서 볼트의 `99_System/배운 규칙.md`를 연다.
2. 그 `- [Lnn] …` 줄과 바로 아래 들여쓴 줄(`- 출처:` 등)을 고치거나 지운다. 지운 번호는 다시 쓰지 않는다. 형식은 [배운 규칙 원본](#배운-규칙-원본)을 지킨다.
3. 다음 세션을 시작하면 사본이 원본대로 맞춰진다. 바로 맞추려면 `sb rules sync`를 실행한다. **결과**: `[brain] 규칙 사본을 원본대로 맞춤: CLAUDE.md, AGENTS.md (백업 …)`. 그 뒤 `sb rules check`가 아무것도 출력하지 않으면 사본이 원본과 같다.

`CLAUDE.md`·`AGENTS.md`의 규칙 구역은 사본이라 손으로 고쳐도 다음 세션에 원본대로 되돌아간다. 규칙은 언제나 원본에서 고친다.

**Claude Code만 쓰다가 Codex도 쓰고 싶다**

1. 저장소 폴더에서 설치 스크립트를 다시 실행한다.
2. `쓰는 에이전트`에 `claude codex`라고 적는다. 나머지 질문은 엔터(이전 답이 기본값이고, 넣을 대화에는 새로 고른 Codex가 더해진다).
3. Codex 데스크톱 앱의 **설정 > Hooks**에서 이 키트의 hook 두 개를 신뢰한다.
4. Codex에서 새 대화를 열고 "오늘 노트 만들어줘"라고 해 본다. **결과**: 같은 볼트의 `10_Daily/<오늘 날짜>.md`를 만들거나, 이미 있으면 그 노트를 쓴다. hook이 도는지는 [자동 기록](#자동-기록)의 "hook이 도는지 확인"으로 본다.

**다른 PC에서도 같은 볼트를 쓰고 싶다**

1. 볼트 폴더를 그 PC로 맞춘다(Obsidian Sync, Git, 클라우드 폴더 등).
2. 그 PC에서 이 저장소를 받아 설치하고, 볼트 경로 질문에 그 PC의 볼트 폴더를 적는다. 경로는 PC마다 달라도 된다.
3. 그 PC의 다음 세션부터 같은 규칙이 들어간다. 모든 PC를 같은 버전으로 두고, 동기화 충돌이 생기면 [여러 PC와 macOS](#여러-pc와-macos)를 따른다.

**특정 작업 폴더의 대화는 일지·dream에 넣고 싶지 않다**

- `~/.second-brain/config.json`의 `journal_exclude`에 그 폴더의 경로 조각을 적는다(예: `"journal_exclude": ["D:/Private"]`). 그 폴더에서 연 세션은 요약하지도, 모델로 보내지도 않는다([config.json](docs/AI와-함께-쓰기.md#configjson)).

**이미 있는 볼트를 연결하고 싶다**

- [빠른 시작](#빠른-시작)의 B를 따른다.

### 직접 쓰는 sb 명령

대부분은 AI가 대신 실행한다. 내가 직접 확인할 때 쓰는 것만 모았다. `sb`는 `python <스킬 폴더>/scripts/sb.py`를 줄여 쓴 것이다. 스킬 폴더는 Claude Code에 설치했으면 `~/.claude/skills/second-brain`, Codex에만 설치했으면 `~/.agents/skills/second-brain`이다.

```powershell
# Windows (PowerShell)
python "$HOME\.claude\skills\second-brain\scripts\sb.py" where
```

```bash
# macOS / Linux (Windows Git Bash에서는 python3 대신 python)
python3 ~/.claude/skills/second-brain/scripts/sb.py where
```

| 명령 | 언제 | 무엇이 나오나 |
|---|---|---|
| `sb where` | 볼트가 어디로 잡혀 있는지 볼 때 | `vault:`, `config:` 등의 경로와 있는지 여부(`exists=True`) |
| `sb today` | 오늘 날짜·이번 주 주차를 볼 때 | `date:`, `iso_week:`, 오늘 노트·주간 노트·일지 경로 |
| `sb tasks --older 2` | 이틀 넘게 남은 할 일을 볼 때 | 미완료 할 일 목록(없으면 `해당하는 미완료 할 일 없음`) |
| `sb stale` | 2주 넘게 손대지 않은 진행 중 프로젝트를 볼 때 | 프로젝트 목록(없으면 `14일 넘게 손대지 않은 active 프로젝트 없음`) |
| `sb lint "<파일>"` | 손으로 고친 노트를 점검할 때 | 마지막 줄이 `점검(지정한 파일) 1개, 문제 0건`이면 깨끗하다 |
| `sb index` | 색인을 바로 다시 만들 때 | `색인 갱신: …` 또는 `색인 변경 없음: …` |
| `sb rules list` | 지금 규칙 목록을 볼 때 | `- [L01] 문구` 줄들 |
| `sb rules sync` | 원본을 고친 뒤 사본을 바로 맞출 때 | 맞춘 파일과 백업 위치, 또는 `[brain] 규칙 사본이 이미 원본과 같음` |
| `sb rules check` | 사본이 원본과 같은지 볼 때 | 같으면 아무것도 출력하지 않는다(종료 코드 0). 다르면 다른 파일을 출력한다(종료 코드 1) |

줄임 명령(`sb`)을 만드는 법과 전체 명령은 [sb.py 명령 참고](docs/AI와-함께-쓰기.md#sbpy-명령-참고)에 있다.

### 뭔가 이상할 때

자주 만나는 다섯 가지다. 나머지는 [AI와 함께 쓰기의 문제 해결](docs/AI와-함께-쓰기.md#문제-해결)과 [입문 가이드의 자주 하는 실수](docs/세컨드-브레인-만들기.md#8-자주-하는-실수와-해결)에 있다.

1. **일지 줄이 생기지 않는다.**
   1. 설치한 뒤 **새로 연** 세션인지 본다. 설치 전부터 열려 있던 세션은 예전 hook 설정을 쓴다.
   2. 대화를 몇 번 주고받았는지 본다. 새 대화가 1KB 미만인 세션은 일지에 남지 않는다.
   3. Codex면 앱의 **설정 > Hooks**에서 이 키트의 hook을 신뢰했는지 본다.
   4. `~/.second-brain/hooks/`의 `brain-journal.log`·`brain-dream.log`를 연다. `로그인 필요`가 있으면 아래 2번을 한다.
   5. 그래도 안 되면 [자동 기록](#자동-기록)의 "손으로 한 번 돌리기"로 돌려 본다.
2. **`[brain] … 로그인이 풀려 있어 …` 알림이 나온다.** 요약 도구가 `claude`면 터미널에서 `claude auth login`, `codex`면 `codex login`을 한 번 한다(터미널에 `codex`가 없을 때는 [자동 기록](#자동-기록)의 명령). 그동안 밀린 요약은 대기열에 남아 있다가 로그인 뒤 처리된다. 알림이 토큰(`claude-token`)을 말하면 [자동 기록](#자동-기록)의 1년짜리 토큰 순서대로 새로 받아 넣는다. `claude` 로그인은 정해진 날에 끝나므로, 다시 끊기지 않게 하려면 [자동 기록](#자동-기록)의 1년짜리 토큰을 둔다.
3. **"오늘 노트 만들어줘"가 `템플릿이 없습니다`로 멈춘다.** 이미 있던 볼트에 이 키트의 템플릿이 없어서다. [빠른 시작](#빠른-시작) B의 3번대로 **Obsidian을 닫고** 스타터 템플릿을 복사한다.
4. **"기억해"나 `sb rules add`가 `배운 규칙 원본이 없습니다`로 멈춘다.** 처음이라 규칙 원본이 아직 없다. `sb rules import`를 한 번 실행해 빈 원본을 만든 뒤 다시 한다. 같은 볼트를 쓰는 다른 PC가 이미 만들었으면 볼트 동기화가 끝난 뒤에 한다.
5. **설치 끝에 `실패:` 줄이 나오고 종료 코드가 `3`이다.** 나머지는 설치된 상태다. 그 줄(예: 요약 도구의 명령을 찾지 못함)을 고친 뒤 설치 스크립트를 다시 실행한다([설치](#설치)의 종료 코드).

### 새 버전으로 올리기

1. 저장소 폴더에서 `git pull`을 한다. ZIP으로 받았으면 새 ZIP을 받아 압축을 푼다.
2. 설치 스크립트를 다시 실행한다. 이전 답(`~/.second-brain/config.json`)이 기본값으로 나오니 엔터로 넘기고, `바뀔 것:`을 본 뒤 `진행할까요? [Y/n]`에 답한다.
3. `마무리 안내:`에 `Codex hook 명령이 바뀌었다`가 나오면 Codex 앱의 **설정 > Hooks**에서 hook을 다시 신뢰한다.
4. 볼트를 여러 PC에서 쓰면 모든 PC를 같은 버전으로 올린다([여러 PC와 macOS](#여러-pc와-macos)).
5. 새 세션을 연다. 열려 있던 세션은 예전 설정을 쓴다.

설치된 스킬 폴더 안에서 고친 내용은 다시 설치할 때 사라진다. 내 설정은 `~/.second-brain/local.md`에 둔다([local.md](docs/AI와-함께-쓰기.md#localmd)). 규칙을 전역 `CLAUDE.md`에 바로 쓰던 예전 버전에서 올리면 설치가 규칙을 볼트 원본으로 옮긴다([배운 규칙 원본](#배운-규칙-원본)의 기존 설치 옮기기).

### 키트 지우기

1. 저장소 폴더에서 hook 등록을 뺀다. Windows는 `powershell -ExecutionPolicy Bypass -File install.ps1 -Remove`, macOS·Linux는 `bash install.sh --remove`다. **결과**: `settings.json:`·`hooks.json:` 줄과 `남은 것(필요하면 직접 지운다, 자동으로 지우지 않음):` 목록이 나온다.
2. `남은 것`에 나온 hook·스킬 폴더를 지운다. `~/.second-brain/state/`는 규칙 백업이 들어 있으니 안을 먼저 본다([지우기](#지우기)의 명령).
3. 전역 `~/.claude/CLAUDE.md`와 Codex `~/.codex/AGENTS.md`의 `<!-- brain:start -->` ~ `<!-- brain:end -->` 구역을 편집기로 지운다.
4. 볼트의 노트(일지, dream 제안, 규칙 원본 포함)는 그대로 남는다. 볼트를 지울지는 내가 정한다.

rsi-kit도 설치했으면 그 저장소 README의 지우기 안내도 따른다(rsi-kit은 이 키트의 규칙 원본을 쓴다).
