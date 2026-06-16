"""
MedFlow — Agent de Résumé de Consultation
Pipeline : Enregistrement audio → Whisper (transcription) → Claude (résumé médical structuré)
"""
import json
import os
import tempfile
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

def transcribe_audio(audio_bytes: bytes, filename: str = "consultation.webm") -> str:
    # Groq accepte directement les bytes sous forme de tuple (nom, données)
    transcription = groq_client.audio.transcriptions.create(
      file=(filename, audio_bytes),
      model="whisper-large-v3",
      prompt="Consultation médicale en français. Vocabulaire médical possible.",
      response_format="text",
      language="fr"
    )
    return transcription


def transcribe_audio_from_path(audio_path: str) -> str:
    """Version alternative: transcription depuis un chemin de fichier."""
    with open(audio_path, "rb") as f:
        return transcribe_audio(f.read(), os.path.basename(audio_path))


# ============================================================
# ÉTAPE 2 : Résumé médical structuré (Claude)
# ============================================================

def generate_consultation_summary(transcription: str, patient_info: dict) -> dict:
    """
    Génère un résumé structuré de la consultation à partir de la transcription.

    Args:
        transcription: Texte brut de la consultation (issu de Whisper)
        patient_info: Infos du patient {nom, prenom, age, antecedents, allergies}

    Returns:
        dict: Résumé structuré JSON {diagnostic, medicaments, suivi, ...}
    """

    # Formater les infos patient pour le contexte    
    patient_context = "\n".join([f"{key}: {value}" for key, value in patient_info.items()])

    prompt = f"""Tu es un assistant médical qui analyse des transcriptions de consultations médicales. 
DOSSIER PATIENT :
{patient_context}

TRANSCRIPTION DE LA CONSULTATION :
\"\"\"
{transcription}
\"\"\"

Analyse cette consultation et génère un résumé médical structuré.

IMPORTANT :
- Ne jamais inventer d'informations non mentionnées dans la transcription
- Si une information est absente, mettre null
- Utiliser un vocabulaire médical précis mais compréhensible
- Identifier toutes les interactions médicamenteuses potentielles avec les médicaments déjà pris

Réponds UNIQUEMENT avec un JSON valide sans texte avant ou après :
{{
  "diagnostic": "Diagnostic principal posé par le médecin (string ou null)",
  "symptomes_rapportes": ["symptôme 1", "symptôme 2"],
  "examen_clinique": "Résultats de l'examen physique mentionnés (string ou null)",
  "tension_arterielle": "ex: 12/8 (string ou null)",
  "temperature": "ex: 37.8°C (string ou null)",
  "medicaments": [
    {{
      "nom": "nom commercial ou DCI",
      "dosage": "ex: 500mg",
      "frequence": "ex: 3 fois par jour",
      "duree": "ex: 7 jours",
      "voie": "orale | injectable | topique | autre"
    }}
  ],
  "examens_demandes": ["prise de sang", "radio thorax", ...],
  "suivi": "Instructions de suivi et date prochain RDV (string ou null)",
  "conseils_hygiene_vie": ["conseil 1", "conseil 2"],
  "notes_importantes": "Informations critiques à retenir (string ou null)",
  "alerte_interactions": "Alerte sur interactions médicamenteuses détectées (string ou null)"
}}"""

    response = groq_client.chat.completions.create(
        model="llama3-70b-8192", # Modèle très performant et gratuit
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"}, # Force l'IA à renvoyer un JSON parfait
        temperature=0.2
    )
    
    raw_json = response.choices[0].message.content
    return json.loads(raw_json)

# ============================================================
# PIPELINE COMPLET
# ============================================================

def process_consultation_audio(
    audio_bytes: bytes,
    filename: str,
    patient_info: dict
) -> dict:
    """
    Pipeline complet : audio binaire → transcription → résumé IA.

    Usage dans l'API FastAPI :
        result = process_consultation_audio(
            audio_bytes=await file.read(),
            filename=file.filename,
            patient_info={"nom": "Benali", "prenom": "Youssef", "age": 45, ...}
        )

    Returns:
        dict: {transcription, resume_ia, status}
    """
    print(f"🎙️  Transcription en cours ({filename})...")
    transcription = transcribe_audio(audio_bytes, filename)
    print(f"✅ Transcription terminée ({len(transcription)} caractères)")

    print("🤖 Génération du résumé IA...")
    resume = generate_consultation_summary(transcription, patient_info)
    print("✅ Résumé généré")

    return {
        "transcription": transcription,
        "resume_ia": resume,
        "status": "success",
    }
