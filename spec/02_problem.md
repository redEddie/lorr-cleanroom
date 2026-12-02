# Stage 2. 문제 파일 읽기 (`lorr/problem.py`)

기능: F03, F04, F05

## 문제

하나의 문제(인스턴스)는 JSON 파일 하나와, 그 파일이 가리키는 지도·로봇·작업 파일 세 개로 이루어집니다. 이것들을 읽어 `Problem` 객체를 만드세요.

## 문제 JSON

```json
{
    "mapFile": "maps/random-32-32-20.map",
    "agentFile": "agents/random_32_32_20_100.agents",
    "teamSize": 10,
    "taskFile": "tasks/random_32_32_20_2000.tasks",
    "numTasksReveal": 1.5,
    "version": "2024 LoRR"
}
```

- 세 파일 경로는 **문제 JSON 파일이 있는 폴더 기준** 상대 경로입니다.
- `numTasksReveal`이 없으면 1.0으로 봅니다. `version`은 읽지 않아도 됩니다.

## agents 파일

```
# version for LoRR 2024
100
360
636
...
```

- `#`으로 시작하는 줄과 빈 줄은 건너뜁니다.
- 남은 첫 줄이 파일에 적힌 로봇 수 N입니다. 그다음 줄들이 로봇별 시작 위치(선형)입니다.
- 쉼표가 있는 줄이면 첫 번째 토큰만 씁니다.
- **앞에서부터 `teamSize`개만** 읽습니다. N이 `teamSize`보다 작으면 `ValueError`를 냅니다.

## tasks 파일

```
# version for LoRR 2024
2000
627,871
802,623
...
```

- 주석·빈 줄 규칙은 agents 파일과 같습니다. 남은 첫 줄이 작업 정의 수 M입니다.
- 이어지는 M개 줄이 작업 정의 하나씩입니다. 쉼표로 구분된 선형 위치들이 **방문 순서대로 나열된 errand**입니다.
- errand 수는 작업마다 다를 수 있습니다. 한 개짜리도 있고, 같은 위치가 연달아 나올 수도 있습니다(`352,352`).

## 구현할 것

```python
def read_agents(path, team_size) -> list[int]
def read_tasks(path) -> list[list[int]]

@dataclass
class Problem:
    grid: Grid
    team_size: int
    starts: list[int]
    task_defs: list[list[int]]
    num_tasks_reveal: float
    @property
    def pool_size(self) -> int     # int(num_tasks_reveal * team_size), 소수점 이하 버림

def load_problem(path) -> Problem
```

`pool_size`는 Stage 5의 작업 풀 크기입니다. 예를 들어 1.5 × 10 = 15, 1.5 × 12 = 18입니다.

## 채점 (`tests/fixtures/stage2_problem.json`)

문제 4개(`random_32_32_20_10`, `random_32_32_20_100`, `warehouse_small_20`, `errors_12`)에 대해 다음을 확인합니다.
- `team_size`, `num_tasks_reveal`, `pool_size`
- 시작 위치 전체
- 작업 정의 수, 앞 5개 정의, 마지막 정의
- 지도 연결 여부

추가로 로봇 수가 부족할 때 `ValueError`가 나는지, 주석 줄을 건너뛰는지 확인합니다.
