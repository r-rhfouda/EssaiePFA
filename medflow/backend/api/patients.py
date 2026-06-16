"""
MedFlow — API Patients
CRUD complet + intégration agent triage pour la file d'attente
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
import os
from supabase import create_client
from agents.triage_agent import evaluate_patient_priority, compute_queue_position, reorder_queue

router = APIRouter()
supabase = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_KEY"))


# ---- Schémas Pydantic ----

class PatientCreate(BaseModel):
    nom: str
    prenom: str
    date_naissance: str          # format "YYYY-MM-DD"
    email: Optional[str] = None
    telephone: Optional[str] = None
    adresse: Optional[str] = None
    groupe_sanguin: Optional[str] = None
    allergies: Optional[list[str]] = []
    antecedents: Optional[str] = None

class PatientUpdate(BaseModel):
    nom: Optional[str] = None
    prenom: Optional[str] = None
    telephone: Optional[str] = None
    adresse: Optional[str] = None
    allergies: Optional[list[str]] = None
    antecedents: Optional[str] = None

class TriageRequest(BaseModel):
    patient_id: str
    appointment_id: Optional[str] = None
    age: int
    sexe: str                    # "M" ou "F"
    motif: str
    symptomes: Optional[str] = ""
    enceinte: Optional[bool] = False
    douleur_niveau: Optional[int] = 0


# ---- Routes ----

@router.get("/")
def list_patients(search: str = ""):
    """Liste tous les patients, avec recherche optionnelle."""
    query = supabase.table("patients").select("*").order("nom")
    if search:
        query = query.ilike("nom", f"%{search}%")
    return query.execute().data


@router.post("/")
def create_patient(patient: PatientCreate):
    """Créer un nouveau dossier patient."""
    result = supabase.table("patients").insert(patient.model_dump()).execute()
    return result.data[0]


@router.get("/{patient_id}")
def get_patient(patient_id: str):
    result = supabase.table("patients").select("*").eq("id", patient_id).single().execute()
    if not result.data:
        raise HTTPException(404, "Patient introuvable")
    return result.data


@router.patch("/{patient_id}")
def update_patient(patient_id: str, updates: PatientUpdate):
    data = {k: v for k, v in updates.model_dump().items() if v is not None}
    result = supabase.table("patients").update(data).eq("id", patient_id).execute()
    return result.data[0]


@router.get("/{patient_id}/prescriptions")
def get_patient_prescriptions(patient_id: str):
    """Toutes les prescriptions d'un patient, les plus récentes d'abord."""
    return (
        supabase.table("prescriptions")
        .select("*, consultations(date_consultation)")
        .eq("patient_id", patient_id)
        .order("created_at", desc=True)
        .execute()
        .data
    )


@router.get("/{patient_id}/documents")
def get_patient_documents(patient_id: str):
    return (
        supabase.table("documents")
        .select("*")
        .eq("patient_id", patient_id)
        .order("created_at", desc=True)
        .execute()
        .data
    )


# ---- Triage IA ----

@router.post("/triage/evaluate")
def triage_patient(request: TriageRequest):
    """
    Lance l'agent triage sur un patient qui arrive en salle d'attente.
    Évalue sa priorité et le place dans la file.
    """
    # Évaluation IA
    triage_result = evaluate_patient_priority(
        age=request.age,
        sexe=request.sexe,
        motif=request.motif,
        symptomes=request.symptomes or "",
        enceinte=request.enceinte or False,
        douleur_niveau=request.douleur_niveau or 0,
    )

    # File d'attente actuelle
    current_queue = (
        supabase.table("waiting_queue")
        .select("priorite, arrive_a")
        .eq("statut", "en_attente")
        .execute()
        .data
    )

    position = compute_queue_position(triage_result["priorite"], current_queue)

    # Insérer dans la file
    queue_entry = {
        "patient_id": request.patient_id,
        "appointment_id": request.appointment_id,
        "priorite": triage_result["priorite"],
        "raison_priorite": triage_result["raison"],
        "position": position,
    }

    queue_result = supabase.table("waiting_queue").insert(queue_entry).execute()

    return {
        **triage_result,
        "position": position,
        "queue_id": queue_result.data[0]["id"],
    }


@router.get("/queue/current")
def get_waiting_queue():
    """File d'attente en cours, triée par priorité puis heure d'arrivée."""
    queue = (
        supabase.table("waiting_queue")
        .select("*, patients(nom, prenom, date_naissance)")
        .eq("statut", "en_attente")
        .order("position")
        .execute()
        .data
    )
    return queue


@router.patch("/queue/{queue_id}/call")
def call_patient(queue_id: str):
    """Marquer un patient comme 'appelé' (passe en consultation)."""
    from datetime import datetime, timezone
    result = supabase.table("waiting_queue").update({
        "statut": "en_consultation",
        "appele_a": datetime.now(timezone.utc).isoformat()
    }).eq("id", queue_id).execute()
    return result.data[0]
