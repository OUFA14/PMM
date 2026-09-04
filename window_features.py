import numpy as np

STATS=('mean','std','min','max','median','slope','range','q25','q75','recent_delta','energy','cv')

def engineered_window(values:np.ndarray)->np.ndarray:
    """Summarize a past-only T×F sensor window in deterministic feature order."""
    x=np.asarray(values,dtype=float); out=[]; t=np.arange(len(x),dtype=float)
    for j in range(x.shape[1]):
        v=x[:,j]; finite=v[np.isfinite(v)]
        if not len(finite): out.extend([np.nan]*len(STATS));continue
        clean=np.where(np.isfinite(v),v,np.nanmedian(finite)); mean=float(clean.mean());std=float(clean.std())
        slope=float(np.polyfit(t,clean,1)[0]) if len(clean)>1 else 0.0
        half=max(1,len(clean)//2); recent_delta=float(clean[-half:].mean()-clean[:half].mean())
        out.extend([mean,std,float(clean.min()),float(clean.max()),float(np.median(clean)),slope,float(np.ptp(clean)),float(np.quantile(clean,.25)),float(np.quantile(clean,.75)),recent_delta,float(np.mean(clean**2)),float(std/(abs(mean)+1e-9))])
    return np.asarray(out,dtype=float)
