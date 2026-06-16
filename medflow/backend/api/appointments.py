"""
MedFlow — API Rendez-vous + Google Calendar
CRUD des rendez-vous + synchronisation Google Calendar
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
import os
from supabase import create_client
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from datetime import datetime, timedelta

router = APIRouter()
supabase = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_KEY"))


# ---- Schémas ----

class AppointmentCreate(BaseModel):
    patient_id: str
    date_rdv: str              # ISO format "2025-06-15T09:00:00"
    duree_minutes: int = 30
    motif: Optional[str] = None
    notes: Optional[str] = None

class AppointmentUpdate(BaseModel):
    date_rdv: Optional[str] = None
    statut: Optional[str] = None
    notes: Optional[str] = None


# ---- Routes ----

@router.get("/")
def list_appointments(date: str = None, patient_id: str = None):
    """
    Liste les rendez-vous.
    Filtres optionnels : date (YYYY-MM-DD) ou patient_id
    """
    query = (
        supabase.table("appointments")
        .select("*, patients(nom, prenom, telephone)")
        .order("date_rdv")
    )
    if date:
        # Filtrer par jour
        start = f"{date}T00:00:00"
        end = f"{date}T23:59:59"
        query = query.gte("date_rdv", start).lte("date_rdv", end)
    if patient_id:
        query = query.eq("patient_id", patient_id)

    return query.execute().data


@router.post("/")
def create_appointment(appt: AppointmentCreate, google_token: str = None):
    """
    Crée un RDV + le synchronise sur Google Calendar si un token est fourni.
    """
    # Récupérer le patient pour l'intitulé de l'événement Calendar
    patient = supabase.table("patients").select("nom, prenom, email").eq("id", appt.patient_id).single().execute().data
    if not patient:
        raise HTTPException(404, "Patient introuvable")

    # Créer en DB
    appt_data = appt.model_dump()
    result = supabase.table("appointments").insert(appt_data).execute()
    appointment = result.data[0]

    # Sync Google Calendar (optionnel, si token disponible)
    if google_token:
        try:
            google_event_id = create_google_calendar_event(
                token=google_token,
                summary=f"Consultation — {patient['prenom']} {patient['nom']}",
                description=appt.motif or "",
                start_datetime=appt.date_rdv,
                duration_minutes=appt.duree_minutes,
                attendee_email=patient.get("email"),
            )
            # Sauvegarder l'ID Google Calendar
            supabase.table("appointments").update({"google_event_id": google_event_id}).eq("id", appointment["id"]).execute()
            appointment["google_event_id"] = google_event_id
        except Exception as e:
            print(f"⚠️  Erreur Google Calendar (non bloquant): {e}")

    return appointment


@router.patch("/{appointment_id}")
def update_appointment(appointment_id: str, updates: AppointmentUpdate, google_token: str = None):
    data = {k: v for k, v in updates.model_dump().items() if v is not None}
    result = supabase.table("appointments").update(data).eq("id", appointment_id).execute()
    appt = result.data[0]

    # Mettre à jour Google Calendar si l'heure a changé
    if google_token and updates.date_rdv and appt.get("google_event_id"):
        try:
            update_google_calendar_event(
                token=google_token,
                event_id=appt["google_event_id"],
                start_datetime=updates.date_rdv,
            )
        except Exception as e:
            print(f"⚠️  Erreur mise à jour Google Calendar: {e}")

    return appt


@router.delete("/{appointment_id}")
def cancel_appointment(appointment_id: str, google_token: str = None):
    appt = supabase.table("appointments").select("google_event_id").eq("id", appointment_id).single().execute().data

    # Annuler (ne pas supprimer pour garder l'historique)
    supabase.table("appointments").update({"statut": "annulé"}).eq("id", appointment_id).execute()

    # Supprimer de Google Calendar
    if google_token and appt and appt.get("google_event_id"):
        try:
            delete_google_calendar_event(google_token, appt["google_event_id"])
        except Exception as e:
            print(f"⚠️  Erreur suppression Google Calendar: {e}")

    return {"status": "cancelled", "id": appointment_id}


# ---- Google Calendar helpers ----

def get_calendar_service(token: str):
    """Construit le service Google Calendar depuis un token OAuth."""
    creds = Credentials(token=token)
    return build("calendar", "v3", credentials=creds)


def create_google_calendar_event(
    token: str,
    summary: str,
    description: str,
    start_datetime: str,
    duration_minutes: int = 30,
    attendee_email: str = None,
) -> str:
    """Crée un événement sur Google Calendar. Retourne l'ID de l'événement."""
    service = get_calendar_service(token)

    start = datetime.fromisoformat(start_datetime)
    end = start + timedelta(minutes=duration_minutes)

    event_body = {
        "summary": summary,
        "description": description,
        "start": {"dateTime": start.isoformat(), "timeZone": "Africa/Casablanca"},
        "end": {"dateTime": end.isoformat(), "timeZone": "Africa/Casablanca"},
        "reminders": {
            "useDefault": False,
            "overrides": [
                {"method": "email", "minutes": 60},
                {"method": "popup", "minutes": 15},
            ],
        },
    }

    if attendee_email:
        event_body["attendees"] = [{"email": attendee_email}]

    event = service.events().insert(calendarId="primary", body=event_body, sendUpdates="all").execute()
    return event.get("id")


def update_google_calendar_event(token: str, event_id: str, start_datetime: str, duration_minutes: int = 30):
    service = get_calendar_service(token)
    start = datetime.fromisoformat(start_datetime)
    end = start + timedelta(minutes=duration_minutes)

    event = service.events().get(calendarId="primary", eventId=event_id).execute()
    event["start"] = {"dateTime": start.isoformat(), "timeZone": "Africa/Casablanca"}
    event["end"] = {"dateTime": end.isoformat(), "timeZone": "Africa/Casablanca"}

    service.events().update(calendarId="primary", eventId=event_id, body=event, sendUpdates="all").execute()


def delete_google_calendar_event(token: str, event_id: str):
    service = get_calendar_service(token)
    service.events().delete(calendarId="primary", eventId=event_id, sendUpdates="all").execute()
