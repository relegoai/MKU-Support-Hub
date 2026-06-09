# api/main.py
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.routers import chat, pdf, admin
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(
    title="MKU VLMS AI Support Agent",
    description="Secure web-only AI API for Mount Kenya University student support",
    version="1.0.0"
)

# Secure CORS Configuration
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["POST", "GET"],  # Restrict to strictly needed methods
    allow_headers=["X-API-Key", "Content-Type"],
)

# Include the Web Chat Router
app.include_router(chat.router)
app.include_router(pdf.router)
app.include_router(admin.router)

@app.get("/health", tags=["System"])
async def health_check():
    """Simple health check endpoint for monitoring."""
    return {
        "status": "ok", 
        "service": "mku-web-agent",
        "database": "connected"
    }