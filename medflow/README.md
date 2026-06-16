# MedFlow — Système de gestion de patients IA

> Plateforme de gestion de cabinet médical avec agents IA intégrés : triage intelligent, transcription audio, résumé de consultations.

## Stack technique

| Couche | Technologie |
|--------|------------|
| Frontend | Next.js 14 (App Router) + TailwindCSS + shadcn/ui |
| Backend | FastAPI (Python 3.11+) |
| Base de données | PostgreSQL via Supabase |
| Auth + Storage | Supabase Auth + Supabase Storage |
| Agent triage | Claude API (claude-sonnet-4-6) |
| Transcription audio | OpenAI Whisper API |
| Résumé IA | Claude API (claude-sonnet-4-6) |
| Calendrier | Google Calendar API |
| Temps réel | Supabase Realtime |

## Fonctionnalités

- **Authentification** — Login / profil avec rôles (médecin, admin, secrétaire)
- **Rendez-vous** — CRUD + synchronisation Google Calendar bidirectionnelle
- **File d'attente intelligente** — Triage IA : urgences, femmes enceintes, personnes âgées
- **Consultation audio** — Enregistrement + transcription Whisper + résumé structuré Claude
- **Historique patient** — Médicaments, ordonnances, documents, suivi
- **Panel Admin** — Statistiques, gestion des utilisateurs

## Démarrage rapide

### 1. Cloner et setup

```bash
git clone <votre-repo> medflow
cd medflow
```

### 2. Supabase

1. Créer un projet sur [supabase.com](https://supabase.com)
2. Aller dans **SQL Editor** → coller le contenu de `database/schema.sql` → Run
3. Activer **Realtime** pour les tables `waiting_queue` et `appointments`
4. Créer un bucket `audio-consultations` et `documents-patients` dans **Storage**

### 3. Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local
# Remplir les variables dans .env.local
npm run dev
```

### 4. Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Remplir les variables dans .env
uvicorn main:app --reload --port 8000
```

## Variables d'environnement

### `frontend/.env.local`

```
NEXT_PUBLIC_SUPABASE_URL=https://xxx.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=eyJ...
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### `backend/.env`

```
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_SERVICE_KEY=eyJ...
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
GOOGLE_CLIENT_ID=xxx.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=GOCSPX-...
```

## Structure du projet

```
medflow/
├── frontend/          # Next.js 14
├── backend/           # FastAPI Python
├── database/          # Schéma SQL + migrations
└── docs/              # Documentation technique
```

## Agents IA

| Agent | Déclencheur | Modèle |
|-------|------------|--------|
| Triage Agent | Arrivée patient en salle d'attente | Claude Sonnet |
| Audio Summary Agent | Fin de consultation | Whisper → Claude Sonnet |
| Medical History Agent | Ouverture fiche patient | Claude Sonnet |

## Licence

Projet académique — BI&A End of Year Project
