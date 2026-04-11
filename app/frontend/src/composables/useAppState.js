// useAppState composable — centralized reactive state + actions
import { reactive } from 'vue'
import { createLogger } from '../utils/logger.js'

const log = createLogger('AppState')

const STEPS = [
  { key: 'upload',     label: 'Upload',     icon: 'upload' },
  { key: 'configure',  label: 'Configure',  icon: 'settings' },
  { key: 'processing', label: 'Processing', icon: 'clock' },
  { key: 'results',    label: 'Results',    icon: 'check' },
]

const state = reactive({
  // Workflow
  currentStep: 0,
  completedSteps: [],

  // Upload
  file: null,
  filePreviewUrl: null,

  // Settings
  sport: 'basketball',  // 'basketball' or 'football'
  detectionMode: null,  // 'local' or 'roboflow' — set by fetchConfig
  availableModes: [],   // populated from backend /api/config
  everyN: 3,
  minConf: 0.50,

  // Processing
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
})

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

  // Validate MIME type starts with "video/"
  if (!file.type.startsWith('video/')) {
    log.warn('File rejected — not a video MIME type', file.type)
    state.error = 'Only video files are accepted'
    return false
  }

  // Clear any previous error
  state.error = null

  // Revoke previous preview URL if it exists
  if (state.filePreviewUrl) {
    URL.revokeObjectURL(state.filePreviewUrl)
  }

  // Set file and create preview URL
  state.file = file
  state.filePreviewUrl = URL.createObjectURL(file)

  // Reset processing results
  resetResults()

  // Mark upload step as completed and advance to configure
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

  // Clamp everyN to integer range [1, 30]
  if (everyN !== undefined) {
    const value = Math.round(everyN)
    state.everyN = isNaN(value) ? 3 : Math.max(1, Math.min(30, value))
  }

  // Clamp minConf to float range [0, 1]
  if (minConf !== undefined) {
    state.minConf = isNaN(minConf) ? 0.5 : Math.max(0, Math.min(1, minConf))
  }

  // Update sport selection
  if (sport !== undefined && (sport === 'basketball' || sport === 'football')) {
    state.sport = sport
  }

  // Update detection mode (only if it's available)
  if (detectionMode !== undefined && state.availableModes.includes(detectionMode)) {
    state.detectionMode = detectionMode
  }

  log.debug('Settings after update', { sport: state.sport, everyN: state.everyN, minConf: state.minConf, detectionMode: state.detectionMode })
}

function goToStep(index) {
  log.debug('goToStep()', { requested: index, current: state.currentStep, processing: state.processing })

  // Block navigation if processing
  if (state.processing) {
    log.warn('Navigation blocked — processing in progress')
    return false
  }

  // Only allow navigation to completed steps or the next step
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

  // Mark configure step as completed
  if (!state.completedSteps.includes(1)) {
    state.completedSteps.push(1)
  }
}

function completeProcessing(data) {
  log.info('completeProcessing()', { job_id: data.job_id, stats: data.stats })

  // Atomic state update: set all fields in one operation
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

  // Mark processing and results steps as completed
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
    state.detectionMode = data.default_mode || state.availableModes[0] || null
    log.info('Config loaded', { availableModes: state.availableModes, detectionMode: state.detectionMode })
  } catch (err) {
    log.error('fetchConfig() failed', err.message)
    // Fallback: assume local only so the UI isn't broken
    state.availableModes = ['local']
    state.detectionMode = 'local'
  }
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
  }
}
