# 부록 A. 파일 형식 요약

자세한 규칙은 괄호 안의 단계 문서에 있습니다.

| 파일 | 위치 | 형식 요점 |
|---|---|---|
| 지도 `.map` (Stage 1) | `data/problems/maps/` | 헤더 4줄(`type`, `height H`, `width W`, `map`) + H행. `@`, `T`만 장애물 |
| 로봇 `.agents` (Stage 2) | `data/problems/agents/` | `#` 주석, 로봇 수 N, N줄의 선형 시작 위치 |
| 작업 `.tasks` (Stage 2) | `data/problems/tasks/` | `#` 주석, 작업 정의 수 M, M줄의 `loc,loc,…` |
| 문제 `.json` (Stage 2) | `data/problems/` | `mapFile`, `agentFile`, `taskFile`(JSON 위치 기준 상대 경로), `num_agents`, `numTasksReveal` |
| plan log `.plan.json` (Stage 6) | `data/planlogs/` | `{"num_agents": n, "steps": [{"actions": "F,W,…", "schedule": [..] 또는 null}, …]}` |
| 출력 `.out.json` (Stage 6) | `data/oracle/` | 18개 키, 고정 순서 (Stage 6 §3) |

## 좌표·방향 규칙 한눈에 보기

- 선형 위치 = `row * cols + col`
- 방향: 0=E, 1=S, 2=W, 3=N. 시작 방향은 항상 E
- 출력의 `start`, `tasks`는 **행·열**, 내부 계산·입력 파일은 **선형 위치**

## 시각(타임스텝) 규칙 한눈에 보기

| 항목 | 기록되는 시각 |
|---|---|
| 스텝 t의 이동 결과 | t+1 |
| `errors`의 timestep | t+1 (이동 후 시각) |
| `events`, `actualSchedule`, `plannerSchedule` | t+1 (`update`에 넘긴 시각) |
| `scheduleErrors`의 timestep | **t+2** (`update`에 넘긴 시각 + 1) |
| 작업의 `t_revealed` | 처음 공개는 0, 이후 `update`에 넘긴 시각 |
