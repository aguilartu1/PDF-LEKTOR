import os
from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, Request, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes.extract import router as extract_router
from app.api.routes.formats import router as formats_router

app = FastAPI(
    title="PDF-LEKTOR",
    description=(
        "REST API that accepts a PDF file and a natural-language prompt, "
        "extracts the requested information using Claude AI, "
        "and returns the result as structured JSON. "
        "Compatible with web apps, Power Apps, and Power Automate."
    ),
    version="1.0.0",
    contact={"name": "PDF-LEKTOR"},
    license_info={"name": "MIT"},
)

# ---------------------------------------------------------------------------
# CORS – allow all origins so Power Apps / Power Automate can call this API.
# Restrict origins in production by setting ALLOWED_ORIGINS env var.
# ---------------------------------------------------------------------------
allowed_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Optional Bearer-token authentication
# ---------------------------------------------------------------------------
API_SECRET_TOKEN = os.getenv("API_SECRET_TOKEN", "")


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    # Skip auth for docs and health endpoints
    if request.url.path in ("/", "/docs", "/redoc", "/openapi.json", "/health"):
        return await call_next(request)

    if API_SECRET_TOKEN:
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer ") or auth_header[7:] != API_SECRET_TOKEN:
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Invalid or missing Bearer token."},
                headers={"WWW-Authenticate": "Bearer"},
            )

    return await call_next(request)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
app.include_router(extract_router, prefix="/api/v1")
app.include_router(formats_router, prefix="/api/v1")


@app.get("/", tags=["Health"])
async def root():
    return {"service": "PDF-LEKTOR", "status": "running", "docs": "/docs"}


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok"}
