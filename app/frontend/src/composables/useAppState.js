// useAppState composable — centralized reactive state + actions
import { reactive, watch } from 'vue'
import { createLogger } from '../utils/logger.js'

const log = createLogger('AppState')

const STORAGE_KEY = 'balltracker_state'

const STEPS = [
  { key: 'upload',     label: 'Upload',     icon: 'upload' },
  { key: 'configure',  label: 'Configure',  icon: 'settings' },
  { key: 'processing', label: 'Processing', icon: 'clock' },
  { key: 'results',    label: 'Results',    icon: 'check' },
]

// ── Persistence helpers ──────────────────────────────────────────────────────

// Fields that get saved to localStorage
const PERSISTED_KEYS = [
  'sport', 'detectionMode', 'everyN', 'minConf',           // settings
  'jobId', 'inputVideoUrl', 'outputVideoUrl',               // results refs
  'stats', 'detections', 'trajectory',                       // results data
  'currentStep', 'completedSteps',                           // workflow position
]

function loadPersistedState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    const saved = JSON.parse(raw)
    log.info('Restored persisted state', { jobId: saved.jobId, step: saved.currentStep })
    return saved
  } catch (e) {
    log.warn('Failed to load persisted state', e.message)
    return null
  }
}

function saveState(state) {
  try {
    const toSave = {}
    for (const key of PERSISTED_KEYS) {
      toSave[key] = state[key]
    }
    localStorage.setItem(STORAGE_KEY, JSON.stringify(toSave))
  } catch (e) {
    log.warn('Failed to persist state', e.message)
  }
}

function clearPersistedState() {
  try {
    localStorage.removeItem(STORAGE_KEY)
  } catch { /* ignore */ }
}

// ── Build initial state ──────────────────────────────────────────────────────

function buildInitialState() {
  const defaults = {
    // Workflow
    currentStep: 0,
    completedSteps: [],

    // Upload (never persisted — File objects can't be serialized)
    file: null,
    filePreviewUrl: null,

    // Settings
    sport: 'basketball',
    detectionMode: null,
    availableModes: [],
    everyN: 3,
    minConf: 0.50,

    // Processing (transient)
    processing: false,
    statusMessage: '',
    error: null,

    // Results
    jobId: null,
    inputVideoUrl: null,
    outputVideoUrl: null,
    stats: null,
    detections: null,
    trajectory: null,
  }

  const saved = loadPersistedState()
  if (!saved) return defaults

  // Merge saved values over defaults
  for (const key of PERSISTED_KEYS) {
    if (saved[key] !== undefined && saved[key] !== null) {
      defaults[key] = saved[key]
    }
  }

  // If we had results, stay on results step.
  // If we were mid-processing, fall back to configure (can't resume).
  if (defaults.currentStep === 2) {
    defaults.currentStep = 1
    defaults.processing = false
    defaults.statusMessage = ''
  }

  return defaults
}

const state = reactive(buildInitialState())

// ── Auto-save on changes ─────────────────────────────────────────────────────
// Debounced watcher — saves at most once per 500ms
let saveTimer = null
watch(
  () => PERSISTED_KEYS.map(k => state[k]),
  () => {
    if (saveTimer) clearTimeout(saveTimer)
    saveTimer = setTimeout(() => saveState(state), 500)
  },
  { deep: true }
)

// ── Actions ──────────────────────────────────────────────────────────────────

function resetResults() {
  log.debug('resetResults()')
  state.jobId = null
  state.inputVideoUrl = null
  state.outputVideoUrl = null
  state.stats = null
  state.detections = null
  state.trajectory = null
  state.error = null
}

function setFile(file) {
  log.info('setFile()', { name: file.name, size: file.size, type: file.type })

  if (!file.type.startsWith('video/')) {
    log.warn('File rejected — not a video MIME type', file.type)
    state.error = 'Only video files are accepted'
    return false
  }

  state.error = null

  if (state.filePreviewUrl) {
    URL.revokeObjectURL(state.filePreviewUrl)
  }

  state.file = file
  state.filePreviewUrl = URL.createObjectURL(file)

  resetResults()

  if (!state.completedSteps.includes(0)) {
    state.completedSteps.push(0)
  }
  state.currentStep = 1
  if (!state.completedSteps.includes(1)) {
    state.completedSteps.push(1)
  }

  log.debug('File accepted, advanced to step 1 (configure)')
  return true
}

function updateSettings({ everyN, minConf, sport, detectionMode }) {
  log.debug('updateSettings()', { everyN, minConf, sport, detectionMode })

  if (everyN !== undefined) {
    const value = Math.round(everyN)
    state.everyN = isNaN(value) ? 3 : Math.max(1, Math.min(30, value))
  }

  if (minConf !== undefined) {
    state.minConf = isNaN(minConf) ? 0.5 : Math.max(0, Math.min(1, minConf))
  }

  if (sport !== undefined && (sport === 'basketball' || sport === 'football')) {
    state.sport = sport
  }

  if (detectionMode !== undefined && state.availableModes.includes(detectionMode)) {
    state.detectionMode = detectionMode
  }

  log.debug('Settings after update', { sport: state.sport, everyN: state.everyN, minConf: state.minConf, detectionMode: state.detectionMode })
}

function goToStep(index) {
  log.debug('goToStep()', { requested: index, current: state.currentStep, processing: state.processing })

  if (state.processing) {
    log.warn('Navigation blocked — processing in progress')
    return false
  }

  const isCompleted = state.completedSteps.includes(index)
  const isNextStep = index === state.currentStep + 1

  if (isCompleted || isNextStep) {
    state.currentStep = index
    log.info(`Navigated to step ${index}`)
    return true
  }

  log.warn('Navigation denied — step not reachable', { index, completedSteps: [...state.completedSteps] })
  return false
}

function startProcessing() {
  log.info('startProcessing()', { sport: state.sport, everyN: state.everyN, minConf: state.minConf })
  state.processing = true
  state.error = null
  state.currentStep = 2
  state.statusMessage = 'Processing your video...'

  if (!state.completedSteps.includes(1)) {
    state.completedSteps.push(1)
  }
}

function completeProcessing(data) {
  log.info('completeProcessing()', { job_id: data.job_id, stats: data.stats })

  Object.assign(state, {
    jobId: data.job_id,
    stats: data.stats,
    detections: data.detections || [],
    trajectory: data.trajectory || [],
    inputVideoUrl: `/api/download/${data.job_id}/input`,
    outputVideoUrl: `/api/download/${data.job_id}/output`,
    processing: false,
    statusMessage: '',
    currentStep: 3
  })

  if (!state.completedSteps.includes(2)) {
    state.completedSteps.push(2)
  }
  if (!state.completedSteps.includes(3)) {
    state.completedSteps.push(3)
  }

  log.debug('Results ready', { inputVideoUrl: state.inputVideoUrl, outputVideoUrl: state.outputVideoUrl })
}

function setError(msg) {
  log.error('setError()', msg)
  state.error = msg
  state.processing = false
  state.statusMessage = ''
}

async function fetchConfig() {
  log.info('fetchConfig() — loading available detection modes from backend')
  try {
    const res = await fetch('/api/config')
    if (!res.ok) throw new Error(`Config fetch failed: ${res.status}`)
    const data = await res.json()
    state.availableModes = data.available_modes || []
    // Only override detectionMode if it wasn't restored or isn't valid
    if (!state.detectionMode || !state.availableModes.includes(state.detectionMode)) {
      state.detectionMode = data.default_mode || state.availableModes[0] || null
    }
    log.info('Config loaded', { availableModes: state.availableModes, detectionMode: state.detectionMode })
  } catch (err) {
    log.error('fetchConfig() failed', err.message)
    state.availableModes = ['local']
    if (!state.detectionMode) state.detectionMode = 'local'
  }
}

function startNewSession() {
  log.info('startNewSession() — clearing persisted state')
  clearPersistedState()

  // Reset everything except availableModes/detectionMode (those come from backend)
  Object.assign(state, {
    currentStep: 0,
    completedSteps: [],
    file: null,
    filePreviewUrl: null,
    processing: false,
    statusMessage: '',
    error: null,
    jobId: null,
    inputVideoUrl: null,
    outputVideoUrl: null,
    stats: null,
    detections: null,
    trajectory: null,
  })
}

export function useAppState() {
  return {
    state,
    STEPS,
    setFile,
    updateSettings,
    goToStep,
    startProcessing,
    completeProcessing,
    setError,
    resetResults,
    fetchConfig,
    startNewSession,
  }
}
