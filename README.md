# PMM — predictive maintenance backend

A backend for predictive maintenance on industrial machines. It takes sensor readings, predicts
whether a machine will fail in the next 24 hours, names the likely fault, estimates the remaining
useful life in hours, and turns all three into a maintenance priority and a ticket.

The intended user is a maintenance planner: a priority board ordered P1 to P4, a reason for each
rank in plain language, and a recommended inspection for the named fault.

## What it produces

For each machine, one prediction record:

| Field | Meaning |
| --- | --- |
| `failure_probability_24h` | Probability of failure in the next 24 hours |
| `predicted_failure` | Whether that probability clears the configured threshold |
| `predicted_fault_type` | The most likely fault, from the fault classes the model was trained on |
| `fault_confidence_percent` | Confidence in that fault; below the threshold the fault becomes `Unknown_Fault` |
| `predicted_time_to_failure_hours` | Remaining useful life in hours |
| `severity_score`, `safety_criticality_score` | Fault severity and how safety-critical the fault is |
| `priority_score`, `priority_level` | Combined 0–100 risk score and its P1–P4 band |
| `recommended_inspection`, `priority_reason` | What to inspect, and why this rank in words |

## How the score is built

The risk engine weights four things: failure probability 0.40, fault severity 0.25, urgency 0.20
and safety criticality 0.15. Urgency decays exponentially with remaining life
(`100 · exp(−RUL / 24)`), so a machine with a day left scores high and one with a week left scores
low. Two overrides sit on top: a severe fault with under 24 hours of life is lifted to at least
P2, and a known safety fault (elevator brake/door mechanism, electrical overload, electrical
connection overheating) at 60% probability or 24 hours of life is forced to P1.

Alerts are not raised on a single reading. The alert policy needs persistence before it opens and
before it clears: two of the last three readings above the open threshold (0.25), an emergency
threshold at 0.80 that opens immediately, and two consecutive readings below 0.14 to clear.

## Models

Three artifacts, loaded together as a versioned bundle:

- a failure classifier (probability of failure in 24 hours),
- a fault classifier (multi-class, over the fault types per asset type),
- a remaining-useful-life regressor.

Each asset type (elevator, electrical, and so on) has its own fault list, severity and safety
scores in `mappings.py`. The loader validates the bundle on startup: it checks that every feature
count in the artifacts matches the metadata, that the sequence configuration matches the model,
and that the fault label encoder matches the trained classes. If any artifact is missing or the
contract fails, the service reports `real_ready: false` and the `/health` endpoint says so rather
than silently serving bad numbers.

There is also a demo mode for development: when the artifacts are absent and demo mode is
enabled, predictions are generated from the sensor trends themselves (rising temperature,
vibration and power draw, falling pressure) with a seed derived from machine and timestamp, so a
run is reproducible and every response is marked `is_demo: true`.

## API

`GET /api/health` — model versions, which artifacts loaded, test metrics from the bundle, and
whether the service is in real or demo mode.

Machines and readings:

- `GET /api/machines`, `POST /api/machines`, `GET /api/machines/{id}`
- `POST /api/sensors`, `POST /api/sensors/batch`
- `GET /api/machines/{id}/sensors?limit=&from=&to=`

Predictions and work:

- `POST /api/predict/{machine_id}`
- `GET /api/predictions`, `GET /api/predictions/{machine_id}`
- `GET /api/priority-board` — the latest prediction per machine, ranked, with ticket status

Tickets move through a status flow (`RESOLVED`, `FALSE_ALARM`, `CLOSED`) and can be assigned and
resolved through the service layer.

## State of this repository

**This is a partial copy of the application, and it does not run as it stands.** The modules are
flat here, while they import each other as a package (`from app.core.config import get_settings`,
`from app.db.session import get_db`, `from app.models import ...`, `from app.schemas import ...`).
`main.py`, `schemas.py`, `requirements.txt` and the database layer are not in this repository, and
the trained model artifacts are not included.

The code that is here is the working core: the inference pipeline, the risk engine, the alert
policy, the feature engineering, the model loader and the API routes. It is published as a record
of the design, not as something to clone and run.

Stack: FastAPI, SQLAlchemy, pandas, NumPy, scikit-learn (and TensorFlow/Keras for a sequence
model, if the bundle uses one), joblib, pydantic-settings.
