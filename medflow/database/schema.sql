-- ============================================================
-- MedFlow — Schéma de base de données PostgreSQL
-- À coller dans : Supabase → SQL Editor → Run
-- ============================================================

-- Extension UUID
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================
-- TABLE : profiles (extension de auth.users Supabase)
-- ============================================================
CREATE TABLE IF NOT EXISTS profiles (
    id          UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email       TEXT NOT NULL,
    nom         TEXT NOT NULL,
    prenom      TEXT NOT NULL,
    role        TEXT NOT NULL DEFAULT 'doctor'
                    CHECK (role IN ('admin', 'doctor', 'receptionist')),
    avatar_url  TEXT,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- Trigger : création automatique du profil à l'inscription
CREATE OR REPLACE FUNCTION handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.profiles (id, email, nom, prenom)
    VALUES (
        NEW.id,
        NEW.email,
        COALESCE(NEW.raw_user_meta_data->>'nom', 'Nouveau'),
        COALESCE(NEW.raw_user_meta_data->>'prenom', 'Utilisateur')
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION handle_new_user();

-- ============================================================
-- TABLE : patients
-- ============================================================
CREATE TABLE IF NOT EXISTS patients (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    nom             TEXT NOT NULL,
    prenom          TEXT NOT NULL,
    date_naissance  DATE NOT NULL,
    email           TEXT,
    telephone       TEXT,
    adresse         TEXT,
    groupe_sanguin  TEXT CHECK (groupe_sanguin IN ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
    allergies       TEXT[] DEFAULT '{}',
    antecedents     TEXT,
    medecin_id      UUID REFERENCES profiles(id),
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Trigger updated_at
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN NEW.updated_at = NOW(); RETURN NEW; END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER patients_updated_at
    BEFORE UPDATE ON patients
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

-- ============================================================
-- TABLE : appointments (rendez-vous)
-- ============================================================
CREATE TABLE IF NOT EXISTS appointments (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id          UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    doctor_id           UUID REFERENCES profiles(id),
    date_rdv            TIMESTAMPTZ NOT NULL,
    duree_minutes       INTEGER DEFAULT 30,
    motif               TEXT,
    statut              TEXT DEFAULT 'confirmé'
                            CHECK (statut IN ('confirmé','annulé','terminé','en_attente')),
    google_event_id     TEXT,           -- ID événement Google Calendar
    google_meet_link    TEXT,           -- Lien Meet si téléconsultation
    notes               TEXT,
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- TABLE : waiting_queue (file d'attente)
-- ============================================================
CREATE TABLE IF NOT EXISTS waiting_queue (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id          UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    appointment_id      UUID REFERENCES appointments(id),
    priorite            TEXT DEFAULT 'NORMAL'
                            CHECK (priorite IN ('URGENT','PRIORITAIRE','NORMAL')),
    raison_priorite     TEXT,           -- Explication de l'agent triage
    position            INTEGER,        -- Position dans la file
    arrive_a            TIMESTAMPTZ DEFAULT NOW(),
    appele_a            TIMESTAMPTZ,
    statut              TEXT DEFAULT 'en_attente'
                            CHECK (statut IN ('en_attente','en_consultation','termine'))
);

-- ============================================================
-- TABLE : consultations
-- ============================================================
CREATE TABLE IF NOT EXISTS consultations (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    appointment_id      UUID REFERENCES appointments(id),
    patient_id          UUID NOT NULL REFERENCES patients(id),
    doctor_id           UUID REFERENCES profiles(id),
    audio_url           TEXT,           -- URL Supabase Storage
    transcription       TEXT,           -- Texte Whisper
    resume_ia           JSONB,          -- Résumé structuré Claude
    -- resume_ia format:
    -- {
    --   "diagnostic": "...",
    --   "symptomes_rapportes": [...],
    --   "examen_clinique": "...",
    --   "medicaments": [{nom, dosage, frequence, duree}],
    --   "examens_demandes": [...],
    --   "suivi": "...",
    --   "notes_importantes": "...",
    --   "alerte_interactions": null | "..."
    -- }
    date_consultation   TIMESTAMPTZ DEFAULT NOW(),
    duree_secondes      INTEGER,
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- TABLE : prescriptions (médicaments prescrits)
-- ============================================================
CREATE TABLE IF NOT EXISTS prescriptions (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    consultation_id     UUID REFERENCES consultations(id) ON DELETE CASCADE,
    patient_id          UUID NOT NULL REFERENCES patients(id),
    medicament          TEXT NOT NULL,
    dosage              TEXT,
    frequence           TEXT,
    duree               TEXT,
    notes               TEXT,
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- TABLE : documents (fichiers patients)
-- ============================================================
CREATE TABLE IF NOT EXISTS documents (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    patient_id          UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    consultation_id     UUID REFERENCES consultations(id),
    type                TEXT CHECK (type IN ('ordonnance','analyse','radiologie','certificat','autre')),
    nom                 TEXT NOT NULL,
    url                 TEXT NOT NULL,  -- URL Supabase Storage
    taille_bytes        INTEGER,
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- ROW LEVEL SECURITY (RLS)
-- ============================================================
ALTER TABLE profiles       ENABLE ROW LEVEL SECURITY;
ALTER TABLE patients       ENABLE ROW LEVEL SECURITY;
ALTER TABLE appointments   ENABLE ROW LEVEL SECURITY;
ALTER TABLE waiting_queue  ENABLE ROW LEVEL SECURITY;
ALTER TABLE consultations  ENABLE ROW LEVEL SECURITY;
ALTER TABLE prescriptions  ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents      ENABLE ROW LEVEL SECURITY;

-- Politique simple MVP : tout utilisateur authentifié peut tout faire
-- (Affiner en production avec des politiques par rôle)
CREATE POLICY "auth_all" ON profiles       FOR ALL USING (auth.role() = 'authenticated');
CREATE POLICY "auth_all" ON patients       FOR ALL USING (auth.role() = 'authenticated');
CREATE POLICY "auth_all" ON appointments   FOR ALL USING (auth.role() = 'authenticated');
CREATE POLICY "auth_all" ON waiting_queue  FOR ALL USING (auth.role() = 'authenticated');
CREATE POLICY "auth_all" ON consultations  FOR ALL USING (auth.role() = 'authenticated');
CREATE POLICY "auth_all" ON prescriptions  FOR ALL USING (auth.role() = 'authenticated');
CREATE POLICY "auth_all" ON documents      FOR ALL USING (auth.role() = 'authenticated');

-- ============================================================
-- REALTIME (mises à jour en temps réel)
-- ============================================================
-- Active le realtime pour la file d'attente et les RDV
ALTER PUBLICATION supabase_realtime ADD TABLE waiting_queue;
ALTER PUBLICATION supabase_realtime ADD TABLE appointments;

-- ============================================================
-- INDEX (performance)
-- ============================================================
CREATE INDEX IF NOT EXISTS idx_appointments_patient    ON appointments(patient_id);
CREATE INDEX IF NOT EXISTS idx_appointments_date       ON appointments(date_rdv);
CREATE INDEX IF NOT EXISTS idx_waiting_statut          ON waiting_queue(statut);
CREATE INDEX IF NOT EXISTS idx_consultations_patient   ON consultations(patient_id);
CREATE INDEX IF NOT EXISTS idx_prescriptions_patient   ON prescriptions(patient_id);
CREATE INDEX IF NOT EXISTS idx_documents_patient       ON documents(patient_id);

-- ============================================================
-- DONNÉES DE TEST (optionnel, commenter en production)
-- ============================================================
-- INSERT INTO patients (nom, prenom, date_naissance, telephone, groupe_sanguin)
-- VALUES
--   ('Benali', 'Youssef', '1985-03-15', '+212600000001', 'O+'),
--   ('Amrani', 'Fatima', '1992-07-22', '+212600000002', 'A+'),
--   ('El Idrissi', 'Mohamed', '1945-11-08', '+212600000003', 'B+');
