'use client'

/**
 * MedFlow — Composant AudioRecorder
 * Enregistre la séance médicale, upload vers l'API et affiche le résumé IA.
 *
 * Usage :
 *   <AudioRecorder patientId="uuid" appointmentId="uuid" />
 */

import { useState, useRef, useCallback } from 'react'

type ResumeIA = {
  diagnostic?: string
  symptomes_rapportes?: string[]
  medicaments?: Array<{ nom: string; dosage?: string; frequence?: string; duree?: string }>
  examens_demandes?: string[]
  suivi?: string
  notes_importantes?: string
  alerte_interactions?: string
}

type ConsultationResult = {
  consultation_id: string
  transcription: string
  resume_ia: ResumeIA
  audio_url: string
}

type Props = {
  patientId: string
  appointmentId?: string
  onComplete?: (result: ConsultationResult) => void
}

export default function AudioRecorder({ patientId, appointmentId, onComplete }: Props) {
  const [status, setStatus] = useState<'idle' | 'recording' | 'processing' | 'done' | 'error'>('idle')
  const [duration, setDuration] = useState(0)
  const [result, setResult] = useState<ConsultationResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [showTranscript, setShowTranscript] = useState(false)

  const mediaRecorder = useRef<MediaRecorder | null>(null)
  const chunks = useRef<Blob[]>([])
  const timerRef = useRef<NodeJS.Timeout | null>(null)

  const startRecording = useCallback(async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const recorder = new MediaRecorder(stream, { mimeType: 'audio/webm' })

      chunks.current = []
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.current.push(e.data)
      }

      recorder.start(1000) // Chunk toutes les secondes
      mediaRecorder.current = recorder
      setStatus('recording')
      setDuration(0)

      // Timer
      timerRef.current = setInterval(() => setDuration(d => d + 1), 1000)
    } catch (err) {
      setError("Impossible d'accéder au microphone. Vérifiez les permissions.")
      setStatus('error')
    }
  }, [])

  const stopRecording = useCallback(async () => {
    if (!mediaRecorder.current) return

    if (timerRef.current) clearInterval(timerRef.current)

    // Promesse qui résout quand l'enregistrement est finalisé
    const audioBlob = await new Promise<Blob>((resolve) => {
      mediaRecorder.current!.onstop = () => {
        const blob = new Blob(chunks.current, { type: 'audio/webm' })
        resolve(blob)
      }
      mediaRecorder.current!.stop()
      mediaRecorder.current!.stream.getTracks().forEach(t => t.stop())
    })

    setStatus('processing')

    // Upload vers l'API
    try {
      const formData = new FormData()
      formData.append('audio', audioBlob, 'consultation.webm')
      formData.append('patient_id', patientId)
      if (appointmentId) formData.append('appointment_id', appointmentId)

      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/api/consultation/audio`,
        { method: 'POST', body: formData }
      )

      if (!response.ok) {
        throw new Error(`Erreur API: ${response.status}`)
      }

      const data: ConsultationResult = await response.json()
      setResult(data)
      setStatus('done')
      onComplete?.(data)
    } catch (err) {
      console.error(err)
      setError("Erreur lors du traitement de l'audio. Veuillez réessayer.")
      setStatus('error')
    }
  }, [patientId, appointmentId, onComplete])

  const formatDuration = (s: number) => {
    const m = Math.floor(s / 60)
    const sec = s % 60
    return `${m}:${sec.toString().padStart(2, '0')}`
  }

  const reset = () => {
    setStatus('idle')
    setDuration(0)
    setResult(null)
    setError(null)
    setShowTranscript(false)
  }

  // ---- Rendu ----

  return (
    <div className="rounded-2xl border border-gray-200 dark:border-gray-700 p-6 space-y-4">
      <h2 className="text-lg font-semibold">Enregistrement de consultation</h2>

      {/* Contrôles */}
      {status === 'idle' && (
        <button
          onClick={startRecording}
          className="flex items-center gap-2 bg-red-500 hover:bg-red-600 text-white px-5 py-2.5 rounded-xl font-medium transition"
        >
          <span className="w-3 h-3 rounded-full bg-white animate-pulse" />
          Démarrer l'enregistrement
        </button>
      )}

      {status === 'recording' && (
        <div className="space-y-3">
          <div className="flex items-center gap-3">
            <span className="w-3 h-3 rounded-full bg-red-500 animate-pulse" />
            <span className="font-mono text-xl">{formatDuration(duration)}</span>
            <span className="text-sm text-gray-500">Enregistrement en cours...</span>
          </div>
          <button
            onClick={stopRecording}
            className="bg-gray-800 dark:bg-gray-100 text-white dark:text-gray-900 px-5 py-2.5 rounded-xl font-medium transition hover:opacity-90"
          >
            Arrêter et analyser
          </button>
        </div>
      )}

      {status === 'processing' && (
        <div className="flex items-center gap-3 text-gray-500">
          <div className="w-5 h-5 border-2 border-gray-300 border-t-blue-500 rounded-full animate-spin" />
          <span>Transcription et analyse IA en cours...</span>
        </div>
      )}

      {status === 'error' && (
        <div className="rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-4 text-red-700 dark:text-red-400">
          <p className="font-medium">Erreur</p>
          <p className="text-sm mt-1">{error}</p>
          <button onClick={reset} className="mt-2 text-sm underline">Réessayer</button>
        </div>
      )}

      {/* Résumé IA */}
      {status === 'done' && result && (
        <div className="space-y-4">
          <div className="flex items-center gap-2 text-green-600 dark:text-green-400 font-medium">
            <span>✓</span>
            <span>Consultation analysée avec succès</span>
          </div>

          {/* Diagnostic */}
          {result.resume_ia?.diagnostic && (
            <div className="rounded-xl bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 p-4">
              <p className="text-xs font-medium text-blue-600 dark:text-blue-400 mb-1">DIAGNOSTIC</p>
              <p className="font-medium">{result.resume_ia.diagnostic}</p>
            </div>
          )}

          {/* Alerte interactions */}
          {result.resume_ia?.alerte_interactions && (
            <div className="rounded-xl bg-amber-50 dark:bg-amber-900/20 border border-amber-300 dark:border-amber-700 p-4">
              <p className="text-xs font-medium text-amber-700 dark:text-amber-400 mb-1">⚠ ALERTE INTERACTIONS</p>
              <p className="text-sm">{result.resume_ia.alerte_interactions}</p>
            </div>
          )}

          {/* Médicaments */}
          {result.resume_ia?.medicaments && result.resume_ia.medicaments.length > 0 && (
            <div>
              <p className="text-sm font-medium text-gray-500 mb-2">Médicaments prescrits</p>
              <div className="space-y-2">
                {result.resume_ia.medicaments.map((m, i) => (
                  <div key={i} className="flex items-center gap-3 text-sm bg-gray-50 dark:bg-gray-800 rounded-lg px-3 py-2">
                    <span className="font-medium">{m.nom}</span>
                    {m.dosage && <span className="text-gray-500">{m.dosage}</span>}
                    {m.frequence && <span className="text-gray-400">— {m.frequence}</span>}
                    {m.duree && <span className="text-gray-400">pendant {m.duree}</span>}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Suivi */}
          {result.resume_ia?.suivi && (
            <div className="text-sm text-gray-600 dark:text-gray-300 border-l-2 border-gray-300 pl-3">
              <span className="font-medium">Suivi :</span> {result.resume_ia.suivi}
            </div>
          )}

          {/* Transcription (collapsible) */}
          <button
            onClick={() => setShowTranscript(t => !t)}
            className="text-sm text-gray-500 hover:text-gray-700 dark:hover:text-gray-300 underline"
          >
            {showTranscript ? 'Masquer' : 'Voir'} la transcription complète
          </button>

          {showTranscript && (
            <div className="bg-gray-50 dark:bg-gray-800 rounded-xl p-4 text-sm text-gray-600 dark:text-gray-300 max-h-48 overflow-y-auto leading-relaxed">
              {result.transcription}
            </div>
          )}

          <button
            onClick={reset}
            className="text-sm text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
          >
            Nouvelle consultation
          </button>
        </div>
      )}
    </div>
  )
}
