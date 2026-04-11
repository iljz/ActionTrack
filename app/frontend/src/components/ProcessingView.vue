<template>
  <div class="processing-view">
    <div v-if="!error" class="processing-content">
      <div class="stage-info">
        <p class="stage-label">{{ stages[currentStage].label }}</p>
        <p class="stage-detail">{{ stages[currentStage].detail }}</p>
      </div>

      <div class="progress-track">
        <div
          class="progress-fill"
          :style="{ width: progressPercent + '%' }"
        ></div>
      </div>

      <div class="progress-meta">
        <span class="progress-pct">{{ Math.round(progressPercent) }}%</span>
        <span class="elapsed-time">{{ elapsedLabel }}</span>
      </div>

      <div class="stage-steps">
        <div
          v-for="(stage, i) in stages"
          :key="stage.key"
          class="stage-step"
          :class="{
            done: i < currentStage,
            active: i === currentStage,
            pending: i > currentStage,
          }"
        >
          <span class="step-icon">
            <span v-if="i < currentStage" class="check">✓</span>
            <span v-else-if="i === currentStage" class="dot-pulse"></span>
            <span v-else class="dot-empty"></span>
          </span>
          <span class="step-label">{{ stage.short }}</span>
        </div>
      </div>
    </div>

    <div v-if="error" class="error-content">
      <IconWarning class="error-icon" />
      <p class="error-message">{{ error }}</p>
      <div class="error-actions">
        <button class="retry-button" @click="handleRetry">Retry</button>
        <button class="back-button" @click="handleBack">Back to Settings</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import IconWarning from './icons/IconWarning.vue'
import { createLogger } from '../utils/logger.js'

const log = createLogger('ProcessingView')

const props = defineProps({
  processing: { type: Boolean, required: true },
  statusMessage: { type: String, default: '' },
  error: { type: String, default: null },
  file: { type: File, default: null },
  sport: { type: String, required: true },
  everyN: { type: Number, required: true },
  minConf: { type: Number, required: true },
  detectionMode: { type: String, default: null },
})

const emit = defineEmits(['complete', 'error', 'back'])

// ── Stage definitions ────────────────────────────────────────────────────────
// weight = approximate % of total processing time for that stage
const stages = [
  { key: 'upload',    short: 'Upload',       label: 'Uploading video',                    detail: 'Sending file to server…',                          weight: 5  },
  { key: 'detect',    short: 'Detection',    label: 'Detecting ball positions',            detail: 'Running ML model on sampled frames…',              weight: 70 },
  { key: 'filter',    short: 'Filtering',    label: 'Filtering & smoothing trajectory',    detail: 'Confidence filter → outlier rejection → median smoothing…', weight: 5  },
  { key: 'interp',    short: 'Interpolation',label: 'Interpolating camera path',           detail: 'Filling gaps and applying triangular smoothing…',  weight: 5  },
  { key: 'crop',      short: 'Cropping',     label: 'Generating 9:16 crop',                detail: 'Writing cropped output video frame by frame…',     weight: 13 },
  { key: 'finalize',  short: 'Done',         label: 'Finalizing',                          detail: 'Building response…',                               weight: 2  },
]

const currentStage = ref(0)
const stageProgress = ref(0) // 0–1 within current stage
const startTime = ref(0)
const elapsedMs = ref(0)
let timerInterval = null

// ── Computed ─────────────────────────────────────────────────────────────────
const progressPercent = computed(() => {
  let pct = 0
  for (let i = 0; i < currentStage.value; i++) {
    pct += stages[i].weight
  }
  pct += stages[currentStage.value].weight * stageProgress.value
  return Math.min(pct, 100)
})

const elapsedLabel = computed(() => {
  const s = Math.floor(elapsedMs.value / 1000)
  if (s < 60) return `${s}s`
  return `${Math.floor(s / 60)}m ${s % 60}s`
})

// ── Stage simulation ─────────────────────────────────────────────────────────
// After upload completes, we don't get per-stage progress from the backend.
// We simulate stage transitions based on estimated time proportions.
// The simulation pauses at 95% of the last real stage until the response arrives.

let simulationTimer = null
let responseReceived = false

function startSimulation() {
  // Start at stage 1 (detection) after upload finishes
  currentStage.value = 1
  stageProgress.value = 0
  responseReceived = false

  // Estimate total server time based on file size (rough: ~3s per MB)
  const fileSizeMB = (props.file?.size || 1_000_000) / (1024 * 1024)
  const estimatedServerMs = Math.max(5000, fileSizeMB * 3000)

  // Calculate ms per stage (stages 1–4, stage 5 is finalize)
  const serverStages = stages.slice(1, 5) // detect, filter, interp, crop
  const totalServerWeight = serverStages.reduce((s, st) => s + st.weight, 0)

  let accumulated = 0
  const stageTiming = serverStages.map((st) => {
    const ms = (st.weight / totalServerWeight) * estimatedServerMs
    accumulated += ms
    return { endMs: accumulated, stageIdx: stages.indexOf(st) }
  })

  const simStart = performance.now()

  simulationTimer = setInterval(() => {
    if (responseReceived) {
      // Jump to finalize
      currentStage.value = 5
      stageProgress.value = 1
      clearInterval(simulationTimer)
      return
    }

    const elapsed = performance.now() - simStart

    // Find which stage we should be in
    for (let i = stageTiming.length - 1; i >= 0; i--) {
      const prev = i > 0 ? stageTiming[i - 1].endMs : 0
      const end = stageTiming[i].endMs

      if (elapsed < end || i === stageTiming.length - 1) {
        if (elapsed >= prev) {
          currentStage.value = stageTiming[i].stageIdx
          const raw = (elapsed - prev) / (end - prev)
          // Cap at 95% so it doesn't look stuck at 100% waiting
          stageProgress.value = Math.min(raw, 0.95)

          if (i === stageTiming.length - 1 && elapsed >= end) {
            // Past estimate — hold at 95% of crop stage
            stageProgress.value = 0.95
          }
          break
        }
      }
    }
  }, 100)
}

function stopSimulation() {
  if (simulationTimer) {
    clearInterval(simulationTimer)
    simulationTimer = null
  }
}

// ── Processing ───────────────────────────────────────────────────────────────

async function processVideo() {
  log.info('processVideo() starting', {
    fileName: props.file?.name,
    sport: props.sport,
    everyN: props.everyN,
    minConf: props.minConf,
  })

  startTime.value = performance.now()
  currentStage.value = 0
  stageProgress.value = 0

  // Elapsed timer
  timerInterval = setInterval(() => {
    elapsedMs.value = performance.now() - startTime.value
  }, 250)

  try {
    const formData = new FormData()
    formData.append('video', props.file)
    formData.append('sport', props.sport)
    formData.append('every_n', props.everyN.toString())
    formData.append('min_conf', props.minConf.toString())
    if (props.detectionMode) {
      formData.append('detection_mode', props.detectionMode)
    }

    // Phase 1: Upload with real progress via XMLHttpRequest
    log.debug('Uploading via XHR for progress tracking')
    const data = await new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest()
      xhr.open('POST', '/api/process-with-stats')

      xhr.upload.addEventListener('progress', (e) => {
        if (e.lengthComputable) {
          stageProgress.value = e.loaded / e.total
          log.debug(`Upload progress: ${Math.round(stageProgress.value * 100)}%`)
        }
      })

      xhr.upload.addEventListener('load', () => {
        log.info('Upload complete, starting simulation for server processing')
        currentStage.value = 1
        stageProgress.value = 0
        startSimulation()
      })

      xhr.addEventListener('load', () => {
        responseReceived = true
        stopSimulation()

        const elapsed = ((performance.now() - startTime.value) / 1000).toFixed(1)
        log.info(`Response received in ${elapsed}s`, { status: xhr.status })

        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            resolve(JSON.parse(xhr.responseText))
          } catch {
            reject(new Error('Invalid JSON response'))
          }
        } else {
          let msg = `Server error: ${xhr.status}`
          try {
            const err = JSON.parse(xhr.responseText)
            if (err.error) msg = err.error
          } catch { /* ignore */ }
          reject(new Error(msg))
        }
      })

      xhr.addEventListener('error', () => {
        responseReceived = true
        stopSimulation()
        reject(new Error('Network error'))
      })

      xhr.addEventListener('abort', () => {
        responseReceived = true
        stopSimulation()
        reject(new Error('Request aborted'))
      })

      xhr.send(formData)
    })

    // Finalize
    currentStage.value = 5
    stageProgress.value = 1
    log.info('Processing complete', { job_id: data.job_id, stats: data.stats })
    emit('complete', data)
  } catch (err) {
    log.error('processVideo() failed', err.message)
    emit('error', err.message || 'Processing failed')
  } finally {
    clearInterval(timerInterval)
    stopSimulation()
  }
}

function handleRetry() {
  log.info('User retrying processing')
  emit('error', null)
  processVideo()
}

function handleBack() {
  log.info('User navigating back to settings')
  emit('back')
}

onMounted(() => {
  log.info('Mounted', { hasFile: !!props.file, hasError: !!props.error })
  if (props.file && !props.error) {
    processVideo()
  }
})

onUnmounted(() => {
  clearInterval(timerInterval)
  stopSimulation()
})
</script>

<style scoped>
.processing-view {
  max-width: 640px;
  margin: 4rem auto;
  padding: 2rem 1.5rem;
}

/* ── Active processing ──────────────────────────────────────────────────── */
.processing-content {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.stage-info {
  text-align: center;
}

.stage-label {
  font-size: 1.35rem;
  font-weight: 600;
  color: #fff;
  margin: 0 0 0.25rem 0;
}

.stage-detail {
  font-size: 0.85rem;
  color: #999;
  margin: 0;
}

/* ── Progress bar ───────────────────────────────────────────────────────── */
.progress-track {
  width: 100%;
  height: 8px;
  background: rgba(255, 255, 255, 0.08);
  border-radius: 4px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #00e5ff, #00b8d4);
  border-radius: 4px;
  transition: width 0.3s ease;
  box-shadow: 0 0 12px rgba(0, 229, 255, 0.4);
}

.progress-meta {
  display: flex;
  justify-content: space-between;
  font-size: 0.8rem;
  color: #888;
}

.progress-pct {
  color: #00e5ff;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.elapsed-time {
  font-variant-numeric: tabular-nums;
}

/* ── Stage steps ────────────────────────────────────────────────────────── */
.stage-steps {
  display: flex;
  justify-content: space-between;
  gap: 0.25rem;
  margin-top: 0.5rem;
}

.stage-step {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.35rem;
  flex: 1;
  min-width: 0;
}

.step-icon {
  width: 22px;
  height: 22px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.check {
  color: #00e5ff;
  font-size: 0.85rem;
  font-weight: 700;
}

.dot-empty {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.15);
}

.dot-pulse {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #00e5ff;
  animation: pulse 1.2s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.4; transform: scale(0.7); }
}

.step-label {
  font-size: 0.7rem;
  color: #666;
  text-align: center;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
  transition: color 0.3s;
}

.stage-step.done .step-label {
  color: #00e5ff;
}

.stage-step.active .step-label {
  color: #fff;
  font-weight: 600;
}

/* ── Error state ────────────────────────────────────────────────────────── */
.error-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1.5rem;
  text-align: center;
}

.error-icon {
  width: 4rem;
  height: 4rem;
  color: #ff6464;
  stroke-width: 1.5;
}

.error-message {
  font-size: 1.125rem;
  color: #ff6464;
  margin: 0;
  max-width: 400px;
}

.error-actions {
  display: flex;
  gap: 1rem;
  margin-top: 1rem;
}

.retry-button,
.back-button {
  padding: 0.75rem 1.5rem;
  font-size: 1rem;
  font-weight: 600;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.retry-button {
  color: #000;
  background: #00e5ff;
}

.retry-button:hover {
  background: #00d4ee;
  transform: translateY(-2px);
}

.back-button {
  color: #fff;
  background: rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.2);
}

.back-button:hover {
  background: rgba(255, 255, 255, 0.15);
  transform: translateY(-2px);
}

/* ── Responsive ─────────────────────────────────────────────────────────── */
@media (max-width: 768px) {
  .processing-view {
    margin: 2rem auto;
    padding: 1.5rem 1rem;
  }

  .stage-label {
    font-size: 1.15rem;
  }

  .stage-steps {
    flex-wrap: wrap;
    gap: 0.5rem;
  }

  .stage-step {
    flex: 0 0 auto;
    min-width: 60px;
  }

  .error-actions {
    flex-direction: column;
    width: 100%;
  }

  .retry-button,
  .back-button {
    width: 100%;
  }
}
</style>
