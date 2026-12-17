"""Immutable, explicitly simulated display data."""
from dataclasses import dataclass
from gui_model import SECTIONS

@dataclass(frozen=True)
class DisplayRow:
    name: str
    state: str
    detail: str
    def __post_init__(self):
        if any(not isinstance(x,str) or not x or len(x)>160 for x in (self.name,self.state,self.detail)):
            raise ValueError("Invalid display row")

@dataclass(frozen=True)
class DemoSnapshot:
    tasks: tuple=(DisplayRow("DEMO-001","等待中","示範開發任務"),)
    stations: tuple=(DisplayRow("DEMO-PC","離線","示範工作站"),)
    def __post_init__(self):
        for rows in (self.tasks,self.stations):
            if type(rows) is not tuple or len(rows)>1000 or any(type(r) is not DisplayRow for r in rows):
                raise ValueError("Invalid snapshot")
    def rows(self,section):
        if section not in SECTIONS:
            raise ValueError("Unknown section")
        if section=="overview":
            return (DisplayRow("示範任務數",str(len(self.tasks)),"非即時資料"),DisplayRow("示範工作站數",str(len(self.stations)),"非即時資料"))
        if section=="tasks":
            return self.tasks
        if section=="stations":
            return self.stations
        return ()
