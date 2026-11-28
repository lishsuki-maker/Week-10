"""StrataCase API - client portal for Liu & Woodland (strata litigation).

Starter app for the AI Log Triage ticket. Students do not need to change this file.

Every log event is ONE JSON line on stdout, so CloudWatch Logs Insights
can filter on fields like level, error_type and request_id.
The app logs matter IDs only - never client names or documents.
"""
import json
import sys
import time
import uuid
from datetime import datetime, timezone

from flask import Flask, g, jsonify, request

SERVICE = "stratacase"

app = Flask(__name__)

# Fake data. Matter IDs and types only - no client details.
MATTERS = {
    "LW-2026-0142": {"type": "Building defects claim", "venue": "NCAT", "status": "Hearing listed", "next_date": "2026-12-03"},
    "LW-2026-0157": {"type": "Levy recovery", "venue": "Local Court NSW", "status": "Statement of claim filed", "next_date": "2026-12-10"},
    "LW-2026-0163": {"type": "By-law dispute", "venue": "NCAT", "status": "Mediation booked", "next_date": "2026-11-28"},
}


def log(level, message, **fields):
    event = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "level": level,
        "service": SERVICE,
        "request_id": getattr(g, "request_id", None),
        "path": request.path if request else None,
        "message": message,
    }
    event.update(fields)
    print(json.dumps(event), file=sys.stdout, flush=True)


@app.before_request
def start_request():
    g.request_id = uuid.uuid4().hex[:6]
    g.started = time.time()
    log("INFO", "request started", method=request.method)


@app.after_request
def end_request(response):
    log("INFO", "request finished", status=response.status_code,
        duration_ms=int((time.time() - g.started) * 1000))
    response.headers["X-Request-Id"] = g.request_id
    return response


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.get("/matters")
def list_matters():
    return jsonify(matters=[{"id": k, **v} for k, v in MATTERS.items()])


@app.get("/matters/<matter_id>")
def get_matter(matter_id):
    matter = MATTERS.get(matter_id)
    if not matter:
        log("WARN", "matter not found", matter_id=matter_id)
        return jsonify(error="matter not found"), 404
    return jsonify(id=matter_id, **matter)


# ---------------------------------------------------------------------------
# Fault simulation. Each fault writes a few INFO/WARN lines and then ONE
# ERROR line with an error_type, like a real failure would.
# ---------------------------------------------------------------------------

def fault_db_timeout():
    log("INFO", "loading matter from db", matter_id="LW-2026-0142", db_host="stratacase-db.internal:3306")
    time.sleep(0.5)
    log("ERROR", "connection to db timed out after 5s", error_type="DBTimeout",
        matter_id="LW-2026-0142", db_host="stratacase-db.internal:3306")
    return "database timeout"


def fault_missing_secret():
    log("INFO", "creating e-sign envelope for cost agreement", matter_id="LW-2026-0157")
    log("ERROR", "ESIGN_API_KEY is not set", error_type="ConfigError",
        matter_id="LW-2026-0157", env_var="ESIGN_API_KEY")
    return "configuration error"


def fault_efiling_503():
    log("INFO", "submitting document to court e-filing service", matter_id="LW-2026-0163",
        document="Points of Claim")
    for attempt in (1, 2, 3):
        log("WARN", "e-filing service returned 503, retrying", attempt=attempt, upstream_status=503)
        time.sleep(0.2)
    log("ERROR", "court e-filing failed after 3 retries: 503 Service Unavailable",
        error_type="UpstreamError", matter_id="LW-2026-0163", upstream_status=503, retries=3)
    return "e-filing unavailable"


def fault_disk_full():
    log("INFO", "building court bundle PDF", matter_id="LW-2026-0142", pages=412)
    log("ERROR", "[Errno 28] No space left on device: '/tmp/bundles/LW-2026-0142.pdf'",
        error_type="OSError", matter_id="LW-2026-0142")
    return "disk full"


FAULTS = {
    "db-timeout": fault_db_timeout,
    "missing-secret": fault_missing_secret,
    "efiling-503": fault_efiling_503,
    "disk-full": fault_disk_full,
}


@app.post("/simulate/<fault>")
def simulate(fault):
    handler = FAULTS.get(fault)
    if not handler:
        return jsonify(error="unknown fault", allowed=sorted(FAULTS)), 400
    reason = handler()
    return jsonify(error=reason, fault=fault, request_id=g.request_id), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)

