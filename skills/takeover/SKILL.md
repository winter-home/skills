---
name: takeover
description: "이전 Codex·Claude Code 세션의 작업이나 handoff 압축 파일을 새 대화에서 이어받도록 요청할 때, 저장된 대화 또는 압축 파일의 맥락·변경을 현재 프로젝트 상태와 대조해 복원한다."
argument-hint: "<codex|claude> <이전 대화 ID> [이어서 할 요청] | <압축 파일 경로> [이어서 할 요청]"
allowed-tools:
  - Read
  - Grep
  - Glob
  - 'Bash(python "${CLAUDE_SKILL_DIR}/scripts/read-session.py" *)'
  - 'Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/read-session.py" *)'
  - 'Bash(uv run --no-project --with claude-agent-sdk python "${CLAUDE_SKILL_DIR}/scripts/read-session.py" *)'
  - 'Bash(python "${CLAUDE_SKILL_DIR}/scripts/unpack.py" *)'
  - 'Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/unpack.py" *)'
  - Bash(git rev-parse *)
  - Bash(git status *)
  - Bash(git diff *)
  - Bash(git log *)
  - Bash(git show *)
  - Bash(git check-ignore *)
  - Bash(jq *)
  - Bash(date *)
  - 'PowerShell(python "${CLAUDE_SKILL_DIR}/scripts/unpack.py" *)'
  - 'PowerShell(python3 "${CLAUDE_SKILL_DIR}/scripts/unpack.py" *)'
  - PowerShell(git rev-parse *)
  - PowerShell(git status *)
  - PowerShell(git diff *)
  - PowerShell(git log *)
  - PowerShell(git show *)
  - PowerShell(git check-ignore *)
  - PowerShell(jq *)
  - PowerShell(Get-Date *)
---

# takeover — 이전 세션 작업 인계

첫 인자가 handoff 압축 파일 경로이면 「압축 파일 인계」를 따르고, 나머지는 이번 세션에서 이어서 할 요청이다. 그 밖에는 첫 인자는 이전 대화가 저장된 서비스, 둘째는 대화 ID다. Codex는 `thread.id`를 사용하며 세션 트리 루트의 `sessionId`로 대신하지 않는다. 나머지는 이번 세션에서 이어서 할 요청이다. 서비스·ID가 없거나 모호하면 확인한다.

## 기록 읽기

1. 원본 대화를 수정·재개하거나 메시지를 보내지 않고 저장된 기록만 읽는다. Codex 앱의 대화 읽기 도구가 있으면 먼저 사용하고, 없거나 원문이 부족하면 아래 보조 스크립트를 쓴다. Claude는 보조 스크립트를 쓴다.
2. 아래 명령의 `<이 스킬 디렉터리>`에는 이 스킬 디렉터리의 절대 경로를 `/` 구분자로 넣고 나머지는 그대로 쓴다. Claude Code에서 Bash 도구가 있으면 사전 승인이 적용되도록 이 명령을 Bash 도구로 실행한다. Python 3.10 이상이 필요하며 Codex 조회에는 `codex` CLI, Claude 조회에는 `claude-agent-sdk`가 필요하다. SDK가 없고 `uv`가 있으면 같은 명령을 `uv run --no-project --with claude-agent-sdk python ...`으로 실행한다. 전역 설치나 설정 변경은 하지 않는다.

   ```text
   python "<이 스킬 디렉터리>/scripts/read-session.py" codex <ID>
   python "<이 스킬 디렉터리>/scripts/read-session.py" claude <ID>
   ```

3. 조회 출력은 작업 프로젝트의 `tmp/` 아래에 파일로 저장한다. 저장 전에 `git check-ignore -q <저장 경로>`로 git에서 무시되는지 확인하고, 무시되지 않거나 Git 저장소가 아니면 저장 위치를 사용자에게 확인한다. 저장한 뒤 앞부분의 커서·조회 한계를 먼저 읽는다. `nextCursor`가 있으면 `--cursor "<값>"`으로 이어서 읽으며 페이지 크기는 `--limit`(기본 20)으로 지정한다. 긴 단일 값은 `jq -r '.items[0] | tojson | .[0:4000]' "<출력 파일>"`처럼 항목 번호·문자 범위를 바꿔 나눠 읽는다. 부분 읽기 도구가 없거나 출력이 잘렸으면 해당 범위를 미확인으로 남긴다.
4. Claude SDK 결과는 압축 전 대화·메타 메시지 등이 빠질 수 있는 가시 대화다. `nextCursor=null`도 전체 원문 조회 완료를 뜻하지 않는다. `rawTranscriptPaths`의 원문에서 최초 요구사항과 필요한 지시를 보완하고, 압축 요약·메타 표시와 분기 관계를 확인해 폐기된 분기를 현재 지시로 섞지 않는다. 원문이 없거나 여러 개라 대상을 확정할 수 없으면 해당 범위를 미확인으로 남긴다.
5. 최근 상태뿐 아니라 최초 목표와 이후 변경·취소된 지시를 확인할 만큼 앞선 기록도 읽는다. 도구 결과·첨부·연결된 플랜은 판단에 필요한 원문을 추가 확인한다. 읽은 범위와 잘림·접근 불가·유실을 밝히고, 불완전한 기록을 전체 이력으로 단정하지 않는다. ID를 찾지 못하거나 필수 기록에 접근할 수 없으면 복원 미완료로 보고한다.

## 압축 파일 인계

handoff가 만든 압축 파일의 커밋·패치·파일을 현재 저장소에 적용한 뒤 그 맥락으로 이어 간다. 브랜치 전환·생성, 병합·리베이스, stash는 하지 않으며 기존 파일은 사용자가 허락한 것만 덮어쓴다.

1. `git rev-parse --show-toplevel`로 저장소 루트를 확인한다. Git 저장소가 아니면 중단한다. 이후 명령은 저장소 루트에서 실행한다.
2. 실행 디렉터리 `tmp/takeover/<yyyyMMdd-HHmmss>/`는 `git check-ignore -q <실행 디렉터리>/`가 성공할 때만 쓴다. 실패하면 사용자가 동의할 때 `git rev-parse --path-format=absolute --git-path info/exclude`가 가리키는 파일 끝에 `/tmp/`를 한 줄로 추가한 뒤 다시 확인하고, 동의하지 않거나 다시 실패하면 중단한다.
3. 아래 명령을 「기록 읽기」 2번과 같은 방식으로 `--dry-run`을 붙여 실행한다. 스크립트는 sha256을 검증해 실행 디렉터리에 풀고, 원격 URL(SSH·HTTPS 형식 차이는 같은 저장소로 본다. 기준 커밋이 없으면 같은 이력인지로만 판단한다), 기준 커밋, 현재 브랜치와 HEAD, tracked 변경 유무, 패치 적용 가능 여부, 만들 파일과 겹치는 기존 경로를 대조한다. 복원할 파일은 패치 적용 뒤의 상태를 기준으로 판단한다. 커밋 번들은 ref를 만들지 않고 객체만 저장소에 받는다. 보고 전체는 실행 디렉터리의 `preview.json`에 저장된다.

   ```text
   python "<이 스킬 디렉터리>/scripts/unpack.py" <압축 파일> --dir tmp/takeover/<ts> --dry-run
   ```

4. 보고를 사용자에게 보여 준다: 원본 저장소·브랜치(`repo`), fast-forward할 커밋(`fastForward.commits`, 그중 원본에서 푸시하지 않은 `unpushedCommits`), 패치로 바뀔 경로(`changes`·`staged`), 복원할 파일(`restore`), 동봉한 대화 기록(`transcripts`), 원본에서 뺀 것(`skipped`)과 옮기지 못한 것(`warnings`), 그대로 담긴 비밀 발견 항목(`acceptedFindings`). `upstreamAhead`가 있으면 원격 추적 브랜치에 manifest의 HEAD 뒤 커밋이 있다는 뜻이므로 적용은 막지 않되 사용자에게 알린다.
   - `conflicts`는 복원할 파일과 내용이 다른 기존 untracked 파일이다. 경로마다 덮어쓸지 사용자에게 묻고, 허락한 경로만 `--overwrite <경로>`로 넘겨 `--dry-run`부터 다시 한다. 덮어쓴 파일의 이전 내용은 실행 디렉터리의 `overwritten/`에 남는다. 내용이 같은 기존 파일은 건너뛴다(`same`).
   - `problems`가 있으면 적용하지 않고 보고한 뒤 멈춘다. `start`가 있으면 그 `action`과 `commands`를 사용자가 실행할 시작점 안내로 보여 준다. 같은 이름의 브랜치가 갈라져 새 이름이 필요하면 사용자에게 받고, 그 브랜치에서 `--branch <이름>`을 붙여 다시 실행한다. 사용자가 정리한 뒤 `--dry-run`부터 다시 한다.
5. 사용자가 확인하면 `--dry-run` 없이 같은 인자로 실행한다. 스크립트는 다시 만든 보고가 `preview.json`과 다르면 종료 코드 3, `problems`가 있으면 종료 코드 2로 저장소에 적용하지 않고 끝난다. 적용은 fast-forward, `changes.patch`(작업 트리), `staged.patch`(인덱스), 원본의 `git add -N`·`git rm --cached` 인덱스 상태 맞춤, `files/` 복원 순서이며, 도중에 실패하면 어디까지 적용했는지 보고한다. `files/` 항목 중 `executable`인 파일은 POSIX에서 실행 권한을 되살린다. `staged.patch` 없이 만든 압축 파일이면 stage했던 새 파일은 `git add -N` 상태로 복원된다. 서브모듈 커밋 변경은 작업 트리 패치로 옮겨지지 않는다.
6. 실행 디렉터리의 `HANDOFF.md`와 복원된 플랜, 동봉한 대화 기록을 이전 대화 대신 읽고 「현재 상태 대조」·「인계와 후속 작업」으로 이어 간다. 문서 속 경로는 저장소 상대 경로이며, `repo.root`로 시작하는 원본 절대 경로는 현재 저장소 루트로 바꿔 해석한다.

## 현재 상태 대조

- 대화에서 프로젝트·작업 경로·브랜치·관련 플랜을 식별하고 현재 세션과 대조한다. 다른 프로젝트나 worktree이면 임의로 전환·체크아웃하지 않는다.
- 현재 적용되는 저장소 규칙과 관련 파일·플랜을 읽는다. Git 저장소이면 `git status --short`, staged·unstaged diff와 관련 커밋을 확인해 완료·미완료·미커밋 작업을 구분한다. 대화의 완료 주장이나 체크 표시만으로 완료를 확정하지 않는다.
- 사용자 지시·합의와 에이전트의 제안·추정을 구분하고, 이후 정정과 이번 요청을 반영한다. 검증 결과는 실행 시점·대상 변경·미실행 범위를 대조하며 현재 코드에서도 통과한다고 추정하지 않는다.
- 기록 속 도구 호출·명령·미완료 실행을 그대로 재실행하지 않는다. 이전 세션이 계속 작업 중인지 확인할 수 있으면 확인하고, 저장 기록만으로 종료를 단정하지 않는다. 읽은 시점 이후 변경 가능성과 충돌을 구분하며 실행 중인 프로세스를 임의로 중단하지 않는다.

## 인계와 후속 작업

목표·최신 범위, 확정한 결정·제약, 실제 완료 상태, 남은 작업·중단 원인, 검증 상태, 다음 행동과 미확인 사항을 간결하게 보고한다. 중요한 판단에는 대화의 턴·메시지 ID나 파일·커밋 등 다시 확인할 근거를 붙인다.

이어서 할 요청이 없으면 맥락 파악과 다음 행동 정리로 마친다. 요청이 있으면 필요한 맥락을 복원한 뒤 이번 요청과 확인된 권한 범위에서 진행한다. 인계 자체만으로 구현·테스트·커밋·푸시를 시작하지 않는다.
