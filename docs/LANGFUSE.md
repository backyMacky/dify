# Self-Hosted Langfuse v4 Observability (`dify-project`)

Dify ships both native OpenTelemetry span export (`api/extensions/ext_otel.py`) and a per-app Langfuse tracing provider (`api/providers/trace/trace-langfuse`). This guide wires Dify to the Sovereign Fleet's self-hosted **Langfuse v4.97.0** instance (`https://langfuse.intra`, `LANGFUSE_MIGRATION_V4_WRITE_MODE=events_only`) with **zero upstream code edits**.

## Fleet Project Mapping

| Field | Value |
|---|---|
| **Langfuse Project** | `Dify` (`dify-project`) |
| **Canonical Endpoint** | `https://langfuse.intra/api/public/otel` (`POST /v1/traces`) |
| **Runtime Host** | `docker2` |
| **Proton Pass (Prod)** | `pass://Fleet-Apps-Prod/dify__prod__langfuse/{public_key,secret_key}` |
| **Proton Pass (Dev)** | `pass://Fleet-Apps-Dev/dify__dev__langfuse/{public_key,secret_key}` |
| **Compose Override** | [`docker/docker-compose.langfuse-override.yaml`](../docker/docker-compose.langfuse-override.yaml) |
| **Secret Map** | [`.env.pass`](../.env.pass) (`pass://` URIs only) |

## Option A (Recommended): Global OTel OTLP v4 Override

[`docker/docker-compose.langfuse-override.yaml`](../docker/docker-compose.langfuse-override.yaml) configures Dify's `api`, `worker`, and `worker_beat` services to export spans directly to `https://langfuse.intra/api/public/otel/v1/traces`:

- **`ENABLE_OTEL=true`** and **`OTEL_EXPORTER_OTLP_PROTOCOL=http`** activate `api/extensions/ext_otel.py` using `OTLPSpanExporter` over HTTP.
- **`OTEL_EXPORTER_OTLP_ENDPOINT=https://langfuse.intra/api/public/otel`**, **`OTLP_BASE_ENDPOINT=https://langfuse.intra/api/public/otel`**, and **`OTLP_TRACE_ENDPOINT=https://langfuse.intra/api/public/otel/v1/traces`** ensure both standard OTel SDK variables and Dify's `OTelConfig` target self-hosted Langfuse (never Langfuse Cloud).
- **Basic Auth wiring (`OTLP_API_KEY=""`):** `api/extensions/ext_otel.py` builds `Authorization: Bearer <OTLP_API_KEY>` when `OTLP_API_KEY` is non-empty. Leaving `OTLP_API_KEY` empty causes `HTTPSpanExporter` to fall back to standard OTel `OTEL_EXPORTER_OTLP_HEADERS="Authorization=Basic <base64(pk:sk)>"`, which Langfuse v4 expects.
- **Private CA trust:** Mounts the public DOODLY Homelab Root CA certificate read-only at `/etc/ssl/certs/homelab-ca.crt` and sets `OTEL_EXPORTER_OTLP_CERTIFICATE`, `SSL_CERT_FILE`, and `REQUESTS_CA_BUNDLE`.

### Launch with Proton Pass (No Plaintext Secrets on Disk)

```bash
cd docker
pass-cli run --env-file ../.env.pass -- sh -c '
  export LANGFUSE_OTLP_AUTH_B64="$(printf "%s:%s" "$LANGFUSE_PUBLIC_KEY" "$LANGFUSE_SECRET_KEY" | base64 -w0)"
  export HOMELAB_CA_CERT=/path/to/homelab-ca.crt
  docker compose -f docker-compose.yaml -f docker-compose.langfuse-override.yaml up -d api worker worker_beat
'
```

> **Note:** Langfuse v4 OTLP ingests traces only (`/v1/traces`); `/v1/metrics` exports from Dify's `PeriodicExportingMetricReader` are ignored by Langfuse.

## Option B: Per-App UI `trace-langfuse` Integration

If you configure Langfuse inside the Dify Studio UI (**App -> Monitoring -> Tracing -> Langfuse**) instead of global OTel:

1. **Always set Host to `https://langfuse.intra`** — upstream `api/providers/trace/trace-langfuse/src/dify_trace_langfuse/config.py` defaults to `https://api.langfuse.com` (Langfuse Cloud), which must never receive internal traces.
2. Supply the `dify-project` Public Key and Secret Key from Proton Pass (`Fleet-Apps-Prod/dify__prod__langfuse`).
3. Ensure `SSL_CERT_FILE=/etc/ssl/certs/homelab-ca.crt` and `REQUESTS_CA_BUNDLE=/etc/ssl/certs/homelab-ca.crt` are mounted on `api` and `worker`.
4. **Avoid duplicate traces:** Do not enable both global OTel (`ENABLE_OTEL=true`) and per-app `trace-langfuse` on the same Dify app unless you intentionally want separate infrastructure + app-level trace pipelines.

## Verification

Verify Langfuse v4.97.0 health and authenticated v2 observations readback (note: `/api/public/v2/traces` does not exist on v4.97.0):

```bash
curl -sS https://langfuse.intra/api/public/health
pass-cli run --env-file .env.pass -- sh -c '
  curl -sS -u "$LANGFUSE_PUBLIC_KEY:$LANGFUSE_SECRET_KEY" \
    "https://langfuse.intra/api/public/v2/observations?limit=5&type=GENERATION&fields=core,basic,model,usage"
'
```
