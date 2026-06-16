'use client'

/**
 * MedFlow — Composant WaitingQueue (File d'attente)
 * Affiche la file d'attente en temps réel avec les priorités colorées.
 * Se met à jour automatiquement via Supabase Realtime.
 *
 * Usage :
 *   <WaitingQueue />
 */

import { useEffect, useState, useCallback } from 'react'
import { supabase, subscribeToQueue, type WaitingQueueRow } from '@/lib/supabase'

const PRIORITY_CONFIG = {
  URGENT: {
    label: 'URGENT',
    bg: 'bg-red-100 dark:bg-red-900/30',
    border: 'border-red-300 dark:border-red-700',
    badge: 'bg-red-500 text-white',
    dot: 'bg-red-500',
  },
  PRIORITAIRE: {
    label: 'PRIORITAIRE',
    bg: 'bg-amber-50 dark:bg-amber-900/20',
    border: 'border-amber-200 dark:border-amber-700',
    badge: 'bg-amber-400 text-white',
    dot: 'bg-amber-400',
  },
  NORMAL: {
    label: 'NORMAL',
    bg: 'bg-white dark:bg-gray-800',
    border: 'border-gray-200 dark:border-gray-700',
    badge: 'bg-gray-200 dark:bg-gray-600 text-gray-700 dark:text-gray-200',
    dot: 'bg-gray-300',
  },
}

function getAge(dateNaissance: string): number {
  const dob = new Date(dateNaissance)
  const today = new Date()
  return Math.floor((today.getTime() - dob.getTime()) / (1000 * 60 * 60 * 24 * 365))
}

function getWaitTime(arrivea: string): string {
  const diff = Math.floor((Date.now() - new Date(arrivea).getTime()) / 60000)
  if (diff < 1) return 'À l'instant'
  if (diff === 1) return '1 min'
  return `${diff} min`
}

export default function WaitingQueue() {
  const [queue, setQueue] = useState<WaitingQueueRow[]>([])
  const [loading, setLoading] = useState(true)
  const [callingId, setCallingId] = useState<string | null>(null)

  // Charger la file d'attente
  const loadQueue = useCallback(async () => {
    const { data } = await supabase
      .from('waiting_queue')
      .select('*, patients(nom, prenom, date_naissance)')
      .eq('statut', 'en_attente')
      .order('position')

    setQueue(data || [])
    setLoading(false)
  }, [])

  // Appeler un patient (passe en consultation)
  const callPatient = async (queueId: string, patientName: string) => {
    setCallingId(queueId)
    try {
      await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/patients/queue/${queueId}/call`,
        { method: 'PATCH' }
      )
      // La mise à jour sera reçue via Realtime
    } catch (err) {
      console.error(err)
    } finally {
      setCallingId(null)
    }
  }

  useEffect(() => {
    loadQueue()

    // Abonnement Realtime — mise à jour automatique sans recharger la page
    const channel = subscribeToQueue(() => {
      loadQueue() // Recharge la file à chaque changement
    })

    return () => {
      supabase.removeChannel(channel)
    }
  }, [loadQueue])

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="w-6 h-6 border-2 border-gray-300 border-t-blue-500 rounded-full animate-spin" />
      </div>
    )
  }

  return (
    <div className="space-y-3">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div>
          <h1 className="text-xl font-semibold">File d'attente</h1>
          <p className="text-sm text-gray-500">{queue.length} patient{queue.length !== 1 ? 's' : ''} en attente</p>
        </div>
        <div className="flex items-center gap-2 text-xs text-gray-400">
          <span className="w-2 h-2 rounded-full bg-green-400 animate-pulse" />
          Temps réel
        </div>
      </div>

      {/* Légende */}
      <div className="flex gap-3 mb-4">
        {(Object.keys(PRIORITY_CONFIG) as Array<keyof typeof PRIORITY_CONFIG>).map((p) => (
          <div key={p} className="flex items-center gap-1.5 text-xs text-gray-500">
            <span className={`w-2 h-2 rounded-full ${PRIORITY_CONFIG[p].dot}`} />
            {PRIORITY_CONFIG[p].label}
          </div>
        ))}
      </div>

      {/* File vide */}
      {queue.length === 0 && (
        <div className="text-center py-16 text-gray-400">
          <p className="text-4xl mb-3">🎉</p>
          <p className="font-medium">File d'attente vide</p>
          <p className="text-sm mt-1">Tous les patients ont été pris en charge</p>
        </div>
      )}

      {/* Patients */}
      {queue.map((entry) => {
        const config = PRIORITY_CONFIG[entry.priorite]
        const patient = entry.patients as { nom: string; prenom: string; date_naissance: string } | undefined
        const isCalling = callingId === entry.id

        return (
          <div
            key={entry.id}
            className={`flex items-center gap-4 border rounded-xl p-4 transition-all ${config.bg} ${config.border}`}
          >
            {/* Position */}
            <div className="w-8 h-8 rounded-full bg-white dark:bg-gray-700 border border-gray-200 dark:border-gray-600 flex items-center justify-center text-sm font-semibold text-gray-600 dark:text-gray-300 flex-shrink-0">
              {entry.position}
            </div>

            {/* Infos patient */}
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="font-medium">
                  {patient ? `${patient.prenom} ${patient.nom}` : 'Patient inconnu'}
                </span>
                <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${config.badge}`}>
                  {entry.priorite}
                </span>
                {patient?.date_naissance && (
                  <span className="text-xs text-gray-500">{getAge(patient.date_naissance)} ans</span>
                )}
              </div>
              {entry.raison_priorite && (
                <p className="text-sm text-gray-500 mt-0.5 truncate">{entry.raison_priorite}</p>
              )}
              <p className="text-xs text-gray-400 mt-0.5">Arrivé il y a {getWaitTime(entry.arrive_a)}</p>
            </div>

            {/* Bouton appeler */}
            <button
              onClick={() => callPatient(entry.id, patient ? `${patient.prenom} ${patient.nom}` : '')}
              disabled={isCalling}
              className="flex-shrink-0 bg-gray-900 dark:bg-white text-white dark:text-gray-900 text-sm px-4 py-2 rounded-lg font-medium hover:opacity-90 transition disabled:opacity-50"
            >
              {isCalling ? '...' : 'Appeler'}
            </button>
          </div>
        )
      })}
    </div>
  )
}
