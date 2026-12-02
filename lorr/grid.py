"""M1 지도와 좌표 — spec/01_grid.md"""


class Grid:
    """4방향 격자 지도.

    속성
        rows (int), cols (int)
        cells (list[int]): 길이 rows*cols, 0=통행 가능, 1=장애물. 인덱스 = 선형 위치.
        name (str): 지도 파일 이름 (경로 제외)
    """

    def __init__(self, rows, cols, cells, name=""):
        self.rows, self.cols, self.cells, self.name = rows, cols, cells, name

    @classmethod
    def from_file(cls, path):
        """.map 파일을 읽어 Grid를 만든다."""
        raise NotImplementedError

    def to_rc(self, loc):
        """선형 위치 → (row, col)."""
        raise NotImplementedError

    def to_loc(self, row, col):
        """(row, col) → 선형 위치."""
        raise NotImplementedError

    def in_bounds(self, loc):
        """0 <= loc < rows*cols 인가."""
        raise NotImplementedError

    def is_free(self, loc):
        """지도 안이고 장애물이 아니면 True. 지도 밖이면 False (예외 금지)."""
        raise NotImplementedError

    def num_free(self):
        """통행 가능한 칸 수."""
        raise NotImplementedError

    def neighbors(self, loc):
        """loc에서 한 칸 이동으로 갈 수 있는 통행 가능 칸들의 선형 위치 목록 (순서 무관)."""
        raise NotImplementedError
