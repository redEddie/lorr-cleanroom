# Stage 1. 지도와 좌표 (`lorr/grid.py`)

기능: F01, F02

## 문제

LoRR의 지도는 텍스트 격자입니다. 이 지도를 읽어서 로봇이 다닐 수 있는 칸과 막힌 칸을 구분하세요. 이후 모든 단계는 위치를 **선형 정수 하나**로 다루므로, 행·열과 선형 위치 사이의 변환도 함께 구현합니다.

## 입력 형식

```
type octile
height 33
width 57
map
@@@@..@@@....@@@....
...(height 줄)
```

- 1~4번째 줄은 헤더입니다. 2번째 줄의 두 번째 토큰이 행 수(`height`), 3번째 줄의 두 번째 토큰이 열 수(`width`)입니다. 1번째·4번째 줄의 내용은 쓰지 않습니다.
- 5번째 줄부터 `height`개 줄이 지도 행입니다. 각 줄의 앞 `width` 글자를 씁니다.
- **`@`와 `T`만 장애물**입니다. 나머지 글자(`.`, `E`, `S` 등)는 모두 통행 가능합니다. `E`(배송 지점)와 `S`(서비스 지점) 표시는 시뮬레이션 규칙에 영향을 주지 않습니다.

## 구현할 것

```python
class Grid:
    rows: int
    cols: int
    cells: list[int]   # 길이 rows*cols, 0=통행 가능, 1=장애물
    name: str          # 파일 이름 (경로 제외)

    @classmethod
    def from_file(cls, path) -> "Grid"
    def to_rc(self, loc) -> tuple[int, int]   # (loc // cols, loc % cols)
    def to_loc(self, row, col) -> int         # row * cols + col
    def in_bounds(self, loc) -> bool          # 0 <= loc < rows*cols
    def is_free(self, loc) -> bool            # 지도 안 + 장애물 아님. 지도 밖이면 False (예외 금지)
    def num_free(self) -> int
    def neighbors(self, loc) -> list[int]     # 상하좌우 중 지도 안이고 통행 가능한 칸 (순서 무관)
```

`neighbors`는 **행·열 기준**으로 이웃을 구해야 합니다. 선형 위치에 ±1을 하는 방식으로 구하면 행 끝에서 다음 행 첫 칸으로 넘어가는 오류가 생깁니다.

## 예시

`random-32-32-20.map` (32×32):

| 질의 | 결과 |
|---|---|
| `to_rc(33)` | `(1, 1)` |
| `to_loc(31, 31)` | `1023` |
| `is_free(10)` | `False` (0행 10열이 `@`) |
| `is_free(-1)`, `is_free(1024)` | `False` |

## 채점 (`tests/fixtures/stage1_grid.json`)

두 지도(`random-32-32-20.map`, `warehouse_small.map`)에 대해 다음을 확인합니다.
- 행·열 수, 통행 가능 칸 수, 장애물 칸 수
- `to_rc`·`to_loc` 왕복
- 지도 밖을 포함한 `is_free`
- `neighbors`
