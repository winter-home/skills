---
name: aareview
description: "단일 커밋 또는 지정한 커밋 범위의 최종 누적 변경을 아키텍처 관점에서 검토한다. 여러 기능·계층·하위 시스템에 미치는 구조·설계 영향을 점검할 때 사용한다."
disable-model-invocation: true
argument-hint: "<커밋 범위 | 단일 커밋> [리뷰 참고 사항 (선택)]"
allowed-tools: Read Grep Glob Bash(git status *) Bash(git diff *) Bash(git show *) Bash(git log *) Bash(git grep *) Bash(git rev-parse *) Bash(git merge-base *) Bash(git ls-tree *) Bash(git hash-object -t tree --stdin) PowerShell(git status *) PowerShell(git diff *) PowerShell(git show *) PowerShell(git log *) PowerShell(git grep *) PowerShell(git rev-parse *) PowerShell(git merge-base *) PowerShell(git ls-tree *) PowerShell(git hash-object -t tree --stdin)
---

# aareview — 커밋 범위 아키텍처·구조 설계 리뷰

사용자가 제공한 인자(`$ARGUMENTS`)의 단일 커밋 또는 커밋 범위가 여러 기능·계층·하위 시스템에 미치는 구조적 영향을 리뷰한다. 범위 뒤의 나머지 인자는 리뷰 참고 사항이다.

## 범위와 근거

`../_shared/review/commit-range-scope.md`를 완전히 읽고 그에 따라 범위와 근거를 확인한다. 이 스킬은 다음을 더한다.

- 구조적 영향을 판단하는 데 필요한 기존 코드·문서와 여러 기능·계층·하위 시스템까지 조사한다. 기존 구조는 비교 기준 tree에서 확인해 종료 tree의 구조와 비교한다.
- 검토 영역에 적용되는 `AGENTS.md`에 지정된 리뷰·설계 지침을 확인한다.
- 필수 자료에 접근할 수 없으면 검토 미완료와 접근 불가 범위를 보고한다.

## 리뷰

`../_shared/review/architecture-guidelines.md`를 완전히 읽고 그 기준을 적용한다.
