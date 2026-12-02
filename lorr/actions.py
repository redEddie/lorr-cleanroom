"""M3 행동 모델과 검증기 — spec/03_actions.md, spec/04_validate.md"""
from dataclasses import dataclass

ORIENTATIONS = "ESWN"   # 0=E(동), 1=S(남), 2=W(서), 3=N(북)
ACTIONS = ("F", "R", "C", "W")


@dataclass(frozen=True)
class State:
    loc: int    # 선형 위치
    ori: int    # 0..3
    t: int      # 타임스텝


def step(grid, state, action):
    """state에 action 하나를 적용한 다음 State (검증하지 않음). spec/03 참고."""
    raise NotImplementedError


def parse_actions(text):
    """'F,R,W' → ['F', 'R', 'W'], '' → []."""
    raise NotImplementedError


def validate(grid, prev_states, actions):
    """한 타임스텝의 공동 행동을 검증한다.
    유효하면 None, 아니면 첫 번째 오류 [agent1, agent2, timestep, description]. spec/04 참고."""
    raise NotImplementedError
