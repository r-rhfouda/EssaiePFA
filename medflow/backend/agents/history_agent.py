"""
MedFlow — Agent d'Analyse de l'Historique Patient
Génère un résumé intelligent du dossier patient avant chaque consultation.
Alerte sur les interactions médicamenteuses et patterns importants.
"""
import json
import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# alias for compatibility with existing usage in this module
client = groq_client


def analyze_patient_history(patient: dict, consultations: list, prescriptions: list) -> dict:
    """
    Analyse l'historique complet d'un patient et génère un briefing médical.

    Args:
        patient: Données du patient {nom, prenom, age, antecedents, allergies, groupe_sanguin}
        consultations: Liste des consultations passées [{date, diagnostic, resume_ia}]
        prescriptions: Liste des médicaments prescrits [{medicament, dosage, date, duree}]

    Returns:
        dict: {resume_dossier, medicaments_actuels, alertes, points_attention, derniere_visite}
    """

    # Formater l'historique pour le prompt
    consultations_text = ""
    if consultations:
        for i, c in enumerate(consultations[-10:], 1):  # 10 dernières max
            resume = c.get("resume_ia", {}) or {}
            consultations_text += f"""
Consultation {i} — {c.get('date_consultation', 'Date inconnue')[:10]}
  Diagnostic : {resume.get('diagnostic') or 'Non renseigné'}
  Médicaments : {', '.join([m.get('nom', '') for m in (resume.get('medicaments') or [])]) or 'Aucun'}
  Suivi : {resume.get('suivi') or 'Aucun'}
"""
    else:
        consultations_text = "Aucune consultation antérieure enregistrée."

    prescriptions_text = ""
    if prescriptions:
        recent = prescriptions[:15]  # 15 derniers médicaments
        for p in recent:
            prescriptions_text += f"- {p.get('medicament')} {p.get('dosage', '')} — {p.get('created_at', '')[:10]}\n"
    else:
        prescriptions_text = "Aucune prescription antérieure."

    prompt = f"""Tu es un assistant médical qui prépare un briefing pour le médecin avant une consultation.

DOSSIER PATIENT :
Nom : {patient.get('prenom')} {patient.get('nom')}
Âge : {patient.get('age', '?')} ans
Antécédents : {patient.get('antecedents') or 'Aucun renseigné'}
Allergies : {', '.join(patient.get('allergies', [])) or 'Aucune connue'}
Groupe sanguin : {patient.get('groupe_sanguin') or 'Non renseigné'}

HISTORIQUE DES CONSULTATIONS :
{consultations_text}

MÉDICAMENTS PRESCRITS (historique récent) :
{prescriptions_text}

Génère un briefing médical concis pour le médecin.

Réponds UNIQUEMENT avec un JSON valide :
{{
  "resume_dossier": "Résumé en 2-3 phrases du profil médical du patient",
  "medicaments_actuels": ["médicament 1 (dosage)", "médicament 2 (dosage)"],
  "alertes": [
    {{
      "niveau": "DANGER" | "ATTENTION" | "INFO",
      "message": "Description de l'alerte"
    }}
  ],
  "points_attention": ["point 1 à vérifier lors de cette consultation", "point 2"],
  "derniere_visite_resume": "Ce qui s'est passé lors de la dernière visite (1 phrase)",
  "suivi_recommande": "Ce que le médecin devrait vérifier en priorité"
}}

Alertes possibles : interactions médicamenteuses, allergies à risque, pathologies chroniques à surveiller,
absence de suivi sur longue période, médicaments pris depuis trop longtemps sans réévaluation."""

    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=800,
            messages=[{"role": "user", "content": prompt}],
        )

        raw = response.content[0].text.strip()
        if raw.startswith("```"):
            parts = raw.split("```")
            raw = parts[1] if len(parts) > 1 else raw
            if raw.startswith("json"):
                raw = raw[4:]

        return json.loads(raw.strip())

    except json.JSONDecodeError:
        return {
            "resume_dossier": "Dossier en cours de chargement.",
            "medicaments_actuels": [],
            "alertes": [],
            "points_attention": [],
            "derniere_visite_resume": None,
            "suivi_recommande": None,
        }
    except Exception as e:
        print(f"Erreur agent historique: {e}")
        raise
