# LoRR 2024 클린룸 구현 문제집 (Python)

제조공정에서 여러 대의 AMR이 자재를 나르는 시스템을 이해하고, 그 실행 환경을 직접 만들어 보고 싶어 시작한 파이썬 미니 프로젝트입니다. 다중 로봇 경로 계획 대회 League of Robot Runners(LoRR)가 공개한 두 저장소를 **명세서만 보고** 파이썬으로 다시 만듭니다.

| 원본 | 역할 | 이 프로젝트에서 만드는 것 |
|---|---|---|
| [MAPF-Competition/Start-Kit](https://github.com/MAPF-Competition/Start-Kit) v2.1.2 | 시뮬레이터, 작업 관리, 행동 검증, 출력 JSON | `lorr` 패키지 |
| [MAPF-Competition/PlanViz](https://github.com/MAPF-Competition/PlanViz) | 실행 결과를 시간축으로 재생하는 시각화 도구 | `planviz` 패키지 |

정답 기준은 원본 Start-Kit을 직접 빌드해 실행한 출력 파일(`data/oracle/`)입니다. 같은 입력에서 원본과 **필드 단위로 똑같은 출력**을 만들면 통과입니다.

## 범위 ① 규칙 버전: 2026이 아닌 2024

Start-Kit의 최신 main은 2026 대회 규칙(v3.x)입니다. 이 프로젝트는 2024 대회 규칙의 릴리스인 **v2.1.2**를 기준으로 합니다.

| | 2024 규칙 (v2.1.2) | 2026 규칙 (v3.x) |
|---|---|---|
| 시간 | 한 타임스텝에 모든 로봇이 행동 하나 | 행동 하나를 여러 tick에 걸쳐 실행 |
| 실행 | 계획한 대로 실행 | 확률적 실행 지연 |
| 충돌 | 칸 단위 정점·간선 충돌 | 로봇 크기를 반영한 겹침 판정 |
| 경로 기록 | `F,R,W,…` | `(F 30)` 같은 구간 압축 문자열 |

2024 규칙을 고른 이유는 세 가지입니다.
- **다중 로봇 물류의 핵심은 2024 규칙에 이미 다 있습니다.** 작업 배정, 방향을 가진 로봇의 이동, 충돌 검증, 처리량 지표가 그렇습니다.
- **상태 전이가 이산적이라 단계마다 원본 출력과 정확히 대조할 수 있습니다.** 2026 규칙은 실행기와 확률적 지연 모델까지 맞춰야 해서 대조할 부분이 크게 늘어납니다.
- **파이썬 기초 과정의 미니 프로젝트 기간에 끝까지 완성할 수 있는 크기입니다.**

2026 규칙의 요소들은 확장 과제로 남겼습니다(`spec/00_overview.md` §6).

## 범위 ② 원본 시스템 중 만드는 부분

| 원본 구성 요소 | 원본이 하는 일 | 이 프로젝트 | 단계 |
|---|---|---|---|
| 입력 파일 | 지도·로봇·작업·문제 JSON 읽기 | 그대로 구현 | 1–2 |
| 행동 모델·검증 | 방향 포함 상태 전이, 이동·충돌 오류 판정 | 그대로 구현 (오류 보고 순서까지) | 3–4 |
| 작업 관리 | 작업 공개, 배정 검증, errand 진행, 이벤트 기록 | 그대로 구현 | 5 |
| 시뮬레이션·출력 | 매 스텝 계획 요청 → 검증 → 이동 → 기록 | 그대로 구현 + plan log 리플레이 추가. **계획 시간 제한·타임아웃은 제외** | 6 |
| 기본 스케줄러 | 가까운 작업부터 탐욕 배정 | 동작 재현. 원본의 해시 순회 순서는 오름차순으로 고정 | 7 |
| 기본 플래너 | 교통 흐름 최적화 + PIBT (C++) | **제외**. 충돌 없는 플래너를 직접 설계해 대체 | 7 |
| 실행 환경 | C++ 빌드, 파이썬 바인딩 | **제외**. 파이썬 단일 프로세스 | — |
| PlanViz 데이터 해석 | 여러 대회 연도의 출력 형식 | **2024 형식만** | 8 |
| PlanViz 화면 | tkinter 대화형 뷰어 (재생, 경로, 오류·이벤트, 생산성) | 화면 상태를 계산하는 모델과 ASCII·SVG 렌더러(자동 채점). 대화형 뷰어는 선택 과제 | 8–9 |

## 클린룸 규칙

1. 원본 저장소의 **소스 코드**(`src/`, `inc/`, `default_planner/`, `script/` 등)를 열지 않습니다. 이 문제집의 `spec/`이 유일한 기준입니다.
2. 명세가 모호하면 `data/oracle/`의 실제 출력과 `tests/fixtures/`의 기대값을 근거로 판단하고, 그 판단을 `NOTES.md`에 기록합니다.
3. **표준 라이브러리만** 사용합니다 (Python 3.10 이상). `tkinter`를 쓰는 선택 과제만 예외입니다.

## 빠른 시작

```bash
cd lorr-cleanroom
python tests/grade.py 1        # Stage 1만 채점
python tests/grade.py          # 전체 채점
python tests/grade.py 6 -v     # 실패 상세(트레이스백 포함)
```

`lorr/`, `planviz/`에는 함수 이름과 시그니처만 있는 뼈대가 들어 있습니다. `raise NotImplementedError`를 하나씩 채워 나가면 됩니다. 시그니처와 속성 이름은 채점기가 그대로 호출하므로 **바꾸지 마세요**. 보조 함수나 모듈은 자유롭게 추가해도 됩니다.

## 진행 순서

| 단계 | 문서 | 모듈 | 핵심 |
|---|---|---|---|
| 1 | `spec/01_grid.md` | `lorr.grid` | 지도 파싱, 선형 좌표 |
| 2 | `spec/02_problem.md` | `lorr.problem` | 문제 JSON·agents·tasks 파일 |
| 3 | `spec/03_actions.md` | `lorr.actions` | 방향을 가진 로봇의 상태 전이 |
| 4 | `spec/04_validate.md` | `lorr.actions` | 충돌·이동 오류 검증 (원본과 같은 오류 보고) |
| 5 | `spec/05_tasks.md` | `lorr.tasks` | 작업 공개·배정 검증·errand 진행·이벤트 |
| 6 | `spec/06_simulator.md` | `lorr.simulator`, `lorr.__main__` | 시뮬레이션 루프, plan log 리플레이, 출력 JSON |
| 7 | `spec/07_entry.md` | `lorr.entry` | 스케줄러·플래너 인터페이스, 기본 탐욕 스케줄러, **내 플래너** |
| 8 | `spec/08_timeline.md` | `planviz.model` | 출력 JSON → 시점별 상태·errand 상태·이벤트·오류 |
| 9 | `spec/09_render.md` | `planviz.render`, `planviz.__main__` | ASCII·SVG 렌더링, CLI, (선택) tkinter 뷰어 |

전체 모듈 구성과 기능 요구사항 목록은 `spec/00_overview.md`에 있습니다.

## 폴더 구조

```
lorr-cleanroom/
├── README.md
├── NOTICE.md                  원본 저장소 라이선스(MIT)와 데이터 출처
├── NOTES.md                   구현 중 내린 판단 기록
├── spec/                      명세서 (00 개요, 01~09 단계, A 파일 형식, B 데이터 출처)
├── lorr/                      Start-Kit 클린룸 (뼈대)
├── planviz/                   PlanViz 클린룸 (뼈대)
├── data/
│   ├── problems/              문제 JSON + maps/ agents/ tasks/
│   ├── planlogs/              리플레이 입력 (매 스텝의 행동·배정 제안)
│   └── oracle/                원본 Start-Kit v2.1.2 실행 결과 (정답)
└── tests/
    ├── grade.py               채점기
    └── fixtures/              단계별 기대값
```
