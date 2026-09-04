import pandas as pd
COMMON=["sensor_temperature","sensor_vibration","sensor_pressure","power_draw_kw"]
OPTIONAL=["voltage_v","current_a","flow_rate","airflow_rate","motor_current_a","door_cycle_time_s"]

def engineer(history:pd.DataFrame)->pd.DataFrame:
    if len(history)<24: raise ValueError("Not enough 24-hour history")
    x=history.sort_values("timestamp").copy(); x["timestamp"]=pd.to_datetime(x["timestamp"])
    for c in COMMON:
        if c not in x or x[c].isna().any(): raise ValueError(f"Missing required common sensor: {c}")
        x[f"{c}_mean_6h"]=x[c].rolling(6,min_periods=1).mean(); x[f"{c}_mean_24h"]=x[c].rolling(24,min_periods=1).mean()
        x[f"{c}_std_24h"]=x[c].rolling(24,min_periods=2).std().fillna(0); x[f"{c}_diff_1h"]=x[c].diff().fillna(0); x[f"{c}_diff_24h"]=x[c].diff(24).fillna(0)
    x["hour_sin"]=__import__('numpy').sin(2*__import__('numpy').pi*x.timestamp.dt.hour/24); x["hour_cos"]=__import__('numpy').cos(2*__import__('numpy').pi*x.timestamp.dt.hour/24)
    for c in OPTIONAL: x[f"{c}_applicable"]=(c in x and x[c].notna()).astype('int8') if c in x else 0
    return x
