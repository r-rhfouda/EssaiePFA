"""
MedFlow — API Consultation
Routes : upload audio, transcription, résumé IA, sauvegarde
"""
from fastapi import APIRouter, UploadFile, File, HTTPException, Form
from pydantic import BaseModel
import os
import json
from supabase import create_client

from agents.summary_agent import process_consultation_audio
from agents.history_agent import analyze_patient_history

router = APIRouter()

supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_KEY")
)


# ============================================================
# POST /api/consultation/audio
# Upload audio + transcription + résumé IA en un seul appel
# ============================================================
@router.post("/audio")
async def upload_and_process_audio(
    audio: UploadFile = File(...),
    patient_id: str = Form(...),
    appointment_id: str = Form(None),
):
    """
    Reçoit le fichier audio de la consultation,
    le transcrit avec Whisper, génère un résumé avec Claude,
    sauvegarde tout en base et retourne le résumé.

    Usage frontend (FormData) :
        const formData = new FormData()
        formData.append('audio', audioBlob, 'consultation.webm')
        formData.append('patient_id', patientId)
        fetch('/api/consultation/audio', { method: 'POST', body: formData })
    """
    # 1. Récupérer les infos du patient
    patient_result = supabase.table("patients").select("*").eq("id", patient_id).single().execute()
    if not patient_result.data:
        raise HTTPException(status_code=404, detail="Patient introuvable")

    patient = patient_result.data
    from datetime import date
    age = (date.today() - patient["date_naissance"]) if patient.get("date_naissance") else None

    patient_info = {
        "nom": patient["nom"],
        "prenom": patient["prenom"],
        "age": age,
        "antecedents": patient.get("antecedents"),
        "allergies": patient.get("allergies", []),
        "groupe_sanguin": patient.get("groupe_sanguin"),
    }

    # 2. Upload du fichier audio vers Supabase Storage
    audio_bytes = await audio.read()
    storage_path = f"{patient_id}/{appointment_id or 'standalone'}/{audio.filename}"

    storage_result = supabase.storage.from_("audio-consultations").upload(
        path=storage_path,
        file=audio_bytes,
        file_options={"content-type": audio.content_type or "audio/webm"}
    )

    audio_url = supabase.storage.from_("audio-consultations").get_public_url(storage_path)

    # 3. Transcription + Résumé IA
    result = process_consultation_audio(
        audio_bytes=audio_bytes,
        filename=audio.filename,
        patient_info=patient_info
    )

    # 4. Sauvegarder la consultation en DB
    consultation_data = {
        "patient_id": patient_id,
        "appointment_id": appointment_id,
        "audio_url": audio_url,
        "transcription": result["transcription"],
        "resume_ia": result["resume_ia"],
    }

    consult_result = supabase.table("consultations").insert(consultation_data).execute()
    consultation_id = consult_result.data[0]["id"]

    # 5. Sauvegarder les médicaments prescrits (depuis le résumé IA)
    medicaments = result["resume_ia"].get("medicaments", []) or []
    if medicaments:
        prescriptions = [
            {
                "consultation_id": consultation_id,
                "patient_id": patient_id,
                "medicament": m.get("nom", ""),
                "dosage": m.get("dosage"),
                "frequence": m.get("frequence"),
                "duree": m.get("duree"),
            }
            for m in medicaments if m.get("nom")
        ]
        if prescriptions:
            supabase.table("prescriptions").insert(prescriptions).execute()

    # 6. Mettre à jour le statut du RDV
    if appointment_id:
        supabase.table("appointments").update({"statut": "terminé"}).eq("id", appointment_id).execute()

    return {
        "consultation_id": consultation_id,
        "transcription": result["transcription"],
        "resume_ia": result["resume_ia"],
        "audio_url": audio_url,
        "status": "success"
    }


# ============================================================
# GET /api/consultation/{patient_id}/history-briefing
# Analyse IA de l'historique avant une consultation
# ============================================================
@router.get("/{patient_id}/history-briefing")
def get_history_briefing(patient_id: str):
    """
    Retourne un briefing IA du dossier patient pour le médecin.
    À appeler à l'ouverture de la fiche patient.
    """
    # Récupérer patient
    patient = supabase.table("patients").select("*").eq("id", patient_id).single().execute().data
    if not patient:
        raise HTTPException(status_code=404, detail="Patient introuvable")

    # Récupérer consultations passées
    consultations = (
        supabase.table("consultations")
        .select("date_consultation, resume_ia")
        .eq("patient_id", patient_id)
        .order("date_consultation", desc=True)
        .limit(10)
        .execute()
        .data
    )

    # Récupérer prescriptions passées
    prescriptions = (
        supabase.table("prescriptions")
        .select("medicament, dosage, created_at")
        .eq("patient_id", patient_id)
        .order("created_at", desc=True)
        .limit(20)
        .execute()
        .data
    )

    # Calculer âge
    from datetime import date
    try:
        dob = date.fromisoformat(patient["date_naissance"])
        patient["age"] = (date.today() - dob).days // 365
    except Exception:
        patient["age"] = None

    briefing = analyze_patient_history(patient, consultations, prescriptions)
    return briefing


# ============================================================
# GET /api/consultation/{consultation_id}
# Récupérer une consultation (transcription + résumé)
# ============================================================
@router.get("/{consultation_id}")
def get_consultation(consultation_id: str):
    result = supabase.table("consultations").select("*").eq("id", consultation_id).single().execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="Consultation introuvable")
    return result.data
