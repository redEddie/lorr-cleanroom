"""M5 시뮬레이터·출력 — spec/06_simulator.md"""
from dataclasses import dataclass, field


@dataclass
class SharedEnv:
    """스케줄러·플래너가 읽는 공유 환경 (spec/07_entry.md)."""
    grid: object
    num_agents: int
    curr_timestep: int = 0
    curr_states: list = field(default_factory=list)        # list[State]
    task_pool: dict = field(default_factory=dict)          # dict[int, Task]
    curr_task_schedule: list = field(default_factory=list)  # list[int]
    new_freeagents: list = field(default_factory=list)
    new_tasks: list = field(default_factory=list)
    goal_locations: list = field(default_factory=list)     # list[int | None]


def path_string(actions):
    raise NotImplementedError


def schedule_string(entries):
    raise NotImplementedError


def run_replay(problem, planlog, sim_time):
    """plan log를 재생해 출력 dict를 돌려준다."""
    raise NotImplementedError


def run_live(problem, sim_time, scheduler, planner):
    """스케줄러·플래너를 매 스텝 호출하며 시뮬레이션하고 출력 dict를 돌려준다."""
    raise NotImplementedError
