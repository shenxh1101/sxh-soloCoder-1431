from dataclasses import dataclass, field
from typing import List, Optional
from enum import Enum


class TaskType(Enum):
    MIX = "和面"
    SHAPE = "整形"
    PROOF = "发酵"
    BAKE = "烘烤"
    COOL = "冷却"


@dataclass
class BreadType:
    name: str
    proof_time: int
    bake_time: int
    oven_temp: int
    mix_time: int = 10
    shape_time: int = 5

    def __repr__(self):
        return f"{self.name}(发酵{self.proof_time}min, 烘烤{self.bake_time}min, {self.oven_temp}°C)"


@dataclass
class Dough:
    id: int
    bread_type: BreadType
    mix_start: Optional[int] = None
    mix_end: Optional[int] = None
    shape_start: Optional[int] = None
    shape_end: Optional[int] = None
    proof_start: Optional[int] = None
    proof_end: Optional[int] = None
    bake_start: Optional[int] = None
    bake_end: Optional[int] = None
    oven_id: Optional[int] = None
    is_overproof: bool = False
    overproof_minutes: int = 0

    @property
    def total_time(self):
        if self.bake_end is not None:
            return self.bake_end
        return None


@dataclass
class Oven:
    id: int
    capacity: int = 4
    available_at: int = 0
    current_load: int = 0


@dataclass
class Proofer:
    capacity: int = 8
    current_load: int = 0
    available_slots: List = field(default_factory=list)


@dataclass
class ProductionPlan:
    bread_quantities: dict
    ovens: List[Oven]
    proofer: Proofer
    doughs: List[Dough] = field(default_factory=list)


@dataclass
class Task:
    time: int
    task_type: TaskType
    description: str
    dough_id: Optional[int] = None
    bread_name: Optional[str] = None
    oven_id: Optional[int] = None

    def __lt__(self, other):
        return self.time < other.time


def get_default_bread_types() -> List[BreadType]:
    return [
        BreadType("吐司", 90, 25, 180),
        BreadType("法棍", 60, 20, 220),
        BreadType("可颂", 120, 18, 200),
        BreadType("贝果", 45, 15, 200),
        BreadType("全麦包", 75, 22, 190),
        BreadType("甜面包", 30, 15, 180),
    ]
