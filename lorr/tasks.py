"""M4 작업 관리자 — spec/05_tasks.md"""


class Task:
    def __init__(self, task_id, locations, t_revealed):
        self.task_id = task_id
        self.locations = list(locations)   # errand 선형 위치들 (순서대로 방문)
        self.t_revealed = t_revealed
        self.idx_next_loc = 0              # 다음에 방문할 errand 인덱스 (= 완료한 errand 수)
        self.agent_assigned = -1
        self.t_completed = -1

    def next_loc(self):
        raise NotImplementedError

    def finished(self):
        raise NotImplementedError


class TaskManager:
    """속성 (채점기가 직접 읽음)
        pool_size (int)
        ongoing (dict[int, Task])           공개됐고 아직 끝나지 않은 작업
        all_tasks (list[Task])              공개된 순서대로 모든 작업
        current (list[int])                 로봇별 현재 배정 작업 id (-1 = 없음)
        events (list[list[int]])            [timestep, agent, task_id, seq]
        schedule_errors (list[list])        [task_id, agent1, agent2, timestep, description]
        actual_schedule (list[list[tuple]]) 로봇별 (timestep, task_id) 기록
        planner_schedule (list[list[tuple]])
        num_finished (int)
        new_tasks (list[int])               가장 최근 reveal에서 공개된 작업 id
        new_freeagents (list[int])          가장 최근 check_finished에서 작업을 끝낸 로봇
    """

    def __init__(self, task_defs, num_agents, num_tasks_reveal):
        raise NotImplementedError

    def reveal(self, t):
        raise NotImplementedError

    def set_assignment(self, proposal, t):
        """제안된 배정을 기록·검증·적용한다. 적용되면 True."""
        raise NotImplementedError

    def check_finished(self, locs, t):
        raise NotImplementedError

    def update(self, locs, proposal, t):
        """set_assignment → check_finished → reveal 순서로 호출."""
        raise NotImplementedError
