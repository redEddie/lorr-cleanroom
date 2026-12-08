# Stage 9. 렌더러·CLI·(선택) GUI (`planviz/render.py`, `planviz/__main__.py`)

기능: F25, F27, F28

Stage 8의 기록을 사용해 로봇과 작업이 어느 칸에 있는지 터미널에서 확인합니다. 한 틱 출력은 특정 장면을 확인할 때, 터미널 재생은 앞뒤 상황을 따라갈 때 사용합니다.

**구현 순서**는 `_errand_marks()`로 방문 표시를 모으고, `_cell_mark()`로 한 칸을 고른 뒤, `ascii_frame()`으로 화면을 조립하는 흐름입니다.

## 1. 칸별 방문 표시 `_errand_marks(timeline, t)`

**입력**은 Stage 8의 `Timeline`과 조회 시각 `t`입니다. `timeline.tasks`에서 작업 ID와 방문 좌표를 읽고, 방문 번호를 0부터 세어 `timeline.errand_status(task_id, seq, t)`에 넘깁니다.

**반환값**은 방문 표시가 있는 좌표만 담은 `{(행, 열): "a" 또는 "u"}` 딕셔너리입니다. 호출할 때마다 해당 시각의 표시를 새로 계산합니다.

시각 t에 칸 (r, c)의 errand 표시는 다음과 같이 정합니다. 그 칸에 있는 모든 작업의 모든 errand를 보고 판정합니다.
- 하나라도 `assigned`면 **a**
- 아니고 하나라도 `unassigned`면 **u**
- 그 밖(`hidden`, `finished`만 있거나 errand가 없음)이면 표시하지 않음

`a`는 로봇에게 배정된 작업의 남은 방문 지점이고, `u`는 공개됐지만 아직 배정되지 않은 작업의 방문 지점입니다. 예를 들어 **A → B** 순서로 방문하는 작업이 배정되면 A와 B가 모두 `a`로 표시됩니다. 로봇의 현재 목적지는 다음 방문 지점 하나이므로 처음에는 A, A를 완료한 뒤에는 B입니다.

**확인 예시.** `(0, 1)`에 `unassigned`와 `assigned`가 함께 있고 `(0, 2)`에는 `finished`만 있다면 결과는 `{(0, 1): "a"}`입니다. 방문 지점을 반대 순서로 읽어도 결과는 같아야 합니다. 로봇과 장애물 때문에 방문 표시가 가려지는지는 §2의 `_cell_mark()`에서 결정합니다.

## 2. 한 칸의 문자 `_cell_mark(timeline, row, col, agent_marks, errand_marks) -> str`

| 입력 | 의미 |
|---|---|
| `timeline` | `obstacle[row][col]`에서 장애물 여부를 읽을 수 있는 타임라인 |
| `row`, `col` | 문자를 고를 칸의 좌표. 지도 범위 안의 값 |
| `agent_marks` | 로봇 위치별 방향 문자. 예를 들어 `{(0, 1): ">"}` |
| `errand_marks` | §1에서 만든 방문 표시. 예를 들어 `{(0, 1): "a"}` |

**반환값**은 해당 칸을 그릴 문자 하나입니다. 아래 표에서 처음 해당하는 조건을 적용합니다.

| 우선순위 | 조건 | 글자 |
|---|---|---|
| 1 | 로봇이 있음 | 방향에 따라 `>` (E), `v` (S), `<` (W), `^` (N) |
| 2 | 장애물 | `@` |
| 3 | errand 표시 a / u | `a` / `u` |
| 4 | 그 밖 | `.` |

**확인 예시.** 같은 칸 `(0, 1)`을 조회한다고 가정합니다.

| 로봇 표시 | 장애물 여부 | 방문 표시 | 기대 반환값 |
|---|---|---|---|
| `>` | 아니요 | `a` | `">"` |
| 없음 | 예 | `u` | `"@"` |
| 없음 | 아니요 | `u` | `"u"` |
| 없음 | 아니요 | 없음 | `"."` |

## 3. ASCII 프레임 `ascii_frame(timeline, t, window=None) -> str`

- 첫 줄은 `t={t}`입니다. 이후에는 그릴 범위의 지도 행이 한 줄씩 이어집니다.
- `window = (r0, c0, r1, c1)`이면 행 `r0 ≤ r < r1`, 열 `c0 ≤ c < c1`만 그립니다(끝은 제외). `None`이면 지도 전체입니다.
- **마지막 줄을 포함한 모든 줄이 `\n`으로 끝납니다.**

### 구현 순서

1. **그릴 범위와 칸별 표시를 준비합니다.** `window`가 없으면 `(0, 0, timeline.rows, timeline.cols)`를 사용합니다. §1의 방문 표시를 준비하고, `timeline.state_at(t)`가 반환하는 `(행, 열, 방향)` 목록에서 로봇 표시도 `{(행, 열): 문자}`로 모읍니다. 예를 들어 `(0, 1, "E")`인 로봇은 `{(0, 1): ">"}`로 기록합니다.
2. **칸을 행으로, 행을 화면으로 합칩니다.** 바깥 반복문은 행, 안쪽 반복문은 열을 순회합니다. 각 칸의 문자는 §2의 `_cell_mark()`에서 받습니다. 한 행의 문자를 이어 붙이고, 첫 줄 `t={t}` 아래에 지도 행을 순서대로 붙입니다. 예를 들어 시각 3의 한 행이 빈칸·로봇·장애물이라면 반환 문자열은 `"t=3\n.>@\n"`입니다.

예 (`errors_12.out.json`, t=3, window=(0,0,12,32)의 앞 세 줄):

```
t=3
^a.u.....>@......@...@.@........
@.u.@.@@u..........@.@...@......
.>.<..........@.u......@@...@...
```

## 4. 명령행 모듈 `planviz.__main__`

### 4.1 `parse_window(value)`

`--window`에 받은 문자열을 쉼표로 나누어 `(r0, c0, r1, c1)` 정수 튜플로 반환합니다. 네 정수가 아니거나 `0 ≤ r0 ≤ r1`, `0 ≤ c0 ≤ c1`을 만족하지 않으면 `argparse.ArgumentTypeError`를 냅니다. 실제 지도 크기와의 대조는 `main`이 맡습니다.

### 4.2 `interactive_view(timeline, t, window)`

**State Changes** 시작 시각의 화면을 먼저 출력합니다. 명령을 받을 때마다 표시 시각만 갱신하고 같은 타임라인을 다시 그립니다. 첫 틱에서 이전으로 가거나 마지막 틱에서 다음으로 가면 현재 틱을 유지합니다.

`--interactive`에서는 `n`이나 빈 Enter로 다음 틱, `p`로 이전 틱, `play`로 마지막 틱까지 연속 재생합니다. 재생 중 `Ctrl+C`는 일시정지, `q`는 종료입니다. `--window`로 표시 범위를 지정할 수 있습니다.

### 4.3 `main(argv=None)` — `python -m planviz`

`lorr`의 `main()`이 시뮬레이션을 실행해 JSON을 만든다면, `planviz/__main__.py`의 `main(argv=None)`은 그 JSON과 지도 파일을 열어 화면을 보여 줍니다. 파일 파싱과 타임라인 준비는 Stage 8의 `Timeline.from_files()`가 맡고, 화면 문자열은 §3의 `ascii_frame()`이 만듭니다.

| 등록할 옵션 | 읽을 값 | 설정 |
|---|---|---|
| `--map PATH` | `args.map` | 지도 파일 경로. 필수 |
| `--plan PATH` | `args.plan` | 실행 결과 JSON 경로. 필수 |
| `--t T` | `args.t` | 볼 시각. 정수, 기본값 `0` |
| `--ascii` | `args.ascii` | 한 틱 출력. 값 없이 붙이는 옵션으로, 지정하면 `True` |
| `--window r0,c0,r1,c1` | `args.window` | 네 정수의 튜플. 생략하면 `None`으로 지도 전체 표시 |
| `--interactive` | `args.interactive` | `--t`에서 시작하는 터미널 재생. `--ascii`와 동시에 지정할 수 없음 |

#### `main()`에서 ASCII 한 틱을 출력하는 순서

1. **터미널 옵션을 읽습니다.** `argparse`로 위 옵션을 등록합니다. `argv`가 전달되면 그 목록을, `None`이면 터미널 인자를 읽습니다. `--ascii`처럼 값 없이 붙이는 옵션은 참·거짓으로 읽습니다. 먼저 `--map`, `--plan`, `--t`, `--ascii`, `--window`로 한 틱 출력 경로를 완성하세요.
2. **창 범위를 네 정수로 바꿉니다.** 예를 들어 `--window 0,0,12,32`를 `(0, 0, 12, 32)`로 바꿉니다. 값이 네 개이며 모두 정수인지, 시작 좌표가 음수가 아니며 끝 좌표를 넘지 않는지 확인합니다. 생략한 경우는 `None`으로 둡니다.
3. **지도와 결과 파일을 읽습니다.** `--map`의 경로를 첫 번째, `--plan`의 경로를 두 번째 인자로 `Timeline.from_files()`에 넘깁니다. 반환된 `timeline`에는 지도 크기와 마지막 틱 `T`, 시각별 로봇 상태가 들어 있습니다.
4. **선택한 시각과 창이 실제 자료의 범위에 들어가는지 확인합니다.** 시각은 `0 ≤ t ≤ timeline.T`여야 합니다. 창을 지정했다면 끝 행은 `timeline.rows` 이하, 끝 열은 `timeline.cols` 이하여야 합니다. 잘못된 입력에는 사용법과 오류를 표시하고 실행을 끝냅니다.
5. **화면 문자열을 그대로 씁니다.** `--ascii`가 켜져 있으면 `timeline`, 시각, 창 범위를 순서대로 `ascii_frame()`에 전달합니다. 반환된 문자열을 표준 출력에 그대로 씁니다. 문자열 자체에 끝 줄바꿈이 있으므로, 제목이나 추가 줄바꿈을 붙이지 않습니다.

**확인 명령.** 아래 입력을 사용하면 첫 줄은 `t=3`이고, 그 뒤에 행 0~11을 각각 32글자로 출력합니다.

```powershell
python -m planviz --map data/problems/maps/random-32-32-20.map --plan data/oracle/errors_12.out.json --t 3 --ascii --window 0,0,12,32
```

#### 다른 명령을 연결하는 위치

- **인터랙티브 재생.** `--interactive`가 켜져 있으면 위 1~4단계에서 준비한 `timeline`, 시작 시각, 창 범위를 §4.2의 재생 함수에 넘깁니다. 터미널 출력 모드는 `--ascii`와 `--interactive` 중 하나를 지정합니다.

## 5. 창고 지도를 터미널에서 재생하기

아래 명령은 프로젝트 루트에서 실행합니다. 지도는 33행 × 57열입니다. 화면이 좁으면 재생 명령 끝에 `--window 0,0,20,40`을 붙여 왼쪽 위만 보고, `--t 150`을 붙이면 시각 150에서 시작합니다.

**원본 결과 재생.** 저장된 원본 결과 JSON을 창고 지도와 함께 엽니다.

```powershell
python -m planviz --map data/problems/maps/warehouse_small.map --plan data/oracle/warehouse_small_20.out.json --interactive
```

**Greedy 결과 생성 후 재생.** 첫 명령으로 로봇 20대를 300틱 실행해 결과를 저장하고, 두 번째 명령으로 그 파일을 엽니다.

```powershell
python -m lorr -i data/problems/warehouse_small_20.json -s 300 -o warehouse_greedy.json
python -m planviz --map data/problems/maps/warehouse_small.map --plan warehouse_greedy.json --interactive
```

## 6. (선택) tkinter 대화형 뷰어, F28: 체크리스트 채점

원본 PlanViz의 2024 화면을 참고한 기능 목록입니다. Stage 8 모델만으로 모두 구현할 수 있습니다.

- [ ] 지도·로봇(원 + 방향 점 + 번호)·errand(노랑/주황) 표시
- [ ] `Play` / `Pause` / `Next` / `Prev` / `Restart` 버튼과 현재 시각 표시
- [ ] 시각 입력 칸으로 바로 이동
- [ ] 로봇을 우클릭하면 이후 경로 표시·숨김
- [ ] 오류 목록(`error_list`)을 클릭하면 관련 로봇을 빨간색으로 강조하고 그 시각으로 이동
- [ ] 최근 이벤트 목록(`recent_events`)과 누적 카운터(`counters`)
- [ ] 생산성 그래프 팝업(`productivity`의 cumulative / instant / throughput)
- [ ] 큰 지도에서 확대·이동

## 채점 (`tests/fixtures/stage9_render.json`)

- **터미널 ASCII 13건**은 프레임 12건(출력 3개 × 시각 4개)과 `--ascii` CLI 출력 1건을 문자 단위로 비교합니다.
