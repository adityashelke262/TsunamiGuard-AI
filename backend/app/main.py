
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.api.sensor import router as sensor_router
from app.api.calibration import router as calibration_router
from app.core.config import settings

app = FastAPI(
    title="TsunamiGuard API",
    description="IoT-Based Tsunami Monitoring and AI Risk Assessment System",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.CORS_ORIGINS.split(",")],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(sensor_router)
app.include_router(calibration_router)


@app.exception_handler(RequestValidationError)
def validation_error(request: Request, error: RequestValidationError):
    # The rejected input is not echoed back: values such as NaN cannot be
    # encoded as JSON.
    return JSONResponse(
        status_code=422,
        content={"detail": [
            {"type": item["type"], "loc": list(item["loc"]), "msg": item["msg"]}
            for item in error.errors()
        ]},
    )


@app.get("/")
def home():
    return {
        "success": True,
        "message": "TsunamiGuard Backend is Running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "TsunamiGuard"
    }
