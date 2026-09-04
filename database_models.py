from datetime import datetime
from sqlalchemy import String, Float, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

class Machine(Base):
    __tablename__="machines"
    id: Mapped[int]=mapped_column(primary_key=True)
    machine_id: Mapped[str]=mapped_column(String(64),unique=True,index=True)
    asset_type: Mapped[str]=mapped_column(String(32)); name: Mapped[str]=mapped_column(String(128))
    location: Mapped[str]=mapped_column(String(128),default="Plant 1")
    status: Mapped[str]=mapped_column(String(32),default="Normal")
    created_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
    updated_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow,onupdate=datetime.utcnow)

class SensorReading(Base):
    __tablename__="sensor_readings"; __table_args__=(UniqueConstraint("machine_id","timestamp"),)
    id: Mapped[int]=mapped_column(primary_key=True); machine_id: Mapped[str]=mapped_column(ForeignKey("machines.machine_id"),index=True)
    timestamp: Mapped[datetime]=mapped_column(DateTime,index=True)
    sensor_temperature: Mapped[float]=mapped_column(Float); sensor_vibration: Mapped[float]=mapped_column(Float)
    sensor_pressure: Mapped[float]=mapped_column(Float); power_draw_kw: Mapped[float]=mapped_column(Float)
    voltage_v: Mapped[float|None]=mapped_column(Float,nullable=True); current_a: Mapped[float|None]=mapped_column(Float,nullable=True)
    flow_rate: Mapped[float|None]=mapped_column(Float,nullable=True); airflow_rate: Mapped[float|None]=mapped_column(Float,nullable=True)
    motor_current_a: Mapped[float|None]=mapped_column(Float,nullable=True); door_cycle_time_s: Mapped[float|None]=mapped_column(Float,nullable=True)

class Prediction(Base):
    __tablename__="predictions"; __table_args__=(UniqueConstraint("machine_id","timestamp"),)
    id: Mapped[int]=mapped_column(primary_key=True); machine_id: Mapped[str]=mapped_column(ForeignKey("machines.machine_id"),index=True)
    timestamp: Mapped[datetime]=mapped_column(DateTime,index=True); failure_probability_24h: Mapped[float]=mapped_column(Float)
    predicted_failure: Mapped[bool]=mapped_column(Boolean); predicted_fault_type: Mapped[str]=mapped_column(String(128))
    fault_confidence_percent: Mapped[float]=mapped_column(Float); predicted_time_to_failure_hours: Mapped[float]=mapped_column(Float)
    fault_severity: Mapped[str]=mapped_column(String(32)); severity_score: Mapped[float]=mapped_column(Float)
    safety_criticality_score: Mapped[float]=mapped_column(Float); priority_score: Mapped[float]=mapped_column(Float)
    priority_level: Mapped[str]=mapped_column(String(32)); recommended_inspection: Mapped[str]=mapped_column(String(512))
    priority_reason: Mapped[str]=mapped_column(String(1024)); is_demo: Mapped[bool]=mapped_column(Boolean,default=False)

class Alert(Base):
    __tablename__="alerts"
    id: Mapped[int]=mapped_column(primary_key=True); machine_id: Mapped[str]=mapped_column(ForeignKey("machines.machine_id"),index=True)
    prediction_id: Mapped[int]=mapped_column(ForeignKey("predictions.id")); timestamp: Mapped[datetime]=mapped_column(DateTime,index=True)
    priority_level: Mapped[str]=mapped_column(String(32)); fault_type: Mapped[str]=mapped_column(String(128))
    title: Mapped[str]=mapped_column(String(256)); message: Mapped[str]=mapped_column(String(1024))
    acknowledged: Mapped[bool]=mapped_column(Boolean,default=False); acknowledged_at: Mapped[datetime|None]=mapped_column(DateTime,nullable=True)
    resolved: Mapped[bool]=mapped_column(Boolean,default=False); resolved_at: Mapped[datetime|None]=mapped_column(DateTime,nullable=True)

class MaintenanceTicket(Base):
    __tablename__='maintenance_tickets'
    id: Mapped[int]=mapped_column(primary_key=True);ticket_number: Mapped[str]=mapped_column(String(32),unique=True,index=True)
    machine_id: Mapped[str]=mapped_column(ForeignKey('machines.machine_id'),index=True);asset_type: Mapped[str]=mapped_column(String(32));prediction_id: Mapped[int]=mapped_column(ForeignKey('predictions.id'))
    created_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow);updated_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow,onupdate=datetime.utcnow)
    predicted_fault_type: Mapped[str]=mapped_column(String(128));fault_confidence_percent: Mapped[float]=mapped_column(Float);failure_probability_24h: Mapped[float]=mapped_column(Float)
    predicted_time_to_failure_hours: Mapped[float]=mapped_column(Float);severity: Mapped[str]=mapped_column(String(32));safety_criticality_score: Mapped[float]=mapped_column(Float)
    priority_score: Mapped[float]=mapped_column(Float);priority_level: Mapped[str]=mapped_column(String(32));recommended_inspection: Mapped[str]=mapped_column(String(512));priority_reason: Mapped[str]=mapped_column(String(1024))
    status: Mapped[str]=mapped_column(String(32),default='OPEN');assigned_to: Mapped[str|None]=mapped_column(String(128),nullable=True);acknowledged_at: Mapped[datetime|None]=mapped_column(DateTime,nullable=True);inspection_started_at: Mapped[datetime|None]=mapped_column(DateTime,nullable=True);resolved_at: Mapped[datetime|None]=mapped_column(DateTime,nullable=True);resolution_notes: Mapped[str|None]=mapped_column(String(1024),nullable=True);technician_confirmation: Mapped[str|None]=mapped_column(String(64),nullable=True);actual_fault_type: Mapped[str|None]=mapped_column(String(128),nullable=True)

class TicketPriorityHistory(Base):
    __tablename__='ticket_priority_history'
    id: Mapped[int]=mapped_column(primary_key=True);ticket_id: Mapped[int]=mapped_column(ForeignKey('maintenance_tickets.id'),index=True);timestamp: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
    previous_priority: Mapped[str]=mapped_column(String(32));new_priority: Mapped[str]=mapped_column(String(32));previous_score: Mapped[float]=mapped_column(Float);new_score: Mapped[float]=mapped_column(Float);reason: Mapped[str]=mapped_column(String(1024))
