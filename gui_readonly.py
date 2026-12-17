"""Read-only projection of coordinator report; never opens or mutates a database."""
from dataclasses import dataclass
from gui_snapshot import DisplayRow

@dataclass(frozen=True)
class CoordinatorView:
    tasks: tuple
    stations: tuple

def project_report(report):
    if type(report) is not dict or set(report)!={"tasks","stations"}:
        raise ValueError("Invalid report")
    counts=report["tasks"]
    states=("pending","running","done","uncertain")
    if type(counts) is not dict or set(counts)!=set(states) or any(type(v) is not int or v<0 for v in counts.values()):
        raise ValueError("Invalid counts")
    stations=report["stations"]
    if type(stations) is not list or len(stations)>1000:
        raise ValueError("Invalid stations")
    rows=[]
    seen=set()
    for s in stations:
        if type(s) is not dict or set(s)!={"id","slots","seen","reserved"}:
            raise ValueError("Invalid station")
        name=s["id"]
        if not isinstance(name,str) or not name or len(name)>100 or name in seen:
            raise ValueError("Invalid station ID")
        if type(s["slots"]) is not int or type(s["reserved"]) is not int or not 0<=s["reserved"]<=s["slots"] or s["slots"]<1:
            raise ValueError("Invalid capacity")
        if s["seen"] is not None and (type(s["seen"]) is not int or s["seen"]<0):
            raise ValueError("Invalid heartbeat")
        seen.add(name)
        rows.append(DisplayRow(name,"未判定",f"保留容量 {s['reserved']}/{s['slots']}"))
    return CoordinatorView(tuple(DisplayRow(k,str(counts[k]),"中央任務統計") for k in states),tuple(rows))
