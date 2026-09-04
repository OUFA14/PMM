import numpy as np

class ImminentRULRouter:
    """Route likely-imminent cases to a dedicated past-feature regressor."""
    def __init__(self,general,specialist,route_threshold):self.general=general;self.specialist=specialist;self.route_threshold=float(route_threshold);self.n_features_in_=general.n_features_in_
    def predict(self,X):
        general=np.asarray(self.general.predict(X),dtype=float);out=general.copy();mask=general<=self.route_threshold
        if mask.any():out[mask]=self.specialist.predict(X.iloc[mask] if hasattr(X,'iloc') else np.asarray(X)[mask])
        return np.clip(out,0,None)
