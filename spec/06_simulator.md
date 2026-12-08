# Stage 6. 시뮬레이터·리플레이·출력 JSON

기능: F12, F13, F14, F15, F16

이 단계에서는 저장된 plan log를 재생해 출력 JSON을 만듭니다. 지도와 문제 파일은 Stage 1~2, 행동 적용·검증은 Stage 3~4, 배정·작업 갱신은 Stage 5의 함수를 사용합니다. 스케줄러와 플래너를 직접 호출하는 `run_live()`의 명세는 [Stage 7](07_entry.md)에 있습니다.

## 1. `path_string(actions) -> str`

로봇 한 대의 행동을 시간순으로 쉼표로 연결합니다. `["F", "R", "W"]`는 `"F,R,W"`, 빈 목록은 `""`입니다.

## 2. `schedule_string(entries) -> str`

로봇 한 대의 `(시각, 작업 ID)` 이력을 순서대로 연결합니다. `[(1, -1), (12, 5)]`는 `"1:-1,12:5"`, 빈 목록은 `""`입니다.

## 3. `_simulate(problem, sim_time, decide, env=None) -> dict`

`decide(env, t)`는 매 스텝 호출할 함수입니다. 리플레이에서는 환경 값이 `None`이고, 반환값은 로봇별 행동 목록과 배정 제안 목록(또는 `None`)의 쌍입니다.

**상태와 변경 · Attributes / State Changes.** `problem`은 시작 조건으로 읽습니다. 한 번의 실행에서 만든 `TaskManager`는 스텝 사이에 유지되고, 로봇 상태 목록은 이동을 적용할 때마다 다음 상태로 교체합니다. 행동과 비용 이력은 실행이 끝날 때까지 쌓입니다. 행동 검증 실패 시에는 실제 행동을 전원 대기로 정한 뒤 시각을 한 스텝 진행하고, 배정 검증과 작업 갱신도 수행합니다.

`_simulate()`는 한 번 호출해서 에피소드 전체를 실행합니다. `State`, `validate`, `step`은 `lorr/actions.py`에서, `TaskManager`는 `lorr/tasks.py`에서 가져옵니다.

1. **시작 상태를 한 번 준비합니다.** 각 로봇은 `problem.starts`의 자기 위치에서 동쪽을 보고 시각 0에 시작합니다. 문제의 작업 정의·로봇 수·공개 비율로 작업 관리자를 만들고 `reveal(0)`으로 초기 작업 풀을 채웁니다. 제안 경로와 실제 경로는 로봇별 빈 이력, 비용은 로봇별 0, 행동 오류는 빈 목록으로 시작합니다.
2. **매 스텝 결정을 받아 제안을 기록합니다.** 시각 0부터 `sim_time - 1`까지 `decide`를 한 번씩 호출합니다. 배정 제안이 `None`이면 현재 배정의 복사본을 사용합니다. 로봇별 제안 경로에는 받은 행동을 남기고 누락된 행동은 `T`로 표시합니다. 검증 전 제안에 그 로봇의 작업 ID가 있고 값이 -1이 아닌 스텝마다 비용을 1 더합니다.
3. **행동을 검증하고 이동합니다.** 원래 행동 목록을 `validate`에 전달합니다. 통과하면 제안대로 움직이고, 실패하면 오류 하나를 남기고 전원이 대기합니다. 모든 로봇에 대해 이동 전 상태와 실제 행동으로 `step`의 결과를 구한 뒤 현재 상태를 교체합니다. 실제 경로에는 실행한 행동을 기록합니다. 로봇 두 대에 행동 하나 `["R"]`만 들어오면 제안 기록은 각각 `R`, `T`이고 실제 기록은 둘 다 `W`입니다.
4. **작업을 갱신합니다.** 이동 후의 로봇별 선형 위치, 이번 배정 제안, 이동이 끝난 시각 `t + 1`을 작업 관리자의 `update`에 전달합니다. 전원이 대기한 스텝에도 한 번 호출합니다.

5. **반복문이 끝나면 아래 표의 순서대로 출력 딕셔너리를 만들어 반환합니다.** JSON 파일 저장은 §6의 `main()`에서 합니다.

### 반환값과 각 키의 출처

아래 순서로 키를 넣은 딕셔너리를 반환합니다. 로봇별 배열은 로봇 번호 순서이며, 선형 위치는 `grid.to_rc(loc)`로 행·열 좌표로 바꿉니다.

| 키 | 값의 출처와 변환 |
|---|---|
| `actionModel` | `"MAPF_T"` |
| `version` | `"2024 LoRR"` |
| `num_agents` | `problem.num_agents` |
| `numTaskFinished` | `task_manager.num_finished` |
| `makespan` | `max(cost, default=0)` |
| `numPlannerErrors` | `len(errors)` |
| `numScheduleErrors` | `len(task_manager.schedule_errors)` |
| `numEntryTimeouts` | `0` |
| `start` | `problem.starts`의 위치를 각각 `[row, col, "E"]`로 변환한 목록 |
| `actualPaths` | 로봇별 실제 행동 이력을 각각 `path_string`으로 변환한 목록 |
| `plannerPaths` | 로봇별 제안 행동 이력을 각각 `path_string`으로 변환한 목록. 누락 표시 `T` 포함 가능 |
| `plannerTimes` | 리플레이에서는 `[0.0] * sim_time`을 사용할 수 있습니다. |
| `errors` | 검증 때 쌓은 `errors`. 원소는 `[agent1, agent2, timestep, description]` |
| `actualSchedule` | `task_manager.actual_schedule`을 로봇별로 `schedule_string()`으로 변환한 목록 |
| `plannerSchedule` | `task_manager.planner_schedule`을 로봇별로 `schedule_string()`으로 변환한 목록 |
| `scheduleErrors` | `task_manager.schedule_errors`. 원소는 `[task_id, agent1, agent2, timestep, description]` |
| `events` | `task_manager.events`. 원소는 `[timestep, agent, task_id, seq]` |
| `tasks` | `task_manager.all_tasks`의 공개 순서대로 `[task_id, t_revealed, [r1, c1, r2, c2, …]]`. 각 errand의 행·열을 순서대로 한 리스트에 펼칩니다. 완료된 작업도 포함합니다. |

## 4. `run_replay(problem, planlog, sim_time) -> dict`

문제 객체, plan log 딕셔너리, 스텝 수를 받습니다. 한 스텝의 입력을 읽을 함수 `decide`를 준비해 공통 루프에 넘기고, 루프가 반환한 결과를 돌려줍니다.

### 4.1 `decide(env, t)`

`data/planlogs/*.plan.json`의 형식입니다.

```json
{
  "num_agents": 2,
  "steps": [
    {"actions": "R,W", "schedule": [0, -1]},
    {"actions": "W,W", "schedule": null}
  ]
}
```

- 루프 인덱스 `t`에 해당하는 결정은 `steps[t]`입니다. `actions`는 `parse_actions()`로 행동 리스트로 바꾸고, `schedule`은 로봇 번호 순서의 작업 ID 리스트로 읽습니다.
- `schedule: null`이면 `decide`는 제안으로 `None`을 반환합니다. `_simulate()`가 그 스텝 시작 시점의 `tm.current`를 복사해 제안으로 사용합니다.
- `t >= len(steps)`이면 `decide`는 행동으로 `["W"] * n`, 제안으로 `None`을 반환합니다.
- 로봇 수 `n`은 `problem.num_agents`입니다. 행동이나 배정 제안의 길이가 `n`과 다른 경우도 입력에 포함됩니다. 이 리스트들은 원래 길이로 검증에 전달합니다.

위 예의 첫 스텝에서 `decide`는 `(["R", "W"], [0, -1])`을 반환합니다. `steps[t]`는 시각 `t`의 결정 전체를 꺼내고, `actions[agent_id]`와 `proposal[agent_id]`는 그 결정에서 로봇 한 대의 값을 꺼냅니다. 작업 ID `-1`은 해당 로봇에 배정할 작업이 없다는 뜻입니다.

예를 들어 15스텝이면 `run_replay`는 `_simulate`를 한 번 호출하고, `_simulate`는 `decide`를 15번 호출합니다. `_simulate`는 `run_replay`와 같은 모듈에 정의합니다. `decide`는 `run_replay` 안에 정의하므로 바깥 함수의 `planlog`를 읽을 수 있습니다. `_simulate`에 넘길 때는 함수 이름만 쓰고, 매 스텝 호출은 `_simulate`가 맡습니다.

## 5. 실행 성능 요약 `performance_summary(result)`

`lorr/metrics.py`의 함수는 §3 형식의 결과 딕셔너리 하나를 받아 성능 지표 네 줄을 문자열로 반환합니다.

1. 완료 작업 수는 `numTaskFinished`, 실행 틱 수는 `plannerTimes`의 길이에서 읽습니다.
2. `actualPaths`의 로봇별 문자열을 쉼표로 나눠 전진(`F`), 대기(`W`), 전체 행동 횟수를 합산합니다. 빈 문자열은 행동 0개로 셉니다.
3. 아래 순서와 형식으로 한 줄에 지표 하나씩 표시합니다. 분모가 0이면 `—`로 표시합니다.

| 지표 | 계산 | 표시 형식 |
|---|---|---|
| 완료 작업 | `numTaskFinished` | 정수 |
| 틱당 완료 작업 | 완료 작업 수 ÷ 실행 틱 수 | 소수점 아래 네 자리 |
| 완료 작업당 전진 횟수 | 전체 `F` 횟수 ÷ 완료 작업 수 | 소수점 아래 두 자리 |
| 대기 비율 | 전체 `W` 횟수 ÷ 전체 행동 횟수 × 100 | 소수점 아래 두 자리와 `%` |

예를 들어 4틱 동안 로봇 한 대가 `F,W,F,R`을 실행하고 작업 하나를 완료했다면, 네 줄의 값은 `1`, `0.2500`, `2.00`, `25.00%`입니다. 완료 작업당 전진 횟수에는 미완료 작업에 쓴 이동도 들어갑니다. 대기 비율에는 충돌 회피와 배정 대기 등 모든 실제 대기가 포함됩니다.

## 6. `main(argv=None)` — `python -m lorr`

```powershell
python -m lorr -i data/problems/errors_12.json -o out.json -s 15 --replay data/planlogs/errors_12.plan.json
```

| 등록할 옵션 | 읽을 값 | 설정 |
|---|---|---|
| `-i`, `--inputFile` | `args.inputFile` | 문제 JSON 경로. 필수 |
| `-o`, `--output` | `args.output` | 출력 JSON 경로. 기본값 `"./output.json"` |
| `-s`, `--simulationTime` | `args.simulationTime` | 실행할 스텝 수. 정수, 기본값 `5000` |
| `--replay` | `args.replay` | plan log JSON 경로. Stage 6의 리플레이 실행에 사용합니다. Stage 7을 구현한 뒤 생략하면 기본 탐욕 스케줄러와 플래너로 라이브 실행합니다. |

`lorr/__main__.py`의 `main()`은 터미널 옵션과 파일을 `run_replay()`에 연결합니다.

아래는 `--replay`가 주어진 경우의 흐름입니다.

1. **터미널 옵션 네 개를 읽습니다.** `argparse`에 위 표의 옵션을 등록하고 입력값을 읽습니다. 읽은 값은 문제 파일 경로, plan log 경로, 출력 경로, 정수 스텝 수입니다. 필수 옵션이 빠지면 사용법을 표시하고 실행을 중단합니다.
2. **입력 파일 두 개를 읽습니다.** 문제 파일 경로를 `load_problem()`에 넘겨 `problem` 객체를 얻습니다. plan log 파일을 UTF-8로 열고 JSON을 읽어 `planlog` 딕셔너리를 얻습니다.
3. **리플레이를 한 번 실행합니다.** `problem`, `planlog`, 스텝 수를 이 순서로 `run_replay()`에 넘깁니다. 반환된 §3 딕셔너리를 `output`에 담습니다.
4. **결과를 JSON 파일로 저장합니다.** 출력 경로를 쓰기 모드로 열고 `output`을 UTF-8 JSON으로 저장합니다.
5. **한 실행의 성능을 터미널에 출력합니다.** 저장이 끝나면 같은 `output`으로 §5의 요약을 만들어 출력합니다. 리플레이와 라이브 실행에서 모두 적용합니다.

## 채점

`python tests/grade.py 6`은 문자열 변환 함수 두 개, 아래 리플레이 네 개, `errors_12`의 CLI 실행 한 개를 확인합니다.

| 문제 | 스텝 | 확인할 상황 |
|---|---:|---|
| `errors_12` | 15 | 짧은 오류 시나리오 |
| `random_32_32_20_10` | 200 | 로봇 10대 |
| `warehouse_small_20` | 300 | 창고 지도, 여러 errand가 있는 작업 |
| `random_32_32_20_100` | 500 | 로봇 100대 |

입력과 기대 출력 경로는 `tests/fixtures/stage6_replay.json`에 있습니다. 채점기는 키의 구성과 순서 및 각 값을 비교합니다. `plannerTimes`는 길이만 비교합니다.
