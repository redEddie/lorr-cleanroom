# Stage 7. Entry: 스케줄러와 플래너 (`lorr/entry.py`, `lorr/simulator.py: run_live`)

기능: F17, F18, F19

## 문제

이제 plan log 대신 **매 스텝 직접 결정하는** 스케줄러와 플래너를 붙입니다. 이 단계에는 두 가지 과제가 있습니다.
- 원본 기본 스케줄러의 동작을 그대로 재현합니다(자동 대조).
- 충돌 없는 플래너를 직접 설계합니다(유효성 + 최소 성능).

## 1. 공유 환경과 호출 규약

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
    goal_locations: list[int | None]  # 시스템이 스케줄러 호출 뒤 채움 (§1-4)
```

`run_live(problem, sim_time, scheduler, planner)`는 Stage 6 루프의 "결정 받기"를 다음으로 대신합니다.

1. 위 환경 필드를 현재 값으로 채웁니다.
2. t=0에 한 번만 `scheduler.initialize(env)`, `planner.initialize(env)`를 호출합니다.
3. `proposal = scheduler.plan(env)`
4. `env.goal_locations[a]`는 `proposal[a]`가 `task_pool`에 있는 작업이면 그 작업의 다음 errand 위치(`locations[idx_next_loc]`), 아니면 `None`입니다. 길이는 로봇 수입니다.
5. `actions = planner.plan(env)`
6. 3~5에 걸린 시간을 초 단위로 `plannerTimes`에 추가합니다.

나머지(makespan 집계, 검증, 이동, 작업 갱신, 출력)는 Stage 6과 같습니다. 그래서 **라이브 실행의 출력에서 뽑은 plan log를 `run_replay`로 재생하면 같은 출력이 나와야 합니다.** 채점기가 이 일관성을 확인합니다.

## 2. 기본 탐욕 스케줄러 `GreedyScheduler` (원본 동작)

인스턴스는 스텝 사이에 유지되는 두 집합을 가집니다. `free_agents`는 배정을 기다리는 로봇, `free_tasks`는 아직 아무에게도 준 적 없는 작업입니다.

`initialize(env)`에서 두 집합을 비우고, 필요하면 거리 계산용 캐시를 준비합니다.

`plan(env)`는 다음 순서로 동작합니다.
1. `proposal = list(env.curr_task_schedule)`
2. `free_agents |= env.new_freeagents`, `free_tasks |= env.new_tasks`
3. `free_agents`의 로봇 i를 **번호 오름차순**으로 돌면서:
   - `free_tasks`의 각 작업(**id 오름차순**)에 대해 비용을 계산합니다. 비용은 `env.curr_states[i].loc`에서 출발해 errand를 순서대로 모두 방문하는 거리의 합 `Σ h(이전 위치, errand)`입니다.
   - `h(a, b)`는 지도 위 **4방향 최단 경로 길이**입니다(방향·회전 무시, BFS). 도달할 수 없으면 `10**9`.
   - 비용이 **가장 작은** 작업을 고르고, 같으면 id가 작은 쪽을 고릅니다(엄격한 `<` 비교로 갱신).
   - 고른 작업이 있으면 `proposal[i] = 작업 id`로 두고, i를 `free_agents`에서, 작업을 `free_tasks`에서 뺍니다. 없으면 그대로 둡니다.
4. `proposal`을 돌려줍니다.

> 원본은 해시 집합의 순회 순서를 따르므로 정확한 재현이 불가능합니다. 그래서 이 명세는 "오름차순"으로 고정했습니다. 원본과 다른 이 결정이 채점 기준입니다.

`h`는 같은 목적지에 대해 여러 번 쓰이므로, **목적지별 BFS 거리표를 캐시**하세요. 그래야 로봇 100대 실행도 금방 끝납니다.

## 3. 내 플래너 `MyPlanner` (설계 자유)

`plan(env) -> list[str]`은 로봇별 `F`/`R`/`C`/`W`를 돌려줍니다. 목표 위치는 `env.goal_locations`를 쓰면 됩니다.

**필수 조건**
- 모든 스텝의 공동 행동이 Stage 4 `validate`를 통과해야 합니다. 계획 오류가 0건이어야 합니다.
- 실행 결과에 스케줄 오류가 0건이어야 합니다. `GreedyScheduler`와 함께 쓰면 자연히 만족합니다.

**출발점이 되는 기준선 (이대로만 해도 통과 기준을 넘습니다)**
1. 로봇마다 목표에서 BFS 거리표를 구합니다.
2. 4방향 이웃 중 거리가 가장 작은 칸을 고르고, 그 방향을 이미 보고 있으면 `F`, 아니면 그쪽으로 도는 `R`/`C`(180°면 `R`)를 냅니다.
3. 목표에 있거나 목표가 없으면 `W`입니다.
4. 충돌 해소는 `validate`를 반복 호출하면서 오류의 첫 번째 로봇을 `W`로 바꿉니다. **이미 `W`인 로봇이 오류로 보고되면 상대 로봇(agent2)을 `W`로 바꿔야** 무한 루프에 빠지지 않습니다(Stage 4의 "대기 로봇도 칸을 차지한다" 참고).

기준선은 마주 보는 로봇끼리 서로 막혀 멈추는 교착이 잦습니다. 성능을 올리는 방향은 다음과 같습니다.
- 오래 막힌 로봇에 무작위 회피를 넣습니다.
- 우선순위를 바꿔 가며 계획합니다.
- 시공간 예약표를 씁니다.
- PIBT를 구현합니다.

## 4. 채점 (`tests/fixtures/stage7_scheduler.json`)

| 항목 | 기준 |
|---|---|
| `GreedyScheduler` 1차 호출 (t=0 상황) | 3개 문제에서 제안 목록 일치 |
| `GreedyScheduler` 2차 호출 (새 로봇·작업 없음) | 1차 결과 유지 |
| 라이브 실행 `random_32_32_20_10` (200스텝) | 오류 0건, 출력 키 구성, 리플레이 일관성, **완료 작업 ≥ 10** |
| 라이브 실행 `warehouse_small_20` (300스텝) | 오류 0건, 출력 키 구성, 리플레이 일관성, **완료 작업 ≥ 15** |
| [도전, 채점 제외] | 완료 작업 ≥ 20 / ≥ 50 (원본 기본 플래너는 39 / 99) |

참고로 위 기준선 플래너는 17개 / 24개를 완료합니다.
