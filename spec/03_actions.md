# Stage 3. 행동 모델 (`lorr/actions.py`: `State`, `step`, `parse_actions`)

기능: F06

## 문제

로봇은 위치와 **바라보는 방향**을 가집니다. 매 타임스텝 행동 하나를 수행합니다. 한 로봇의 상태 전이를 구현하고, 원본 출력의 실제 경로(`actualPaths`)를 처음부터 재생해서 매 시점의 위치·방향을 복원하세요.

## 상태

```python
@dataclass(frozen=True)
class State:
    loc: int   # 선형 위치
    ori: int   # 0=E, 1=S, 2=W, 3=N
    t: int     # 타임스텝
```

- 모든 로봇은 시각 0에 **동쪽(ori=0)**을 보고 시작합니다.
- `frozen=True`이므로 값으로 비교하고 해시할 수 있어야 합니다.

## 상태 전이 `step(grid, state, action) -> State`

| 행동 | 위치 | 방향 | 시각 |
|---|---|---|---|
| `F` | `loc + d[ori]`, 여기서 `d = (+1, +cols, -1, -cols)` | 그대로 | t+1 |
| `R` | 그대로 | `(ori + 1) % 4` | t+1 |
| `C` | 그대로 | `(ori + 3) % 4` | t+1 |
| 그 밖(`W`, `T` 등) | 그대로 | 그대로 | t+1 |

- `step`은 **검증하지 않습니다**. 0행에서 북쪽으로 전진하면 음수 위치가, 마지막 열에서 동쪽으로 전진하면 다음 행 첫 칸이 그대로 나옵니다. 이런 이동을 잡아내는 것은 Stage 4 `validate`의 일입니다.

## 경로 문자열 `parse_actions(text) -> list[str]`

`"F,R,C,W"` → `['F', 'R', 'C', 'W']`, 빈 문자열 → `[]`.

## 예시 (`random-32-32-20.map`, cols=32)

| 상태 (loc, ori, t) | 행동 | 결과 |
|---|---|---|
| (65, 0, 7) | F | (66, 0, 8) |
| (65, 1, 7) | F | (97, 1, 8) |
| (65, 3, 7) | R | (65, 0, 8) |
| (65, 0, 7) | C | (65, 3, 8) |
| (0, 3, 7) | F | (-32, 3, 8) |
| (127, 0, 7) | F | (128, 0, 8) |

## 채점 (`tests/fixtures/stage3_actions.json`)

- `parse_actions`
- 단위 전이 11건
- `State`의 값 비교·해시
- 원본 출력 두 개(`warehouse_small_20`, `random_32_32_20_10`)의 `actualPaths`를 처음부터 재생: 모든 로봇의 정해진 시점(0, 1, 2, 10, 50, 100, T/2, T)별 (loc, ori, t)
