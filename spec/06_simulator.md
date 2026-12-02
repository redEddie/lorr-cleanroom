# Stage 6. 시뮬레이터·리플레이·출력 JSON (`lorr/simulator.py`, `lorr/__main__.py`)

기능: F12, F13, F14, F15, F16

## 문제

Stage 1~5를 묶어 시뮬레이션 루프를 완성하세요. 결정을 내리는 쪽(스케줄러·플래너)을 **plan log 재생**으로 대신하면, 원본이 만든 출력 JSON을 그대로 재현할 수 있어야 합니다. 이 단계의 채점은 원본 출력 4개와 필드 단위로 대조합니다.

## 1. 루프 (스텝 `t = 0 … sim_time-1`)

시작 전에 다음을 준비합니다.
- `tm = TaskManager(...)`, `tm.reveal(0)`
- 로봇 상태 `cur[i] = State(starts[i], 0, 0)`
- 로봇별 `cost[i] = 0`

매 스텝 다음 순서로 진행합니다.

| 순서 | 할 일 |
|---|---|
| 1 | 결정 받기: `actions`(행동 목록)와 `proposal`(배정 제안). 제안이 없으면(`None`) `tm.current`의 복사본을 씁니다. |
| 2 | **makespan 집계**: `a < len(proposal)`이고 `proposal[a] != -1`인 로봇마다 `cost[a] += 1` |
| 3 | 제안 행동 기록: 로봇 k마다 `k < len(actions)`이면 `actions[k]`, 아니면 `"T"`를 plannerPaths에 추가 |
| 4 | `err = validate(grid, cur, actions)`. 오류가 있으면 errors에 추가하고 `actions = ["W"] * n`으로 바꿈 |
| 5 | `cur = [step(...)]`. 실제 행동을 actualPaths에 추가 |
| 6 | `tm.update([s.loc for s in cur], proposal, t + 1)` |

루프가 끝나면 `makespan = max(cost)`입니다(로봇이 없으면 0).

## 2. plan log 형식 (`data/planlogs/*.plan.json`)

```json
{"teamSize": 12,
 "steps": [
   {"actions": "W,R,W,C,W,W,R,W,W,W,W,F", "schedule": [-1,-1,-1,-1,-1,-1,-1,-1,-1,1,-1,0]},
   {"actions": "W,R,F,W,W,W,R,W,W,W,W,R", "schedule": null},
   ...
 ]}
```

- 스텝 t의 결정은 `steps[t]`입니다. `actions`는 `parse_actions`로 풀고, `schedule`이 `null`이면 "제안 없음"(현재 배정 유지)입니다.
- `actions`와 `schedule`의 길이는 로봇 수와 **다를 수 있습니다**. 오류 시나리오에서 일부러 그렇게 만들었습니다.
- `t >= len(steps)`이면 모든 로봇 `W`, 제안 없음.

## 3. 출력 JSON (키 순서까지 이대로)

| 키 | 값 |
|---|---|
| `actionModel` | `"MAPF_T"` |
| `version` | `"2024 LoRR"` |
| `teamSize` | 로봇 수 |
| `numTaskFinished` | `tm.num_finished` |
| `makespan` | §1 참고 |
| `numPlannerErrors` | errors 개수 |
| `numScheduleErrors` | scheduleErrors 개수 |
| `numEntryTimeouts` | `0` |
| `start` | `[[row, col, "E"], …]` |
| `actualPaths` | 로봇별 `path_string(실제 행동들)`, 예 `"F,R,W"` |
| `plannerPaths` | 로봇별 `path_string(제안 행동들)` (`T` 포함 가능) |
| `plannerTimes` | 길이 `sim_time`의 실수 목록 (값은 자유, 리플레이면 0.0으로 채워도 됨) |
| `errors` | `[[agent1, agent2, timestep, description], …]` |
| `actualSchedule` | 로봇별 `schedule_string(actual_schedule[a])`, 예 `"1:-1,12:5,13:-1"` |
| `plannerSchedule` | 로봇별 `schedule_string(planner_schedule[a])` |
| `scheduleErrors` | `[[task_id, agent1, agent2, timestep, description], …]` |
| `events` | `[[timestep, agent, task_id, seq], …]` |
| `tasks` | 공개된 모든 작업 `[[task_id, t_revealed, [r1, c1, r2, c2, …]], …]` (errand를 행·열 쌍으로 펼침) |

```python
def path_string(actions) -> str                 # ['F','R'] → "F,R"
def schedule_string(entries) -> str             # [(1,-1),(12,5)] → "1:-1,12:5"
def run_replay(problem, planlog: dict, sim_time) -> dict   # 위 키 순서의 dict
```

## 4. 명령행 (`python -m lorr`)

```
python -m lorr -i data/problems/errors_12.json -o out.json -s 15 --replay data/planlogs/errors_12.plan.json
python -m lorr -i data/problems/random_32_32_20_10.json -o out.json -s 200      # Stage 7 라이브 실행
```

| 옵션 | 뜻 |
|---|---|
| `-i`, `--inputFile` | 문제 JSON (필수) |
| `-o`, `--output` | 출력 경로 (기본 `./output.json`) |
| `-s`, `--simulationTime` | 시뮬레이션 스텝 수 (기본 5000) |
| `--replay` | plan log 경로. 없으면 Stage 7의 `GreedyScheduler` + `MyPlanner`로 실행 |

## 채점 (`tests/fixtures/stage6_replay.json`)

| 문제 | plan log | 스텝 | 특징 |
|---|---|---|---|
| errors_12 | 손으로 설계한 오류 시나리오 | 15 | 모든 오류 종류 포함 |
| random_32_32_20_10 | 원본 기본 플래너 | 200 | 로봇 10대 |
| warehouse_small_20 | 원본 기본 플래너 | 300 | 창고 지도, errand 2개짜리 작업 |
| random_32_32_20_100 | 원본 기본 플래너 | 500 | 로봇 100대 (성능 확인용) |

`plannerTimes`는 길이만 확인하고, 나머지 키는 구성·순서·값을 모두 대조합니다. CLI로 errors_12를 실행한 결과도 같은 방식으로 대조합니다.
