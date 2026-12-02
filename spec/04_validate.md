# Stage 4. 행동 검증기 (`lorr/actions.py`: `validate`)

기능: F07

## 문제

매 타임스텝 시스템은 모든 로봇의 행동을 **한꺼번에** 받습니다. 이 공동 행동이 유효한지 검사하세요. 원본 시뮬레이터는 **처음 발견한 오류 하나만** 기록하고, 그 스텝에서는 모든 로봇을 대기시킵니다. 어떤 오류를 먼저 발견하는지, 오류에 어느 로봇 번호를 적는지까지 원본과 같아야 합니다.

## 구현할 것

```python
def validate(grid, prev_states: list[State], actions: list[str]) -> list | None
```

유효하면 `None`, 아니면 `[agent1, agent2, timestep, description]`을 돌려줍니다. 이 형식은 출력 JSON의 `errors` 원소 형식과 같습니다.

## 검사 규칙 (이 순서 그대로)

1. **크기 검사**: `len(actions) != len(prev_states)`이면 즉시 `[-1, -1, prev_states[0].t + 1, "incorrect vector size"]`.
2. 모든 로봇의 다음 상태 `next[i] = step(grid, prev[i], actions[i])`를 계산합니다.
3. 빈 사전 두 개를 준비합니다. `occupied`는 다음 위치 → 로봇 번호, `reversed_edge`는 (다음 위치, 이전 위치) → 로봇 번호입니다.
4. 로봇 번호 `i = 0, 1, 2, …` 순서로 아래를 검사합니다. 처음 걸리는 규칙의 오류를 **바로 돌려줍니다**.

   | 순서 | 조건 | 돌려줄 값 |
   |---|---|---|
   | a | `next[i].loc`가 지도 밖 (`< 0` 또는 `>= rows*cols`) | `[i, -1, next[i].t, "unallowed move"]` |
   | b | 이전 위치와 다음 위치의 **행·열 맨해튼 거리 > 1** (행 넘김) | `[i, -1, next[i].t, "unallowed move"]` |
   | c | `next[i].loc`가 장애물 | `[i, -1, next[i].t, "unallowed move"]` |
   | d | `next[i].loc`가 이미 `occupied`에 있음 (먼저 처리된 로봇 j의 다음 위치) | `[i, j, next[i].t, "vertex conflict"]` |
   | e | `(prev[i].loc, next[i].loc)`가 `reversed_edge`에 있음 (로봇 j와 자리 맞바꿈) | `[i, j, next[i].t, "edge conflict"]` |
   | f | (통과) `occupied[next[i].loc] = i`, `reversed_edge[(next[i].loc, prev[i].loc)] = i` 기록 | — |

5. 끝까지 오류가 없으면 `None`.

## 꼭 알아둘 성질

- **대기·회전하는 로봇도 자기 칸을 차지합니다.** 다른 로봇이 그 칸으로 들어오면 정점 충돌입니다.
- 오류의 첫 번째 로봇은 **나중에 검사된(번호가 큰) 로봇**입니다. 0번이 1번 칸으로 전진하고 1번이 대기하면 `[1, 0, …]`입니다. 0번이 대기하고 1번이 0번 칸으로 들어와도 `[1, 0, …]`입니다.
- **따라가기는 허용됩니다.** 앞 로봇이 빠지는 칸으로 뒤 로봇이 같은 스텝에 들어가는 것은 오류가 아닙니다.
- 행 끝에서 동쪽으로 전진하면 선형 위치로는 1 차이지만, 행·열로는 거리가 1보다 큽니다(규칙 b).
- 타임스텝 값은 **다음 시각**(`prev.t + 1`)입니다.

## 예시 (`errors_12` 시나리오, `data/problems/errors_12.json`)

| 스텝 | 상황 | 기대값 |
|---|---|---|
| 2 | 9·10번이 나란히 동쪽 전진 (따라가기) | `None` |
| 3 | 0번 동쪽, 1번 서쪽으로 같은 칸 진입 | `[1, 0, 4, "vertex conflict"]` |
| 4 | 2번이 장애물로 전진 | `[2, -1, 5, "unallowed move"]` |
| 5 | 3번이 0행에서 북쪽 전진 | `[3, -1, 6, "unallowed move"]` |
| 6 | 4번이 31열에서 동쪽 전진 (행 넘김) | `[4, -1, 7, "unallowed move"]` |
| 7 | 5·6번 자리 맞바꿈 | `[6, 5, 8, "edge conflict"]` |
| 8 | 7번이 대기 중인 8번 칸으로 전진 | `[8, 7, 9, "vertex conflict"]` |
| 9 | 행동이 11개뿐 (로봇 12대) | `[-1, -1, 10, "incorrect vector size"]` |
| 10 | 2번 장애물 + 7·8번 충돌 동시 발생 | `[2, -1, 11, "unallowed move"]` (번호가 작은 쪽 먼저) |

## 채점 (`tests/fixtures/stage4_validate.json`)

`errors_12` 시나리오의 12개 스텝(이전 스텝에 오류가 있었다면 모두 대기한 결과를 이어서 사용)과 추가 경계 사례 10건, 모두 22건입니다.
