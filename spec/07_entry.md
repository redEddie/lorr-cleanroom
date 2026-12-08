# Stage 7. Entry: 스케줄러와 플래너 (`lorr/entry.py`, `lorr/simulator.py: run_live`)

기능: F17, F18, F19

이제 plan log 대신 **매 스텝 직접 결정하는** 스케줄러와 플래너를 붙입니다. 이 단계에는 두 가지 과제가 있습니다.
- 원본 기본 스케줄러의 동작을 그대로 재현합니다(자동 대조).
- 기본 `GreedyPlanner`로 이동 계획을 만듭니다. 직접 설계한 플래너는 선택 과제입니다.

`python -m lorr -i data/problems/warehouse_small_20.json -o out.json -s 300`으로 기본 라이브 실행을 시작할 수 있습니다. `--replay`를 생략하면 `GreedyScheduler`와 `GreedyPlanner`를 사용합니다.

## 1. `SharedEnv`

`SharedEnv`는 `lorr/simulator.py`에 이미 정의되어 있습니다. 시뮬레이터가 매 스텝 필드를 채우고, `lorr/entry.py`의 스케줄러와 플래너는 `initialize(env)`와 `plan(env)`의 인자로 그 객체를 받습니다. 아래 코드는 각 필드에 어떤 값이 들어가는지 보여주는 명세입니다.

```python
@dataclass
class SharedEnv:
    grid: Grid
    num_agents: int
    curr_timestep: int
    curr_states: list[State]
    task_pool: dict[int, Task]        # 공개됐고 끝나지 않은 작업 (읽기 전용으로 쓰세요)
    curr_task_schedule: list[int]     # 현재 실제 배정 (tm.current의 복사본)
    new_freeagents: list[int]         # 직전 갱신에서 작업을 끝낸 로봇. t=0이면 전체 로봇 [0..n-1]
    new_tasks: list[int]              # 직전 reveal에서 공개된 작업. t=0이면 처음 공개된 작업들
    goal_locations: list[int | None]  # 시스템이 스케줄러 호출 뒤 채움
```

생성할 때 지도와 로봇 수를 받습니다. 시각은 0, 목록과 사전은 객체별로 비어 있는 상태에서 시작합니다. 매 스텝 시뮬레이터가 최신 값을 채웁니다.

## 2. `Scheduler`

라이브 루프가 작업 배정을 요청할 때 사용하는 기본 인터페이스입니다.

### 2.1 `initialize(env)`

첫 결정 직전에 한 번 호출합니다. 기본 구현은 준비할 상태가 없으며, 하위 클래스에서 필요한 상태를 초기화합니다.

### 2.2 `plan(env)`

매 스텝 공유 환경을 읽어 로봇별 작업 ID 목록을 반환합니다. 기본 메서드는 `NotImplementedError`를 내며 실제 결정은 하위 클래스가 구현합니다.

## 3. `Planner`

라이브 루프가 이동 행동을 요청할 때 사용하는 기본 인터페이스입니다.

### 3.1 `initialize(env)`

첫 결정 직전에 한 번 호출합니다. 기본 구현은 준비할 상태가 없으며, 하위 클래스에서 필요한 상태를 초기화합니다.

### 3.2 `plan(env)`

매 스텝 공유 환경을 읽어 로봇별 행동 목록을 반환합니다. 기본 메서드는 `NotImplementedError`를 내며 실제 결정은 하위 클래스가 구현합니다.

## 4. `distances_to(grid, goal, cache)`

목적지별 거리표를 스케줄러와 플래너가 재사용합니다. `cache`에 목표 칸이 없으면 그 칸에서 4방향 BFS를 시작해 도달 가능한 각 칸까지의 거리를 기록합니다. 목표의 거리는 0입니다. `cache[goal]`에 거리표를 저장하고 이 표를 반환합니다. 이미 계산한 목표면 저장된 표를 반환합니다.

## 5. `GreedyScheduler`

인스턴스는 스텝 사이에 유지되는 두 집합을 가집니다. `free_agents`는 배정을 기다리는 로봇, `free_tasks`는 아직 아무에게도 준 적 없는 작업입니다.

### 5.1 `initialize(env)`

`free_agents`와 `free_tasks`는 빈 정수 집합으로, `distance_cache`는 빈 사전으로 시작합니다. 같은 실행 안에서 세 속성을 계속 사용합니다.

### 5.2 `plan(env) -> list[int]`

`plan(env)`는 다음 순서로 동작합니다.
1. 현재 실제 배정을 복사해 이번 제안의 시작값으로 삼습니다.
2. `env.new_freeagents`의 로봇들을 `free_agents`에, `env.new_tasks`의 작업들을 `free_tasks`에 추가합니다.
3. `free_agents`의 로봇 i를 **번호 오름차순**으로 돌면서:
   - `free_tasks`의 각 작업(**id 오름차순**)에 대해 비용을 계산합니다. 비용은 `env.curr_states[i].loc`에서 출발해 errand를 순서대로 모두 방문하는 거리의 합 `Σ h(이전 위치, errand)`입니다.
   - `h(a, b)`는 지도 위 **4방향 최단 경로 길이**입니다(방향·회전 무시, BFS). 도달할 수 없으면 `10**9`.
   - 비용이 **가장 작은** 작업을 고르고, 같으면 id가 작은 쪽을 고릅니다(엄격한 `<` 비교로 갱신).
   - 고른 작업이 있으면 로봇 i의 제안에 그 작업 ID를 담고, i를 `free_agents`에서, 작업을 `free_tasks`에서 뺍니다. 없으면 그대로 둡니다.
4. `proposal`을 돌려줍니다.

> 원본은 해시 집합의 순회 순서를 따르므로 정확한 재현이 불가능합니다. 그래서 이 명세는 "오름차순"으로 고정했습니다. 원본과 다른 이 결정이 채점 기준입니다.

`h`는 같은 목적지에 대해 여러 번 쓰이므로, **목적지별 BFS 거리표를 캐시**하세요. 그래야 로봇 100대 실행도 금방 끝납니다.

## 6. `GreedyPlanner`

다음 방문 지점까지 이동할 공동 행동을 고릅니다. 목적지별 거리표를 `distance_cache`에 보관합니다.

### 6.1 `initialize(env)`

이번 실행에서 쓸 거리 캐시를 빈 사전으로 초기화합니다.

### 6.2 `plan(env) -> list[str]`

**상태 변경 · State Changes.** 플래너는 거리 캐시를 채우고 행동 목록을 반환합니다. 로봇의 실제 위치·방향을 바꾸는 책임은 검증 후 행동을 적용하는 시뮬레이터에 있습니다.

`plan(env) -> list[str]`은 로봇별 `F`/`R`/`C`/`W`를 돌려줍니다. 목표 위치는 `env.goal_locations`를 쓰면 됩니다.

**필수 조건**
- 모든 스텝의 공동 행동이 Stage 4 `validate`를 통과해야 합니다. 계획 오류가 0건이어야 합니다.
- 실행 결과에 스케줄 오류가 0건이어야 합니다. `GreedyScheduler`와 함께 쓰면 자연히 만족합니다.

**출발점이 되는 기준선 (이대로만 해도 통과 기준을 넘습니다)**
1. 로봇마다 목표에서 BFS 거리표를 구합니다.
2. 4방향 이웃 중 거리가 가장 작은 칸을 고르고, 그 방향을 이미 보고 있으면 `F`, 아니면 그쪽으로 도는 `R`/`C`(180°면 `R`)를 냅니다.
3. 목표에 있거나 목표가 없으면 `W`입니다.
4. `validate`를 반복 호출해 충돌을 해소합니다. 오류에 포함된 로봇 중 전진(`F`)하는 로봇을 `W`로 바꿉니다. 제자리에서 대기하거나 회전하는 로봇이 먼저 보고되면 상대 로봇의 전진을 취소합니다.

목표 칸에 도달할 경로가 없는 로봇도 대기합니다.

## 7. `MyPlanner`

선택 과제입니다. `GreedyPlanner`의 초기화와 계획 메서드를 상속하면 기본 동작을 그대로 사용할 수 있습니다.

기준선은 마주 보는 로봇끼리 서로 막혀 멈추는 교착이 잦습니다. 성능을 올리는 방향은 다음과 같습니다.
- 오래 막힌 로봇에 무작위 회피를 넣습니다.
- 우선순위를 바꿔 가며 계획합니다.
- 시공간 예약표를 씁니다.
- PIBT를 구현합니다.

## 8. `run_live(problem, sim_time, scheduler=None, planner=None)`

**입력과 반환 · Parameters / Returns.** `run_live()`는 문제, 실행 스텝 수, 사용할 스케줄러와 플래너를 받습니다. 기본 구현을 쓸 때는 두 객체를 생략할 수 있습니다. 결과는 Stage 6과 같은 출력 딕셔너리입니다.

기본 객체와 `SharedEnv`를 준비하고 `_simulate(problem, sim_time, decide, env)`를 한 번 호출합니다. 종료 후 결과의 `plannerTimes`에 실측 시간 목록을 넣어 반환합니다.

### 8.1 `decide(env, t)`

공통 루프가 매 스텝 호출하는 지역 함수입니다. `(actions, proposal)`을 반환합니다.

1. 공통 루프가 현재 값으로 채워 전달한 공유 환경을 읽습니다.
2. t=0에 한 번만 `scheduler.initialize(env)`, `planner.initialize(env)`를 호출합니다.
3. 스케줄러의 `plan`에 환경을 전달해 로봇별 배정 제안을 받습니다.
4. `env.goal_locations[a]`는 `proposal[a]`가 `task_pool`에 있는 작업이면 그 작업의 다음 errand 위치(`locations[idx_next_loc]`), 아니면 `None`입니다. 길이는 로봇 수입니다.
5. 목표를 채운 환경을 플래너의 `plan`에 전달해 로봇별 행동을 받습니다.
6. 3~5에 걸린 시간을 초 단위로 `plannerTimes`에 추가합니다.

나머지(makespan 집계, 검증, 이동, 작업 갱신, 출력)는 Stage 6과 같습니다. 그래서 라이브 결과에서 뽑은 plan log를 재생하면 같은 행동·배정·작업 이력이 나와야 합니다. 실행 시간은 길이만 비교합니다. 채점기가 이 일관성을 확인합니다.

행동은 제안에서 얻은 목표를 기준으로 계획합니다. 이동 후 `TaskManager`가 배정 제안을 거부하면 이전 배정이 유지되고, 이미 실행한 이동은 그 스텝의 실제 경로에 남습니다.

## 채점 (`tests/fixtures/stage7_scheduler.json`)

| 항목 | 기준 |
|---|---|
| `GreedyScheduler` 1차 호출 (t=0 상황) | 3개 문제에서 제안 목록 일치 |
| `GreedyScheduler` 2차 호출 (새 로봇·작업 없음) | 1차 결과 유지 |
| 라이브 실행 `random_32_32_20_10` (200스텝) | 오류 0건, 출력 키 구성, 리플레이 일관성, **완료 작업 ≥ 10** |
| 라이브 실행 `warehouse_small_20` (300스텝) | 오류 0건, 출력 키 구성, 리플레이 일관성, **완료 작업 ≥ 15** |
| [도전, 채점 제외] | 완료 작업 ≥ 20 / ≥ 50 (원본 기본 플래너는 39 / 99) |
