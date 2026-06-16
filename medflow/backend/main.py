"""
MedFlow — Backend FastAPI
Lancer : uvicorn main:app --reload --port 8000
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import os
from dotenv import load_dotenv

load_dotenv()

# Importer les routers (créer les fichiers au fur et à mesure)
# from api import appointments, patients, consultation, admin


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("✅ MedFlow API démarrée")
    yield
    print("🛑 MedFlow API arrêtée")


app = FastAPI(
    title="MedFlow API",
    description="Système de gestion de patients avec agents IA",
    version="1.0.0",
    lifespan=lifespan
)

# CORS — autoriser le frontend Next.js
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        os.getenv("FRONTEND_URL", "http://localhost:3000")
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================
# Routers — décommenter au fur et à mesure que vous créez les fichiers
# ============================================================
# app.include_router(appointments.router, prefix="/api/appointments", tags=["Rendez-vous"])
# app.include_router(patients.router,     prefix="/api/patients",     tags=["Patients"])
# app.include_router(consultation.router, prefix="/api/consultation", tags=["Consultation"])
# app.include_router(admin.router,        prefix="/api/admin",        tags=["Admin"])


# ============================================================
# Routes de base
# ============================================================
@app.get("/")
def root():
    return {
        "message": "MedFlow API",
        "status": "running",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.get("/health")
def health_check():
    """Vérification de l'état de l'API (utile pour les démos)"""
    return {"status": "ok"}


# ============================================================
# Route de test pour les agents IA
# ============================================================
@app.post("/api/test/triage")
async def test_triage(data: dict):
    """
    Test rapide de l'agent triage.
    Body: {"age": 75, "sexe": "F", "motif": "douleur thoracique", "symptomes": "...", "douleur_niveau": 8}
    """
    from agents.triage_agent import evaluate_patient_priority
    result = evaluate_patient_priority(
        age=data.get("age", 30),
        sexe=data.get("sexe", "M"),
        motif=data.get("motif", ""),
        symptomes=data.get("symptomes", ""),
        enceinte=data.get("enceinte", False),
        douleur_niveau=data.get("douleur_niveau", 0)
    )
    return result


@app.post("/api/test/summary")
async def test_summary(data: dict):
    """
    Test du résumé IA sans audio (transcription fournie directement).
    Body: {"transcription": "...", "patient": {"nom": "...", "prenom": "...", "age": 45}}
    """
    from agents.summary_agent import generate_consultation_summary
    result = generate_consultation_summary(
        transcription=data.get("transcription", ""),
        patient_info=data.get("patient", {})
    )
    return result
