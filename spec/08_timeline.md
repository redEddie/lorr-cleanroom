# Stage 8. PlanViz 타임라인 모델 (`planviz/model.py`)

기능: F20, F21, F22, F23, F24

원본 PlanViz는 지도 파일과 출력 JSON을 읽어 시간축을 오가며 로봇·작업·이벤트·오류를 보여 줍니다. 화면을 그리기 전 단계인 **"시각 t에 무엇이 보여야 하는가"를 계산하는 모델**을 만드세요. 이 모델은 `lorr`를 import하지 않고 파일만 읽습니다.

## 1. `Timeline`

**Purpose** 실행 결과 한 건을 보관해 원하는 시각의 로봇, 방문 지점, 이벤트를 여러 번 조회할 수 있게 합니다.

```python
class Timeline:
    rows: int; cols: int
    obstacle: list[list[bool]]                       # obstacle[r][c]
    n: int                                           # num_agents
    T: int                                           # actualPaths[0]의 행동 수
    tasks: dict[int, tuple[int, list[tuple[int, int]]]]   # id → (공개 시각, [(r, c), ...])
    states_by_time: list[list[tuple[int, int, str]]]  # [시각][로봇 번호]
```

지도 파싱 규칙은 Stage 1과 같습니다. `t`의 범위는 0~T입니다.

### 1.1 `_apply_action(state, action)`

`(행, 열, 방향 문자)`와 행동 하나를 받아 다음 상태를 같은 형식으로 반환합니다.

이동은 **행·열 공간에서** 계산합니다. `F`이면 E (0,+1), S (+1,0), W (0,-1), N (-1,0)만큼 움직입니다. `R`/`C`는 회전이고, `W`/`T`는 그대로입니다.

Stage 3의 `step()`은 선형 위치와 정수 방향을 가진 `State`를 갱신합니다. 타임라인은 JSON의 `(행, 열, 방향 문자)`를 사용하므로, 이 형식에 맞춘 행동 적용 함수를 `planviz` 안에 두면 `lorr`를 import하지 않고 궤적을 재구성할 수 있습니다.

### 1.2 `_build_event_feed(events)`

여기서 **종류**는 화면에 표시할 이벤트의 종류입니다. `0`은 작업 배정, `1`은 중간 방문 완료, `2`는 마지막 방문을 끝내 작업을 완료한 기록을 뜻합니다. 이 번호로 같은 시각의 이벤트 순서를 정하고 `counters(t)`에서 종류별로 셉니다.

로봇별 실제 배정 이력(시각과 작업 ID의 쌍)과 작업별 방문 위치 목록이 준비된 상태에서 호출합니다. 배정 이력과 입력 이벤트를 합쳐 정렬한 목록을 반환합니다. `from_files`가 이 결과를 보관합니다.

다음 두 출처로 피드 항목을 만듭니다.
- `actualSchedule`에서 작업이 -1이 아닌 모든 항목 → **배정** (시각, 종류 0, 로봇, 작업)
- `events`의 모든 항목 `[te, a, tid, s]`
  - `s == len(작업의 errand)`이면 **작업 완료** (te, 종류 2, a, tid)
  - 아니면 **errand 완료** (te, 종류 1, a, tid, s)

항목 형식은 `(시각, 종류, 로봇, 작업, 방문 번호)`입니다. 배정이면 마지막 값은 `None`, 방문 완료이면 입력의 `s`입니다. 앞 네 값으로 오름차순 정렬합니다.

### 1.3 `from_files(map_path, plan_path) -> Timeline`

1. **지도 파일을 읽습니다.** 헤더에서 행과 열을 읽고, 지도 본문에서 `@`와 `T`를 장애물로 표시해 `obstacle[row][col]`에 저장합니다.
2. **행동 기록 JSON을 읽습니다.** `num_agents`와 `start`를 읽고, 로봇별 `actualPaths` 문자열을 행동 리스트로 나눕니다. 첫 로봇의 행동 개수가 `T`입니다. `tasks`의 펼쳐진 좌표는 방문 순서대로 `(행, 열)` 쌍으로 묶습니다.
3. **실제 궤적을 재구성해 `Timeline`을 반환합니다.** 시각 0에 시작 상태를 저장합니다. 각 스텝마다 모든 로봇의 실제 행동을 한 번씩 적용해 다음 시각의 상태 목록을 만듭니다. 완성된 목록을 `Timeline`에 담아 반환합니다.

바깥 반복문은 행동 인덱스 `i`, 안쪽 반복문은 로봇 번호를 순회합니다. 모든 로봇의 `i`번째 행동을 적용한 결과를 시각 `i + 1`에 저장합니다. 따라서 행동이 `T`개면 시각별 목록은 `T + 1`개이고, `state_at(t)`는 그중 `t`번째 목록을 반환합니다.

**State Changes** 새 객체에 지도와 궤적을 저장합니다. 조회에 쓸 실제 배정 이력, 방문별 완료 시각, 정렬된 이벤트 피드, 행동·배정 오류와 제안 행동도 파일을 읽을 때 준비합니다.

### 1.4 `state_at(t)`

시각 `t`의 로봇 상태 목록을 로봇 번호 순서로 복사해 반환합니다.

`states_by_time[t]`는 **시각 `t`의 모든 로봇 상태**, `states_by_time[t][agent_id]`는 **그 시각의 로봇 한 대 상태 `(행, 열, 방향)`**입니다. 예를 들어 로봇 한 대가 `(2, 3, "E")`에서 `R,F`를 실행하면 `states_by_time`은 `[[(2, 3, "E")], [(2, 3, "S")], [(3, 3, "S")]]`가 됩니다.

### 1.5 `errand_status(task_id, seq, t)`

`seq`는 0부터 셉니다. 아래를 위에서부터 차례로 판정합니다.

| 결과 | 조건 |
|---|---|
| `"hidden"` | `t < 공개 시각` |
| `"finished"` | `events`에 `[te, a, task_id, seq+1]`이 있고 `te <= t` |
| `"assigned"` | 어떤 로봇 a의 "시각 t의 배정"이 task_id |
| `"unassigned"` | 그 밖 |

"시각 t에 로봇 a의 배정"은 `actualSchedule[a]`의 `"시각:작업"` 항목 중 **시각 ≤ t인 마지막 항목의 작업**입니다. 그런 항목이 없으면 -1입니다.

### 1.6 `recent_events(t, k=10)`

시각이 `t` 이하인 이벤트 중 정렬 순서상 마지막 `k`개를 골라 같은 순서의 문자열 목록을 반환합니다. `k ≤ 0`이면 빈 목록입니다. 각 종류의 문자열 형식은 다음과 같습니다.

```
t=12 a5 assigned task 5
t=12 a7 finished errand 1 of task 6
t=13 a7 finished task 6
```

### 1.7 `counters(t)`

`{"assigned": 종류 0 수, "errands": 종류 1+2 수, "finished": 종류 2 수}`. 모두 시각 ≤ t인 항목만 셉니다.

### 1.8 `productivity()`

시각 `0`부터 `T`까지의 생산성을 세 목록으로 반환합니다. 세 목록은 모두 길이가 `T + 1`이고, 인덱스 `t`가 시각 `t`를 뜻합니다. `instant`와 `cumulative`는 정수 `0`으로, `throughput`은 실수 `0.0`으로 채워 시작할 수 있습니다.

| 키 | 시각 `t`에서의 의미 |
|---|---|
| `instant` | **그 시각에** 끝난 작업 수. 이벤트 피드의 작업 완료(종류 `2`)를 셉니다. |
| `cumulative` | **그 시각까지** 끝난 작업 수. `instant[0]`부터 `instant[t]`까지의 합입니다. |
| `throughput` | **그 시각까지의 틱당 평균** 완료 수. `cumulative[t] / t`를 소수 넷째 자리까지 반올림합니다. 시각 `0`의 값은 `0.0`입니다. |

예를 들어 시각 2에 작업 하나가 끝나고 시각 3에는 완료가 없으면, `instant[3]`은 `0`, `cumulative[3]`은 `1`, `throughput[3]`은 `0.3333`입니다.

### 1.9 `error_list()`

`error_list()`는 JSON에 기록된 오류를 **표시할 문자열 목록**으로 바꿉니다. 오류 종류는 `errors` 항목 `[a1, a2, t, desc]`의 `desc`에서 읽습니다. 로봇 상태와 제안 행동은 정점·간선 충돌에 표시할 좌표를 계산하는 데 사용합니다.

1. **파일을 읽을 때 오류와 제안 행동을 준비합니다.** `from_files()`에서 `errors`, `scheduleErrors`, `plannerPaths`를 보관합니다. `plannerPaths`의 문자열은 로봇별 행동 리스트로 나눠 둡니다.
2. **행동 오류를 저장된 순서대로 읽습니다.** `desc`가 `vertex conflict` 또는 `edge conflict`라면 아래 방법으로 가려던 칸을 계산합니다. 다른 오류는 표에 따라 로봇 번호·설명·시각 중 필요한 값만 사용합니다.
3. **배정 오류를 뒤에 붙입니다.** `scheduleErrors`의 `[tid, a1, a2, t, desc]`를 `task {tid}: {desc}, t={t}`로 바꿔 같은 목록에 추가한 뒤 반환합니다.

#### 충돌 좌표 구하기

오류의 `t`는 행동을 실행하려던 스텝이 끝나는 시각입니다. 따라서 다음 두 값은 모두 `t - 1`에서 읽습니다.

- **출발 상태**는 `state_at(t - 1)[a1]`입니다. 여기서 출발 칸과 방향을 얻습니다.
- **제안 행동**은 로봇 `a1`의 `plannerPaths`에서 인덱스 `t - 1`에 있는 행동입니다.

출발 상태에 제안 행동을 한 번 적용하고 결과의 행·열을 꺼냅니다. `F`는 바라보는 방향으로 한 칸 전진하고, 나머지 행동은 칸이 그대로입니다. 예를 들어 `[6, 5, 8, "edge conflict"]`에서 시각 7의 로봇 6이 `(8, 2, "W")`이고 제안이 `F`라면, 출발 칸은 `(8, 2)`, 가려던 칸은 `(8, 1)`입니다. 실제 기록에서는 오류가 난 스텝에 대기했으므로, 시각 8의 실제 상태로는 가려던 칸을 알 수 없습니다.

| desc | 형식 |
|---|---|
| `vertex conflict` | `a{a1}, a{a2}, v=({r},{c}), t={t}`, 칸은 a1이 가려던 칸 |
| `edge conflict` | `a{a1}, a{a2}, e=(({r0},{c0}),({r1},{c1})), t={t}`, a1의 이전 칸 → 가려던 칸 |
| `unallowed move` | `a{a1}, unallowed move, t={t}` |
| 그 밖 | `{desc}, t={t}` |

## 조회 결과 예시 (`errors_12.out.json`)

```
error_list()[0]  'a1, a0, v=(2,2), t=4'
error_list()[4]  'a6, a5, e=((8,2),(8,1)), t=8'
error_list()[5]  'a8, a7, v=(11,1), t=9'
error_list()[-1] 'task -1: Invalid schedule size, t=7'
counters(15)     {'assigned': 6, 'errands': 5, 'finished': 3}
```

## 채점 (`tests/fixtures/stage8_timeline.json`)

출력 3개(errors_12, random_10, warehouse_20)에 대해, 정해진 여러 시각에서 다음 항목을 대조합니다.
- `T`
- `state_at`
- 작업 최대 40개의 모든 errand에 대한 `errand_status`
- `recent_events(t, 5)`, `counters`
- `productivity`, `error_list`
