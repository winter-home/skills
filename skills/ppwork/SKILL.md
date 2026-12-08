---
name: ppwork
description: "단일 커밋 또는 커밋 범위를 새 세션의 codex·claude 리뷰어(ccreview·ssreview·aareview)로 한 번 병렬 리뷰하고, 지적을 vreview 절차로 검증해 보고한다. 코드는 수정하지 않는다."
disable-model-invocation: true
argument-hint: "<커밋 범위 | 단일 커밋> [리뷰어 구성 (예: c11s01a11, 기본 c11s01)] [리뷰 참고 사항 (선택)]"
allowed-tools: Read Grep Glob Write Bash(git *) Bash(pwsh -NoProfile -File "${CLAUDE_SKILL_DIR}/../_shared/parallel/run-sessions.ps1" *) PowerShell(git *)
---

# ppwork — 커밋 범위 병렬 리뷰·검증

커밋된 최종 누적 변경을 새 세션 리뷰어들이 병렬로 한 번 리뷰하고, 이 세션이 지적을 vreview 절차로 검증해 보고한다. 권장안 적용·stage·커밋·checkout은 하지 않는다.

## 인자

먼저 단일 커밋 또는 커밋 범위를 해석한다. 범위 뒤의 구성 토큰은 `../pwork/SKILL.md`의 「인자」 규칙을 따르며, 숫자로만 된 단일 ref를 구성으로 해석하지 않는다. 나머지는 리뷰 참고 사항이다.

| 그룹 | 리뷰 스킬(Codex·Claude 공통) |
| --- | --- |
| `c` | `ccreview` |
| `s` | `ssreview` |
| `a` | `aareview` |

예: `HEAD c11s01a11`, `main...HEAD a11`, `abc123부터 def456까지 c11 인증 흐름`.

## 준비

준비와 리뷰어 실행은 저장소 루트에서 한다.

1. `../_shared/review/commit-range-scope.md`를 완전히 읽고 범위를 확정한다. working tree의 변경 유무와 무관하게 진행하며 `git add -N`은 하지 않는다. 대상 diff가 없으면 종료한다.
2. 실행 디렉터리 `tmp/ppwork/<yyyyMMdd-HHmmss>`는 `git check-ignore -q <실행 디렉터리>/`가 성공할 때만 만든다. 실패하면 실행 스크립트가 시작하지 않는다고 알리고, 사용자가 동의하면 `git rev-parse --path-format=absolute --git-path info/exclude`가 가리키는 파일 끝에 `/tmp/`를 한 줄로 추가한 뒤 다시 확인한다. 동의하지 않거나 다시 확인해도 실패하면 종료한다.
3. 실행 디렉터리에 `brief.md`를 작성한다. `../pwork/SKILL.md`의 「brief 원칙」·「원문 접근」을 따르되, Git 대상으로는 미커밋 변경 대신 사용자 입력 범위, 고정한 `<base>..<end>`, 종료 커밋을 적는다. 플랜 작업 중이면 확인된 플랜 경로·현재 단계를 리뷰 참고 사항과 별개인 작업 맥락으로 포함한다. 원문 확인도 종료 tree 기준으로 한다. 과거 변경의 목적이 불명확하면 그렇게 적고 현재 요청을 과거 요구사항으로 간주하지 않는다.

## 실행·검증

`../pwork/SKILL.md`를 읽고 「리뷰」·「실행 환경과 대기」·「최종 보고」를 적용하되 아래 차이를 따른다.

고정한 범위를 공유 스크립트에 전달한다. 각 리뷰어는 같은 범위를 구성에 따라 위 표의 스킬로 검토한다.

```
pwsh -NoProfile -File "<이 스킬 디렉터리>/../_shared/parallel/run-sessions.ps1" -Spec <구성> -CommitRange "<base>..<end>" -OutDir "<실행 디렉터리>" -BriefFile "<실행 디렉터리>/brief.md"
```

- `<이 스킬 디렉터리>`에는 이 스킬 디렉터리의 절대 경로를 `/` 구분자로 넣고 나머지는 위 형태 그대로 쓴다.
- 분리 프로세스로 실행할 때도 `-CommitRange`와 필요한 `-SourceDirsFile`을 전달한다.
- 대상 diff가 있는데 "변경 사항 없음"으로 끝난 리뷰는 실패다. working tree 변경 유무로 성공을 판단하지 않는다. `worktreeUnchanged`가 false이면 검증은 이어 가되, 실행 중 HEAD나 작업 트리가 바뀌었다고 최종 보고에 남기고 자동으로 되돌리지 않는다.
- 「지적 정리」의 creview·areview는 각각 ccreview·aareview로 읽는다.
- vreview의 사실 확인과 이력 조회도 고정한 종료 tree·커밋을 기준으로 한다. 현재 checkout의 파일·이력과 섞지 않는다.
- 최종 보고에 사용자 입력 범위, 실제 diff 명령, 종료 커밋을 포함한다.
