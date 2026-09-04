from datetime import datetime
import pandas as pd
from fastapi import HTTPException
from sqlalchemy import select, desc
from sqlalchemy.exc import IntegrityError
from app.models import Machine,SensorReading,Prediction,Alert,MaintenanceTicket,TicketPriorityHistory
from app.ml.inference_pipeline import PredictiveMaintenancePipeline

VALID_ASSETS={"Elevator","HVAC","Water","Electrical"}
class PlatformService:
    def __init__(self,db,pipeline:PredictiveMaintenancePipeline): self.db=db; self.pipeline=pipeline
    def machine(self,machine_id):
        m=self.db.scalar(select(Machine).where(Machine.machine_id==machine_id))
        if not m: raise HTTPException(404,"Machine does not exist")
        return m
    def create_machine(self,data):
        if data.asset_type not in VALID_ASSETS: raise HTTPException(422,"Invalid asset type")
        m=Machine(**data.model_dump()); self.db.add(m)
        try: self.db.commit(); self.db.refresh(m); return m
        except IntegrityError: self.db.rollback(); raise HTTPException(409,"Machine already exists")
    def add_sensor(self,data,auto_predict=False):
        self.machine(data.machine_id); r=SensorReading(**data.model_dump()); self.db.add(r)
        try: self.db.commit(); self.db.refresh(r)
        except IntegrityError: self.db.rollback(); raise HTTPException(409,"Sensor reading already exists for machine/timestamp")
        if auto_predict:
            try: self.predict(data.machine_id)
            except HTTPException as exc:
                if exc.status_code!=422: raise
        return r
    def history(self,machine_id,limit=500,from_dt=None,to_dt=None):
        self.machine(machine_id); q=select(SensorReading).where(SensorReading.machine_id==machine_id)
        if from_dt:q=q.where(SensorReading.timestamp>=from_dt)
        if to_dt:q=q.where(SensorReading.timestamp<=to_dt)
        return list(self.db.scalars(q.order_by(desc(SensorReading.timestamp)).limit(limit)))[::-1]
    def predict(self,machine_id):
        m=self.machine(machine_id); rows=self.history(machine_id,limit=168)
        if len(rows)<24: raise HTTPException(422,"Not enough 24-hour history")
        frame=pd.DataFrame([{c.name:getattr(r,c.name) for c in r.__table__.columns if c.name!="id"} for r in rows])
        try: result=self.pipeline.predict(machine_id,m.asset_type,frame)
        except (ValueError,RuntimeError) as exc: raise HTTPException(422,str(exc))
        existing=self.db.scalar(select(Prediction).where(Prediction.machine_id==machine_id,Prediction.timestamp==result["timestamp"]))
        if existing:return existing
        p=Prediction(**{k:v for k,v in result.items() if k!="asset_type"}); self.db.add(p); m.status="Warning" if p.predicted_failure else "Normal"; self.db.commit(); self.db.refresh(p)
        if p.priority_level.startswith(("P1","P2")) and self.confirmed_operational_risk(p):
            self.ensure_alert(p);self.ensure_ticket(p,m.asset_type)
        return p
    def confirmed_operational_risk(self,p):
        cfg=self.pipeline.artifacts.models.get('operational_config',{})
        if not cfg:return True
        probability=float(p.failure_probability_24h)
        if probability>=float(cfg['emergency_threshold']):return True
        active=self.db.scalar(select(MaintenanceTicket).where(MaintenanceTicket.machine_id==p.machine_id,MaintenanceTicket.status.in_({'OPEN','ACKNOWLEDGED','ASSIGNED','IN_PROGRESS','INSPECTION_REQUIRED'})))
        recent=list(self.db.scalars(select(Prediction).where(Prediction.machine_id==p.machine_id).order_by(desc(Prediction.timestamp)).limit(int(cfg['persistence_window']))))[::-1]
        if active:
            clear_n=int(cfg.get('clear_readings',2));return not (len(recent)>=clear_n and all(x.failure_probability_24h<float(cfg['maintain_threshold']) for x in recent[-clear_n:]))
        return sum(x.failure_probability_24h>=float(cfg['open_threshold']) for x in recent)>=int(cfg['minimum_positive_count'])
    def ensure_alert(self,p):
        duplicate=self.db.scalar(select(Alert).where(Alert.machine_id==p.machine_id,Alert.fault_type==p.predicted_fault_type,Alert.resolved.is_(False)))
        if duplicate:return duplicate
        a=Alert(machine_id=p.machine_id,prediction_id=p.id,timestamp=p.timestamp,priority_level=p.priority_level,fault_type=p.predicted_fault_type,title=f"{p.priority_level}: {p.predicted_fault_type.replace('_',' ')}",message=p.priority_reason)
        self.db.add(a); self.db.commit(); return a
    def ensure_ticket(self,p,asset_type):
        active={'OPEN','ACKNOWLEDGED','ASSIGNED','IN_PROGRESS','INSPECTION_REQUIRED'}
        ticket=self.db.scalar(select(MaintenanceTicket).where(MaintenanceTicket.machine_id==p.machine_id,MaintenanceTicket.predicted_fault_type==p.predicted_fault_type,MaintenanceTicket.status.in_(active)))
        if ticket:
            old_level,old_score=ticket.priority_level,ticket.priority_score
            ticket.prediction_id=p.id;ticket.failure_probability_24h=p.failure_probability_24h;ticket.predicted_time_to_failure_hours=p.predicted_time_to_failure_hours;ticket.priority_score=p.priority_score;ticket.priority_level=p.priority_level;ticket.priority_reason=p.priority_reason;ticket.updated_at=datetime.utcnow()
            rank={'P1 - Critical':1,'P2 - High':2,'P3 - Medium':3,'P4 - Low':4}
            if rank[p.priority_level]<rank[old_level] or p.priority_score>old_score+1:
                self.db.add(TicketPriorityHistory(ticket_id=ticket.id,previous_priority=old_level,new_priority=p.priority_level,previous_score=old_score,new_score=p.priority_score,reason=p.priority_reason))
            self.db.commit();return ticket
        number=f"PM-{datetime.utcnow().year}-{self.db.query(MaintenanceTicket).count()+1:05d}"
        ticket=MaintenanceTicket(ticket_number=number,machine_id=p.machine_id,asset_type=asset_type,prediction_id=p.id,predicted_fault_type=p.predicted_fault_type,fault_confidence_percent=p.fault_confidence_percent,failure_probability_24h=p.failure_probability_24h,predicted_time_to_failure_hours=p.predicted_time_to_failure_hours,severity=p.fault_severity,safety_criticality_score=p.safety_criticality_score,priority_score=p.priority_score,priority_level=p.priority_level,recommended_inspection=p.recommended_inspection,priority_reason=p.priority_reason)
        self.db.add(ticket);self.db.commit();self.db.refresh(ticket);return ticket
