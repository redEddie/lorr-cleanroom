# Stage 2. 문제 파일 읽기 (`lorr/problem.py`)

기능: F03, F04, F05

하나의 문제(인스턴스)는 JSON 파일 하나와, 그 파일이 가리키는 지도·로봇·작업 파일 세 개로 이루어집니다. 이것들을 읽어 `Problem` 객체를 만드세요.

## 1. `Problem`

**Purpose** 지도와 시작 조건을 한 객체에 묶어 Stage 6에 전달합니다. 생성할 때 아래 다섯 값을 입력 순서대로 받습니다.

| Attributes | 타입 | 생성 시 담는 값 |
|---|---|---|
| `grid` | `Grid` | 읽어 온 지도 |
| `num_agents` | `int` | 이번 실행의 로봇 수 |
| `starts` | `list[int]` | 로봇 번호 순서의 시작 위치 |
| `task_defs` | `list[list[int]]` | 작업별 방문 위치 목록 |
| `num_tasks_reveal` | `float` | 로봇 한 대당 공개할 작업 수 |

입력 JSON의 `num_agents`를 `Problem.num_agents`에 저장합니다.

### 1.1 `pool_size` 속성

작업 관리자가 유지할 풀 크기를 `int(num_tasks_reveal * num_agents)`로 계산합니다. 예를 들어 로봇 3대에 1.5면 풀 크기는 4입니다.

## 2. `_data_lines(path)`

로봇·작업 파일 파서가 공통으로 쓰는 줄 목록을 반환합니다. 앞뒤 공백을 제거한 뒤 빈 줄과 `#`으로 시작하는 줄을 제외하고 파일 순서를 유지합니다.

## 3. `read_agents(path, num_agents) -> list[int]`

지정된 수만큼 로봇의 시작 위치를 읽습니다. 실제 위치 줄이 `num_agents`개보다 적어도 `ValueError`입니다.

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
- **앞에서부터 `num_agents`개만** 읽습니다. N이 `num_agents`보다 작으면 `ValueError`를 냅니다.

## 4. `read_tasks(path) -> list[list[int]]`

작업 하나당 방문 위치 목록 하나를 만들어 파일 순서대로 반환합니다.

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

## 5. `load_problem(path) -> Problem`

문제 JSON을 읽고, 세 경로를 해석한 뒤 `Grid.from_file`, `read_agents`, `read_tasks`의 결과로 새 `Problem`을 만듭니다.

```json
{
    "mapFile": "maps/random-32-32-20.map",
    "agentFile": "agents/random_32_32_20_100.agents",
    "num_agents": 10,
    "taskFile": "tasks/random_32_32_20_2000.tasks",
    "numTasksReveal": 1.5,
    "version": "2024 LoRR"
}
```

- 세 파일 경로는 **문제 JSON 파일이 있는 폴더 기준** 상대 경로입니다.
- `numTasksReveal`이 없으면 1.0으로 봅니다. `version`은 읽지 않아도 됩니다.

## 채점 (`tests/fixtures/stage2_problem.json`)

문제 4개(`random_32_32_20_10`, `random_32_32_20_100`, `warehouse_small_20`, `errors_12`)에 대해 다음을 확인합니다.
- `num_agents`, `num_tasks_reveal`, `pool_size`
- 시작 위치 전체
- 작업 정의 수, 앞 5개 정의, 마지막 정의
- 지도 연결 여부

추가로 로봇 수가 부족할 때 `ValueError`가 나는지, 주석 줄을 건너뛰는지 확인합니다.
