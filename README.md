# wt

Codex와 Claude Code에서 쓰는 코드 리뷰·플랜 실행·커밋 스킬 플러그인이다.

## 구성

```text
plugin.json                       Codex용 Agent Plugins 1.0 매니페스트
.claude-plugin/plugin.json        Claude Code 매니페스트
.claude-plugin/marketplace.json   공용 설치 카탈로그
skills/                           두 도구가 사용하는 스킬 원본
```

`skills/`만 수정한다. `.agents/skills`는 로컬 탐색용 링크이며 플러그인 설치에는 필요하지 않다.

| 스킬 | 용도 |
| --- | --- |
| `creview` | 미커밋 변경 코드 리뷰 |
| `ccreview` | 지정한 커밋·범위 리뷰 |
| `areview` | 미커밋 변경이 추가·변경한 단위와 그 경계의 아키텍처 리뷰 |
| `aareview` | 지정한 커밋·범위가 추가·변경한 단위와 그 경계의 아키텍처 리뷰 |
| `sreview` | 변경 범위·불필요한 확장 리뷰 |
| `ssreview` | 지정한 커밋·범위의 불필요한 확장 리뷰 |
| `vreview` | 리뷰 지적과 처방 검증 |
| `pwork` | 새 세션 리뷰어 병렬 실행·검증·보고 |
| `pjob` | 지정한 작업의 병렬 점검·분석·제안과 결과 검증 |
| `ppwork` | 지정한 커밋·범위의 병렬 리뷰·검증·보고 |
| `lwork` | 리뷰·수정 반복과 실패 복구, 성공 시 커밋 |
| `mkplan` | 요구사항·설계를 합의하고 적절한 작업 단위로 단계를 나눠 구현 플랜 생성 |
| `rplan` | 구현 전 플랜 파일 병렬 검토·검증 |
| `implan` | 플랜 단계별 구현·검증·리뷰·커밋 |
| `retro` | 실행 기록의 반복 지적을 재발 방지 후보로 정리 |
| `commit` | 프로젝트 메시지 규칙에 따른 커밋 |
| `mkpr` | 커밋과 작업 맥락으로 PR 제목·본문을 쓰고 확인을 받아 푸시·PR 생성 |
| `prompt-master` | AI 도구용 프롬프트 작성·개선 |
| `skcheck` | 스킬 문서·호출 설정·목록·플러그인 등록 정보의 정합성 리뷰 |
| `handoff` | 작업 맥락·플랜·미커밋 변경·푸시하지 않은 커밋을 다른 PC용 압축 파일로 내보내기 |
| `takeover` | 이전 세션 기록이나 handoff 압축 파일을 현재 프로젝트 상태와 대조해 작업 맥락 복원 |

## 설치

아래 명령은 플러그인 구성이 저장소에 커밋·푸시된 뒤 사용한다.

### Claude Code

```powershell
claude plugin marketplace add winter-home/skills
claude plugin install wt@winter-home-skills
```

새 세션에서 `/wt:pwork c11`처럼 호출한다.

`/wt:pwork c11s01a11`, `/wt:lwork c11s01a11`, `/wt:implan plans/plan.md c11s01a11 3단계`처럼 리뷰 구성을 지정한다. `c`는 코드, `s`는 간결성, `a`는 구조·설계이며 각 두 자리는 Codex·Claude 수(0~2)다. 그룹 순서는 자유이고 생략한 종류는 0명이며 기본은 `c11s01`이다. 여러 계층·모듈에 걸친 변경에는 `a`를 붙인다(예: `c11s01a11`). 리뷰 스킬이 아닌 일반 Codex·Claude 세션은 `j`와 두 자리로 지정한다(예: `j21`).

`/wt:areview`는 로컬 미커밋 변경을 대상으로, 변경이 추가·변경한 단위와 그것이 닿는 경계의 책임 배치·의존 방향·상태 소유·공유 계약을 검토한다. `/wt:areview 인증·권한 영역의 경계`처럼 리뷰 참고 사항을 덧붙일 수 있다.

`/wt:pjob j21 로그인 기능에 문제 없는지 확인해봐`는 Codex 2명·Claude 1명에게 같은 요청을 보내 결과를 검증한다. 미커밋 변경에 한정하지 않으며 파일은 수정하지 않는다.

`/wt:mkplan 로그인 기능 구현`은 프로젝트 루트의 `plans/`에 `202610311005_로그인-기능-구현.md` 같은 플랜을 생성한다. 플랜을 쓰기 전에 이해한 요구사항과 설계를 보여 주고 승인을 받으며, 세션 구성 없이 대화에서 이 작업의 설계를 이미 승인했으면 이 승인 과정만 건너뛰고, 어느 경우든 사용자가 확인하지 않은 리뷰 수용 기준 항목은 플랜을 만들기 전에 확인받는다(mkplan 「생성」 2·「설계 합의」). `/wt:mkplan JIRA-1234 로그인 기능 구현`처럼 지라 번호를 앞에 주면 파일명이 `202610311005_JIRA-1234-로그인-기능-구현.md`가 된다. Git 저장소에서 `/wt:mkplan j21 로그인 기능 구현`처럼 세션 구성을 주면 Codex 2명·Claude 1명이 각자 설계안을 내고, 검증·비교한 뒤 사용자가 고른 설계로 플랜을 만든다. 단계별 체크리스트·완료 조건, 리뷰 지적 가운데 고칠 대상과 한계로 기록할 대상을 정한 리뷰 수용 기준, 요구사항이 암시하지만 단계 완료 조건이 다루지 않는 위험 상황을 적은 검토 초점과 진행 중 갱신 규칙을 포함하며 구현은 시작하지 않는다. Git 저장소에서 생성할 플랜 파일이 무시되지 않으면 동의를 받아 저장소의 `info/exclude`에 `/plans/`를 추가한다.

`/wt:rplan plans/plan.md j11`은 구현 전에 플랜을 Codex 1명·Claude 1명에게 검토시키고 결과를 검증해 권장안을 보고한다. git에서 무시된 플랜도 대상이며 플랜은 수정하지 않는다.

커밋된 변경은 `/wt:ccreview HEAD`, `/wt:aareview HEAD~3..HEAD`, `/wt:ssreview HEAD~3..HEAD`, `/wt:ppwork main...HEAD c11`처럼 범위를 먼저 지정한다.

`/wt:implan plans/plan.md c11 3단계`는 3단계만 구현·검증·리뷰·커밋한다. 단계 인자를 생략하면 첫 미완료 단계부터 끝까지 실행한다. 어느 경우든 플랜에 보류를 뺀 미완료 작업이 남지 않으면 「전체 검증」(요구사항 대조 포함)을 수행한다. 플랜의 리뷰 수용 기준에 항목이 있으면 리뷰는 그 기준으로 판정한다. lwork가 복구 판단에서 「범위 미정 실패」로 분류하면(기준이 정하지 않은 경우가 라운드마다 새로 나와 실패한 경우) 자동화만 줄이는 기본 동작을 기준에 에이전트 결정으로 더해 이어 갈 수 있으며, 더한 항목은 최종 보고에 따로 보인다. 적용 조건과 멈추는 경우는 vreview의 「리뷰 수용 기준」과 lwork의 「범위 미정 실패」·「범위 미정 처리」를 따른다.

리뷰어가 사용 한도로 멈추면 lwork가 멈추고, implan에서 실행했으면 implan도 멈춘다. HEAD와 미커밋 변경을 중단 때와 같게 두고 같은 명령으로 다시 호출하면 멈춘 라운드부터 이어 갈 수 있다. 이어 갈 중단 기록을 고르는 방법과 예외는 lwork의 「이어 하기」와 implan의 「사용 한도 이어 하기」를 따른다.

지라 번호는 `/wt:lwork JIRA-1234 c11`, `/wt:implan JIRA-1234 plans/plan.md c11 3단계`처럼 첫 인자로 지정한다. 일반·복구 커밋 모두 같은 번호를 사용한다.

구현을 마친 브랜치는 `/wt:mkpr`로 올린다. 커밋·diff·플랜·implan 기록·대화에서 확인한 사실로 PR 제목과 본문을 쓰고, 번역투 표현을 점검한 뒤 보여 준다. 플랜이나 대화에서 확인한 요청, 확인하지 않고 남긴 전제가 있으면 본문 끝에 리뷰 에이전트가 로컬 플랜 없이 판단할 수 있도록 요구사항, 제외 범위, 확정 사항을 접힌 블록으로 붙인다. 확인을 받으면 푸시하고 `gh pr create`로 PR을 만든다. `/wt:mkpr JIRA-1234 draft release/26.8 기준, plans/plan.md`처럼 지라 번호, 초안 여부, base 브랜치, 플랜을 줄 수 있다. 저장소에 PR 템플릿이 있으면 그 구성을 따른다. PR은 `origin` 저장소에 만든다. 미커밋 변경이 있거나 현재 브랜치가 base이면 멈추며, PR을 만들려면 GitHub CLI(`gh`)가 인증되어 있어야 한다.

`/wt:retro plans/plan.md`는 그 플랜의 implan·lwork·pwork 실행 기록에서 반복된 지적을 모아 재발 방지 후보를 보고하고, `tmp/retro/`가 git에서 무시되면 그 아래에 보고서를 저장한다. 인자를 생략하면 전체 기록을 본다. 후보는 적용하지 않는다.

다른 PC로 작업을 옮길 때는 원래 PC에서 `/wt:handoff plans/plan.md`를 실행한다. 담을 목록과 비밀 검사 결과를 확인받은 뒤 `tmp/handoff/<시각>/`에 압축 파일을 만들며 업로드하지 않는다. 압축 파일을 다른 PC로 옮기고, 같은 원격을 fetch한 깨끗한 clone에서 `/wt:takeover <압축 파일> 남은 단계 진행해`를 실행하면, 적용할 커밋·패치·복원 파일을 보여 주고 확인받아 fast-forward·패치 적용·파일 복원을 한 뒤 `HANDOFF.md`와 플랜으로 이어 간다. 브랜치 불일치나 충돌이 있으면 브랜치를 바꾸지 않고 멈춰 시작점을 안내한다.

### Codex

```powershell
codex plugin marketplace add winter-home/skills
codex plugin add wt@winter-home-skills
```

Codex 앱을 다시 열거나 새 세션을 시작한 뒤 플러그인의 스킬 목록에서 실행한다. 로컬 설치를 시험할 때는 양쪽 `marketplace add`의 저장소 이름 대신 깨끗한 패키지 폴더의 절대 경로를 쓸 수 있다.

### 업데이트

Windows에서는 저장소 루트의 `update-plugins.cmd`를 더블클릭하면 Claude Code·Codex에 `wt`, `document-skills`, `example-skills`, `discernment-nudge`를 설치하거나 갱신한다. 필요한 마켓플레이스도 없으면 등록하며, Claude Code 플러그인은 사용자 범위에 설치·갱신한다. 실패하면 해당 단계에서 멈추고 결과 창을 유지한다. 완료 후 앱을 다시 열거나 새 세션을 시작한다.

## 실행 조건

- 리뷰 스크립트는 Git과 PowerShell 7.2 이상을 사용한다. 선택한 리뷰어의 `codex`·`claude` CLI가 PATH에 있고 각각 인증되어 있어야 한다.
- 리뷰 결과는 작업 대상 저장소의 `tmp/`에 쓴다. 현재 스크립트는 저장소 안의 결과 폴더가 Git ignore 대상일 것을 요구하므로 실행 전에 해당 저장소의 `tmp/` ignore 설정을 확인한다.
- 리뷰어는 패키지의 `creview`·`sreview`·`areview`(커밋 범위는 `ccreview`·`ssreview`·`aareview`) 파일을 직접 읽는다. 대상 프로젝트에 같은 이름의 스킬을 복사할 필요가 없다.
- 각 스킬의 stage·커밋·초기화·검증 권한은 해당 `SKILL.md`와 대상 프로젝트 규칙을 따른다.

## 로컬 검증과 배포

`/wt:skcheck`는 현재 프로젝트의 스킬과 관련 문서를 직접 읽고 정합성을 검토한다. `/wt:skcheck <경로>`로 다른 프로젝트나 단일 스킬을 지정할 수 있다. 별도 검사기나 설정 파일은 필요하지 않다.

`plugin.json`, `.claude-plugin/`, `skills/`, 이 README만 별도 폴더에 복사해 검증한다. 기존 `.claude/`, `.agents/`, 개발 환경용 `.mcp.json`, `tmp/`는 패키지에 넣지 않는다.

```powershell
claude plugin validate <패키지폴더> --strict
claude --plugin-dir <패키지폴더> plugin list --json
```

배포할 때 두 플러그인 매니페스트의 이름·버전을 함께 맞춘다. 버전을 올려 설치된 사본이 갱신되도록 한다.

형식 참고: [OpenAI 플러그인 패키징](https://developers.openai.com/plugins/build/plugins), [Claude 플러그인 매니페스트](https://code.claude.com/docs/en/plugins/manifest-reference).
