# 부록 B. 데이터 출처와 정답 생성 방법

## 1. 원본에서 가져온 파일 (MIT 라이선스, `NOTICE.md` 참고)

| 파일 | 출처 |
|---|---|
| `maps/random-32-32-20.map` | Start-Kit v2.1.2 `example_problems/random.domain/maps/` |
| `agents/random_32_32_20_100.agents` | Start-Kit v2.1.2 `example_problems/random.domain/agents/` |
| `tasks/random_32_32_20_2000.tasks` | Start-Kit v2.1.2 `random_32_32_20.tasks`(10만 개)의 앞 2000개 |
| `maps/warehouse_small.map` | PlanViz `example/warehouse_small.map` |
| `agents/warehouse_small_20.agents` | PlanViz `example/warehouse_small_2024.json`의 `start`를 선형 위치로 변환 |
| `tasks/warehouse_small.tasks` | 같은 파일의 `tasks`(73개)를 선형 위치로 변환 |

## 2. 직접 만든 파일

`errors_12.agents`, `errors_20.tasks`, `errors_12.plan.json`은 `random-32-32-20.map` 위에서 **모든 오류 종류가 정해진 스텝에 한 번씩 나오도록** 설계한 시나리오입니다.

| 스텝 | 행동 쪽 상황 | 배정 쪽 상황 |
|---|---|---|
| 0 | 회전 준비, 11번 전진 | 11번→작업 0, 9번→작업 1 |
| 1 | 회전 준비, 2번 전진 | 제안 없음 |
| 2 | 9·10번 따라가기 (허용) | 11번이 시작한 작업 0 대신 작업 2 제안 → opened 오류 |
| 3 | 0·1번 같은 칸 진입 → 정점 충돌 | 0·1번이 같은 작업 3 → 중복 오류 |
| 4 | 2번 장애물로 전진 | 끝난 작업 0 제안 → finished 오류 |
| 5 | 3번 북쪽 지도 밖 | 길이 5짜리 제안 → 크기 오류 |
| 6 | 4번 행 넘김 | 9번→작업 4, 10번→작업 1 (정상 재배정) |
| 7 | 5·6번 자리 맞바꿈 → 간선 충돌 | 제안 없음 |
| 8 | 7번이 대기 중인 8번 칸으로 | 10번 배정 해제 |
| 9 | 행동 11개 (로봇 12대) | 제안 없음 |
| 10 | 장애물 + 충돌 동시 발생 → 번호가 작은 쪽만 보고 | 제안 없음 |
| 11 | 모두 대기 | 5번→작업 5(제자리 단일 errand), 7번→작업 6(같은 칸 2회) |

## 3. 정답 출력(`data/oracle/`) 생성

원본 Start-Kit을 태그 `v2.1.2`로 체크아웃해 C++로 빌드했습니다(Release, `-DPYTHON=false`).

| 출력 | 방법 |
|---|---|
| `random_32_32_20_10.out.json` | `lifelong -i random_32_32_20_10.json -s 200 -t 100 -p 5000` (기본 스케줄러·플래너) |
| `warehouse_small_20.out.json` | `lifelong -i warehouse_small_20.json -s 300 -t 100 -p 5000` |
| `random_32_32_20_100.out.json` | `lifelong -i random_32_32_20_100.json -s 500 -t 150 -p 10000` |
| `errors_12.out.json` | `Entry::compute`만 "plan log를 읽어 그대로 돌려주는" 코드로 바꾼 빌드, `-s 15`. 시뮬레이터·작업 관리자·검증기는 원본 그대로입니다. |

세 실행 모두 타임아웃(`numEntryTimeouts`)은 0건이었습니다.

기본 플래너 실행의 plan log(`data/planlogs/`)는 출력의 `plannerPaths`와 `plannerSchedule`에서 복원했습니다. 스텝 t의 제안은 각 로봇 `plannerSchedule`에서 시각 ≤ t+1인 마지막 항목입니다.

## 4. 정답 검증

이 명세만으로 작성한 별도의 참조 구현으로 네 출력을 다시 만들어, `plannerTimes`를 뺀 모든 필드가 키 순서까지 일치하는 것을 확인했습니다. 또한 원본 출력의 모든 `events`에서, 그 시각 로봇의 위치(`actualPaths` 재생)가 해당 errand 위치와 일치하는지도 확인했습니다. 참조 구현은 문제집에 포함하지 않았습니다.
