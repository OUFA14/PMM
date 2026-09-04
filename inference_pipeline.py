import hashlib
import numpy as np
import pandas as pd
from app.core.config import get_settings
from .feature_engineering import engineer
from .mappings import FAULTS,FAULTS_BY_ASSET
from .risk_engine import RiskPriorityEngine
from .window_features import engineered_window

class PredictiveMaintenancePipeline:
    def __init__(self,artifacts): self.artifacts=artifacts; self.risk=RiskPriorityEngine()
    def predict(self,machine_id:str,asset_type:str,history:pd.DataFrame)->dict:
        x=engineer(history); row=x.iloc[-1]; demo=not self.artifacts.real_ready
        if demo and not get_settings().demo_mode: raise RuntimeError("Model artifact missing; enable DEMO_MODE only for simulated testing")
        if demo:
            seed=int(hashlib.sha256(f"{machine_id}{row.timestamp}".encode()).hexdigest()[:8],16); rng=np.random.default_rng(seed)
            def rise(column):
                series=x[column].tail(24); scale=max(float(series.std()),.1); return max(0,float(series.iloc[-1]-series.head(6).median())/scale)
            def fall(column):
                series=x[column].tail(24); scale=max(float(series.std()),.1); return max(0,float(series.head(6).median()-series.iloc[-1])/scale)
            z=rise('sensor_temperature')+rise('sensor_vibration')+rise('power_draw_kw')+.5*fall('sensor_pressure')
            probability=float(np.clip(.06+.12*z+rng.uniform(0,.06),.01,.99)); fault=FAULTS_BY_ASSET[asset_type][seed%3] if probability>=.35 else "Normal"
            if probability>=.75 and asset_type=='Elevator': fault='Elevator_Brake_Door_Mechanism_Fault'
            if probability>=.75 and asset_type=='Electrical': fault='Electrical_Connection_Overheating'
            confidence=float(55+40*probability if fault!="Normal" else 100*(1-probability)); rul=float(np.clip(96*(1-probability)+rng.uniform(0,10),2,120))
        else:
            meta=self.artifacts.models["metadata"]; fcols=meta.get("failure_feature_columns",[])
            probability=float(self.artifacts.models["failure_model"].predict_proba(x[fcols].tail(1))[:,1][0])
            cfg=self.artifacts.models['sequence_config']; seq_cols=cfg['feature_columns']; seq=x.reindex(columns=seq_cols).tail(cfg['sequence_length']).to_numpy(float)
            if cfg.get('representation')=='engineered':seq=engineered_window(seq).reshape(1,-1)
            else:
                med=np.asarray(cfg['imputation_median']); seq=np.where(np.isnan(seq),med,seq).reshape(1,-1)
            probs=self.artifacts.models["fault_model"].predict_proba(seq)[0]; fault=self.artifacts.models['label_encoder'].inverse_transform([int(probs.argmax())])[0]; confidence=float(probs.max()*100)
            if probs.max()<float(meta.get('fault_confidence_threshold',.55)):fault='Unknown_Fault'
            rul=float(max(0,self.artifacts.models["rul_model"].predict(x[meta["rul_feature_columns"]].tail(1))[0]))
        severity,safety,label,inspection=FAULTS.get(fault,(0,0,"Low","Continue routine monitoring and review anomalous trends."))
        risk=self.risk.calculate(probability,severity,rul,safety,fault)
        reason=f"{risk.level.split()[0]} because failure probability is {probability:.1%}, predicted RUL is {rul:.1f} hours, severity is {label}, and safety criticality is {safety:.0f}/100."
        threshold=float(self.artifacts.models.get('metadata',{}).get('failure_threshold',.5))
        return dict(machine_id=machine_id,asset_type=asset_type,timestamp=pd.Timestamp(row.timestamp).to_pydatetime(),failure_probability_24h=round(probability,4),predicted_failure=probability>=threshold,predicted_fault_type=fault,fault_confidence_percent=round(confidence,2),predicted_time_to_failure_hours=round(rul,2),fault_severity=label,severity_score=severity,safety_criticality_score=safety,priority_score=risk.score,priority_level=risk.level,recommended_inspection=inspection,priority_reason=reason,is_demo=demo)
