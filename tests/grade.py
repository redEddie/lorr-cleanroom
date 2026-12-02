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
def stage5():
    r = Report(5, '작업 관리자 (lorr.tasks.TaskManager)')
    from lorr.tasks import TaskManager
    from lorr.problem import load_problem
    for tr in fx('stage5_tasks.json'):
        tag = os.path.basename(tr['problem'])
        box = {}

        def build(tr=tr):
            p = load_problem(dpath(tr['problem']))
            tm = TaskManager(p.task_defs, p.team_size, p.num_tasks_reveal)
            tm.reveal(0)
            box['init'] = {'pool_ids': sorted(tm.ongoing), 'new_tasks': list(tm.new_tasks)}
            snaps = {}
            for st in tr['steps']:
                tm.update(list(st['locs']), list(st['proposal']), st['t'])
                if str(st['t']) in tr['snapshots']:
                    snaps[str(st['t'])] = {'num_finished': tm.num_finished, 'current': list(tm.current),
                                           'pool_ids': sorted(tm.ongoing), 'new_tasks': list(tm.new_tasks),
                                           'new_freeagents': list(tm.new_freeagents)}
            box['tm'], box['snaps'] = tm, snaps
            return True
        r.run('%s: 전체 trace 실행' % tag, build)
        if 'tm' not in box:
            continue
        tm, f = box['tm'], tr['final']
        r.run('%s: 초기 공개 (t=0)' % tag, lambda: same(tr['initial'], box['init']))
        r.run('%s: 중간 스냅샷' % tag, lambda: same(tr['snapshots'], box['snaps']))
        r.run('%s: events' % tag, lambda: same(f['events'], [list(e) for e in tm.events]))
        r.run('%s: schedule_errors' % tag, lambda: same(f['schedule_errors'], [list(e) for e in tm.schedule_errors]))
        r.run('%s: actual_schedule' % tag, lambda: same(f['actual_schedule'], [[list(e) for e in s] for s in tm.actual_schedule]))
        r.run('%s: planner_schedule' % tag, lambda: same(f['planner_schedule'], [[list(e) for e in s] for s in tm.planner_schedule]))
        r.run('%s: num_finished' % tag, lambda: same(f['num_finished'], tm.num_finished))
        r.run('%s: all_tasks (id, 공개, 위치, 완료)' % tag,
              lambda: same(f['all_tasks'], [[t.task_id, t.t_revealed, list(t.locations), t.t_completed] for t in tm.all_tasks]))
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
