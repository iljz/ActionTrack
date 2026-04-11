<template>
  <div class="settings-panel">
    <h2 class="settings-title">Configure Detection Parameters</h2>

    <div class="settings-form">
      <div class="setting-group">
        <label class="setting-label">Detection Model</label>
        <p class="setting-description">
          {{ availableModes.length === 2
            ? 'Choose between the local YOLO model or the Roboflow cloud API.'
            : singleModeLabel }}
        </p>
        <div class="sport-toggle">
          <button
            class="sport-button"
            :class="{ active: detectionMode === 'local', locked: !availableModes.includes('local') }"
            :disabled="!availableModes.includes('local')"
            @click="handleModeChange('local')"
          >
            <span>Local Model</span>
            <span v-if="!availableModes.includes('local')" class="lock-badge">not loaded</span>
          </button>
          <button
            class="sport-button"
            :class="{ active: detectionMode === 'roboflow', locked: !availableModes.includes('roboflow') }"
            :disabled="!availableModes.includes('roboflow')"
            @click="handleModeChange('roboflow')"
          >
            <span>Roboflow API</span>
            <span v-if="!availableModes.includes('roboflow')" class="lock-badge">not loaded</span>
          </button>
        </div>
      </div>

      <div class="setting-group">
        <label class="setting-label">Sport</label>
        <p class="setting-description">
          Select the sport for optimized tracking algorithms.
        </p>
        <div class="sport-toggle">
          <button
            class="sport-button"
            :class="{ active: sport === 'basketball' }"
            @click="handleSportChange('basketball')"
          >
            <IconBasketball class="sport-icon" />
            <span>Basketball</span>
          </button>
          <button
            class="sport-button"
            :class="{ active: sport === 'football' }"
            @click="handleSportChange('football')"
          >
            <IconFootball class="sport-icon" />
            <span>Football</span>
          </button>
        </div>
      </div>

      <div class="setting-group">
        <label for="every-n" class="setting-label">Every N Frames</label>
        <p class="setting-description">
          Process every Nth frame to balance speed and accuracy. Lower values = slower but more thorough.
        </p>
        <input
          id="every-n"
          type="number"
          :value="everyN"
          @input="handleEveryNChange"
          min="1"
          max="30"
          step="1"
          class="setting-input"
        />
        <span class="setting-value">Current: {{ everyN }}</span>
      </div>

      <div class="setting-group">
        <label for="min-conf" class="setting-label">Minimum Confidence</label>
        <p class="setting-description">
          Minimum detection confidence threshold (0-1). Higher values = fewer false positives.
        </p>
        <input
          id="min-conf"
          type="number"
          :value="minConf"
          @input="handleMinConfChange"
          min="0"
          max="1"
          step="0.05"
          class="setting-input"
        />
        <span class="setting-value">Current: {{ minConf.toFixed(2) }}</span>
      </div>

      <button
        class="process-button"
        @click="handleProcess"
      >
        Process Video
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import IconBasketball from './icons/IconBasketball.vue'
import IconFootball from './icons/IconFootball.vue'

const props = defineProps({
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
  },
  detectionMode: {
    type: String,
    default: null
  },
  availableModes: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['update', 'process'])

const singleModeLabel = computed(() => {
  if (props.availableModes.length === 1) {
    const mode = props.availableModes[0]
    return mode === 'local'
      ? 'Only the local YOLO model is loaded. Set ROBOFLOW_API_KEY to enable cloud inference.'
      : 'Only the Roboflow cloud API is loaded. Set MODEL_PATH to enable local inference.'
  }
  return ''
})

function handleModeChange(mode) {
  emit('update', { detectionMode: mode })
}

function handleSportChange(newSport) {
  emit('update', { sport: newSport })
}

function handleEveryNChange(e) {
  emit('update', { everyN: parseInt(e.target.value) })
}

function handleMinConfChange(e) {
  emit('update', { minConf: parseFloat(e.target.value) })
}

function handleProcess() {
  emit('process')
}
</script>

<style scoped>
.settings-panel {
  max-width: 600px;
  margin: 2rem auto;
  padding: 1rem;
}

.settings-title {
  font-size: 1.5rem;
  color: #fff;
  margin-bottom: 2rem;
  text-align: center;
  font-weight: 600;
}

.settings-form {
  display: flex;
  flex-direction: column;
  gap: 2rem;
}

.setting-group {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding: 1.5rem;
  background: rgba(255, 255, 255, 0.02);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 8px;
}

.setting-label {
  font-size: 1rem;
  color: #00e5ff;
  font-weight: 600;
  margin: 0;
}

.setting-description {
  font-size: 0.875rem;
  color: #ccc;
  margin: 0;
  line-height: 1.4;
}

.setting-input {
  padding: 0.75rem;
  font-size: 1rem;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.15);
  border-radius: 6px;
  color: #fff;
  transition: all 0.2s ease;
}

.setting-input:hover {
  border-color: rgba(0, 229, 255, 0.3);
}

.setting-input:focus {
  outline: none;
  border-color: #00e5ff;
  box-shadow: 0 0 0 3px rgba(0, 229, 255, 0.1);
}

.setting-value {
  font-size: 0.875rem;
  color: #00e5ff;
  font-weight: 500;
}

.sport-toggle {
  display: flex;
  gap: 1rem;
}

.sport-button {
  flex: 1;
  padding: 0.75rem 1rem;
  font-size: 1rem;
  font-weight: 500;
  color: #ccc;
  background: rgba(255, 255, 255, 0.05);
  border: 2px solid rgba(255, 255, 255, 0.15);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
}

.sport-button:hover {
  border-color: rgba(0, 229, 255, 0.3);
  background: rgba(255, 255, 255, 0.08);
}

.sport-button.active {
  color: #000;
  background: #00e5ff;
  border-color: #00e5ff;
  box-shadow: 0 0 20px rgba(0, 229, 255, 0.3);
}

.sport-button.locked {
  opacity: 0.35;
  cursor: not-allowed;
  pointer-events: none;
}

.lock-badge {
  font-size: 0.65rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #888;
  background: rgba(255, 255, 255, 0.08);
  padding: 0.15rem 0.4rem;
  border-radius: 4px;
}

.sport-icon {
  width: 1.25rem;
  height: 1.25rem;
  stroke-width: 2;
}

.process-button {
  margin-top: 1rem;
  padding: 1rem 2rem;
  font-size: 1.125rem;
  font-weight: 600;
  color: #000;
  background: #00e5ff;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.process-button:hover {
  background: #00d4ee;
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 229, 255, 0.3);
}

.process-button:active {
  transform: translateY(0);
}

@media (max-width: 768px) {
  .settings-panel {
    padding: 0.5rem;
  }

  .settings-title {
    font-size: 1.25rem;
  }

  .setting-group {
    padding: 1rem;
  }
}
</style>
