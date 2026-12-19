---
name: sreview
description: "미커밋된 staged 및 unstaged tracked 변경에 불필요한 구현·테스트 확장이 있는지 검토한다. 요청 범위와 동작을 유지하면서 단순화할 수 있는지 점검할 때 사용한다."
disable-model-invocation: true
argument-hint: "[리뷰 참고 사항 (선택)]"
allowed-tools: Read Grep Glob Bash(git status *) Bash(git diff *) Bash(git show *) Bash(git log *) Bash(git grep *) PowerShell(git status *) PowerShell(git diff *) PowerShell(git show *) PowerShell(git log *) PowerShell(git grep *)
---

# sreview — 변경 범위·간결성 리뷰

`$ARGUMENTS`는 리뷰 참고 사항이다.

`../_shared/review/uncommitted-scope.md`(범위와 근거)와 `../_shared/review/simplicity-guidelines.md`(리뷰 기준)를 완전히 읽고 따른다.
