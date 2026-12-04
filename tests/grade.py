#!/usr/bin/env python3
"""LoRR 2024 클린룸 구현 문제집 채점기.

사용법 (저장소 루트에서):
    python tests/grade.py            # 모든 단계
    python tests/grade.py 1 2 3      # 지정한 단계만
    python tests/grade.py 6 -v       # 실패 상세 출력

채점기는 표준 라이브러리만 사용합니다. 구현 코드는 저장소 루트의
`lorr/`, `planviz/` 패키지에 있어야 합니다.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import traceback
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
FIX = os.path.join(ROOT, 'tests', 'fixtures')
sys.path.insert(0, ROOT)
VERBOSE = '-v' in sys.argv


def fx(name):
    with open(os.path.join(FIX, name), encoding='utf-8') as f:
        return json.load(f)


def dpath(rel):
    return os.path.join(DATA, rel)


class Report:
    def __init__(self, stage, title):
        self.stage, self.title, self.items = stage, title, []

    def check(self, name, ok, detail=''):
        self.items.append((name, bool(ok), detail))

    def info(self, name, ok, detail=''):
        """채점에 넣지 않는 참고 항목 (도전 목표 등)."""
        self.infos = getattr(self, 'infos', [])
        self.infos.append((name, bool(ok), detail))

    def run(self, name, fn):
        """fn()이 (ok, detail)을 돌려주거나 예외를 내면 실패로 기록."""
        try:
            res = fn()
            ok, detail = res if isinstance(res, tuple) else (res, '')
        except NotImplementedError:
            ok, detail = False, '미구현 (NotImplementedError)'
        except Exception as e:  # noqa: BLE001
            ok, detail = False, '%s: %s' % (type(e).__name__, e)
            if VERBOSE:
                detail += '\n' + traceback.format_exc()
        self.check(name, ok, detail)

    def summary(self):
        passed = sum(1 for _, ok, _ in self.items if ok)
        print('\n[Stage %d] %s  —  %d/%d 통과' % (self.stage, self.title, passed, len(self.items)))
        for name, ok, detail in self.items:
            mark = 'PASS' if ok else 'FAIL'
            line = '  %s  %s' % (mark, name)
            if not ok and detail:
                d = detail if VERBOSE else detail.splitlines()[0][:160]
                line += '  →  ' + d
            print(line)
        for name, ok, detail in getattr(self, 'infos', []):
            print('  %s  %s  (%s, 채점 제외)' % ('GOAL' if ok else ' -- ', name, detail))
        return passed, len(self.items)


def first_diff(exp, got, path='root'):
    """두 JSON 값의 첫 번째 차이를 사람이 읽을 수 있게 설명."""
    if type(exp) is not type(got) and not (isinstance(exp, (int, float)) and isinstance(got, (int, float))):
        if isinstance(exp, list) and isinstance(got, tuple):
            got = list(got)
        else:
            return '%s: 타입 %s 기대, %s 받음 (%r)' % (path, type(exp).__name__, type(got).__name__, got)
    if isinstance(exp, dict):
        for k in exp:
            if k not in got:
                return '%s: 키 %r 없음' % (path, k)
            d = first_diff(exp[k], got[k], '%s.%s' % (path, k))
            if d:
                return d
        extra = [k for k in got if k not in exp]
        if extra:
            return '%s: 예상 밖의 키 %r' % (path, extra[:3])
        return None
    if isinstance(exp, list):
        for i, (a, b) in enumerate(zip(exp, got)):
            d = first_diff(a, b, '%s[%d]' % (path, i))
            if d:
                return d
        if len(exp) != len(got):
            return '%s: 길이 %d 기대, %d 받음' % (path, len(exp), len(got))
        return None
    if exp != got:
        return '%s: %r 기대, %r 받음' % (path, exp, got)
    return None


def same(exp, got):
    d = first_diff(exp, normalize(got))
    return (d is None, d or '')


def normalize(x):
    if isinstance(x, tuple):
        return [normalize(v) for v in x]
    if isinstance(x, list):
        return [normalize(v) for v in x]
    if isinstance(x, dict):
        return {k: normalize(v) for k, v in x.items()}
    return x


def state_list(s):
    return [s.loc, s.ori, s.t]


# --------------------------------------------------------------------------- stage 1
def stage1():
    r = Report(1, '지도와 좌표 (lorr.grid)')
    from lorr.grid import Grid
    for case in fx('stage1_grid.json'):
        tag = os.path.basename(case['map'])
        g = None

        def load():
            nonlocal g
            g = Grid.from_file(dpath(case['map']))
            return True
        r.run('%s: from_file' % tag, load)
        if g is None:
            continue
        r.run('%s: rows/cols' % tag, lambda: same([case['rows'], case['cols']], [g.rows, g.cols]))
        r.run('%s: num_free' % tag, lambda: same(case['num_free'], g.num_free()))
        r.run('%s: cells 길이·장애물 수' % tag,
              lambda: same([case['rows'] * case['cols'], case['num_obstacle']], [len(g.cells), sum(1 for v in g.cells if v == 1)]))
        r.run('%s: to_rc / to_loc 왕복' % tag,
              lambda: same(case['to_rc'], [[l, list(g.to_rc(l))] for l, _ in case['to_rc']])
              if all(g.to_loc(*rc) == l for l, rc in case['to_rc']) else (False, 'to_loc(to_rc(x)) != x'))
        r.run('%s: is_free (경계 밖 포함)' % tag, lambda: same(case['is_free'], [[l, g.is_free(l)] for l, _ in case['is_free']]))
        r.run('%s: neighbors' % tag, lambda: same(case['neighbors'], [[l, sorted(g.neighbors(l))] for l, _ in case['neighbors']]))
    return r


# --------------------------------------------------------------------------- stage 2
def stage2():
    r = Report(2, '문제 파일 읽기 (lorr.problem)')
    from lorr.problem import load_problem, read_agents, read_tasks
    for case in fx('stage2_problem.json'):
        tag = os.path.basename(case['problem'])
        box = {}

        def load():
            box['p'] = load_problem(dpath(case['problem']))
            return True
        r.run('%s: load_problem' % tag, load)
        if 'p' not in box:
            continue
        p = box['p']
        r.run('%s: team_size/num_tasks_reveal/pool_size' % tag,
              lambda: same([case['team_size'], case['num_tasks_reveal'], case['pool_size']], [p.team_size, p.num_tasks_reveal, p.pool_size]))
        r.run('%s: starts' % tag, lambda: same(case['starts'], list(p.starts)))
        r.run('%s: task_defs' % tag, lambda: same([case['num_task_defs'], case['first_task_defs'], case['last_task_def']],
                                                  [len(p.task_defs), [list(t) for t in p.task_defs[:5]], list(p.task_defs[-1])]))
        r.run('%s: grid 연결' % tag, lambda: same([case['map_rows'], case['map_cols']], [p.grid.rows, p.grid.cols]))
    r.run('read_agents: 요청 수보다 적으면 ValueError', lambda: _expect_value_error(
        lambda: read_agents(dpath('problems/agents/errors_12.agents'), 13)))
    r.run('read_tasks: 주석 줄 무시', lambda: same([627, 871], list(read_tasks(dpath('problems/tasks/random_32_32_20_2000.tasks'))[0])))
    return r


def _expect_value_error(fn):
    try:
        fn()
    except ValueError:
        return True, ''
    return False, 'ValueError가 발생하지 않음'


# --------------------------------------------------------------------------- stage 3
def stage3():
    r = Report(3, '행동 모델 (lorr.actions: State, step, parse_actions)')
    from lorr.grid import Grid
    from lorr.actions import State, step, parse_actions
    from lorr.problem import load_problem
    d = fx('stage3_actions.json')
    g = Grid.from_file(dpath(d['map']))
    r.run('parse_actions', lambda: same([e for _, e in d['parse']], [parse_actions(s) for s, _ in d['parse']]))
    for u in d['unit']:
        r.run('step %s %s' % (u['state'], u['action']),
              lambda u=u: same(u['next'], state_list(step(g, State(*u['state']), u['action']))))
    r.run('State는 값 비교·해시 가능', lambda: (State(1, 0, 0) == State(1, 0, 0) and len({State(1, 0, 0), State(1, 0, 0)}) == 1, ''))
    for tr in d['trajectories']:
        tag = os.path.basename(tr['problem'])

        def run_traj(tr=tr):
            p = load_problem(dpath(tr['problem']))
            out = json.load(open(dpath(tr['oracle'])))
            for a in range(p.team_size):
                s = State(p.starts[a], 0, 0)
                seq = {0: s}
                for t, act in enumerate(parse_actions(out['actualPaths'][a])):
                    s = step(p.grid, s, act)
                    seq[t + 1] = s
                for t in tr['checks']:
                    exp = tr['expected'][str(a)][str(t)]
                    if state_list(seq[t]) != exp:
                        return False, 'agent %d t=%d: %r 기대, %r 받음' % (a, t, exp, state_list(seq[t]))
            return True, ''
        r.run('%s: 원본 actualPaths 재생 위치·방향' % tag, run_traj)
    return r


# --------------------------------------------------------------------------- stage 4
def stage4():
    r = Report(4, '행동 검증기 (lorr.actions.validate)')
    from lorr.grid import Grid
    from lorr.actions import State, validate
    d = fx('stage4_validate.json')
    g = Grid.from_file(dpath(d['map']))
    for c in d['cases']:
        r.run(c['name'], lambda c=c: same(c['expected'], validate(g, [State(*p) for p in c['prev']], list(c['actions']))))
    return r


# --------------------------------------------------------------------------- stage 5
# 단위 시나리오에서 쓰는 작은 작업 정의. 손으로 따라가기 쉽도록 errors_20.tasks에서 골랐습니다.
#   정의 0: [161, 193]  errand 2개
#   정의 1: [1]
#   정의 2: [3]
#   정의 3: [257]
#   정의 4: [352, 352]  같은 칸 두 번
UNIT_DEFS = [[161, 193], [1], [3], [257], [352, 352]]
ERR_SIZE = 'Invalid schedule size'
ERR_DONE = 'task already finished'
ERR_SAME = 'task is already assigned by the second agent at the same time'
ERR_OPEN = 'task is already opened by the second agent'


def expect(*pairs):
    """(이름, 기대값, 받은값) 묶음을 차례로 비교해 첫 차이를 알려 준다."""
    for label, exp, got in pairs:
        d = first_diff(normalize(exp), normalize(got), label)
        if d:
            return False, d
    return True, ''


def seeded(n, ids=(0, 1, 2, 3, 4)):
    """reveal 없이 ongoing을 직접 채운 TaskManager. 다른 메서드를 reveal과 따로 채점하려고 씁니다."""
    from lorr.tasks import TaskManager, Task
    tm = TaskManager(UNIT_DEFS, n, 10)
    for i in ids:
        tk = Task(i, UNIT_DEFS[i], 0)
        tm.ongoing[i] = tk
        tm.all_tasks.append(tk)
    return tm


def hist(tm):
    return [[list(e) for e in s] for s in tm.planner_schedule], [[list(e) for e in s] for s in tm.actual_schedule]


def stage5_units(r):
    from lorr.tasks import TaskManager, Task

    # ---- 5-1 Task
    def task_basic():
        tk = Task(0, [161, 193], 0)
        a = (tk.next_loc(), tk.finished())
        tk.idx_next_loc = 1
        b = (tk.next_loc(), tk.finished())
        tk.idx_next_loc = 2
        return expect(('처음 (next_loc, finished)', [161, False], a),
                      ('errand 1개 완료 뒤', [193, False], b),
                      ('errand 2개 완료 뒤 finished()', True, tk.finished()))
    r.run('[Task] next_loc·finished', task_basic)

    # ---- 5-2 생성자·reveal
    def init_values():
        tm = TaskManager(UNIT_DEFS, 4, 1.5)
        tm3 = TaskManager(UNIT_DEFS, 3, 1.5)
        return expect(('pool_size (1.5×4)', 6, tm.pool_size),
                      ('pool_size (1.5×3=4.5 → int)', 4, tm3.pool_size),
                      ('current', [-1] * 4, tm.current),
                      ('ongoing', {}, tm.ongoing), ('all_tasks', [], tm.all_tasks),
                      ('events', [], tm.events), ('schedule_errors', [], tm.schedule_errors),
                      ('actual_schedule', [[], [], [], []], tm.actual_schedule),
                      ('planner_schedule', [[], [], [], []], tm.planner_schedule),
                      ('num_finished', 0, tm.num_finished),
                      ('new_tasks', [], tm.new_tasks), ('new_freeagents', [], tm.new_freeagents))
    r.run('[생성자] 초기값', init_values)

    def reveal_first():
        tm = TaskManager(UNIT_DEFS, 4, 1.0)
        tm.reveal(0)
        return expect(('ongoing 키', [0, 1, 2, 3], sorted(tm.ongoing)),
                      ('new_tasks', [0, 1, 2, 3], tm.new_tasks),
                      ('all_tasks의 [id, t_revealed, locations]',
                       [[0, 0, [161, 193]], [1, 0, [1]], [2, 0, [3]], [3, 0, [257]]],
                       [[t.task_id, t.t_revealed, t.locations] for t in tm.all_tasks]))
    r.run('[reveal] t=0에 풀 크기만큼 공개 (로봇 4대 × 1.0)', reveal_first)

    def reveal_refill():
        tm = TaskManager(UNIT_DEFS, 4, 1.0)
        tm.reveal(0)
        del tm.ongoing[1], tm.ongoing[3]     # 작업 1, 3이 끝났다고 가정
        tm.reveal(7)
        return expect(('new_tasks', [4, 5], tm.new_tasks),
                      ('ongoing 키', [0, 2, 4, 5], sorted(tm.ongoing)),
                      ('all_tasks id', [0, 1, 2, 3, 4, 5], [t.task_id for t in tm.all_tasks]),
                      ('작업 4의 [t_revealed, locations]', [7, [352, 352]], [tm.ongoing[4].t_revealed, tm.ongoing[4].locations]),
                      ('작업 5의 locations (정의가 5개뿐이라 정의 0을 다시 씀)', [161, 193], tm.ongoing[5].locations))
    r.run('[reveal] 빈 자리만 채우고, 정의는 순환해서 씀', reveal_refill)

    def reveal_full():
        tm = TaskManager(UNIT_DEFS, 4, 1.0)
        tm.reveal(0)
        tm.reveal(1)
        return expect(('풀이 이미 차 있을 때 new_tasks', [], tm.new_tasks),
                      ('all_tasks 개수', 4, len(tm.all_tasks)))
    r.run('[reveal] 풀이 차 있으면 아무것도 공개하지 않음', reveal_full)

    # ---- 5-3 check_finished (ongoing을 직접 채우고 current를 직접 정해서 reveal·set_assignment와 따로 채점)
    def cf_single():
        tm = seeded(3)
        tm.current = [3, -1, -1]
        tm.ongoing[3].agent_assigned = 0
        t3 = tm.ongoing[3]
        tm.check_finished([257, 0, 0], 5)
        return expect(('events', [[5, 0, 3, 1]], tm.events),
                      ('current', [-1, -1, -1], tm.current),
                      ('작업 3이 ongoing에 남아 있는가', False, 3 in tm.ongoing),
                      ('작업 3의 t_completed', 5, t3.t_completed),
                      ('작업 3의 agent_assigned (그대로 둠)', 0, t3.agent_assigned),
                      ('num_finished', 1, tm.num_finished),
                      ('new_freeagents', [0], tm.new_freeagents))
    r.run('[check_finished] errand 1개짜리 작업 완료', cf_single)

    def cf_two():
        tm = seeded(3)
        tm.current = [0, -1, -1]
        tm.check_finished([161, 0, 0], 1)
        a = [list(tm.events), list(tm.current), tm.ongoing[0].idx_next_loc, tm.num_finished, list(tm.new_freeagents)]
        tm.check_finished([161, 0, 0], 2)
        b = len(tm.events)
        tm.check_finished([193, 0, 0], 3)
        return expect(('t=1 (161 도착) [events, current, idx_next_loc, num_finished, new_freeagents]',
                       [[[1, 0, 0, 1]], [0, -1, -1], 1, 0, []], a),
                      ('t=2 (161에 그대로) events 개수', 1, b),
                      ('t=3 (193 도착) events', [[1, 0, 0, 1], [3, 0, 0, 2]], tm.events),
                      ('t=3 current', [-1, -1, -1], tm.current),
                      ('t=3 new_freeagents', [0], tm.new_freeagents))
    r.run('[check_finished] errand 2개짜리 작업을 차례로 진행', cf_two)

    def cf_same_cell():
        tm = seeded(3)
        tm.current = [4, -1, -1]
        tm.check_finished([352, 0, 0], 1)
        a = [list(tm.events), list(tm.current)]
        tm.check_finished([352, 0, 0], 2)
        return expect(('t=1 [events, current] (한 스텝에 errand 하나만)', [[[1, 0, 4, 1]], [4, -1, -1]], a),
                      ('t=2 events', [[1, 0, 4, 1], [2, 0, 4, 2]], tm.events),
                      ('t=2 current', [-1, -1, -1], tm.current))
    r.run('[check_finished] 같은 칸 두 번(352,352)은 두 스텝에 걸쳐 끝남', cf_same_cell)

    def cf_ignore():
        tm = seeded(3)
        tm.current = [-1, 1, -1]
        tm.check_finished([257, 0, 3], 1)   # 0·2번은 배정 없이 errand 칸 위, 1번은 엉뚱한 칸
        return expect(('events', [], tm.events), ('current', [-1, 1, -1], tm.current),
                      ('new_freeagents', [], tm.new_freeagents), ('num_finished', 0, tm.num_finished))
    r.run('[check_finished] 배정 없는 로봇·errand 칸이 아닌 로봇은 무시', cf_ignore)

    def cf_order():
        tm = seeded(3)
        tm.current = [2, 1, 3]
        tm.check_finished([3, 1, 257], 4)
        a = [list(tm.events), list(tm.new_freeagents), tm.num_finished]
        tm.check_finished([3, 1, 257], 5)
        return expect(('t=4 [events, new_freeagents, num_finished]',
                       [[[4, 0, 2, 1], [4, 1, 1, 1], [4, 2, 3, 1]], [0, 1, 2], 3], a),
                      ('t=5 new_freeagents (매번 새로 시작)', [], tm.new_freeagents))
    r.run('[check_finished] 로봇 번호 순서로 처리, new_freeagents는 매번 초기화', cf_order)

    # ---- 5-4 배정: 보조 메서드 네 개와 set_assignment (ongoing = 작업 0~4, 로봇 3대)
    def snapshot(tm):
        """'바꾸는 속성' 밖을 건드렸는지 보려고 배정 관련 속성을 모두 찍어 둔다."""
        p, a = hist(tm)
        return {'current': list(tm.current), 'planner_schedule': p, 'actual_schedule': a,
                'schedule_errors': [list(e) for e in tm.schedule_errors],
                'agent_assigned': {i: tk.agent_assigned for i, tk in tm.ongoing.items()}}

    def untouched(before, tm, allowed):
        after = snapshot(tm)
        return [('%s (이 메서드는 바꾸면 안 됨)' % k, before[k], after[k]) for k in before if k not in allowed]

    # 3-1 record_proposal
    def rp_basic():
        tm = seeded(3)
        b = snapshot(tm)
        tm.record_proposal([0, -1, 3], 1)
        return expect(('planner_schedule', [[[1, 0]], [[1, -1]], [[1, 3]]], hist(tm)[0]),
                      *untouched(b, tm, ['planner_schedule']))
    r.run('[record_proposal] 로봇마다 planner_schedule[a]에 (t, 작업 id) 추가', rp_basic)

    def rp_repeat():
        tm = seeded(3)
        tm.record_proposal([0, -1, 3], 1)
        tm.record_proposal([0, 1, 3], 2)
        return expect(('planner_schedule', [[[1, 0]], [[1, -1], [2, 1]], [[1, 3]]], hist(tm)[0]))
    r.run('[record_proposal] 마지막 기록과 작업 id가 같으면 추가하지 않음', rp_repeat)

    def rp_length():
        tm = seeded(3)
        tm.record_proposal([0, 1], 1)
        short = hist(tm)[0]
        tm.record_proposal([0, 1, 3, 4], 2)
        return expect(('짧은 제안 [0, 1] 뒤 planner_schedule', [[[1, 0]], [[1, 1]], []], short),
                      ('긴 제안 [0, 1, 3, 4] 뒤 planner_schedule', [[[1, 0]], [[1, 1]], [[2, 3]]], hist(tm)[0]))
    r.run('[record_proposal] 길이가 n과 달라도 앞 min(len, n)개만 기록', rp_length)

    # 3-2 find_schedule_error
    def fe(proposal, t, expected, setup=None):
        def go():
            tm = seeded(3)
            if setup:
                setup(tm)
            b = snapshot(tm)
            got = tm.find_schedule_error(proposal, t)
            return expect(('반환값', expected, got), *untouched(b, tm, []))
        return go

    def opened(tm):
        tm.current = [0, -1, -1]
        tm.ongoing[0].agent_assigned = 0
        tm.ongoing[0].idx_next_loc = 1          # 작업 0의 첫 errand를 끝냈다고 가정

    r.run('[find_schedule_error] 정상 제안은 None, 아무 속성도 바꾸지 않음', fe([0, -1, 3], 1, None))
    r.run('[find_schedule_error] 길이 오류 (timestep = t+1)', fe([0, 1], 1, [-1, -1, -1, 2, ERR_SIZE]))
    r.run('[find_schedule_error] ① ongoing에 없는 작업', fe([9, -1, -1], 4, [9, 0, -1, 5, ERR_DONE]))
    r.run('[find_schedule_error] ② 같은 작업을 동시에 제안 (로봇2 = 먼저 고른 로봇)',
          fe([-1, 2, 2], 1, [2, 2, 1, 2, ERR_SAME]))
    r.run('[find_schedule_error] 로봇 순서로 첫 오류 하나만', fe([3, 3, 9], 1, [3, 1, 0, 2, ERR_SAME]))

    def fe_open():
        res = []
        for prop in ([1, -1, -1], [-1, -1, -1], [0, 1, -1]):
            tm = seeded(3)
            opened(tm)
            res.append(tm.find_schedule_error(prop, 1))
        return expect(('다른 작업 [1, -1, -1]', [1, 0, 0, 2, ERR_OPEN], res[0]),
                      ('내려놓기 [-1, -1, -1]', [-1, 0, 0, 2, ERR_OPEN], res[1]),
                      ('유지 [0, 1, -1]', None, res[2]))
    r.run('[find_schedule_error] ③ 시작한 작업은 바꾸거나 내려놓을 수 없음', fe_open)

    # 3-3 apply_assignment
    def aa_basic():
        tm = seeded(3)
        b = snapshot(tm)
        tm.apply_assignment([0, -1, 3])
        return expect(('current', [0, -1, 3], tm.current),
                      ('작업 0·3의 agent_assigned', [0, 2], [tm.ongoing[0].agent_assigned, tm.ongoing[3].agent_assigned]),
                      *untouched(b, tm, ['current', 'agent_assigned']))
    r.run('[apply_assignment] current와 agent_assigned를 바꿈 (이력은 건드리지 않음)', aa_basic)

    def aa_reassign():
        tm = seeded(3)
        tm.current = [0, 1, -1]
        tm.ongoing[0].agent_assigned, tm.ongoing[1].agent_assigned = 0, 1
        tm.apply_assignment([0, 3, -1])
        return expect(('current', [0, 3, -1], tm.current),
                      ('작업 0·1·3의 agent_assigned', [0, -1, 1],
                       [tm.ongoing[0].agent_assigned, tm.ongoing[1].agent_assigned, tm.ongoing[3].agent_assigned]))
    r.run('[apply_assignment] 지우고 → 쓴다: 바뀐 작업은 -1, 유지한 작업은 그대로', aa_reassign)

    # 3-4 record_actual
    def ra_basic():
        tm = seeded(3)
        tm.current = [0, -1, 3]
        b = snapshot(tm)
        tm.record_actual(1)
        first = hist(tm)[1]
        tm.current[0] = -1                      # 로봇 0이 작업을 끝냈다고 가정
        tm.record_actual(5)
        return expect(('t=1 actual_schedule', [[[1, 0]], [[1, -1]], [[1, 3]]], first),
                      ('t=5 actual_schedule (로봇 0만 바뀜)', [[[1, 0], [5, -1]], [[1, -1]], [[1, 3]]], hist(tm)[1]),
                      ('planner_schedule (이 메서드는 바꾸면 안 됨)', b['planner_schedule'], hist(tm)[0]))
    r.run('[record_actual] proposal이 아니라 current 기준으로, 바뀔 때만 추가', ra_basic)

    # 3 set_assignment = 네 메서드의 조합
    def sa_ok():
        tm = seeded(3)
        ret = tm.set_assignment([0, -1, 3], 1)
        p, a = hist(tm)
        return expect(('반환값', True, ret), ('current', [0, -1, 3], tm.current),
                      ('planner_schedule', [[[1, 0]], [[1, -1]], [[1, 3]]], p),
                      ('actual_schedule', [[[1, 0]], [[1, -1]], [[1, 3]]], a),
                      ('schedule_errors', [], tm.schedule_errors))
    r.run('[set_assignment] 통과: 기록 → 검증 → 적용 → 기록, True', sa_ok)

    def sa_fail():
        tm = seeded(3)
        ret = tm.set_assignment([0, 1], 1)
        p, a = hist(tm)
        return expect(('반환값', False, ret),
                      ('schedule_errors (오류를 여기에 추가하는 건 set_assignment)', [[-1, -1, -1, 2, ERR_SIZE]], tm.schedule_errors),
                      ('current (적용 안 함)', [-1, -1, -1], tm.current),
                      ('planner_schedule (검증 전에 기록)', [[[1, 0]], [[1, 1]], []], p),
                      ('actual_schedule (통과하지 못해 기록 없음)', [[], [], []], a))
    r.run('[set_assignment] 실패: 제안 이력과 오류만 남고 False', sa_fail)

    def sa_open():
        tm = seeded(3)
        tm.set_assignment([0, -1, -1], 1)
        tm.ongoing[0].idx_next_loc = 1
        r1 = tm.set_assignment([1, -1, -1], 2)
        r2 = tm.set_assignment([0, 1, -1], 3)
        p, a = hist(tm)
        return expect(('[t=2 반환값, t=3 반환값]', [False, True], [r1, r2]),
                      ('schedule_errors', [[1, 0, 0, 3, ERR_OPEN]], tm.schedule_errors),
                      ('planner_schedule', [[[1, 0], [2, 1], [3, 0]], [[1, -1], [3, 1]], [[1, -1]]], p),
                      ('actual_schedule', [[[1, 0]], [[1, -1], [3, 1]], [[1, -1]]], a))
    r.run('[set_assignment] 여러 스텝 연속: 실패한 스텝은 실제 이력에 남지 않음', sa_open)

    # ---- 5-5 update
    def upd_order():
        tm = TaskManager(UNIT_DEFS, 2, 1.0)
        tm.reveal(0)                                # 작업 0 [161,193], 작업 1 [1]
        tm.update([1, 0], [1, -1], 1)               # 로봇 0이 작업 1의 errand 칸(1)에 서서 배정받음
        p, a = hist(tm)
        return expect(('events (배정한 스텝에 바로 진행)', [[1, 0, 1, 1]], tm.events),
                      ('new_freeagents', [0], tm.new_freeagents),
                      ('current', [-1, -1], tm.current),
                      ('new_tasks (끝난 자리를 같은 스텝에 채움)', [2], tm.new_tasks),
                      ('ongoing 키', [0, 2], sorted(tm.ongoing)),
                      ('actual_schedule', [[[1, 1]], [[1, -1]]], a))
    r.run('[update] set_assignment → check_finished → reveal 순서', upd_order)


# 단위 시나리오는 메서드별로 묶어 채점 항목 하나로 보고합니다.
# 묶음 안의 시나리오를 모두 돌리고, 통과 수와 첫 실패를 알려 줍니다.
GROUPS = [
    ('Task', '[Task] next_loc·finished (§1-1)'),
    ('생성자', '[생성자] 초기값 (§1-2)'),
    ('reveal', '[reveal] 공개 (§2)'),
    ('record_proposal', '[record_proposal] 제안 이력 (§3-1)'),
    ('find_schedule_error', '[find_schedule_error] 검증 (§3-2)'),
    ('apply_assignment', '[apply_assignment] 적용 (§3-3)'),
    ('record_actual', '[record_actual] 실제 이력 (§3-4)'),
    ('set_assignment', '[set_assignment] 네 메서드 조합 (§3)'),
    ('check_finished', '[check_finished] 진행 (§4)'),
    ('update', '[update] 한 스텝의 갱신 (§5)'),
]


class _Collector:
    """stage5_units의 r.run(이름, fn) 호출을 모아 묶음별로 나눈다."""
    def __init__(self):
        self.items = []

    def run(self, name, fn):
        group, scenario = name[1:].split('] ', 1)
        self.items.append((group, scenario, fn))


def _run_scenario(fn):
    try:
        res = fn()
        return res if isinstance(res, tuple) else (res, '')
    except NotImplementedError:
        return False, '미구현 (NotImplementedError)'
    except Exception as e:  # noqa: BLE001
        detail = '%s: %s' % (type(e).__name__, e)
        if VERBOSE:
            detail += '\n' + traceback.format_exc()
        return False, detail


def _run_group(scenarios):
    passed, first = 0, None
    for name, fn in scenarios:
        ok, detail = _run_scenario(fn)
        if ok:
            passed += 1
        elif first is None:
            first = (name, detail)
    if first is None:
        return True, ''
    return False, '%d/%d 시나리오 통과 — 첫 실패「%s」: %s' % (passed, len(scenarios), first[0], first[1])


# trace 대조: 매 스텝 세 메서드를 하나씩 부르고, 호출 직후의 상태를 기준값과 비교합니다.
PHASE_FIELDS = {
    'set_assignment': ['ret', 'errors_new', 'current', 'assigned', 'planner_new', 'actual_new'],
    'check_finished': ['events_new', 'new_freeagents', 'num_finished', 'current', 'progress'],
    'reveal': ['pool_ids', 'new_tasks'],
}
FIELD_DESC = {'ret': '반환값', 'errors_new': '이번에 추가된 schedule_errors', 'current': 'current',
              'assigned': 'agent_assigned가 있는 작업 [id, 로봇]',
              'planner_new': '이번에 추가된 planner_schedule [로봇, t, 작업]',
              'actual_new': '이번에 추가된 actual_schedule [로봇, t, 작업]',
              'events_new': '이번에 추가된 events', 'new_freeagents': 'new_freeagents',
              'num_finished': 'num_finished', 'progress': '진행 중인 작업 [id, idx_next_loc]',
              'pool_ids': 'ongoing 키', 'new_tasks': 'new_tasks'}


def _err_text(e):
    return '미구현 (NotImplementedError)' if isinstance(e, NotImplementedError) else '%s: %s' % (type(e).__name__, e)


def _input_text(st, n):
    prop = st['proposal']
    busy = ['%d→%d' % (a, x) for a, x in enumerate(prop) if x != -1]
    s = 'proposal(길이 %d%s): %s' % (len(prop), '' if len(prop) == n else ', 로봇 수 %d와 다름' % n,
                                      ', '.join(busy) if busy else '모두 -1')
    return s + '\n      locs: %s' % st['locs']


def _phase_state(tm, method, before, n):
    if method == 'set_assignment':
        ne, nerr, pl, ac = before
        return {'current': list(tm.current), 'errors_new': [list(e) for e in tm.schedule_errors[nerr:]],
                'planner_new': [[a] + list(e) for a in range(n) for e in tm.planner_schedule[a][pl[a]:]],
                'actual_new': [[a] + list(e) for a in range(n) for e in tm.actual_schedule[a][ac[a]:]],
                'assigned': [[i, tk.agent_assigned] for i, tk in sorted(tm.ongoing.items()) if tk.agent_assigned != -1]}
    if method == 'check_finished':
        ne = before[0]
        return {'events_new': [list(e) for e in tm.events[ne:]], 'new_freeagents': list(tm.new_freeagents),
                'num_finished': tm.num_finished, 'current': list(tm.current),
                'progress': [[i, tk.idx_next_loc] for i, tk in sorted(tm.ongoing.items()) if tk.idx_next_loc > 0]}
    return {'pool_ids': sorted(tm.ongoing), 'new_tasks': list(tm.new_tasks)}


def _trace_steps(tr, box):
    """스텝별로 대조하다가 처음 어긋난 곳에서 멈춘다. 마지막 TaskManager는 box['tm']에 남긴다."""
    from lorr.tasks import TaskManager
    n = tr['team_size']
    tm = TaskManager(tr['task_defs'], n, tr['num_tasks_reveal'])
    tm.reveal(0)
    box['tm'] = tm
    d = first_diff(tr['initial'], {'pool_ids': sorted(tm.ongoing), 'new_tasks': list(tm.new_tasks)}, '초기 공개')
    if d:
        return False, 't=0 reveal(0) 뒤 — %s' % d
    for st in tr['steps']:
        t = st['t']
        for method in ('set_assignment', 'check_finished', 'reveal'):
            before = (len(tm.events), len(tm.schedule_errors),
                      [len(s) for s in tm.planner_schedule], [len(s) for s in tm.actual_schedule])
            try:
                if method == 'set_assignment':
                    ret = tm.set_assignment(list(st['proposal']), t)
                elif method == 'check_finished':
                    tm.check_finished(list(st['locs']), t)
                else:
                    tm.reveal(t)
            except Exception as e:  # noqa: BLE001
                return False, 't=%d %s 호출 중 예외 — %s' % (t, method, _err_text(e))
            got = _phase_state(tm, method, before, n)
            if method == 'set_assignment':
                got['ret'] = ret
            exp = st[method]
            for f in PHASE_FIELDS[method]:
                d = first_diff(normalize(exp[f]), normalize(got[f]), FIELD_DESC[f])
                if d:
                    detail = 't=%d %s 뒤 — %s' % (t, method, d)
                    if VERBOSE:
                        detail += '\n      이번 스텝 입력 %s' % _input_text(st, n)
                        detail += '\n      [%s]\n        기대 %s\n        받음 %s' % (FIELD_DESC[f], exp[f], got[f])
                    return False, detail
    return True, ''


def stage5_trace(r, tr):
    tag, n, f = tr['name'], tr['team_size'], tr['final']
    box = {}
    r.run('[trace %s] 스텝별 대조 (%d스텝)' % (tag, len(tr['steps'])), lambda: _trace_steps(tr, box))

    def final():
        from lorr.tasks import TaskManager
        u = TaskManager(tr['task_defs'], n, tr['num_tasks_reveal'])
        u.reveal(0)
        for st in tr['steps']:
            u.update(list(st['locs']), list(st['proposal']), st['t'])
        return expect(('events', f['events'], u.events), ('schedule_errors', f['schedule_errors'], u.schedule_errors),
                      ('actual_schedule', f['actual_schedule'], u.actual_schedule),
                      ('planner_schedule', f['planner_schedule'], u.planner_schedule),
                      ('num_finished', f['num_finished'], u.num_finished),
                      ('all_tasks [id, 공개, 위치, 완료]', f['all_tasks'],
                       [[t.task_id, t.t_revealed, list(t.locations), t.t_completed] for t in u.all_tasks]))
    r.run('[trace %s] update()로 실행한 최종 결과' % tag, final)


def stage5():
    r = Report(5, '작업 관리자 (lorr.tasks.TaskManager)')
    import lorr.tasks  # noqa: F401  (import 실패는 준비 단계 오류로 보고)
    c = _Collector()
    stage5_units(c)
    for key, title in GROUPS:
        scenarios = [(name, fn) for g, name, fn in c.items if g == key]
        r.run('%s — %d 시나리오' % (title, len(scenarios)), lambda s=scenarios: _run_group(s))
    for tr in fx('stage5_tasks.json'):
        stage5_trace(r, tr)
    return r


# --------------------------------------------------------------------------- stage 6
OUTPUT_KEYS = ['actionModel', 'version', 'teamSize', 'numTaskFinished', 'makespan', 'numPlannerErrors',
               'numScheduleErrors', 'numEntryTimeouts', 'start', 'actualPaths', 'plannerPaths', 'plannerTimes',
               'errors', 'actualSchedule', 'plannerSchedule', 'scheduleErrors', 'events', 'tasks']


def compare_output(exp, got, sim_time):
    if list(got.keys()) != OUTPUT_KEYS:
        return False, '키 순서/구성 불일치: %r' % list(got.keys())
    if len(got['plannerTimes']) != sim_time:
        return False, 'plannerTimes 길이 %d 기대, %d 받음' % (sim_time, len(got['plannerTimes']))
    for k in OUTPUT_KEYS:
        if k == 'plannerTimes':
            continue
        d = first_diff(exp[k], normalize(got[k]), k)
        if d:
            return False, d
    return True, ''


def stage6():
    r = Report(6, '시뮬레이터·리플레이·출력 JSON (lorr.simulator, lorr CLI)')
    from lorr.problem import load_problem
    from lorr.simulator import run_replay, path_string, schedule_string
    r.run('path_string', lambda: same('F,R,W', path_string(['F', 'R', 'W'])))
    r.run('schedule_string', lambda: same('1:-1,12:5', schedule_string([(1, -1), (12, 5)])))
    for c in fx('stage6_replay.json'):
        tag = os.path.basename(c['problem'])

        def run(c=c):
            p = load_problem(dpath(c['problem']))
            pl = json.load(open(dpath(c['planlog'])))
            exp = json.load(open(dpath(c['oracle'])))
            t0 = time.perf_counter()
            got = run_replay(p, pl, c['sim_time'])
            ok, d = compare_output(exp, got, c['sim_time'])
            return ok, d or '%.2fs' % (time.perf_counter() - t0)
        r.run('%s: run_replay == 원본 출력' % tag, run)

    def cli():
        c = fx('stage6_replay.json')[0]
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, 'out.json')
            cmd = [sys.executable, '-m', 'lorr', '-i', dpath(c['problem']), '-o', out, '-s', str(c['sim_time']),
                   '--replay', dpath(c['planlog'])]
            res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=120)
            if res.returncode != 0:
                return False, 'exit %d: %s' % (res.returncode, res.stderr.strip()[-200:])
            got = json.load(open(out))
            return compare_output(json.load(open(dpath(c['oracle']))), got, c['sim_time'])
    r.run('CLI: python -m lorr ... --replay', cli)
    return r


# --------------------------------------------------------------------------- stage 7
def planlog_from_output(out):
    n = out['teamSize']
    pp = [p.split(',') for p in out['plannerPaths']]
    T = len(pp[0]) if pp else 0
    sched = [[tuple(map(int, e.split(':'))) for e in s.split(',')] if s else [] for s in out['plannerSchedule']]
    steps = []
    for t in range(T):
        prop = []
        for a in range(n):
            v = -1
            for tm, tid in sched[a]:
                if tm <= t + 1:
                    v = tid
            prop.append(v)
        steps.append({'actions': ','.join(pp[a][t] for a in range(n)), 'schedule': prop})
    return {'teamSize': n, 'steps': steps}


def stage7():
    r = Report(7, 'Entry: 기본 스케줄러 + 내 플래너 (lorr.entry, lorr.simulator.run_live)')
    from lorr.problem import load_problem
    from lorr.tasks import TaskManager
    from lorr.actions import State
    from lorr.simulator import SharedEnv, run_live, run_replay
    from lorr import entry
    d = fx('stage7_scheduler.json')
    for c in d['scheduler_cases']:
        tag = os.path.basename(c['problem'])

        def sch(c=c):
            p = load_problem(dpath(c['problem']))
            tm = TaskManager(p.task_defs, p.team_size, p.num_tasks_reveal)
            tm.reveal(0)
            env = SharedEnv(grid=p.grid, num_agents=p.team_size, curr_timestep=0,
                            curr_states=[State(l, 0, 0) for l in p.starts], task_pool=tm.ongoing,
                            curr_task_schedule=[-1] * p.team_size, new_freeagents=list(range(p.team_size)),
                            new_tasks=list(tm.new_tasks), goal_locations=[])
            s = entry.GreedyScheduler()
            s.initialize(env)
            p1 = list(s.plan(env))
            ok, dd = same(c['first_call'], p1)
            if not ok:
                return False, '1차 호출: ' + dd
            env.curr_task_schedule, env.new_freeagents, env.new_tasks = list(p1), [], []
            ok, dd = same(c['second_call_no_news'], list(s.plan(env)))
            return ok, ('2차 호출: ' + dd) if not ok else ''
        r.run('%s: GreedyScheduler 배정' % tag, sch)
    for c in d['live_runs']:
        tag = os.path.basename(c['problem'])
        box = {}

        def live(c=c):
            p = load_problem(dpath(c['problem']))
            t0 = time.perf_counter()
            out = run_live(p, c['sim_time'], entry.GreedyScheduler(), entry.MyPlanner())
            box['out'], box['p'], box['sec'] = out, p, time.perf_counter() - t0
            return True, '%.1fs' % box['sec']
        r.run('%s: run_live 실행' % tag, live)
        if 'out' not in box:
            continue
        out = box['out']
        r.run('%s: 계획 오류 0건' % tag, lambda: same(0, out['numPlannerErrors']))
        r.run('%s: 스케줄 오류 0건' % tag, lambda: same(0, out['numScheduleErrors']))
        r.run('%s: 출력 키 구성' % tag, lambda: same(OUTPUT_KEYS, list(out.keys())))
        r.run('%s: 리플레이 일관성 (run_replay로 재현)' % tag,
              lambda: compare_output(out, run_replay(box['p'], planlog_from_output(out), c['sim_time']), c['sim_time']))
        fin = out['numTaskFinished']
        r.check('%s: 완료 작업 ≥ %d (통과 기준)' % (tag, c['pass_min_finished']), fin >= c['pass_min_finished'],
                '%d개 완료' % fin)
        r.info('%s: [도전] 완료 작업 ≥ %d (원본 기본 플래너 %d개)' % (tag, c['stretch_finished'], c['default_planner_finished']),
                fin >= c['stretch_finished'], '%d개 완료' % fin)
    return r


# --------------------------------------------------------------------------- stage 8
def stage8():
    r = Report(8, 'PlanViz 타임라인 모델 (planviz.model.Timeline)')
    from planviz.model import Timeline
    for c in fx('stage8_timeline.json'):
        tag = os.path.basename(c['plan'])
        box = {}

        def load(c=c):
            box['tl'] = Timeline.from_files(dpath(c['map']), dpath(c['plan']))
            return True
        r.run('%s: from_files' % tag, load)
        if 'tl' not in box:
            continue
        tl = box['tl']
        ts = c['timesteps']
        r.run('%s: T' % tag, lambda: same(c['T'], tl.T))
        r.run('%s: state_at' % tag, lambda: same(c['state_at'], {str(t): [list(x) for x in tl.state_at(t)] for t in ts}))
        r.run('%s: errand_status' % tag, lambda: same(c['errand_status'], {
            k: {str(t): tl.errand_status(int(k.split('/')[0]), int(k.split('/')[1]), t) for t in ts} for k in c['errand_status']}))
        r.run('%s: recent_events(t, 5)' % tag, lambda: same(c['recent_events'], {str(t): list(tl.recent_events(t, 5)) for t in ts}))
        r.run('%s: counters' % tag, lambda: same(c['counters'], {str(t): dict(tl.counters(t)) for t in ts}))
        r.run('%s: productivity' % tag, lambda: _prod_same(c['productivity'], tl.productivity()))
        r.run('%s: error_list' % tag, lambda: same(c['error_list'], list(tl.error_list())))
    return r


def _prod_same(exp, got):
    for k in ('instant', 'cumulative'):
        d = first_diff(exp[k], list(got[k]), k)
        if d:
            return False, d
    thr = list(got['throughput'])
    if len(thr) != len(exp['throughput']):
        return False, 'throughput 길이 불일치'
    for i, (a, b) in enumerate(zip(exp['throughput'], thr)):
        if abs(a - b) > 1e-4:
            return False, 'throughput[%d]: %r 기대, %r 받음' % (i, a, b)
    return True, ''


# --------------------------------------------------------------------------- stage 9
def stage9():
    r = Report(9, 'PlanViz 렌더러·CLI (planviz.render, planviz CLI)')
    from planviz.model import Timeline
    from planviz.render import ascii_frame, svg_frame
    d = fx('stage9_render.json')
    cache = {}

    def tl_of(c):
        key = (c['map'], c['plan'])
        if key not in cache:
            cache[key] = Timeline.from_files(dpath(c['map']), dpath(c['plan']))
        return cache[key]
    for c in d['ascii']:
        tag = '%s t=%d' % (os.path.basename(c['plan']), c['t'])

        def asc(c=c):
            got = ascii_frame(tl_of(c), c['t'], tuple(c['window']) if c['window'] else None)
            if got == c['ascii']:
                return True, ''
            el, gl = c['ascii'].splitlines(), got.splitlines()
            for i, (a, b) in enumerate(zip(el, gl)):
                if a != b:
                    return False, '%d번째 줄: %r 기대, %r 받음' % (i, a, b)
            return False, '줄 수 %d 기대, %d 받음 (또는 끝 줄바꿈 차이)' % (len(el), len(gl))
        r.run('ascii_frame %s' % tag, asc)
    for c in d['svg']:
        tag = '%s t=%d' % (os.path.basename(c['plan']), c['t'])

        def svg(c=c):
            root = ET.fromstring(svg_frame(tl_of(c), c['t'], c['cell']))
            if not root.tag.endswith('svg'):
                return False, '루트 요소가 svg가 아님'
            ok, dd = same([c['width'], c['height']], [int(float(root.get('width'))), int(float(root.get('height')))])
            if not ok:
                return False, 'width/height ' + dd
            cnt = {}
            for el in root.iter():
                k = el.get('class')
                if k:
                    cnt[k] = cnt.get(k, 0) + 1
            for k, v in c['class_counts'].items():
                if cnt.get(k, 0) != v:
                    return False, 'class="%s" 요소 %d개 기대, %d개 받음' % (k, v, cnt.get(k, 0))
            agents = sorted([int(el.get('data-id')), float(el.get('cx')), float(el.get('cy'))]
                            for el in root.iter() if el.get('class') == 'agent')
            return same(sorted(c['agents']), agents)
        r.run('svg_frame %s' % tag, svg)

    def cli():
        c = d['ascii'][1]
        cmd = [sys.executable, '-m', 'planviz', '--map', dpath(c['map']), '--plan', dpath(c['plan']),
               '--t', str(c['t']), '--ascii']
        if c['window']:
            cmd += ['--window', ','.join(map(str, c['window']))]
        res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=60)
        if res.returncode != 0:
            return False, 'exit %d: %s' % (res.returncode, res.stderr.strip()[-200:])
        return (res.stdout == c['ascii'], '' if res.stdout == c['ascii'] else 'stdout이 ascii_frame 결과와 다름')
    r.run('CLI: python -m planviz --ascii', cli)

    def cli_svg():
        c = d['svg'][0]
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, 'f.svg')
            cmd = [sys.executable, '-m', 'planviz', '--map', dpath(c['map']), '--plan', dpath(c['plan']),
                   '--t', str(c['t']), '--svg', out]
            res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=60)
            if res.returncode != 0:
                return False, 'exit %d: %s' % (res.returncode, res.stderr.strip()[-200:])
            ET.parse(out)
            return True, ''
    r.run('CLI: python -m planviz --svg', cli_svg)
    return r


TITLES = {1: '지도와 좌표', 2: '문제 파일 읽기', 3: '행동 모델', 4: '행동 검증기', 5: '작업 관리자',
          6: '시뮬레이터·리플레이·출력 JSON', 7: 'Entry: 스케줄러 + 플래너', 8: 'PlanViz 타임라인 모델',
          9: 'PlanViz 렌더러·CLI'}
STAGES = {1: stage1, 2: stage2, 3: stage3, 4: stage4, 5: stage5, 6: stage6, 7: stage7, 8: stage8, 9: stage9}


def main():
    wanted = [int(a) for a in sys.argv[1:] if a.isdigit()] or sorted(STAGES)
    total_p = total_n = 0
    for s in wanted:
        try:
            rep = STAGES[s]()
        except NotImplementedError:
            rep = Report(s, TITLES[s])
            rep.check('준비 단계', False, '미구현 함수 호출 — 앞 단계(지도 읽기 등)를 먼저 구현하세요')
        except Exception as e:  # import 실패 등
            rep = Report(s, TITLES[s])
            rep.check('준비 단계', False, '%s: %s' % (type(e).__name__, e))
        p, n = rep.summary()
        total_p += p
        total_n += n
    print('\n합계: %d/%d 통과' % (total_p, total_n))
    sys.exit(0 if total_p == total_n else 1)


if __name__ == '__main__':
    main()
