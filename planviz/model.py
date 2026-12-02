"""M8 타임라인 모델 — spec/08_timeline.md"""


class Timeline:
    """속성: rows, cols, obstacle (list[list[bool]]), n, T, tasks (dict[int, (release, [(r, c), ...])])"""

    @classmethod
    def from_files(cls, map_path, plan_path):
        raise NotImplementedError

    def state_at(self, t):
        """로봇별 (row, col, 'E'|'S'|'W'|'N')."""
        raise NotImplementedError

    def errand_status(self, task_id, seq, t):
        """'hidden' | 'unassigned' | 'assigned' | 'finished'."""
        raise NotImplementedError

    def recent_events(self, t, k=10):
        raise NotImplementedError

    def counters(self, t):
        raise NotImplementedError

    def productivity(self):
        raise NotImplementedError

    def error_list(self):
        raise NotImplementedError
