# Stage 5. 작업 관리자 (`lorr/tasks.py`)

기능: F08, F09, F10, F11

## 문제

작업 관리자는 네 가지 일을 합니다.
- 작업을 공개해 풀을 일정 크기로 유지합니다.
- 스케줄러의 배정 제안을 검증해 적용합니다.
- 로봇이 errand에 도착하면 진행을 기록합니다.
- 이 모든 것을 출력용 이력으로 남깁니다.

원본의 기록 시점과 오류 형식을 그대로 재현하는 것이 이 단계의 핵심입니다.

## 데이터

```python
class Task:
    task_id: int
    locations: list[int]   # errand 위치, 순서대로
    t_revealed: int
    idx_next_loc: int = 0  # 다음 errand 인덱스 = 완료한 errand 수
    agent_assigned: int = -1
    t_completed: int = -1
    def next_loc(self) -> int     # locations[idx_next_loc]
    def finished(self) -> bool    # idx_next_loc == len(locations)
```

`TaskManager(task_defs, num_agents, num_tasks_reveal)`의 초기 상태는 다음과 같습니다.

| 속성 | 초기값 |
|---|---|
| `pool_size` | `int(num_tasks_reveal * num_agents)` |
| `ongoing` | `{}` (id → Task, 공개됐고 끝나지 않은 작업) |
| `all_tasks` | `[]` (공개된 순서대로 모든 Task) |
| `current` | `[-1] * num_agents` (로봇별 현재 배정) |
| `events`, `schedule_errors` | `[]` |
| `actual_schedule`, `planner_schedule` | 로봇별 빈 리스트 |
| `num_finished` | 0 |
| `new_tasks`, `new_freeagents` | `[]` |
| 다음에 발급할 작업 id | 0 |

## 1. 공개 `reveal(t)`

1. `new_tasks = []`
2. `len(ongoing) < pool_size`인 동안 반복합니다.
   - id = 다음 발급 id. 위치는 `task_defs[id % len(task_defs)]`로, 작업 정의를 **순환해서** 씁니다. 공개 시각은 `t`입니다.
   - `ongoing`, `all_tasks`, `new_tasks`에 추가하고 다음 발급 id를 1 늘립니다.

시뮬레이션 시작 전에 `reveal(0)`을 한 번 호출합니다.

## 2. 배정 `set_assignment(proposal, t) -> bool`

`proposal`은 로봇별 작업 id 목록이고, `-1`은 배정 없음입니다. 길이가 로봇 수와 다를 수 있습니다.

**(1) 제안 이력 기록.** 검증보다 먼저 합니다. `a = 0 … min(len(proposal), n)-1`에 대해, `planner_schedule[a]`가 비었거나 마지막 기록의 작업 id가 `proposal[a]`와 다르면 `(t, proposal[a])`를 추가합니다.

**(2) 검증.** 처음 걸리는 오류 하나만 `schedule_errors`에 추가하고 `False`를 돌려줍니다. 이때 아무것도 적용하지 않습니다. 오류 형식은 `[task_id, agent1, agent2, timestep, description]`이고, **timestep은 `t + 1`**입니다(원본 동작).

- 먼저 길이를 봅니다. `len(proposal) != n`이면 `[-1, -1, -1, t+1, "Invalid schedule size"]`.
- 이어서 로봇 `i = 0, 1, …` 순서로, `x = proposal[i]`에 대해 아래를 차례로 검사합니다.

  | 순서 | 조건 | 오류 |
  |---|---|---|
  | ① | `x != -1`이고 `x`가 `ongoing`에 없음 (이미 끝났거나 공개 전인 id) | `[x, i, -1, t+1, "task already finished"]` |
  | ② | `x != -1`이고 앞선 로봇 j가 같은 `x`를 제안함 | `[x, i, j, t+1, "task is already assigned by the second agent at the same time"]` |
  | ③ | `current[i] != -1`이고, 그 작업의 `idx_next_loc > 0`(이미 시작함)인데 `x != current[i]` | `[x, i, ongoing[current[i]].agent_assigned, t+1, "task is already opened by the second agent"]` |

**(3) 적용.** 검증을 통과했을 때만 합니다.
1. 현재 배정된 모든 작업의 `agent_assigned`를 -1로 되돌립니다.
2. 모든 `a`에 대해 `current[a] = proposal[a]`로 바꾸고, 작업이 있으면 그 작업의 `agent_assigned = a`로 둡니다.

**(4) 실제 이력 기록.** 모든 `a`에 대해, `actual_schedule[a]`가 비었거나 마지막 기록의 작업 id가 `current[a]`와 다르면 `(t, current[a])`를 추가하고 `True`를 돌려줍니다.

> 결과적으로 실제 이력은 **검증을 통과한 스텝에만** 기록됩니다. 작업을 끝내 `current`가 -1이 되더라도, 그 사실은 다음에 통과하는 배정 시점에야 `(t, -1)`로 남습니다.

## 3. 진행 `check_finished(locs, t)`

`locs`는 이동이 끝난 뒤 로봇별 선형 위치입니다.

1. `new_freeagents = []`
2. 로봇 `k = 0, 1, …` 순서로, `current[k] != -1`이고 `locs[k] == task.next_loc()`이면 다음을 합니다.
   - `task.idx_next_loc += 1`
   - 작업이 끝났으면 다음을 처리합니다.
     - `current[k] = -1`, `ongoing`에서 제거, `t_completed = t`
     - `num_finished += 1`, `new_freeagents`에 k 추가
     - `agent_assigned`는 그대로 둡니다.
   - `events`에 `[t, k, task_id, idx_next_loc]`를 추가합니다(증가 후 값).

**한 스텝에 errand는 최대 하나만 진행됩니다.** 같은 위치가 연달아 나오는 작업(`352,352`)은 두 스텝에 걸쳐 끝납니다. 배정받은 순간 이미 첫 errand 위에 서 있으면, 바로 그 스텝에 진행됩니다.

## 4. 한 스텝의 갱신 `update(locs, proposal, t)`

`set_assignment(proposal, t)` → `check_finished(locs, t)` → `reveal(t)`. 순서를 바꾸면 안 됩니다.

여기서 `t`는 **이동이 끝난 뒤의 시각**입니다. 시뮬레이션 스텝 0의 이동이 끝나면 `update(…, t=1)`입니다.

## 예시: `errors_12` 시나리오 결과 (원본 출력)

```
events          [[1, 11, 0, 1], [3, 11, 0, 2], [12, 5, 5, 1], [12, 7, 6, 1], [13, 7, 6, 2]]
scheduleErrors  [[2, 11, 11, 4, "task is already opened by the second agent"],
                 [3, 1, 0, 5, "task is already assigned by the second agent at the same time"],
                 [0, 9, -1, 6, "task already finished"],
                 [-1, -1, -1, 7, "Invalid schedule size"]]
actualSchedule  로봇 11: "1:0,7:-1"     ← 3에 작업을 끝냈지만 t=3·4·5·6의 배정 갱신이 모두 오류(기록된 timestep 4~7)라 7에야 -1 기록
plannerSchedule 로봇 11: "1:0,3:2,4:-1"  ← 제안은 오류와 상관없이 기록
```

- 5번 로봇은 12에 자기가 서 있는 칸이 유일한 errand인 작업 5를 배정받아, 같은 스텝에 바로 완료합니다.
- 7번 로봇의 작업 6(`352,352`)은 12에 errand 1, 13에 완료됩니다.
- 작업 20은 정의가 20개뿐이라 `task_defs[0]`을 다시 씁니다.

## 채점 (`tests/fixtures/stage5_tasks.json`)

`python tests/grade.py 5`는 세 묶음으로 채점합니다. 메서드마다 따로 채점하므로, 하나씩 구현하면서 통과 항목이 늘어나는 것을 볼 수 있습니다.

1. **단위 시나리오 (19개)**: `[Task]`, `[생성자]`, `[reveal]`, `[check_finished]`, `[set_assignment]`, `[update]`. 작은 작업 정의 5개(`UNIT_DEFS`)로 규칙 하나씩을 확인합니다. `check_finished`와 `set_assignment` 시나리오는 `ongoing`과 `current`를 채점기가 직접 채우므로 `reveal` 없이도 채점됩니다. 시나리오 코드가 짧으니 실패하면 `grade.py`에서 해당 함수를 읽어 보세요.
2. **trace 대조 (`errors_12` 15스텝, `warehouse_small_20` 300스텝)**: 채점기가 매 스텝 `set_assignment` → `check_finished` → `reveal`을 하나씩 부르고, 각 호출 직후의 상태를 원본 기준값과 비교합니다. 비교는 네 갈래(배정 검증·적용, 이력 기록, errand 진행, 작업 공개)로 나뉘고, 갈래마다 **처음 어긋난 스텝과 값**을 알려 줍니다. `GOAL/--` 줄의 "가장 먼저 어긋난 곳"부터 고치세요.
3. **최종 결과**: `all_tasks`와, `update()`로 같은 trace를 돌렸을 때의 events, schedule_errors, actual/planner_schedule, num_finished.

`-v`를 붙이면 실패한 스텝의 입력(제안, 로봇 위치)과 기대값·받은 값을 함께 보여 줍니다.
