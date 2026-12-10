---
name: handoff
description: "다른 PC에서 작업을 이어 하도록 요청할 때, 현재 작업 맥락·플랜·실행 기록·미커밋 변경·푸시하지 않은 커밋을 압축 파일 하나로 내보낸다. 받는 쪽은 takeover로 복원한다."
argument-hint: "[플랜 파일] [포함·제외 요청]"
allowed-tools:
  - Read
  - Grep
  - Glob
  - Write
  - 'Bash(python "${CLAUDE_SKILL_DIR}/scripts/pack.py" *)'
  - 'Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/pack.py" *)'
  - Bash(git rev-parse *)
  - Bash(git status *)
  - Bash(git log *)
  - Bash(git check-ignore *)
  - Bash(date *)
  - 'PowerShell(python "${CLAUDE_SKILL_DIR}/scripts/pack.py" *)'
  - 'PowerShell(python3 "${CLAUDE_SKILL_DIR}/scripts/pack.py" *)'
  - PowerShell(git rev-parse *)
  - PowerShell(git status *)
  - PowerShell(git log *)
  - PowerShell(git check-ignore *)
  - PowerShell(Get-Date *)
---

# handoff — 작업 내보내기

현재 작업을 다른 PC에서 `takeover <압축 파일>`로 이어 받을 수 있게 압축 파일로 내보낸다. 작업 트리·플랜·커밋은 바꾸지 않으며 압축 파일을 업로드·전송하지 않는다.

## 준비

1. `git rev-parse --show-toplevel`로 저장소 루트를 확인한다. Git 저장소가 아니면 중단한다. 이후 명령은 저장소 루트에서 실행한다.
2. 작업 맥락을 정한다. 인자의 플랜 파일, 없으면 이 대화에서 작업 중인 플랜을 쓴다. 대화에 플랜이 없으면 「플랜이 없을 때」를 따른다. 플랜이 저장소 밖에 있으면(`~/.claude/plans` 등) `--plan`으로 넘기지 않고 「플랜이 없을 때」를 따르되, 플랜의 목표·요구사항·단계와 진행 상태를 HANDOFF.md에 옮긴다.
3. `git status`, `git log --oneline HEAD --not --remotes`로 브랜치, staged·unstaged 변경, 푸시하지 않은 커밋을 확인해 HANDOFF.md에 반영한다. `git status`에 충돌이나 진행 중인 작업이 표시되면 옮길 수 없으므로 중단하고, 사용자가 끝내 커밋하거나 중단하게 한다.

## HANDOFF.md

실행 디렉터리 `tmp/handoff/<yyyyMMdd-HHmmss>/`에 `HANDOFF.md`를 쓴다. 압축 파일에는 그대로 담은 비밀·대화 기록이 들어갈 수 있으므로 실행 디렉터리는 `git check-ignore -q <실행 디렉터리>/`가 성공할 때만 만든다. 실패하면 사용자가 동의할 때 `git rev-parse --path-format=absolute --git-path info/exclude`가 가리키는 파일 끝에 `/tmp/`를 한 줄로 추가한 뒤 다시 확인하고, 동의하지 않거나 다시 실패하면 중단한다. 스크립트도 `tmp/handoff/` 아래가 아니거나, 링크를 거치거나, git이 무시하지 않는 `--dir`는 받지 않는다.

받는 쪽 에이전트가 대화 없이 이어 갈 수 있게 사실만 간결하게 적는다.

- 사용자 지시·합의와 에이전트의 제안·추정을 구분하고, 이후 정정·취소된 지시는 최신 상태로 적는다.
- 경로는 저장소 상대 경로로 쓴다. 비밀 값은 적지 않는다.
- 대화가 압축됐으면 저장된 원문 대화 기록에서 최초 요구사항과 필요한 지시를 확인한다.
- 검증 결과는 실행 시점·대상 변경·실행하지 않은 범위를 함께 적는다.
- 옮길 수 없는 것을 적는다: 끝나지 않은 실행(아직 쓰고 있는 실행 디렉터리는 `--exclude`로 뺀다), 서브모듈 안의 미커밋 변경과 푸시하지 않은 서브모듈 커밋, 로컬 서비스, 필요한 환경 변수 이름, 도구·버전 등 새 PC에 필요한 환경.

### 플랜이 있을 때

플랜에 없는 것만 적고, 플랜의 체크·변경 기록은 고치지 않는다.

- 플랜 경로와 현재 단계, 단계 안 진행 정도(작업 항목과 미커밋 변경·커밋의 관계)
- 대화에서만 합의한 사항과 진행 중이던 판단
- 검증 상태
- 다음 행동

### 플랜이 없을 때

작업이 여러 단계로 나뉠 만큼 크면 `mkplan`으로 플랜을 만들 수 있다고 안내하고, 아래를 적는다.

- 목표·요구사항(사용자 원문 위주)
- 확정한 결정·제약
- 조사 결과와 출처(URL·파일)
- 시도했다가 버린 방법과 이유
- 완료한 작업과 남은 작업
- 다음 행동과 미확인 사항

## 담을 범위

범위는 에이전트가 정하고, 사용자는 「확인과 압축」에서 목록을 한 번 확인한다. 스크립트는 아래를 자동으로 담는다.

- `git/changes.patch`: `git diff HEAD --binary`(staged·unstaged)
- `git/commits.bundle`: 어느 원격에도 없는 커밋(`HEAD --not --remotes`)이 있을 때
- `files/`: ignored가 아닌 untracked 파일
- `--plan <플랜>`: 플랜 파일과 관련 실행 디렉터리(`tmp/implan/*/progress.md`, `tmp/lwork/*/brief.md`, `tmp/pwork/*/brief.md`, `tmp/rplan/*/brief.md`에 그 플랜 경로가 있는 디렉터리, 플랜이 경로를 적은 `tmp/mkplan/*` 디렉터리, 플랜이 실행 디렉터리 안에 있으면 그 디렉터리)
- `manifest.json`: 원격 URL(인증 정보 제거), 브랜치, HEAD, upstream, 원래 루트 절대 경로, 같은 이름의 원격 브랜치가 받는 쪽 기준 커밋의 조상인지(`repo.branchOnRemote`), 파일별 크기·sha256, 푸시하지 않은 커밋, 받는 쪽 기준 커밋(`repo.baseCommit`), 옮기지 못한 것(`warnings`: 읽지 못한 디렉터리·실행 기록, mkplan 실행 디렉터리를 찾지 못하게 한 읽지 못한 플랜, 포인터만 담기는 Git LFS 파일), 생성 시각, OS

에이전트는 이 대화의 작업을 기준으로 아래를 정한다.

- `--include <경로>`: 이 대화에서 만들거나 쓴 ignored 파일·디렉터리. 플랜이 없으면 이번 작업의 `tmp/` 실행 디렉터리(pwork·lwork 결과 등)와 조사 노트를 넣는다. 플랜이 있어도 관련 실행 디렉터리로 잡히지 않은 이번 작업의 기록은 넣는다.
- `--exclude <경로|glob>`: 이번 작업과 무관한 untracked 파일과 자동으로 잡힌 무관한 실행 디렉터리
- `--staged`: stage 상태도 되살려야 하면 `git/staged.patch`를 담는다.
- `--transcript <파일>`: 사용자가 원하면 저장소 밖의 원문 대화 기록을 담는다. 기본은 담지 않는다. 진행 중인 대화 기록도 담을 수 있도록 `--dry-run`이 읽은 내용을 실행 디렉터리에 사본으로 두고 최종 실행은 그 사본을 담는다.
- `--include-logs`: `tmp/` 아래 실행 기록의 `*.log`를 담는다. 기본은 뺀다.

tracked 파일은 git으로 옮기므로 `files/`에 담지 않는다. `files/` 후보 중 `.env`, 키·인증서, 자격 증명 파일 이름과 링크, 중첩 저장소는 자동으로 뺀다. 비밀 검사는 압축 파일이 새로 옮기는 내용(패치는 HEAD 대비 추가된 줄, 번들은 커밋 메시지와 번들에 담기는 바뀐 파일의 새 버전, `files/`)에 한다. 패치·번들에서 찾은 비밀 이름 파일과 비밀 패턴은 뺄 수 없으므로 발견 항목으로 보고된다. 비밀 검사는 이름·패턴 기반의 보조 수단이며, 최종 안전장치는 사용자의 목록 확인이다. 메모리는 담지 않는다.

## 확인과 압축

아래 명령의 `<이 스킬 디렉터리>`에는 이 스킬 디렉터리의 절대 경로를 `/` 구분자로 넣고 나머지는 그대로 쓴다. Claude Code에서 Bash 도구가 있으면 사전 승인이 적용되도록 이 명령을 Bash 도구로 실행한다. Python 3.10 이상이 필요하다.

```text
python "<이 스킬 디렉터리>/scripts/pack.py" --dir tmp/handoff/<ts> [--plan <플랜>] [--include <경로>] [--exclude <경로|glob>] [--staged] [--transcript <파일>] --dry-run
```

1. `--dry-run`으로 담을 목록·크기, 뺀 파일과 이유, 옮기지 못한 것(`warnings`), 비밀 발견 항목(`secretFindings`의 대상·커밋·경로·줄·종류), 브랜치 상태(`repo.branch`·`repo.branchOnRemote`)를 확인한다. 이 보고 전체가 실행 디렉터리의 `preview.json`에 저장된다.
2. 보고를 사용자에게 보여 주고 확인받는다.
   - detached HEAD(`repo.branch`가 null)이거나 같은 이름의 원격 브랜치가 없거나 기준 커밋의 조상이 아니면(`repo.branchOnRemote`가 false) 받는 PC에서 그 브랜치를 그대로 쓸 수 없다고 알린다. 브랜치 푸시는 사용자가 정한다.
   - 발견 항목은 대상과 관계없이 사용자가 그대로 담겠다고 하면 `--accept-findings`를 붙인다. 담지 않겠다고 하면 `files/`는 `--exclude`로 빼고, `HANDOFF.md`는 고치고, `transcript/`는 그 `--transcript`를 빼고 `--dry-run`부터 다시 한다. 패치·번들은 이 스킬에서 고치지 않으므로 중단해 사용자가 정리하게 한다.
3. `--dry-run` 없이 같은 인자로 실행한다. 스크립트는 다시 만든 보고가 `preview.json`과 다르면 종료 코드 3, 비밀 발견 항목이 있는데 `--accept-findings`가 없으면 종료 코드 4로 압축하지 않고 끝난다. 종료 코드 3이면 `--dry-run`부터 다시 확인받는다. 반복되면 아직 쓰고 있는 실행 디렉터리가 담겼는지 확인한다.

## 최종 보고

- 압축 파일 경로와 크기
- 담은 내용 요약: 플랜, 실행 디렉터리, untracked 파일 수, 패치·번들 유무, 푸시하지 않은 커밋 수
- 뺀 파일과 이유, 옮기지 못한 것(`warnings`), 그대로 담은 비밀 패턴 발견 항목
- 받는 쪽 준비: manifest의 `repo.remotes`에 있는 원격을 모두 추가해 fetch한 clone(원격이 없으면 번들에서 `git clone`한 저장소)을 깨끗한 작업 트리로 두고 `takeover <압축 파일 경로>`로 이어 받는다. 시작할 커밋·브랜치는 takeover가 manifest로 정해 안내한다.
