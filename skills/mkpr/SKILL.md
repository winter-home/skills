---
name: mkpr
description: "현재 브랜치의 커밋과 작업 맥락(플랜·실행 기록·대화)으로 사람이 읽기 쉬운 PR 제목과 본문을 쓰고 리뷰 에이전트용 작업 맥락을 접힌 블록으로 붙인 뒤, 사용자가 확인하면 푸시한 뒤 GitHub PR을 만든다. 커밋과 force push는 하지 않는다."
disable-model-invocation: true
argument-hint: "[지라 티켓 번호] [draft] [참고 사항 (base 브랜치, 플랜 파일, 리뷰어에게 전할 말)]"
allowed-tools: Read Grep Glob Write Bash(date *) PowerShell(Get-Date *) Bash(git check-ignore *) PowerShell(git check-ignore *) Bash(git remote get-url *) Bash(git status *) Bash(git switch *) Bash(git fetch *) Bash(git symbolic-ref *) Bash(git rev-list *) Bash(git rev-parse *) Bash(git log *) Bash(git diff *) Bash(git merge-base *) Bash(git push *) Bash(gh auth status *) Bash(gh repo view *) Bash(gh pr list *) Bash(gh pr create *) Bash(gh pr edit *) Bash(ssh -G *) PowerShell(git remote get-url *) PowerShell(git status *) PowerShell(git switch *) PowerShell(git fetch *) PowerShell(git symbolic-ref *) PowerShell(git rev-list *) PowerShell(git rev-parse *) PowerShell(git log *) PowerShell(git diff *) PowerShell(git merge-base *) PowerShell(git push *) PowerShell(gh auth status *) PowerShell(gh repo view *) PowerShell(gh pr list *) PowerShell(gh pr create *) PowerShell(gh pr edit *) PowerShell(ssh -G *)
---

# mkpr — 작업 맥락으로 PR 올리기

현재 브랜치의 커밋을 GitHub PR로 올린다. 본문은 커밋·diff·플랜·실행 기록·이번 대화에서 확인한 사실로만 쓴다. 사용자가 제목과 본문을 확인하기 전에는 푸시하지 않는다. PR은 다른 사람이 읽는 공개 글이므로 확인 없이 올리지 않는다.

## 인자

- 첫 항목이 `KEY-숫자` 형식(예: `JIRA-1234`)이면 지라 티켓 번호로 쓴다.
- `draft` 항목이 있으면 초안 PR로 만든다.
- 나머지는 참고 사항이다.
  - base 브랜치를 지정할 수 있다. base를 정하는 순서는 「준비」 6에 있다.
  - 플랜 파일 경로가 있으면 그 플랜을 쓴다. 없으면 이번 대화에서 다룬 플랜을 쓰고, 그것도 없으면 플랜 없이 쓴다.
  - 리뷰어에게 전할 말은 본문 끝의 「리뷰어에게」 줄에 옮긴다.
  - 이슈 번호나 문서 링크는 본문 끝의 「관련」 줄에 넣는다.

## 준비

저장소 루트에서 아래 단계를 차례로 확인한다. 이 스킬에서 브랜치, base, 제목이 들어가는 명령 인자는 셸이 해석하지 않게 작은따옴표로 감싸고, 값 안의 작은따옴표는 Bash에서 `'\''`, PowerShell에서 `''`로 바꾼다.

1. `git remote get-url origin`이 실패하면 멈춘다. 성공하면 URL에서 호스트, 소유자, 저장소 이름을 얻는다. URL이 SSH 형식(`git@<호스트>:`, `<호스트>:<경로>`, `ssh://`)이면 `ssh -G <호스트>` 출력의 `hostname` 값을 호스트로 쓰고, 그 값이 `ssh.github.com`이면 `github.com`을 쓴다. SSH 설정의 별칭과 접속 지점을 GitHub 호스트로 바꾸기 위해서다. PR 대상 저장소는 `<호스트>/<소유자>/<이름>`인 `origin` 저장소다. 포크에서 원본 저장소로 올리는 PR은 다루지 않는다.
2. `git status --porcelain --untracked-files=no`가 실패하면 출력을 보여 주고 멈춘다. 출력이 있으면 멈추고, 미커밋 변경을 `commit` 스킬로 커밋하거나 정리하라고 알린다.
3. `git symbolic-ref HEAD`가 실패하면 detached HEAD로 보고 멈춘다. 사용자가 새 브랜치 이름을 주면 `git switch -c <이름>`으로 만들고 이어 간다. 성공하면 출력에서 `refs/heads/`를 뺀 값이 `<브랜치>`다. `--short`는 같은 이름의 태그가 있으면 `heads/<브랜치>`를 출력하므로 쓰지 않는다.
4. `gh auth status --active --hostname <호스트>`가 실패하면 출력을 보여 주고, 이후 `gh` 명령을 건너뛰고 다음 단계를 이어 간다. 이 경우 「자체 점검」까지 마친 뒤 「올리기」 대신 제목과 본문을 출력하고 멈춘다.
5. `gh pr list --repo <대상 저장소> --head <브랜치> --state open --json number,url,baseRefName,isCrossRepository`의 결과에서 `isCrossRepository`가 false인 PR을 기존 PR로 본다. 조회가 실패하면 출력을 보여 주고 멈춘다. 기존 PR이 여럿이면 지정한 base로 열린 PR을 기존 PR로 본다. base를 지정하지 않았거나 그 base로 열린 PR이 없으면 PR 목록을 보여 주고 멈춘다. 기존 PR이 있으면 새로 만들지 않는다. 그 PR의 제목과 본문을 바꿀지는 「올리기」 1에서 묻는다.
6. base를 정한다. 지정한 base가 있으면 그것을 쓴다. 없으면 5에서 찾은 기존 PR의 base를 쓴다. 기존 PR도 없으면 `git symbolic-ref refs/remotes/origin/HEAD`의 출력에서 `refs/remotes/origin/`을 뺀 이름을 쓰고, 이 명령이 실패하면 `gh repo view <대상 저장소> --json defaultBranchRef --jq .defaultBranchRef.name`의 결과를 쓴다. 둘 다 실패하면 사용자에게 묻는다. 지정한 base가 기존 PR의 base와 다르면 두 base를 알리고 멈춘다. 이때 PR의 base는 GitHub에서 바꾸거나, base 인자 없이 다시 실행하라고 안내한다.
7. 현재 브랜치가 base와 같으면 멈춘다. 사용자가 새 브랜치 이름을 주면 `git switch -c <이름>`으로 만들고 5부터 다시 확인한다.
8. `git fetch --no-recurse-submodules origin +refs/heads/<base>:refs/remotes/origin/<base>`로 base를 갱신한다. fetch가 실패하면 출력을 보여 주고 멈춘다.
9. `git rev-list --count refs/remotes/origin/<base>..refs/heads/<브랜치>`가 0이면 올릴 커밋이 없다고 알리고 멈춘다.

## 맥락 수집

시작할 때 `git rev-parse refs/heads/<브랜치>`의 값을 기록해 둔다.

| 출처 | 확인 명령·위치 | 본문에서 쓰는 곳 |
| --- | --- | --- |
| 커밋과 변경 | `git log --reverse --format='%h %s%n%b' refs/remotes/origin/<base>..refs/heads/<브랜치>`, `git diff --stat refs/remotes/origin/<base>...refs/heads/<브랜치>`, 필요한 파일의 `git diff refs/remotes/origin/<base>...refs/heads/<브랜치> -- <파일>` | 무엇을 바꿨나 |
| PR 템플릿 | `gh` 인증이 되어 있으면 `gh repo view <대상 저장소> --json pullRequestTemplates`. 인증이 안 되어 있으면 작업 트리의 저장소 루트·`.github/`·`docs/`에 있는 `pull_request_template.md`(대소문자 무관)와 `PULL_REQUEST_TEMPLATE/` 디렉터리 | 본문 구성 |
| 최근 PR 제목 | `gh pr list --repo <대상 저장소> --state merged --limit 10 --json title` | 제목 형식 |
| 플랜 | 목표·요구사항(요청, 의도와 이유, 비목표), 고른 접근과 택하지 않은 접근, 남은 보류·`[확인 필요]` | 왜 바꿨나, 무엇을 바꿨나, 에이전트용 맥락 |
| implan 기록 | 그 플랜 경로를 적은 `tmp/implan/*/progress.md`의 「전체 검증」 기록. 실행한 명령, 결과, 검증 대상 커밋이 모두 적혀 있고 그 커밋이 `git merge-base --is-ancestor <해시> refs/heads/<브랜치>`를 통과하는 기록 중 가장 최근 것만 쓴다 | 어떻게 확인했나 |
| 이번 대화 | 직접 실행한 빌드·테스트 명령과 결과, 사용자가 정한 결정 | 어떻게 확인했나, 왜 바꿨나, 에이전트용 맥락 |

「커밋과 변경」 행의 명령이 실패하면 출력을 보여 주고 멈춘다.

다음은 본문에 넣지 않는다.

- 리뷰 지적·판정·수정 이력(lwork·pwork·rplan 실행 기록). 내부 실행 로그다.
- `plans/`, `tmp/` 같은 로컬 경로와 로컬 절대 경로. 리뷰어가 열 수 없다.
- 플랜의 결정 주체 표시, 비밀 값, 개인 정보.

## 초안

**제목**은 최근 PR 제목 형식을 따른다. 최근 PR이 없으면 `../commit/SKILL.md`의 「타이틀」 형식을 쓴다. 커밋이 하나면 그 커밋 제목에서 시작한다. 제목에는 큰따옴표를 쓰지 않는다. Windows PowerShell 5.1은 외부 명령에 인자를 넘길 때 큰따옴표를 지우기 때문이다.

PR 템플릿은 파일 이름이 `pull_request_template.md`(대소문자 무관)인 것이 있으면 그것을 쓴다. 없으면 나머지 템플릿을 쓰고, 템플릿이 여럿이면 사용자에게 고르게 한다.

**본문**은 PR 템플릿이 있으면 템플릿의 섹션과 순서를 그대로 쓴다. 채울 내용이 없는 칸은 템플릿의 안내를 따르고, 안내가 없으면 "없음"으로 둔다. 템플릿에 리뷰 중점 사항을 묻는 칸은 아래 「리뷰어에게」 규칙으로 채우고, 옮길 말이 없으면 채울 내용이 없는 칸으로 본다. 템플릿 칸이 아래 「왜 바꿨나」·「무엇을 바꿨나」·「어떻게 확인했나」와 같은 내용을 물으면 그 항목의 규칙으로 채운다. 템플릿이 없으면 아래 순서로 쓴다.

```markdown
## 왜 바꿨나
## 무엇을 바꿨나
## 어떻게 확인했나

리뷰어에게: <사용자가 준 전달 사항>

관련: <지라 번호, 이슈, 문서 링크>
```

- 왜 바꿨나: 해결하려는 문제나 요청과 이 방법을 고른 이유를 쓴다. 택하지 않은 방법이 있으면 버린 이유를 한 줄로 쓴다.
- 무엇을 바꿨나: 바뀐 동작을 목록으로 쓴다.
  - 바뀐 대상(스킬, 모듈, 화면)이 여럿이면 대상마다 `**<대상>**: <요지>` 항목을 두고, 같은 대상의 나머지 내용은 그 아래 하위 항목으로 묶는다. `**<대상>**:`은 양식이 정한 표식이고, 대상 이름은 백틱 없이 굵은 글씨로만 쓴다. 요지는 동사가 있는 문장으로 쓴다.
  - 사용자에게 보이는 변경이나 호환성이 깨지는 변경이 있으면, 대상별로 묶지 않았을 때는 첫 항목에 쓰고 묶었을 때는 그런 변경이 속한 대상들을 다른 대상보다 앞에 둔다.
  - 동작이 바뀐 항목은 한 항목 안에 이전 동작과 바뀐 동작을 한 문장씩 쓴다. 예: "전에는 저장에 실패해도 창이 닫혔음. 이제 오류를 보여 주고 창을 유지함."
  - 플랜에 남은 보류나 `[확인 필요]`가 있으면 마지막 항목에 "이번 PR에 넣지 않은 것"으로 적는다.
- 어떻게 확인했나: 실제로 실행한 명령과 결과만 쓴다. 실행하지 않은 검증은 "확인하지 않음: <검증>"으로 적는다. implan 기록의 검증 대상 커밋이 브랜치 끝 커밋(`refs/heads/<브랜치>`)이 아니면 그 결과는 "<해시> 기준"으로 적는다. 그 뒤 커밋을 이번 대화에서 검증하지 않았으면 "확인하지 않음"으로 적는다. 화면이 바뀌는 변경이면 리뷰어가 따라 할 확인 절차를 번호 단계로 적고, 그 아래에 `스크린샷: (첨부 필요)` 자리를 남긴다.
- 리뷰어에게: 사용자가 리뷰어에게 전할 말을 줬을 때만 그 말을 옮긴다. 에이전트가 검토할 곳을 골라 요청하지 않는다. 리뷰가 그 부분으로 쏠려 다른 곳을 덜 보게 되기 때문이다. 옮길 말이 없으면 이 줄을 뺀다.
- 관련: 지라 번호와 사용자가 준 이슈 번호, 문서 링크를 한 줄로 적는다. GitHub 이슈를 닫는 `Fixes #<번호>`는 사용자가 그 이슈 번호를 줬을 때만 쓴다. 적을 것이 없으면 이 줄을 뺀다.
- 본문 끝 attribution 줄은 실행 중인 도구의 설정을 그대로 따른다. 이 줄은 문체 검사에서 뺀다.

### 문체

- 본문은 커밋 메시지와 같은 언어로 쓴다.
- 한국어 제목과 본문은 `../_shared/writing-ko.md`의 「문장 모양」을 따른다.

### 에이전트용 맥락

PR을 리뷰하거나 리뷰 지적에 대응하는 에이전트는 로컬의 플랜과 실행 기록을 읽을 수 없다. 그 에이전트가 합의한 범위를 기준으로 판단할 수 있게 본문 끝에 접힌 블록을 붙인다. 블록은 「관련」 줄 뒤, attribution 줄 앞에 둔다. PR 템플릿이 있어도 템플릿 내용 뒤에 붙인다.

```markdown
<details>
<summary>에이전트용 작업 맥락</summary>

### 요구사항
### 제외 범위
### 확정 사항
### 검증 범위
</details>
```

- 작성 원칙은 `../_shared/parallel/brief.md`를 따른다.
- 요구사항: PR 리뷰어가 열 수 있는 원문(티켓, 문서 링크)은 위치와 해당 절을 적고, 원문에 없는 합의만 덧붙인다. 플랜이나 이번 대화처럼 로컬에만 있는 요구사항은 필요한 내용을 옮겨 적는다.
- 제외 범위에는 플랜의 비목표도 넣는다.
- 검증 범위: 실행한 검증과, 「어떻게 확인했나」에 "확인하지 않음"으로 적은 검증을 쓴다.
- 설계 의도나 구현을 정당화하는 설명은 쓰지 않는다. 특정 지적을 하지 말라는 지시도 쓰지 않는다. 리뷰어가 기준만 받고 결론은 스스로 내리게 하기 위해서다.
- 이 블록에는 「문체」와 「자체 점검」 2의 문체 검사를 적용하지 않는다. 항목을 빠짐없이 짧게 쓴다.
- 플랜도 없고 대화에서 확인한 요청도 없으면 이 블록을 넣지 않는다.

## 자체 점검

1. 사실 대조: 본문의 문장마다 근거(커밋, diff, 플랜, implan 기록, 이번 대화의 실행 결과, 사용자가 준 인자, 이번 대화에서 사용자가 정한 결정)를 찾는다. 근거가 없는 문장은 지운다.
2. 문체 검사: 한국어 제목과 본문은 `../_shared/writing-ko.md`의 「점검표」로 고친다.

## 올리기

1. 대상 저장소, base, 브랜치, 커밋 수, draft 여부, 제목, 본문 전문을 보여 주고 확인을 받는다. 사용자가 고치라고 하면 반영하고 「자체 점검」을 다시 한 뒤 다시 보여 준다.
   - 기존 PR이 있으면 먼저 `git fetch --no-recurse-submodules origin +refs/heads/<브랜치>:refs/remotes/origin/<브랜치>`로 원격 브랜치를 갱신한다. fetch가 실패하면 출력을 보여 주고 멈춘다. 그 PR의 번호, 주소, base와 이번 푸시로 그 PR에 더해질 커밋 수(`git rev-list --count refs/heads/<브랜치> ^refs/remotes/origin/<브랜치> ^refs/remotes/origin/<base>`)도 보여 준다. `draft` 인자를 줬으면 기존 PR에는 적용하지 않는다고 알린다. 이때 받는 확인은 그 PR의 제목과 본문을 이번 초안으로 바꿀지에 대한 것이다. 바꾸지 않기로 하면 푸시하지 않고 멈춘다.
2. 확인을 받으면 먼저 확인받은 본문을 파일 쓰기 도구로 실행 디렉터리 `tmp/mkpr/<yyyyMMdd-HHmmss>`의 `body.md`에 UTF-8로 저장한다. 본문이 셸을 거치지 않게 해서 백틱, `$`, 한국어가 바뀌지 않게 하기 위해서다. 저장에 실패하면 푸시하지 않고 멈춘다. 이어서 `git remote get-url --push --all origin`의 URL마다 「준비」 1과 같은 방식으로 호스트, 소유자, 이름을 얻어 대상 저장소와 비교한다. 하나라도 다르면 그 URL의 호스트, 소유자, 이름만 알리고 멈춘다. URL에 인증 정보가 들어 있을 수 있어서 URL 전체는 보여 주지 않는다. 이어서 `git rev-parse refs/heads/<브랜치>`를 「맥락 수집」을 시작할 때 기록한 값과 비교한다. 값이 다르면 「준비」 9부터 다시 해서 초안을 고치고 다시 확인을 받는다. 값이 같으면 `git push --no-follow-tags --recurse-submodules=no -u origin refs/heads/<브랜치>:refs/heads/<브랜치>`로 푸시한다. 원격이 푸시를 거부하면 멈추고 출력을 보여 준다. force push는 하지 않는다.
3. 제목은 「준비」의 인용 규칙에 따라 넘긴다. 본문은 2에서 저장한 `body.md`의 경로로 넘긴다.
   - 새 PR: `gh pr create --repo <대상 저장소> --base <base> --head <브랜치> --title '<제목>' --body-file '<body.md 경로>'`, `draft`면 `--draft`를 붙인다.
   - 기존 PR이 있고 사용자가 바꾸기로 했으면: `gh pr edit <번호> --repo <대상 저장소> --title '<제목>' --body-file '<body.md 경로>'`.

## 최종 보고

- PR 주소, 대상 저장소, 제목, base
- 본문에 쓴 맥락 출처와, 찾지 못했거나 쓰지 않은 출처와 그 이유(플랜 없음, implan 기록에 검증 명령 없음 등)
- "확인하지 않음"으로 적은 검증
- 에이전트용 맥락 블록을 넣었는지 여부. 넣지 않았으면 그 이유
- 본문에 남긴 `스크린샷: (첨부 필요)` 자리. 사용자가 PR 화면에서 붙여야 한다.
- `git check-ignore -q tmp/mkpr/`가 실패하면, 저장한 `body.md`가 Git이 추적하지 않는 파일로 남는다는 사실과 그 경로
