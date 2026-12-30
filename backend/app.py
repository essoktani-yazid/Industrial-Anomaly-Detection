"""TileVision AI ASGI entry point."""
import hashlib
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.staticfiles import StaticFiles

from backend.api.routes import router
from backend.database import Store
from backend.preprocessing import (ImageTooLargeError, ImageValidationError, MAX_IMAGE_SIZE_BYTES,
                                   UnsupportedImageTypeError, load_class_mapping)
from backend.services.inference import Predictor

ROOT = Path(__file__).resolve().parents[1]
log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    state = app.state
    # Explicit candidate selection is opt-in; historical delivery remains the default.
    state.root = Path(os.getenv("TILEVISION_ARTIFACT_ROOT", str(ROOT))).resolve()
    state.store = Store(Path(os.getenv("DATABASE_PATH", state.root / "results/predictions.db")))
    state.mapping = load_class_mapping(os.getenv("MAPPING_PATH"))
    state.metrics = json.loads(Path(os.getenv("METRICS_PATH", state.root / "models/metrics.json")).read_text())
    state.device = os.getenv("INFERENCE_DEVICE", "cpu")
    state.model_loaded = False
    state.baseline = state.predictor = None

    def load(path):
        predictor = Predictor(path, state.mapping, state.device)
        recorded = state.metrics["models"][predictor.meta["architecture"]]
        for field in ("test_metrics", "training_meta", "inference_time_ms_cpu"):
            if predictor.meta[field] != recorded[field]:
                raise ValueError(f"Checkpoint incompatible avec metrics.json ({field})")
        if state.metrics.get("protocol") == "grouped-v2":
            if hashlib.sha256(Path(path).read_bytes()).hexdigest() != recorded["sha256"]:
                raise ValueError("Empreinte du checkpoint candidat incorrecte")
            calibration = recorded["calibration"]
            if calibration["fit_partition"] != "val":
                raise ValueError("Calibration non validée")
            predictor.set_temperature(calibration["temperature"])
        return predictor

    try:
        state.predictor = load(os.getenv("MODEL_PATH", state.root / "models/best_model.pth"))
        state.model_loaded = True
        log.info("Loaded %s on %s", state.predictor.meta["architecture"], state.device)
    except Exception:
        log.exception("Checkpoint unavailable")
    if state.model_loaded and state.predictor.meta["architecture"] == "resnet18_improved":
        try:
            baseline = load(os.getenv("BASELINE_PATH", state.root / "models/baseline_model.pth"))
            if baseline.meta["architecture"] != "baseline_cnn":
                raise ValueError("Expected BaselineCNN")
            state.baseline = baseline
        except Exception:
            log.exception("Baseline unavailable, comparison disabled")
    yield
    state.baseline = state.predictor = None
    state.model_loaded = False


app = FastAPI(title="TileVision AI", docs_url=None, version="2.1.0", lifespan=lifespan,
              description="Inspection de tuiles magnétiques par PyTorch avec Grad-CAM.")
app.include_router(router)
app.mount("/swagger", StaticFiles(directory=ROOT / "backend/static/swagger"), name="swagger")


@app.get("/docs", include_in_schema=False)
def swagger():
    """Keep the interactive documentation usable during an offline demonstration."""
    return get_swagger_ui_html(openapi_url=app.openapi_url, title="TileVision AI · API",
                               swagger_js_url="/swagger/swagger-ui-bundle.js",
                               swagger_css_url="/swagger/swagger-ui.css",
                               swagger_favicon_url="/swagger/favicon-32x32.png",
                               swagger_ui_parameters={"validatorUrl": None})


@app.middleware("http")
async def access_log(request: Request, call_next):
    started = time.perf_counter()
    size = request.headers.get("content-length", "0")
    if request.url.path in {"/predict", "/compare"} and (not size.isdigit() or len(size) > 16 or
                                            int(size) > MAX_IMAGE_SIZE_BYTES + 65536):
        return JSONResponse({"detail": "Fichier trop volumineux (10 Mo maximum)."}, status_code=400)
    try:
        response = await call_next(request)
    except Exception:
        log.exception("Request failure %s", request.url.path)
        return JSONResponse({"detail": "Erreur interne du service."}, status_code=500)
    log.info("%s %s %d %.1fms", request.method, request.url.path, response.status_code,
             (time.perf_counter() - started) * 1000)
    return response


@app.exception_handler(ImageTooLargeError)
@app.exception_handler(ImageValidationError)
@app.exception_handler(UnsupportedImageTypeError)
async def image_error(request, exc):
    status = 415 if isinstance(exc, UnsupportedImageTypeError) else 400
    return JSONResponse({"detail": str(exc)}, status_code=status)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    fields = ", ".join(str(err["loc"][-1]) for err in exc.errors())
    return JSONResponse({"detail": f"Champ absent ou invalide ({fields})."}, status_code=422)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[x.strip() for x in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")],
    allow_methods=["GET", "PUT", "POST"],
    allow_headers=["Content-Type"],
)
