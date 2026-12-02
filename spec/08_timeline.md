# Stage 8. PlanViz 타임라인 모델 (`planviz/model.py`)

기능: F20, F21, F22, F23, F24

## 문제

원본 PlanViz는 지도 파일과 출력 JSON을 읽어 시간축을 오가며 로봇·작업·이벤트·오류를 보여 줍니다. 화면을 그리기 전 단계인 **"시각 t에 무엇이 보여야 하는가"를 계산하는 모델**을 만드세요. 이 모델은 `lorr`를 import하지 않고 파일만 읽습니다.

## 구현할 것

```python
class Timeline:
    rows: int; cols: int
    obstacle: list[list[bool]]                       # obstacle[r][c]
    n: int                                           # teamSize
    T: int                                           # actualPaths[0]의 행동 수
    tasks: dict[int, tuple[int, list[tuple[int, int]]]]   # id → (공개 시각, [(r, c), ...])

    @classmethod
    def from_files(cls, map_path, plan_path) -> "Timeline"
    def state_at(self, t) -> list[tuple[int, int, str]]
    def errand_status(self, task_id, seq, t) -> str
    def recent_events(self, t, k=10) -> list[str]
    def counters(self, t) -> dict
    def productivity(self) -> dict
    def error_list(self) -> list[str]
```

지도 파싱 규칙은 Stage 1과 같습니다. `t`의 범위는 0~T입니다.

## 1. 로봇 상태 `state_at(t)`

- `start[a] = [r, c, "E"]`에서 시작해 `actualPaths[a]`의 행동을 차례로 적용합니다. 반환값은 로봇별 `(row, col, 방향 글자)`입니다.
- 이동은 **행·열 공간에서** 계산합니다. `F`이면 E (0,+1), S (+1,0), W (0,-1), N (-1,0)만큼 움직입니다. `R`/`C`는 회전이고, `W`/`T`는 그대로입니다.
- 미리 전부 계산해 두면 질의가 빠릅니다.

## 2. errand 상태 `errand_status(task_id, seq, t)`

`seq`는 0부터 셉니다. 아래를 위에서부터 차례로 판정합니다.

| 결과 | 조건 |
|---|---|
| `"hidden"` | `t < 공개 시각` |
| `"finished"` | `events`에 `[te, a, task_id, seq+1]`이 있고 `te <= t` |
| `"assigned"` | 어떤 로봇 a의 "시각 t의 배정"이 task_id |
| `"unassigned"` | 그 밖 |

"시각 t에 로봇 a의 배정"은 `actualSchedule[a]`의 `"시각:작업"` 항목 중 **시각 ≤ t인 마지막 항목의 작업**입니다. 그런 항목이 없으면 -1입니다.

## 3. 이벤트 피드

다음 두 출처로 피드 항목을 만듭니다.
- `actualSchedule`에서 작업이 -1이 아닌 모든 항목 → **배정** (시각, 종류 0, 로봇, 작업)
- `events`의 모든 항목 `[te, a, tid, s]`
  - `s == len(작업의 errand)`이면 **작업 완료** (te, 종류 2, a, tid)
  - 아니면 **errand 완료** (te, 종류 1, a, tid, s)

정렬 키는 `(시각, 종류, 로봇, 작업)`이고, 각 항목은 아래 형식의 문자열로 나타냅니다.

```
t=12 a5 assigned task 5
t=12 a7 finished errand 1 of task 6
t=13 a7 finished task 6
```

- `recent_events(t, k)`: 시각 ≤ t인 항목 중 **정렬 순서상 마지막 k개**를 문자열로 돌려줍니다.
- `counters(t)`: `{"assigned": 종류 0 수, "errands": 종류 1+2 수, "finished": 종류 2 수}`. 모두 시각 ≤ t인 항목만 셉니다.

## 4. 생산성 `productivity()`

모두 길이 T+1의 목록인 dict를 돌려줍니다.
- `instant[t]`: 시각 t에 완료된 **작업** 수
- `cumulative[t]`: `instant[0..t]`의 합
- `throughput[t]`: `cumulative[t] / t`를 소수 넷째 자리로 반올림(`round(x, 4)`). `throughput[0] = 0.0`

## 5. 오류 목록 `error_list()`

`errors`의 각 항목 `[a1, a2, t, desc]`를 문자열로 바꿉니다. 충돌 칸은 직접 계산합니다. 오류가 난 스텝에서는 모두 대기했으므로 `state_at(t-1)[a1]`이 a1의 이전 상태입니다. 여기에 `plannerPaths[a1]`의 `t-1`번째 행동을 적용하면 a1이 가려던 칸이 나옵니다(`F`가 아니면 제자리).

| desc | 형식 |
|---|---|
| `vertex conflict` | `a{a1}, a{a2}, v=({r},{c}), t={t}`, 칸은 a1이 가려던 칸 |
| `edge conflict` | `a{a1}, a{a2}, e=(({r0},{c0}),({r1},{c1})), t={t}`, a1의 이전 칸 → 가려던 칸 |
| `unallowed move` | `a{a1}, unallowed move, t={t}` |
| 그 밖 | `{desc}, t={t}` |

그다음 `scheduleErrors`의 `[tid, a1, a2, t, desc]`를 `task {tid}: {desc}, t={t}`로 덧붙입니다.

## 예시 (`errors_12.out.json`)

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
