"""FastAPI application - Nusantara Core + Hermes."""
from contextlib import asynccontextmanager
import time
import os
import json
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse

os.environ['HAYSTACK_TELEMETRY_ENABLED'] = 'False'

# Explicit local evidence-only boot; default runtime composition is preserved.
_READ_ONLY_EVIDENCE = os.environ.get('NUSANTARA_CONTROL_PLANE_READ_ONLY') == '1'
_configuration = None
_ATTESTATION = False
if not _READ_ONLY_EVIDENCE:
    from app.core.config import settings

    # Compose through the existing owner before either API constructs dependencies.
    _configuration = settings.effective_configuration
    _ATTESTATION = _configuration.runtime.profile == 'ATTESTATION'
    if not _ATTESTATION:
        from app.api.inspection_preview import router as inspection_preview_router
        from app.api.routes import router as api_router
        # V1-only runtime: keep V2 code archived in place without importing its
        # model/index services or registering any /v2 endpoints.
from app.api.control_plane import router as control_plane_router
from app.observability import configure_logging, request_context, metrics
from app.exceptions import register_exception_handlers
from app.core.runtime_identity import BUILD_ID
from app.core.runtime_attestation import install_runtime_attestation

UI_FILE = Path(__file__).parent / "ui" / "index.html"
CONTROL_PLANE_BUNDLE = Path(__file__).resolve().parents[1] / 'control-plane' / 'dist'
_LOCAL_SERVICES_FILE = Path(__file__).resolve().parents[1] / 'config' / 'local-services.json'
_LOCAL_SERVICES = json.loads(_LOCAL_SERVICES_FILE.read_text(encoding='utf-8')) if _LOCAL_SERVICES_FILE.exists() else {'frontendPort': 5180}

_API_CFG = _LOCAL_SERVICES.get('api', {})
_CORS_ORIGINS = _API_CFG.get('cors_allowed_origins', [
    f"http://{_LOCAL_SERVICES.get('host', '127.0.0.1')}:{_LOCAL_SERVICES.get('frontendPort', 5180)}",
    f"http://{_LOCAL_SERVICES.get('host', '127.0.0.1')}:{_LOCAL_SERVICES.get('test_playwright_port', 5174)}",
])


@asynccontextmanager
async def lifespan(app: FastAPI):
    watcher = None
    if not _READ_ONLY_EVIDENCE and not _ATTESTATION:
        import asyncio
        import logging
        from app.api.routes import _knowledge
        logger=logging.getLogger(__name__)
        async def monitor():
            while True:
                try:
                    await asyncio.to_thread(_knowledge.scan_knowledge_watch)
                    from app.knowledge.document_tools import DocumentTools
                    await asyncio.to_thread(lambda: DocumentTools(_knowledge, operator=True).resume_queued())
                except Exception:
                    # Pipeline failures are retained per source; service stays available.
                    logger.exception('Knowledge folder monitor failed')
                await asyncio.sleep(5)
        watcher=asyncio.create_task(monitor())
    try:
        yield
    finally:
        if watcher:
            watcher.cancel()


app = FastAPI(
    title="Nusantara Core + Hermes API",
    description="AI Core Engine and Agent/Orchestrator API",
    version="0.1.0",
    lifespan=lifespan,
)
app.state.effective_configuration = _configuration
app.state.configuration_owner = settings if not _READ_ONLY_EVIDENCE and not _ATTESTATION else None
app.state.runtime_profile = 'ATTESTATION' if _ATTESTATION else 'NORMAL'
app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Content-Type", "X-Admin-Token", "X-Request-ID", "Accept"],
    expose_headers=["X-Request-ID"],
)
register_exception_handlers(app)
if not _READ_ONLY_EVIDENCE and not _ATTESTATION:
    app.include_router(api_router)
    app.include_router(inspection_preview_router, prefix='/v1')
app.include_router(control_plane_router)
if not _READ_ONLY_EVIDENCE and not _ATTESTATION:
    configure_logging(_configuration.runtime.log_level)


@app.middleware("http")
async def request_id_middleware(request, call_next):
    """Correlation ID + V1 HTTP observability (§4).
    - Teruskan X-Request-ID dari klien jika ada.
    - Jika tidak ada, buat req_ + UUID.
    - Kembalikan di header respons X-Request-ID.
    """
    incoming = '' if getattr(request.app.state, 'runtime_profile', 'NORMAL') == 'ATTESTATION' else request.headers.get("x-request-id", "")[:64]
    rid = incoming if incoming and incoming.replace("-", "").replace("_", "").isalnum() else None
    if not rid:
        rid = "req_" + uuid.uuid4().hex

    started = time.perf_counter()
    metrics.incr("requests_total")

    with request_context(request_id=rid) as ids:
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = ids["request_id"]
            return response
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            metrics.observe("http_request", elapsed_ms)


@app.get("/healthz")
async def healthz():
    """§3.1 Liveness probe — proses hidup (root level, tanpa auth)."""
    if _READ_ONLY_EVIDENCE:
        return {'status': 'ok', 'mode': 'READ_ONLY'}
    return {"status": "ok"}


@app.get("/readyz")
async def readyz():
    """§3.1 Readiness probe — kesiapan dependensi (root level, tanpa auth)."""
    provider_status = "ok"
    try:
        from app.models.ollama import OllamaProvider
        from app.core.config import settings as _s
        prov = OllamaProvider(nusantara_config=_s.effective_configuration)
        hc = await prov.health_check()
        await prov.close()
        provider_status = "ok" if hc.get("available") else "unavailable"
    except Exception:
        provider_status = "unavailable"

    all_ok = provider_status == "ok"
    return {
        "status": "ok" if all_ok else "degraded",
        "checks": {
            "api": "ok",
            "ollama": provider_status,
            "knowledge_engine": "ok",
            "provider": "ollama",
        },
        "request_id": None,
    }


@app.get("/health")
async def health_check():
    if _READ_ONLY_EVIDENCE:
        return {'status': 'evidence_only', 'runtime': 'NOT_VERIFIED', 'mode': 'READ_ONLY'}
    return {"status": "ok", "version": "0.1.0", "build_id": BUILD_ID}


@app.get("/", include_in_schema=False)
@app.get("/ui", include_in_schema=False)
@app.get("/assistant", include_in_schema=False)
async def dashboard(request: Request):
    if _READ_ONLY_EVIDENCE:
        from fastapi import HTTPException
        raise HTTPException(404, 'Legacy runtime UI is unavailable in evidence-only mode')
    if _ATTESTATION:
        return FileResponse(UI_FILE)
    target = request.url.replace(scheme='http', netloc=f"{_LOCAL_SERVICES.get('host', '127.0.0.1')}:{_LOCAL_SERVICES['frontendPort']}")
    return RedirectResponse(str(target), status_code=307)


for ui_path in ('console', 'review-execute', 'overview', 'system', 'evidence', 'test', 'review', 'decision',
                'engineering-overview', 'roadmap', 'architecture', 'engineering',
                'governance', 'verification', 'runtime', 'knowledge',
                'dashboard', 'workspace', 'tasks', 'blockers', 'approvals', 'costs', 'settings', 'technical'):
    if not _READ_ONLY_EVIDENCE and not _ATTESTATION:
        app.add_api_route('/' + ui_path, dashboard, methods=['GET'], include_in_schema=False)


if _ATTESTATION:
    from app.api.runtime_verification import install_runtime_verification
    from app.approval.runtime_authorization import install_authorization_foundation
    controller = install_runtime_verification(app, _configuration)
    # No policy provisioning, IPC listener, live grant or deployment authorization.
    install_authorization_foundation(app, controller)

install_runtime_attestation(app, entrypoint='app.main:app')

