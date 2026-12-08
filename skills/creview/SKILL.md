---
name: creview
description: "미커밋된 staged 및 unstaged tracked 변경을 일반적인 코드 리뷰 기준으로 검토한다. 커밋 전 로컬 변경 점검에 사용한다."
disable-model-invocation: true
argument-hint: "[리뷰 참고 사항 (선택)]"
allowed-tools: Read Grep Glob Bash(git status *) Bash(git diff *) Bash(git show *) Bash(git log *) Bash(git grep *) PowerShell(git status *) PowerShell(git diff *) PowerShell(git show *) PowerShell(git log *) PowerShell(git grep *)
---

# creview — 미커밋 코드 리뷰

미커밋 변경을 일반적인 코드 리뷰 기준으로 리뷰한다. 사용자가 호출 시 제공한 리뷰 참고 사항(`$ARGUMENTS`)을 반영하되 전체 변경의 중대한 문제도 놓치지 않는다.

## 범위와 근거

`../_shared/review/uncommitted-scope.md`를 완전히 읽고 그에 따라 범위와 근거를 확인한다.

## 리뷰

`../_shared/review/code-review-guidelines.md`를 완전히 읽고 그 기준을 적용한다.
