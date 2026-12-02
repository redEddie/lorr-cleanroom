"""M6 Entry: 스케줄러와 플래너 — spec/07_entry.md"""


class Scheduler:
    def initialize(self, env):
        pass

    def plan(self, env):
        """로봇별 제안 작업 id 목록(list[int])을 돌려준다."""
        raise NotImplementedError


class Planner:
    def initialize(self, env):
        pass

    def plan(self, env):
        """로봇별 행동 목록(list[str], 'F'/'R'/'C'/'W')을 돌려준다."""
        raise NotImplementedError


class GreedyScheduler(Scheduler):
    """원본 기본 스케줄러의 동작 (spec/07 §2)."""


class MyPlanner(Planner):
    """직접 설계하는 플래너 (spec/07 §3)."""
