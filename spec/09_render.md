# Stage 9. 렌더러·CLI·(선택) GUI (`planviz/render.py`, `planviz/__main__.py`)

기능: F25, F26, F27, F28

## 1. 칸 표시 규칙 (ASCII·SVG 공통)

시각 t에 칸 (r, c)의 errand 표시는 다음과 같이 정합니다. 그 칸에 있는 모든 작업의 모든 errand를 보고 판정합니다.
- 하나라도 `assigned`면 **a**
- 아니고 하나라도 `unassigned`면 **u**
- 그 밖(`hidden`, `finished`만 있거나 errand가 없음)이면 표시하지 않음

## 2. ASCII 프레임 `ascii_frame(timeline, t, window=None) -> str`

- 첫 줄은 `t={t}`입니다.
- 그다음 줄마다 지도 한 행을 그립니다. 칸 글자의 우선순위는 다음과 같습니다.

| 우선순위 | 조건 | 글자 |
|---|---|---|
| 1 | 로봇이 있음 | 방향에 따라 `>` (E), `v` (S), `<` (W), `^` (N) |
| 2 | 장애물 | `@` |
| 3 | errand 표시 a / u | `a` / `u` |
| 4 | 그 밖 | `.` |

- `window = (r0, c0, r1, c1)`이면 행 `r0 ≤ r < r1`, 열 `c0 ≤ c < c1`만 그립니다(끝은 제외). `None`이면 지도 전체입니다.
- **마지막 줄을 포함한 모든 줄이 `\n`으로 끝납니다.**

예 (`errors_12.out.json`, t=3, window=(0,0,12,32)의 앞 세 줄):

```
t=3
^a.u.....>@......@...@.@........
@.u.@.@@u..........@.@...@......
.>.<..........@.u......@@...@...
```

## 3. SVG 프레임 `svg_frame(timeline, t, cell=10) -> str`

- 루트는 `<svg xmlns="http://www.w3.org/2000/svg" width=W height=H …>`이고, `W = cols*cell`, `H = rows*cell`입니다.
- 아래 `class`를 가진 요소의 **개수가 정확해야** 합니다. 다른 장식(그리드 선, 방향 표시 등)은 넣어도 되지만, 이 class 이름은 쓰지 마세요.

| class | 요소 | 개수 |
|---|---|---|
| `background` | `rect` | 1 |
| `obstacle` | `rect` | 장애물 칸 수 |
| `errand-assigned` | `rect` | 표시가 a인 칸 수 |
| `errand-unassigned` | `rect` | 표시가 u인 칸 수 |
| `agent` | `circle` | 로봇 수. 속성 `data-id`(로봇 번호), `cx = c*cell + cell/2`, `cy = r*cell + cell/2` |

- 로봇이 errand 칸 위에 있어도 errand rect는 그립니다. 로봇 원이 위에 겹쳐 보이면 됩니다.
- 권장 색(채점하지 않음): 배경 흰색, 장애물 검정, assigned 주황 `#ffa500`, unassigned 노랑 `#ffd700`, 로봇 파랑. 원본 PlanViz의 색 규칙과 비슷하게 맞춘 것입니다.

## 4. 명령행 (`python -m planviz`)

```
python -m planviz --map data/problems/maps/random-32-32-20.map \
                  --plan data/oracle/errors_12.out.json --t 3 --ascii --window 0,0,12,32
python -m planviz --map ... --plan ... --t 150 --svg frame.svg
python -m planviz --map ... --plan ... --gui        # 선택 과제
```

| 옵션 | 뜻 |
|---|---|
| `--map`, `--plan` | 지도·출력 JSON 경로 (필수) |
| `--t` | 시각 (기본 0) |
| `--ascii` | `ascii_frame` 결과를 **그대로** 표준 출력에 씀 (다른 출력 금지) |
| `--window r0,c0,r1,c1` | ASCII 창 |
| `--svg PATH` | `svg_frame` 결과를 파일로 저장 |
| `--gui` | (선택) 대화형 뷰어 실행 |

## 5. (선택) tkinter 대화형 뷰어, F28: 체크리스트 채점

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

- ASCII 12건(출력 3개 × 시각 4개)은 문자 단위로 일치해야 합니다.
- SVG 2건은 크기, class별 개수, 로봇 좌표를 확인합니다.
- CLI 2건(`--ascii` 출력 일치, `--svg` 파일이 XML로 파싱되는지)을 확인합니다.
