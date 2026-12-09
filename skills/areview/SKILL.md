---
name: areview
description: "미커밋된 staged·unstaged tracked 변경의 아키텍처를 검토한다. 변경이 추가·변경한 모듈·타입·공개 함수와 그것이 닿는 경계의 책임 배치, 의존 방향, 상태 소유와 공유 계약을 점검할 때 사용한다."
disable-model-invocation: true
argument-hint: "[리뷰 참고 사항 (선택)]"
allowed-tools: Read Grep Glob Bash(git status *) Bash(git diff *) Bash(git show *) Bash(git log *) Bash(git grep *) PowerShell(git status *) PowerShell(git diff *) PowerShell(git show *) PowerShell(git log *) PowerShell(git grep *)
---

# areview — 아키텍처·구조 설계 리뷰

미커밋 변경이 추가·변경한 단위와 그것이 닿는 경계의 구조 설계를 리뷰한다. 호출 인자(`$ARGUMENTS`)는 리뷰 참고 사항이다.

## 범위와 근거

`../_shared/review/uncommitted-scope.md`를 완전히 읽고 그에 따라 범위와 근거를 확인한다. 이 스킬은 다음을 더한다.

- 구조적 영향을 판단하는 데 필요한 기존 코드·문서와 변경 단위가 닿는 경계까지 조사한다.
- 검토 영역에 적용되는 `AGENTS.md`에 지정된 리뷰·설계 지침을 확인한다.
- 필수 자료에 접근할 수 없으면 검토 미완료와 접근 불가 범위를 보고한다.

## 리뷰

`../_shared/review/architecture-guidelines.md`를 완전히 읽고 그 기준을 적용한다.
