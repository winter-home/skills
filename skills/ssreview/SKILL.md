---
name: ssreview
description: "단일 커밋 또는 지정한 커밋 범위의 최종 누적 변경에 불필요한 구현·테스트 확장이 있는지 검토한다. 커밋된 변경의 범위와 간결성 점검에 사용한다."
disable-model-invocation: true
argument-hint: "<커밋 범위 | 단일 커밋> [리뷰 참고 사항 (선택)]"
allowed-tools: Read Grep Glob Bash(git status *) Bash(git diff *) Bash(git show *) Bash(git log *) Bash(git grep *) Bash(git rev-parse *) Bash(git merge-base *) Bash(git ls-tree *) Bash(git hash-object -t tree --stdin) PowerShell(git status *) PowerShell(git diff *) PowerShell(git show *) PowerShell(git log *) PowerShell(git grep *) PowerShell(git rev-parse *) PowerShell(git merge-base *) PowerShell(git ls-tree *) PowerShell(git hash-object -t tree --stdin)
---

# ssreview — 커밋 범위·간결성 리뷰

사용자가 제공한 인자(`$ARGUMENTS`)의 단일 커밋 또는 커밋 범위에 요청 범위를 벗어난 변경이나 불필요한 구현·테스트 확장이 있는지 리뷰한다. 범위 뒤의 나머지 인자는 리뷰 참고 사항이다.

## 범위와 근거

`../_shared/review/commit-range-scope.md`를 완전히 읽고 그에 따라 범위와 근거를 확인한다.

## 리뷰

`../_shared/review/simplicity-guidelines.md`를 완전히 읽고 그 기준을 적용한다.
