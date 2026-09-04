from datetime import datetime
from fastapi import APIRouter,Depends,Query,Request,HTTPException
from sqlalchemy import select,desc,func
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models import Machine,SensorReading,Prediction,Alert,MaintenanceTicket
from app.schemas import MachineCreate,MachineOut,SensorIn,SensorOut,PredictionOut,AlertOut,TicketOut,TicketAssign,TicketResolve
from app.services.platform_service import PlatformService
from app.core.config import get_settings

router=APIRouter(prefix="/api")
def svc(request:Request,db:Session=Depends(get_db)): return PlatformService(db,request.app.state.pipeline)

@router.get('/health')
def health(request:Request):
    b=request.app.state.artifacts; metadata=b.models.get('metadata',{})
    fm=metadata.get('failure_final_test',{});xm=metadata.get('fault_final_test',{});rm=metadata.get('rul_final_test',{})
    return {'status':'ok' if b.real_ready else 'error','backend':'healthy','database':'healthy','mode':'real' if b.real_ready else 'demo','demo_mode':not b.real_ready,'real_models_ready':b.real_ready,
        'failure_model_loaded':'failure_model' in b.models,'fault_model_loaded':'fault_model' in b.models,
        'rul_model_loaded':'rul_model' in b.models,'missing_artifacts':b.missing,'artifact_validation_errors':b.validation_errors,
        'model_versions':{'bundle':metadata.get('version'),'failure':metadata.get('failure_model'),'fault':metadata.get('fault_model'),'rul':metadata.get('rul_model')},
        'failure_model':{'loaded':'failure_model' in b.models,'version':metadata.get('version'),'test_f1':fm.get('f1'),'failure_recall':fm.get('recall'),'threshold':metadata.get('failure_threshold')},
        'fault_model':{'loaded':'fault_model' in b.models,'version':metadata.get('version'),'macro_f1':xm.get('macro_f1'),'critical_recall':xm.get('critical_recall'),'confidence_threshold':metadata.get('fault_confidence_threshold')},
        'rul_model':{'loaded':'rul_model' in b.models,'version':metadata.get('version'),'mae_hours':rm.get('mae'),'mae_le_24h':rm.get('mae_le_24h')},
        'ai_disclaimer':'AI Maintenance Risk Estimate; technician review required.'}

def require_ticket(db:Session,ticket_id:int):
    ticket=db.get(MaintenanceTicket,ticket_id)
    if ticket is None: raise HTTPException(status_code=404,detail='Maintenance ticket not found')
    return ticket
@router.get('/machines',response_model=list[MachineOut])
def machines(db:Session=Depends(get_db)): return list(db.scalars(select(Machine).order_by(Machine.machine_id)))
@router.post('/machines',response_model=MachineOut,status_code=201)
def create_machine(data:MachineCreate,s:PlatformService=Depends(svc)): return s.create_machine(data)
@router.get('/machines/{machine_id}',response_model=MachineOut)
def machine(machine_id:str,s:PlatformService=Depends(svc)): return s.machine(machine_id)
@router.post('/sensors',response_model=SensorOut,status_code=201)
def sensor(data:SensorIn,s:PlatformService=Depends(svc)): return s.add_sensor(data,get_settings().auto_predict)
@router.post('/sensors/batch',response_model=list[SensorOut],status_code=201)
def sensors_batch(data:list[SensorIn],s:PlatformService=Depends(svc)): return [s.add_sensor(x,False) for x in data]
@router.get('/machines/{machine_id}/sensors',response_model=list[SensorOut])
def history(machine_id:str,limit:int=Query(500,le=5000),from_:datetime|None=Query(None,alias='from'),to:datetime|None=None,s:PlatformService=Depends(svc)): return s.history(machine_id,limit,from_,to)
@router.post('/predict/{machine_id}',response_model=PredictionOut)
def predict(machine_id:str,s:PlatformService=Depends(svc)): return s.predict(machine_id)
@router.get('/predictions',response_model=list[PredictionOut])
def predictions(db:Session=Depends(get_db)): return list(db.scalars(select(Prediction).order_by(desc(Prediction.timestamp)).limit(500)))
@router.get('/predictions/{machine_id}',response_model=list[PredictionOut])
def predictions_machine(machine_id:str,db:Session=Depends(get_db)): return list(db.scalars(select(Prediction).where(Prediction.machine_id==machine_id).order_by(desc(Prediction.timestamp))))
@router.get('/priority-board')
def priority_board(db:Session=Depends(get_db)):
    latest=select(Prediction.machine_id,func.max(Prediction.timestamp).label('ts')).group_by(Prediction.machine_id).subquery()
    rows=db.execute(select(Prediction,Machine.asset_type).join(latest,(Prediction.machine_id==latest.c.machine_id)&(Prediction.timestamp==latest.c.ts)).join(Machine,Machine.machine_id==Prediction.machine_id)).all()
    order={'P1 - Critical':1,'P2 - High':2,'P3 - Medium':3,'P4 - Low':4}; data=[]
    for p,asset in rows:
        d={c.name:getattr(p,c.name) for c in p.__table__.columns}; d['asset_type']=asset
        t=db.scalar(select(MaintenanceTicket).where(MaintenanceTicket.machine_id==p.machine_id,MaintenanceTicket.status.notin_(['RESOLVED','FALSE_ALARM','CLOSED'])).order_by(desc(MaintenanceTicket.updated_at)))
        d['ticket_status']=t.status if t else None;d['ticket_number']=t.ticket_number if t else None;data.append(d)
    data.sort(key=lambda x:(order[x['priority_level']],-x['priority_score'],x['predicted_time_to_failure_hours']))
    for i,d in enumerate(data,1):d['priority_rank']=i
    return data
@router.get('/alerts',response_model=list[AlertOut])
def alerts(db:Session=Depends(get_db)): return list(db.scalars(select(Alert).order_by(desc(Alert.timestamp)).limit(500)))
@router.get('/alerts/{machine_id}',response_model=list[AlertOut])
def alerts_machine(machine_id:str,db:Session=Depends(get_db)): return list(db.scalars(select(Alert).where(Alert.machine_id==machine_id).order_by(desc(Alert.timestamp))))
@router.patch('/alerts/{alert_id}/acknowledge',response_model=AlertOut)
def acknowledge(alert_id:int,db:Session=Depends(get_db)):
    a=db.get(Alert,alert_id); a.acknowledged=True;a.acknowledged_at=datetime.utcnow();db.commit();db.refresh(a);return a
@router.patch('/alerts/{alert_id}/resolve',response_model=AlertOut)
def resolve(alert_id:int,db:Session=Depends(get_db)):
    a=db.get(Alert,alert_id);a.resolved=True;a.resolved_at=datetime.utcnow();db.commit();db.refresh(a);return a
@router.get('/dashboard/summary')
def summary(db:Session=Depends(get_db)):
    machines=list(db.scalars(select(Machine))); board=priority_board(db); alerts=list(db.scalars(select(Alert).where(Alert.resolved.is_(False))));active=list(db.scalars(select(MaintenanceTicket).where(MaintenanceTicket.status.notin_(['RESOLVED','FALSE_ALARM','CLOSED']))))
    return {'total_machines':len(machines),'normal_machines':sum(m.status=='Normal' for m in machines),'warning_machines':sum(m.status!='Normal' for m in machines),'critical_machines':sum(x['priority_level'].startswith('P1') for x in board),'p1_alerts':sum(a.priority_level.startswith('P1') for a in alerts),'p2_alerts':sum(a.priority_level.startswith('P2') for a in alerts),'p1_tickets':sum(t.priority_level.startswith('P1') for t in active),'p2_tickets':sum(t.priority_level.startswith('P2') for t in active),'open_tickets':len(active),'unacknowledged_critical_tickets':sum(t.priority_level.startswith('P1') and t.status=='OPEN' for t in active),'failures_predicted_next_24h':sum(x['predicted_failure'] for x in board),'average_risk':round(sum(x['priority_score'] for x in board)/len(board),1) if board else 0,'fault_distribution':{f:sum(x['predicted_fault_type']==f for x in board) for f in set(x['predicted_fault_type'] for x in board)},'asset_risk_distribution':{a:round(sum(x['priority_score'] for x in board if x['asset_type']==a)/max(1,sum(x['asset_type']==a for x in board)),1) for a in ['Elevator','HVAC','Water','Electrical']}}
@router.get('/dashboard/recent-alerts',response_model=list[AlertOut])
def recent_alerts(db:Session=Depends(get_db)): return list(db.scalars(select(Alert).order_by(desc(Alert.timestamp)).limit(8)))

@router.get('/tickets',response_model=list[TicketOut])
def tickets(priority:str|None=None,status:str|None=None,asset_type:str|None=None,machine:str|None=None,fault:str|None=None,technician:str|None=None,db:Session=Depends(get_db)):
    q=select(MaintenanceTicket)
    for value,column in [(priority,MaintenanceTicket.priority_level),(status,MaintenanceTicket.status),(asset_type,MaintenanceTicket.asset_type),(machine,MaintenanceTicket.machine_id),(fault,MaintenanceTicket.predicted_fault_type),(technician,MaintenanceTicket.assigned_to)]:
        if value:q=q.where(column==value)
    rows=list(db.scalars(q));order={'P1 - Critical':1,'P2 - High':2,'P3 - Medium':3,'P4 - Low':4};return sorted(rows,key=lambda t:(order[t.priority_level],-t.priority_score,t.predicted_time_to_failure_hours,t.created_at))
@router.get('/tickets/{ticket_id}',response_model=TicketOut)
def ticket(ticket_id:int,db:Session=Depends(get_db)): return require_ticket(db,ticket_id)
@router.post('/tickets/{ticket_id}/acknowledge',response_model=TicketOut)
def ticket_ack(ticket_id:int,db:Session=Depends(get_db)):
    t=require_ticket(db,ticket_id);t.status='ACKNOWLEDGED';t.acknowledged_at=datetime.utcnow();db.commit();db.refresh(t);return t
@router.patch('/tickets/{ticket_id}/assign',response_model=TicketOut)
def ticket_assign(ticket_id:int,data:TicketAssign,db:Session=Depends(get_db)):
    t=require_ticket(db,ticket_id);t.status='ASSIGNED';t.assigned_to=data.assigned_to;db.commit();db.refresh(t);return t
@router.patch('/tickets/{ticket_id}/start',response_model=TicketOut)
def ticket_start(ticket_id:int,db:Session=Depends(get_db)):
    t=require_ticket(db,ticket_id);t.status='IN_PROGRESS';t.inspection_started_at=datetime.utcnow();db.commit();db.refresh(t);return t
@router.patch('/tickets/{ticket_id}/resolve',response_model=TicketOut)
def ticket_resolve(ticket_id:int,data:TicketResolve,db:Session=Depends(get_db)):
    t=require_ticket(db,ticket_id);t.status='RESOLVED';t.resolved_at=datetime.utcnow();t.resolution_notes=data.resolution_notes;t.technician_confirmation=data.technician_confirmation;t.actual_fault_type=data.actual_fault_type;db.commit();db.refresh(t);return t
@router.patch('/tickets/{ticket_id}/false-alarm',response_model=TicketOut)
def ticket_false_alarm(ticket_id:int,data:TicketResolve,db:Session=Depends(get_db)):
    t=require_ticket(db,ticket_id);t.status='FALSE_ALARM';t.resolved_at=datetime.utcnow();t.resolution_notes=data.resolution_notes;t.technician_confirmation='No Fault Found';db.commit();db.refresh(t);return t
