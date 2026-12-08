---
name: ccreview
description: "단일 커밋 또는 지정한 커밋 범위의 최종 누적 변경을 일반적인 코드 리뷰 기준으로 검토한다. 과거 tree나 임의 Git 범위 리뷰에 사용한다."
disable-model-invocation: true
argument-hint: "<커밋 범위 | 단일 커밋> [리뷰 참고 사항 (선택)]"
allowed-tools: Read Grep Glob Bash(git status *) Bash(git diff *) Bash(git show *) Bash(git log *) Bash(git grep *) Bash(git rev-parse *) Bash(git merge-base *) Bash(git ls-tree *) Bash(git hash-object -t tree --stdin) PowerShell(git status *) PowerShell(git diff *) PowerShell(git show *) PowerShell(git log *) PowerShell(git grep *) PowerShell(git rev-parse *) PowerShell(git merge-base *) PowerShell(git ls-tree *) PowerShell(git hash-object -t tree --stdin)
---

# ccreview — 커밋 범위 코드 리뷰

사용자가 호출 시 제공한 인자(`$ARGUMENTS`)로 지정한 단일 커밋 또는 커밋 범위를 일반적인 코드 리뷰 기준으로 리뷰한다. 범위 뒤의 나머지 인자는 리뷰 참고 사항이며, 이를 반영하되 전체 변경의 중대한 문제도 놓치지 않는다.

## 범위와 근거

`../_shared/review/commit-range-scope.md`를 완전히 읽고 그에 따라 범위와 근거를 확인한다.

## 리뷰

`../_shared/review/code-review-guidelines.md`를 완전히 읽고 그 기준을 적용한다.
