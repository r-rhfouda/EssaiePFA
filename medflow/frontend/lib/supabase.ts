// MedFlow — Configuration Supabase pour Next.js
// Usage : import { supabase } from '@/lib/supabase'

import { createClientComponentClient, createServerComponentClient } from '@supabase/auth-helpers-nextjs'
import { cookies } from 'next/headers'

// Types générés depuis le schéma DB
export type PatientRow = {
  id: string
  nom: string
  prenom: string
  date_naissance: string
  email?: string
  telephone?: string
  adresse?: string
  groupe_sanguin?: string
  allergies?: string[]
  antecedents?: string
  created_at: string
}

export type AppointmentRow = {
  id: string
  patient_id: string
  date_rdv: string
  duree_minutes: number
  motif?: string
  statut: 'confirmé' | 'annulé' | 'terminé' | 'en_attente'
  google_event_id?: string
  created_at: string
}

export type WaitingQueueRow = {
  id: string
  patient_id: string
  appointment_id?: string
  priorite: 'URGENT' | 'PRIORITAIRE' | 'NORMAL'
  raison_priorite?: string
  position: number
  arrive_a: string
  appele_a?: string
  statut: 'en_attente' | 'en_consultation' | 'termine'
  patients?: { nom: string; prenom: string; date_naissance: string }
}

export type ConsultationRow = {
  id: string
  patient_id: string
  appointment_id?: string
  audio_url?: string
  transcription?: string
  resume_ia?: {
    diagnostic?: string
    symptomes_rapportes?: string[]
    examen_clinique?: string
    tension_arterielle?: string
    temperature?: string
    medicaments?: Array<{
      nom: string
      dosage?: string
      frequence?: string
      duree?: string
    }>
    examens_demandes?: string[]
    suivi?: string
    conseils_hygiene_vie?: string[]
    notes_importantes?: string
    alerte_interactions?: string
  }
  date_consultation: string
}

// ============================================================
// Client côté navigateur (Client Components)
// ============================================================
// Usage : const supabase = createBrowserClient()
export const createBrowserClient = () => createClientComponentClient()

// ============================================================
// Client côté serveur (Server Components, Route Handlers)
// ============================================================
export const createServerClient = () =>
  createServerComponentClient({ cookies })

// ============================================================
// Instance globale pour les composants clients
// (importer directement dans les composants)
// ============================================================
export const supabase = createClientComponentClient()

// ============================================================
// Helpers File d'attente avec Realtime
// ============================================================

/**
 * S'abonner aux changements de la file d'attente en temps réel.
 * Utiliser dans useEffect sur la page waiting-room.
 *
 * @example
 * useEffect(() => {
 *   const sub = subscribeToQueue((payload) => {
 *     setQueue(prev => updateQueueFromPayload(prev, payload))
 *   })
 *   return () => { supabase.removeChannel(sub) }
 * }, [])
 */
export function subscribeToQueue(callback: (payload: unknown) => void) {
  return supabase
    .channel('waiting_queue_changes')
    .on('postgres_changes', { event: '*', schema: 'public', table: 'waiting_queue' }, callback)
    .subscribe()
}

// ============================================================
// Helpers Auth
// ============================================================

export async function getCurrentUser() {
  const { data: { user } } = await supabase.auth.getUser()
  return user
}

export async function getUserProfile() {
  const user = await getCurrentUser()
  if (!user) return null
  const { data } = await supabase.from('profiles').select('*').eq('id', user.id).single()
  return data
}

export async function signOut() {
  await supabase.auth.signOut()
  window.location.href = '/login'
}
