import logging
from pathlib import Path
from app.core.config import get_settings
log=logging.getLogger(__name__)

class ArtifactBundle:
    required={"failure_model":"failure_predictor_v5.joblib","fault_model":"fault_diagnosis_v5.joblib","rul_model":"rul_predictor_v5.joblib","metadata":"model_metadata_v5.json","label_encoder":"fault_encoder_v5.joblib","sequence_config":"sequence_config_v5.json","operational_config":"operational_alert_config_v5.json"}
    def __init__(self): self.models={}; self.missing=[]; self.validation_errors=[]
    def load(self):
        root=Path(get_settings().model_artifacts_path)
        for name,file in self.required.items():
            path=root/file
            if not path.exists(): self.missing.append(file); log.warning("Model artifact missing: %s",path); continue
            try:
                if path.suffix==".json":
                    import json; self.models[name]=json.loads(path.read_text(encoding='utf-8'))
                elif path.suffix==".keras":
                    from tensorflow.keras.models import load_model; self.models[name]=load_model(path)
                else:
                    import joblib; self.models[name]=joblib.load(path)
                log.info("Loaded %s",name)
            except Exception as exc: log.exception("Could not load %s: %s",path,exc)
        if not self.missing:self._validate_contract()
        return self
    def _validate_contract(self):
        try:
            meta=self.models['metadata'];cfg=self.models['sequence_config'];encoder=self.models['label_encoder']
            expected_failure=len(meta['failure_feature_columns']);expected_rul=len(meta['rul_feature_columns'])
            expected_fault=len(cfg['feature_columns'])*len(cfg.get('stats',[])) if cfg.get('representation')=='engineered' else int(cfg['sequence_length'])*len(cfg['feature_columns'])
            checks=[('failure',self.models['failure_model'],expected_failure),('fault',self.models['fault_model'],expected_fault),('rul',self.models['rul_model'],expected_rul)]
            for name,model,expected in checks:
                actual=getattr(model,'n_features_in_',None)
                if actual is not None and int(actual)!=expected:self.validation_errors.append(f'{name} feature count {actual} != metadata {expected}')
            if cfg['sequence_length']!=meta['sequence_length'] or cfg['feature_columns']!=meta['sequence_feature_columns']:self.validation_errors.append('sequence configuration does not match model metadata')
            if list(encoder.classes_)!=meta['fault_classes']:self.validation_errors.append('fault class encoder does not match model metadata')
        except (KeyError,TypeError,ValueError) as exc:self.validation_errors.append(f'invalid artifact metadata: {exc}')
        for error in self.validation_errors:log.error('Artifact contract error: %s',error)
    @property
    def real_ready(self): return not self.missing and not self.validation_errors and len(self.models)==len(self.required)
