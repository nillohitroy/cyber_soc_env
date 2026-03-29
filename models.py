from pydantic import BaseModel, Field
from typing import List, Dict, Any

# 1. Action Model
class CyberSocAction(BaseModel):
    """The allowed moves in our RL mini-game."""
    action_type: str = Field(..., description="Action type: BLOCK_IP, KILL_PID, CLOSE_PORT")
    target: str = Field(..., description="Target IP, PID, or port")

# 2. Observation Model
class CyberSocObservation(BaseModel):
    """The board state the agent sees."""
    syslogs: List[str] = Field(default_factory=list)
    running_processes: List[Dict[str, str]] = Field(default_factory=list)
    open_ports: List[int] = Field(default_factory=list)
    blocked_ips: List[str] = Field(default_factory=list)
    
    # Meta's template expects done and reward directly in the observation return
    done: bool = False
    reward: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)

# 3. Reward Model
class Reward(BaseModel):
    value: float = Field(..., description="The reward value for the action")

# 4. State Model
class State(BaseModel):
    task_id: str
    step_count: int
    current_score: float
    is_done: bool
    observation: CyberSocObservation
    target_ip: str = ""
    target_pid: str = ""
    target_port: int = 0

# 5. Step Response Model
class StepResponse(BaseModel):
    observation: CyberSocObservation
    reward: Reward
    done: bool
    info: Dict[str, Any]