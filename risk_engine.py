from dataclasses import dataclass
from math import exp

@dataclass(frozen=True)
class RiskResult: score: float; level: str; urgency: float

class RiskPriorityEngine:
    weights={"failure":.40,"severity":.25,"urgency":.20,"safety":.15}
    safety_faults={"Elevator_Brake_Door_Mechanism_Fault","Electrical_Overload","Electrical_Connection_Overheating"}
    def calculate(self, probability:float,severity:float,rul_hours:float,safety:float,fault_type:str)->RiskResult:
        urgency=100*exp(-max(rul_hours,0)/24)
        score=min(100,max(0,self.weights["failure"]*probability*100+self.weights["severity"]*severity+self.weights["urgency"]*urgency+self.weights["safety"]*safety))
        level="P1 - Critical" if score>=80 else "P2 - High" if score>=60 else "P3 - Medium" if score>=40 else "P4 - Low"
        if severity>=85 and rul_hours<=24 and level in {"P3 - Medium","P4 - Low"}: level="P2 - High"
        if fault_type in self.safety_faults and (probability>=.60 or rul_hours<=24): level="P1 - Critical"
        return RiskResult(round(score,2),level,round(urgency,2))
