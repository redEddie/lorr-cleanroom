"""M2 문제 파일 읽기 — spec/02_problem.md"""
from dataclasses import dataclass

from .grid import Grid


def read_agents(path, num_agents):
    """agents 파일에서 앞의 num_agents개 시작 위치(선형)를 읽는다.
    파일에 적힌 로봇 수가 num_agents보다 적으면 ValueError."""
    raise NotImplementedError


def read_tasks(path):
    """tasks 파일을 읽어 작업 정의 목록(list[list[int]])을 돌려준다."""
    raise NotImplementedError


@dataclass
class Problem:
    grid: Grid
    num_agents: int
    starts: list            # list[int], 로봇별 시작 선형 위치
    task_defs: list         # list[list[int]], 작업별 errand 선형 위치 목록
    num_tasks_reveal: float

    @property
    def pool_size(self):
        """작업 풀 목표 크기. spec/02 참고."""
        raise NotImplementedError


def load_problem(path):
    """문제 JSON을 읽어 Problem을 만든다. 파일 경로는 JSON 파일 위치 기준 상대 경로."""
    raise NotImplementedError
