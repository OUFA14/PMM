from dataclasses import dataclass

@dataclass(frozen=True)
class AlertPolicyConfig:
    raw_threshold:float=.175;open_threshold:float=.25;maintain_threshold:float=.14;persistence_window:int=3;minimum_positive_count:int=2;emergency_threshold:float=.80;clear_readings:int=2

def confirmed_states(probabilities,config:AlertPolicyConfig):
    states=[];active=False;below=0
    for i,p in enumerate(probabilities):
        recent=probabilities[max(0,i-config.persistence_window+1):i+1]
        if p>=config.emergency_threshold or sum(x>=config.open_threshold for x in recent)>=config.minimum_positive_count:active=True;below=0
        elif active:
            below=below+1 if p<config.maintain_threshold else 0
            if below>=config.clear_readings:active=False
        states.append(active)
    return states
