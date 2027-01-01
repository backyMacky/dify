"""Sovereign Fleet OTel noise filter for Dify (zero upstream image edits).

Dify's extensions/otel/instrumentation.py calls RedisInstrumentor, SQLAlchemyInstrumentor,
and CeleryInstrumentor directly, bypassing the opentelemetry-instrument CLI filter.
Mounting this read-only sitecustomize via PYTHONPATH=/app/otel_filter honors
OTEL_PYTHON_DISABLED_INSTRUMENTATIONS so noisy infra spans (Redis/SQL/Celery beat) are
suppressed while preserving Dify workflow, LLM, HTTPX, and non-health Flask spans.
"""
import os

_disabled = {
    x.strip().lower()
    for x in os.getenv("OTEL_PYTHON_DISABLED_INSTRUMENTATIONS", "").split(",")
    if x.strip()
}


def _noop_instrument(self, *args, **kwargs):
    return None


def _patch(mod_name, cls_name):
    try:
        mod = __import__(mod_name, fromlist=[cls_name])
        cls = getattr(mod, cls_name, None)
        if cls is not None:
            cls.instrument = _noop_instrument
            if hasattr(cls, "instrument_app"):
                cls.instrument_app = _noop_instrument
    except Exception:
        pass


if "redis" in _disabled:
    _patch("opentelemetry.instrumentation.redis", "RedisInstrumentor")
if "sqlalchemy" in _disabled:
    _patch("opentelemetry.instrumentation.sqlalchemy", "SQLAlchemyInstrumentor")
if "celery" in _disabled:
    _patch("opentelemetry.instrumentation.celery", "CeleryInstrumentor")
if "flask" in _disabled:
    _patch("opentelemetry.instrumentation.flask", "FlaskInstrumentor")
