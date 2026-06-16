"""
MedFlow — Agent de Triage Intelligent
Évalue la priorité d'un patient à son arrivée en salle d'attente.
Utilise Claude API pour analyser âge, symptômes, urgence.
"""
import json
from dotenv import load_dotenv
from groq import Groq
import os

load_dotenv()

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))


def evaluate_patient_priority(
    age: int,
    sexe: str,
    motif: str,
    symptomes: str,
    enceinte: bool = False,
    douleur_niveau: int = 0,
) -> dict:
    """
    Évalue la priorité d'un patient dans la file d'attente.

    Args:
        age: Âge du patient en années
        sexe: "M" ou "F"
        motif: Motif de la consultation
        symptomes: Description des symptômes par le patient
        enceinte: True si la patiente est enceinte
        douleur_niveau: Niveau de douleur de 0 (aucune) à 10 (maximale)

    Returns:
        dict: {priorite, raison, recommandation, alerte_medecin}
    """

    prompt = f"""Tu es un agent de triage médical dans un cabinet médical au Maroc.

Informations du patient qui vient d'arriver :
- Âge : {age} ans
- Sexe : {"Femme" if sexe == "F" else "Homme"}
- Femme enceinte : {"Oui" if enceinte else "Non"}
- Motif de visite : {motif}
- Symptômes décrits : {symptomes if symptomes else "Non précisé"}
- Niveau de douleur (0 = aucune, 10 = insupportable) : {douleur_niveau}/10

Critères de triage à appliquer :

URGENT (passe en premier absolument) :
- Douleur >= 8/10
- Douleur thoracique / difficulté respiratoire / perte de connaissance
- Saignement important ou traumatisme grave
- Enfant < 2 ans avec fièvre > 39°C
- AVC suspecté (trouble de la parole, paralysie faciale)
- Réaction allergique sévère

PRIORITAIRE (passe avant les cas normaux) :
- Femme enceinte (quelque soit le motif)
- Personne âgée de plus de 75 ans
- Douleur entre 5 et 7/10
- Enfant malade de moins de 12 ans
- Patient revenant pour suivi post-opératoire urgent
- Diabétique avec symptômes inhabituels

NORMAL :
- Consultation de routine
- Renouvellement d'ordonnance
- Bilan de santé
- Douleur légère < 5/10
- Résultats d'analyse

Réponds UNIQUEMENT avec un JSON valide, sans texte avant ou après :
{{
  "priorite": "URGENT" | "PRIORITAIRE" | "NORMAL",
  "raison": "Explication en 1 phrase courte (max 15 mots)",
  "recommandation": "Instruction ou conseil pour le patient (max 20 mots)",
  "alerte_medecin": true | false,
  "temps_attente_estime_minutes": nombre entier
}}"""

    try:
        response = groq_client.chat.completions.create(
            model="llama3-70b-8192",
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}],
        )

        raw = response.content[0].text.strip()
        # Nettoyer si Claude ajoute des backticks
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        result = json.loads(raw.strip())
        return result

    except json.JSONDecodeError as e:
        print(f"Erreur parsing JSON triage: {e}")
        # Fallback sécurisé si Claude ne répond pas en JSON
        return {
            "priorite": "NORMAL",
            "raison": "Évaluation automatique indisponible",
            "recommandation": "Veuillez patienter, le personnel va vous prendre en charge.",
            "alerte_medecin": False,
            "temps_attente_estime_minutes": 30,
        }
    except Exception as e:
        print(f"Erreur agent triage: {e}")
        raise


def compute_queue_position(priorite: str, current_queue: list[dict]) -> int:
    """
    Calcule la position dans la file d'attente.
    URGENT → devant tous les autres URGENT existants
    PRIORITAIRE → après les URGENT, avant les NORMAL
    NORMAL → en dernier

    Args:
        priorite: "URGENT", "PRIORITAIRE", ou "NORMAL"
        current_queue: Liste des patients en attente (avec champ "priorite")

    Returns:
        int: Position dans la file (1 = premier)
    """
    urgent_count = sum(1 for p in current_queue if p.get("priorite") == "URGENT")
    prioritaire_count = sum(1 for p in current_queue if p.get("priorite") == "PRIORITAIRE")

    if priorite == "URGENT":
        return urgent_count + 1
    elif priorite == "PRIORITAIRE":
        return urgent_count + prioritaire_count + 1
    else:
        return len(current_queue) + 1


def reorder_queue(queue: list[dict]) -> list[dict]:
    """
    Réorganise toute la file d'attente selon les priorités.
    Utile quand un nouveau patient URGENT arrive et rebat les cartes.

    Returns:
        Liste triée: URGENT d'abord, puis PRIORITAIRE, puis NORMAL
        À priorité égale, on garde l'ordre d'arrivée (arrive_a).
    """
    priority_order = {"URGENT": 0, "PRIORITAIRE": 1, "NORMAL": 2}

    sorted_queue = sorted(
        queue,
        key=lambda p: (priority_order.get(p.get("priorite", "NORMAL"), 2), p.get("arrive_a", ""))
    )

    # Réassigner les positions
    for i, patient in enumerate(sorted_queue):
        patient["position"] = i + 1

    return sorted_queue
