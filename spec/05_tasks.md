# Stage 5. 작업 관리자 (`lorr/tasks.py`)

기능: F08, F09, F10, F11

## 문제

작업 관리자는 시뮬레이션 한 스텝마다 세 가지 일을 합니다.

| 일 | 메서드 | 한 줄 요약 |
|---|---|---|
| 배정 | `set_assignment` | 스케줄러의 배정 제안을 검증하고, 통과하면 적용합니다. |
| 진행 | `check_finished` | 로봇이 errand 칸에 도착했으면 작업을 한 칸 진행합니다. |
| 공개 | `reveal` | 끝난 작업 자리에 새 작업을 공개해 풀 크기를 유지합니다. |

이 과정을 모두 출력용 기록으로 남깁니다. 원본 LoRR의 **기록 시점과 오류 형식**을 그대로 재현해야 Stage 6에서 원본 출력과 일치합니다.

## 이 문서를 읽는 법

- `n`은 로봇 수(`self.num_agents`)입니다.
- 메서드 절은 모두 **바꾸는 속성 → 규칙 → 예** 순서입니다. "바꾸는 속성"에 없는 속성은 건드리면 안 됩니다. 채점기가 확인합니다.
- 규칙은 `self.planner_schedule[a].append((t, proposal[a]))`처럼 **어느 속성에 무엇을 하는지** 코드로 적습니다. 코드로 적힌 규칙은 그대로 옮겨 써도 됩니다.
- "마지막 기록"은 리스트의 마지막 원소 `[-1]`입니다. 이력의 원소는 `(t, 작업 id)`이므로 마지막 기록의 작업 id는 `[-1][1]`입니다.

---

## 1. 데이터

### 1-1. `Task`

작업 하나입니다. 생성자는 스켈레톤에 이미 있습니다.

| 속성 | 뜻 | 바꾸는 메서드 |
|---|---|---|
| `task_id` | 작업 id | 바뀌지 않음 |
| `locations` | errand 위치 목록. 이 순서대로 방문합니다. | 바뀌지 않음 |
| `t_revealed` | 공개된 시각 | 바뀌지 않음 |
| `idx_next_loc` | 다음에 방문할 errand의 인덱스. 곧 마친 errand의 수입니다. 처음엔 0 | `check_finished` |
| `agent_assigned` | 이 작업을 맡은 로봇. 처음엔 -1 | `apply_assignment` |
| `t_completed` | 끝난 시각. 처음엔 -1 | `check_finished` |

구현할 메서드는 두 개입니다.
- `next_loc()`: `self.locations[self.idx_next_loc]`
- `finished()`: `self.idx_next_loc == len(self.locations)`

### 1-2. `TaskManager(task_defs, num_agents, num_tasks_reveal)`

| 속성 | 초기값 | 뜻 | 바꾸는 메서드 |
|---|---|---|---|
| `task_defs` | 인자 | 작업 정의 목록. `task_defs[k]` = errand 위치 리스트 | 바뀌지 않음 |
| `num_agents` | 인자 | 로봇 수 `n` | 바뀌지 않음 |
| `pool_size` | `int(num_tasks_reveal * num_agents)` | 풀에 유지할 작업 수 | 바뀌지 않음 |
| `next_id` | `0` | 다음에 공개할 작업 id. 1씩 늘기만 합니다. | `reveal` |
| `ongoing` | `{}` | `{작업 id: Task}`. 공개됐고 아직 끝나지 않은 작업 | `reveal`(추가), `check_finished`(제거) |
| `all_tasks` | `[]` | 공개된 순서대로 모든 Task. 끝나도 지우지 않습니다. | `reveal` |
| `current` | `[-1] * n` | `current[로봇]` = 지금 맡은 작업 id. -1이면 배정 없음 | `apply_assignment`, `check_finished` |
| `planner_schedule` | `[[] for _ in range(n)]` | 로봇별 **제안** 이력. 원소는 `(t, 작업 id)` | `record_proposal` |
| `actual_schedule` | `[[] for _ in range(n)]` | 로봇별 **실제 적용** 이력. 원소는 `(t, 작업 id)` | `record_actual` |
| `schedule_errors` | `[]` | 거부된 배정. 원소는 `[작업 id, 로봇1, 로봇2, timestep, 설명]` | `set_assignment` |
| `events` | `[]` | errand 진행 기록. 원소는 `[t, 로봇, 작업 id, 진행 후 idx_next_loc]` | `check_finished` |
| `num_finished` | `0` | 끝난 작업 수 | `check_finished` |
| `new_tasks` | `[]` | 가장 최근 `reveal`에서 공개된 작업 id | `reveal` |
| `new_freeagents` | `[]` | 가장 최근 `check_finished`에서 작업을 끝낸 로봇 | `check_finished` |

`task_defs`, `num_agents`, `next_id`를 뺀 나머지 이름은 채점기가 직접 읽습니다. 이름을 바꾸지 마세요.

---

## 2. 공개 `reveal(t)`

**바꾸는 속성**: `new_tasks`, `next_id`, `ongoing`, `all_tasks`

**규칙**
1. `self.new_tasks = []`
2. `len(self.ongoing) < self.pool_size`인 동안 반복합니다.
   1. `task_id = self.next_id`
   2. `task = Task(task_id, self.task_defs[task_id % len(self.task_defs)], t)`. 정의가 바닥나면 처음 정의부터 다시 씁니다. id는 되돌아가지 않습니다.
   3. `self.ongoing[task_id] = task`, `self.all_tasks.append(task)`, `self.new_tasks.append(task_id)`
   4. `self.next_id += 1`

시뮬레이션을 시작하기 전에 `reveal(0)`을 한 번 호출합니다.

**예** (정의 5개, 로봇 4대, `num_tasks_reveal` 1.0 → `pool_size` 4)
- `reveal(0)` → `new_tasks == [0, 1, 2, 3]`
- 작업 1, 3이 끝난 뒤 `reveal(7)` → `new_tasks == [4, 5]`. 작업 5는 정의 `5 % 5 = 0`을 다시 씁니다.
- 풀이 이미 차 있으면 `new_tasks == []`

---

## 3. 배정 `set_assignment(proposal, t) -> bool`

`proposal`은 로봇별 작업 id 목록이고, `-1`은 배정 없음입니다. **길이가 `n`과 다를 수 있습니다.**

배정은 네 단계로 나뉘고, 단계마다 보조 메서드가 하나씩 있습니다. `set_assignment`는 이들을 순서대로 부르기만 합니다. 아래 코드가 이 절의 명세이고, 그대로 써도 됩니다.

```python
def set_assignment(self, proposal, t):
    self.record_proposal(proposal, t)              # 3-1. 제안 이력  (항상)
    error = self.find_schedule_error(proposal, t)  # 3-2. 검증       (읽기만)
    if error is not None:
        self.schedule_errors.append(error)         #      실패: 오류 하나만 남기고 끝
        return False
    self.apply_assignment(proposal)                # 3-3. 적용       (통과했을 때만)
    self.record_actual(t)                          # 3-4. 실제 이력  (통과했을 때만)
    return True
```

| 단계 | 메서드 | 바꾸는 속성 | 검증 실패 시 |
|---|---|---|---|
| 3-1 | `record_proposal` | `planner_schedule` | 실행됨 |
| 3-2 | `find_schedule_error` | 없음 | 실행됨 |
| — | (`set_assignment` 본문) | `schedule_errors` | 오류 하나 추가 |
| 3-3 | `apply_assignment` | `current`, `Task.agent_assigned` | 실행 안 됨 |
| 3-4 | `record_actual` | `actual_schedule` | 실행 안 됨 |

### 3-1. 제안 이력 `record_proposal(proposal, t)`

**바꾸는 속성**: `planner_schedule`

**규칙**: `a = 0 … min(len(proposal), n) - 1`마다
- `self.planner_schedule[a]`가 비어 있거나, 그 마지막 기록의 작업 id(`self.planner_schedule[a][-1][1]`)가 `proposal[a]`와 다르면
- `self.planner_schedule[a].append((t, proposal[a]))`

범위가 `min(...)`인 이유는 두 가지입니다. 제안 길이가 틀려도 있는 만큼은 기록하고, 로봇 수보다 긴 부분은 버리기 위해서입니다.

**예** (로봇 3대)

| 호출 | `planner_schedule` 결과 |
|---|---|
| `record_proposal([0, -1, 3], 1)` | `[[(1, 0)], [(1, -1)], [(1, 3)]]` |
| 이어서 `record_proposal([0, 1, 3], 2)` | `[[(1, 0)], [(1, -1), (2, 1)], [(1, 3)]]` (로봇 1만 바뀌어서 로봇 1에만 추가) |
| 처음 상태에서 `record_proposal([0, 1], 1)` | `[[(1, 0)], [(1, 1)], []]` (로봇 2는 제안이 없어 기록 없음) |

### 3-2. 검증 `find_schedule_error(proposal, t) -> list | None`

**바꾸는 속성**: 없음. 읽기만 하고, `schedule_errors`에도 추가하지 않습니다. 추가는 `set_assignment`가 합니다.

**반환**: 처음 발견한 오류 하나를 `[작업 id, 로봇1, 로봇2, timestep, 설명]`으로 돌려줍니다. 오류가 없으면 `None`입니다. **timestep은 항상 `t + 1`**입니다(원본 동작).

**규칙**: 아래 순서로 검사하다가 처음 걸리는 오류를 바로 반환합니다.

1. `len(proposal) != n`이면 `[-1, -1, -1, t + 1, "Invalid schedule size"]`를 반환합니다. 로봇별 검사는 하지 않습니다.
2. `first_owner = {}`를 만듭니다. `{작업 id: 이 제안에서 그 작업을 처음 고른 로봇}`입니다.
3. 로봇 `i = 0, 1, …, n-1` 순서로 `x = proposal[i]`, `cur = self.current[i]`에 대해 ①②③을 차례로 검사합니다.

| | 조건 | 반환할 오류 |
|---|---|---|
| ① | `x != -1`이고 `x not in self.ongoing` | `[x, i, -1, t + 1, "task already finished"]` |
| ② | `x != -1`이고 `x in first_owner` | `[x, i, first_owner[x], t + 1, "task is already assigned by the second agent at the same time"]` |
| ③ | `cur != -1`이고 `self.ongoing[cur].idx_next_loc > 0`이고 `x != cur` | `[x, i, self.ongoing[cur].agent_assigned, t + 1, "task is already opened by the second agent"]` |

   셋 다 통과하고 `x != -1`이면 `first_owner[x] = i`를 기록합니다.
4. 끝까지 오류가 없으면 `None`을 반환합니다.

각 오류의 뜻은 이렇습니다.
- ① 공개 전이거나 이미 끝난 작업을 골랐습니다. 두 경우 모두 메시지는 "already finished"입니다.
- ② 앞 번호 로봇이 같은 작업을 이미 골랐습니다. `-1`은 여러 로봇이 함께 골라도 됩니다.
- ③ 지금 맡은 작업 `cur`를 이미 시작했는데(errand를 하나 이상 마침) 다른 것으로 바꾸려 합니다. **시작한 작업은 끝날 때까지 바꿀 수 없습니다.** `x == -1`로 내려놓는 것도 안 됩니다. `cur`는 이번 제안을 적용하기 **전**의 배정입니다. 작업을 끝낸 로봇은 `check_finished`가 이미 `current`를 -1로 바꿔 두었으므로, `cur != -1`이면 그 작업은 항상 `ongoing`에 있습니다.

**예** (로봇 3대, `ongoing` = 작업 0~4, `current = [-1, -1, -1]`, `t = 1`)

| `proposal` | 반환 |
|---|---|
| `[0, -1, 3]` | `None` |
| `[0, 1]` | `[-1, -1, -1, 2, "Invalid schedule size"]` |
| `[9, -1, -1]` | `[9, 0, -1, 2, "task already finished"]` |
| `[-1, 2, 2]` | `[2, 2, 1, 2, "...at the same time"]` |
| `[3, 3, 9]` | `[3, 1, 0, 2, "...at the same time"]` (로봇 1의 ②가 로봇 2의 ①보다 먼저 걸림) |
| `current = [0, -1, -1]`, 작업 0의 `idx_next_loc = 1`, `agent_assigned = 0`일 때 `[1, -1, -1]` | `[1, 0, 0, 2, "...opened..."]` |
| 같은 상태에서 `[-1, -1, -1]` | `[-1, 0, 0, 2, "...opened..."]` |
| 같은 상태에서 `[0, 1, -1]` | `None` (시작한 작업을 유지하면 통과) |

### 3-3. 적용 `apply_assignment(proposal)`

**바꾸는 속성**: `current`, `Task.agent_assigned`

**전제**: `find_schedule_error`를 통과한 제안입니다. 길이가 `n`이고, -1이 아닌 작업은 모두 `ongoing`에 있습니다.

**규칙**: 순서를 지켜야 합니다.
1. **지우기**: `self.current`의 각 `task_id`가 -1이 아니면 `self.ongoing[task_id].agent_assigned = -1`
2. **쓰기**: `a = 0 … n-1`마다 `self.current[a] = proposal[a]`. `proposal[a] != -1`이면 `self.ongoing[proposal[a]].agent_assigned = a`

순서를 뒤집으면, 같은 작업을 계속 맡는 로봇의 `agent_assigned`가 쓰자마자 지워집니다.

**예**: `current = [0, 1, -1]`(작업 0은 로봇 0, 작업 1은 로봇 1 담당)에서 `apply_assignment([0, 3, -1])`
→ `current == [0, 3, -1]`, 작업 0의 `agent_assigned == 0`(유지), 작업 1은 -1, 작업 3은 1

### 3-4. 실제 이력 `record_actual(t)`

**바꾸는 속성**: `actual_schedule`

**규칙**: `a = 0 … n-1`마다
- `self.actual_schedule[a]`가 비어 있거나, 그 마지막 기록의 작업 id가 `self.current[a]`와 다르면
- `self.actual_schedule[a].append((t, self.current[a]))`

3-1과 모양이 같지만, 기준이 `proposal`이 아니라 **`self.current`**이고 범위는 로봇 전체입니다.

이 메서드는 검증을 통과한 스텝에만 불립니다. 그래서 작업을 끝내 `current`가 -1이 되더라도, 그 사실은 **다음에 검증을 통과하는 스텝**에야 `(t, -1)`로 남습니다(§6의 로봇 11).

---

## 4. 진행 `check_finished(locs, t)`

`locs`는 이동이 끝난 뒤 로봇별 선형 위치입니다.

**바꾸는 속성**: `new_freeagents`, `current`, `ongoing`, `num_finished`, `events`, `Task.idx_next_loc`, `Task.t_completed`

**규칙**
1. `self.new_freeagents = []`
2. 로봇 `k = 0, 1, …, n-1` 순서로
   1. `task_id = self.current[k]`. -1이면 다음 로봇으로 넘어갑니다.
   2. `task = self.ongoing[task_id]`. `locs[k] != task.next_loc()`이면 다음 로봇으로 넘어갑니다.
   3. `task.idx_next_loc += 1`
   4. `task.finished()`이면
      - `self.current[k] = -1`
      - `del self.ongoing[task_id]`
      - `task.t_completed = t`
      - `self.num_finished += 1`
      - `self.new_freeagents.append(k)`
      - `task.agent_assigned`는 **그대로 둡니다.**
   5. `self.events.append([t, k, task_id, task.idx_next_loc])` (증가한 뒤의 값)

**한 스텝에 errand는 최대 하나만 진행됩니다.** 그래서 같은 위치가 연달아 나오는 작업(`352,352`)은 두 스텝에 걸쳐 끝납니다.

---

## 5. 한 스텝의 갱신 `update(locs, proposal, t)`

```python
def update(self, locs, proposal, t):
    self.set_assignment(proposal, t)
    self.check_finished(locs, t)
    self.reveal(t)
```

**입력이 오는 곳** (Stage 6 루프의 한 스텝)
1. 스케줄러·플래너가 스텝을 **시작할 때**의 상태를 보고 `proposal`과 행동을 정합니다.
2. 로봇들이 이동합니다. 이동이 끝난 위치가 `locs`입니다.
3. `update(locs, proposal, t)`를 부릅니다. `t`는 **이동이 끝난 뒤의 시각**입니다. 시뮬레이션 스텝 0의 이동이 끝나면 `t = 1`입니다.

**순서의 이유**
- **배정이 진행보다 먼저**: 제안은 스텝을 시작할 때의 상태로 만든 것이므로, 이번 이동으로 끝난 작업을 반영하기 전에 검증합니다. 또 배정을 먼저 적용하므로, 배정받은 로봇이 이미 errand 칸에 서 있으면 같은 스텝에 바로 진행됩니다.
- **진행이 공개보다 먼저**: 작업이 끝나 `ongoing`에서 빠져야 빈자리가 생깁니다. 그래서 같은 스텝에 새 작업으로 채울 수 있습니다.

---

## 6. 예시: `errors_12` 시나리오 결과 (원본 출력)

```
events          [[1, 11, 0, 1], [3, 11, 0, 2], [12, 5, 5, 1], [12, 7, 6, 1], [13, 7, 6, 2]]
scheduleErrors  [[2, 11, 11, 4, "task is already opened by the second agent"],
                 [3, 1, 0, 5, "task is already assigned by the second agent at the same time"],
                 [0, 9, -1, 6, "task already finished"],
                 [-1, -1, -1, 7, "Invalid schedule size"]]
actualSchedule  로봇 11: "1:0,7:-1"
plannerSchedule 로봇 11: "1:0,3:2,4:-1"
```

로봇 11을 시간 순서로 따라가면 이렇습니다. 작업 0은 `161,193`(errand 2개)입니다.

| t | 제안 | 검증 (3-2) | 진행 (4) | 남는 기록 |
|---|---|---|---|---|
| 1 | 0 | 통과 → `current[11] = 0` | 161에 서 있어 바로 진행 | planner `(1, 0)`, actual `(1, 0)`, event `[1, 11, 0, 1]` |
| 3 | 2 | ③ 작업 0을 시작했는데 2를 제안 | 193 도착 → 작업 0 완료, `current[11] = -1` | planner `(3, 2)`, error `[2, 11, 11, 4, …]`, event `[3, 11, 0, 2]` |
| 4 | -1 | ② 로봇 0과 1이 작업 3을 함께 제안 | | planner `(4, -1)`, error `[3, 1, 0, 5, …]` |
| 5 | -1 | ① 로봇 9가 끝난 작업 0을 제안 | | error `[0, 9, -1, 6, …]` |
| 6 | (길이 5) | 길이 오류 | | error `[-1, -1, -1, 7, …]` |
| 7 | -1 | 통과 | | actual `(7, -1)` |

- t=3의 검증은 진행보다 먼저라서, 작업 0이 아직 진행 중인 상태로 판정됩니다.
- t=4~6의 오류는 로봇 11과 상관없지만, 제안 전체가 거부되므로 로봇 11의 -1도 적용되지 않습니다. 그래서 actual에는 t=7에야 `(7, -1)`이 남습니다.
- 그 밖에 로봇 5는 t=12에 자기가 서 있는 칸이 유일한 errand인 작업 5를 배정받아 같은 스텝에 완료합니다. 로봇 7의 작업 6(`352,352`)은 12에 errand 1, 13에 완료됩니다. 작업 20은 정의가 20개뿐이라 정의 0을 다시 씁니다.

---

## 7. 채점 (`tests/fixtures/stage5_tasks.json`)

`python tests/grade.py 5 [-v]`의 채점 항목은 14개입니다. **메서드 하나가 항목 하나**이므로, 통과 개수로 어디까지 구현했는지 바로 알 수 있습니다.

| 항목 | 시나리오 수 | 명세 |
|---|---|---|
| `[Task]` | 1 | §1-1 |
| `[생성자]` | 1 | §1-2 |
| `[reveal]` | 3 | §2 |
| `[record_proposal]` | 3 | §3-1 |
| `[find_schedule_error]` | 6 | §3-2 |
| `[apply_assignment]` | 2 | §3-3 |
| `[record_actual]` | 1 | §3-4 |
| `[set_assignment]` | 3 | §3 |
| `[check_finished]` | 5 | §4 |
| `[update]` | 1 | §5 |
| `[trace errors_12]` 스텝별 대조, 최종 결과 | 2 | 전체 |
| `[trace warehouse_small_20]` 스텝별 대조, 최종 결과 | 2 | 전체 |

- **메서드 항목**: 각 절의 **예**가 그대로 시나리오입니다. 항목 안의 시나리오를 모두 돌린 뒤, 통과 수와 첫 실패 시나리오를 보여 줍니다. 예: `1/6 시나리오 통과 — 첫 실패「길이 오류 (timestep = t+1)」: 반환값[3]: 2 기대, 1 받음`. 채점기가 `ongoing`과 `current`를 직접 채우므로, 앞 메서드가 없어도 뒤 메서드를 채점할 수 있습니다. "바꾸는 속성" 밖의 속성을 건드리면 실패합니다.
- **스텝별 대조**: 매 스텝 `set_assignment` → `check_finished` → `reveal`을 하나씩 부르고, 호출 직후의 상태를 원본 기준값과 비교합니다. **처음 어긋난 스텝·메서드·값**에서 멈추고 그것을 보고합니다.
- **최종 결과**: `update()`로 같은 trace를 돌린 뒤 events, schedule_errors, 두 이력, num_finished, all_tasks를 비교합니다.

`-v`를 붙이면 스텝별 대조가 실패한 스텝의 입력(제안, 로봇 위치)과 기대값·받은 값을 함께 보여 줍니다.
