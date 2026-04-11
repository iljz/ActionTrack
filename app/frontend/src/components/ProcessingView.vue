<template>
  <div class="processing-view">
    <div v-if="processing && !error" class="processing-content">
      <div class="spinner"></div>
      <p class="status-message">{{ statusMessage }}</p>
    </div>

    <div v-if="error" class="error-content">
      <IconWarning class="error-icon" />
      <p class="error-message">{{ error }}</p>
      <div class="error-actions">
        <button class="retry-button" @click="handleRetry">
          Retry
        </button>
        <button class="back-button" @click="handleBack">
          Back to Settings
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import IconWarning from './icons/IconWarning.vue'
import { createLogger } from '../utils/logger.js'

const log = createLogger('ProcessingView')

const props = defineProps({
  processing: {
    type: Boolean,
    required: true
  },
  statusMessage: {
    type: String,
    default: ''
  },
  error: {
    type: String,
    default: null
  },
  file: {
    type: File,
    default: null
  },
  sport: {
    type: String,
    required: true
  },
  everyN: {
    type: Number,
    required: true
  },
  minConf: {
    type: Number,
    required: true
  }
})

const emit = defineEmits(['complete', 'error', 'back'])

onMounted(() => {
  log.info('Mounted', { hasFile: !!props.file, hasError: !!props.error })
  if (props.file && !props.error) {
    processVideo()
  }
})

async function processVideo() {
  log.info('processVideo() starting', {
    fileName: props.file?.name,
    sport: props.sport,
    everyN: props.everyN,
    minConf: props.minConf,
  })
  const startTime = performance.now()

  try {
    const formData = new FormData()
    formData.append('video', props.file)
    formData.append('sport', props.sport)
    formData.append('every_n', props.everyN.toString())
    formData.append('min_conf', props.minConf.toString())

    log.debug('Sending POST /api/process-with-stats')
    const response = await fetch('/api/process-with-stats', {
      method: 'POST',
      body: formData
    })

    const elapsed = ((performance.now() - startTime) / 1000).toFixed(1)
    log.info(`Response received in ${elapsed}s`, { status: response.status, ok: response.ok })

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}))
      log.error('Server returned error', { status: response.status, errorData })
      throw new Error(errorData.error || `Server error: ${response.status}`)
    }

    const data = await response.json()
    log.info('Processing complete', { job_id: data.job_id, detections: data.detections?.length, stats: data.stats })
    emit('complete', data)
  } catch (err) {
    log.error('processVideo() failed', err.message)
    emit('error', err.message || 'Processing failed')
  }
}

function handleRetry() {
  log.info('User retrying processing')
  emit('error', null) // Clear error
  processVideo()
}

function handleBack() {
  log.info('User navigating back to settings')
  emit('back')
}
</script>

<style scoped>
.processing-view {
  max-width: 600px;
  margin: 4rem auto;
  padding: 3rem 1rem;
  text-align: center;
}

.processing-content,
.error-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1.5rem;
}

.spinner {
  width: 60px;
  height: 60px;
  border: 4px solid rgba(255, 255, 255, 0.1);
  border-top-color: #00e5ff;
  border-radius: 50%;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.status-message {
  font-size: 1.25rem;
  color: #fff;
  font-weight: 500;
  margin: 0;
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

@media (max-width: 768px) {
  .processing-view {
    margin: 2rem auto;
    padding: 2rem 0.5rem;
  }

  .spinner {
    width: 50px;
    height: 50px;
  }

  .status-message {
    font-size: 1.125rem;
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
