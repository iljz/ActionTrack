<template>
  <div class="app">
    <header class="app-header">
      <h1 class="app-title">Ball Tracker</h1>
    </header>

    <WorkflowStepper
      :currentStep="state.currentStep"
      :completedSteps="state.completedSteps"
      :processing="state.processing"
      :STEPS="STEPS"
      @navigate="goToStep"
    />

    <main class="step-content">
      <!-- Step 0: Upload -->
      <UploadPanel
        v-if="state.currentStep === 0"
        :file="state.file"
        :filePreviewUrl="state.filePreviewUrl"
        :error="state.error"
        @fileSelected="handleFileSelected"
      />

      <!-- Step 1: Configure -->
      <SettingsPanel
        v-if="state.currentStep === 1"
        :sport="state.sport"
        :everyN="state.everyN"
        :minConf="state.minConf"
        :detectionMode="state.detectionMode"
        :availableModes="state.availableModes"
        @update="updateSettings"
        @process="startProcessing"
      />

      <!-- Step 2: Processing -->
      <ProcessingView
        v-if="state.currentStep === 2"
        :processing="state.processing"
        :statusMessage="state.statusMessage"
        :error="state.error"
        :file="state.file"
        :sport="state.sport"
        :everyN="state.everyN"
        :minConf="state.minConf"
        :detectionMode="state.detectionMode"
        @complete="handleProcessingComplete"
        @error="setError"
        @back="goToStep(1)"
      />

      <!-- Step 3: Results -->
      <ResultsView v-if="state.currentStep === 3" />
    </main>
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import { useAppState } from './composables/useAppState.js'
import WorkflowStepper from './components/WorkflowStepper.vue'
import UploadPanel from './components/UploadPanel.vue'
import SettingsPanel from './components/SettingsPanel.vue'
import ProcessingView from './components/ProcessingView.vue'
import ResultsView from './components/ResultsView.vue'

const {
  state,
  STEPS,
  setFile,
  updateSettings,
  goToStep,
  startProcessing,
  completeProcessing,
  setError,
  fetchConfig,
} = useAppState()

onMounted(() => {
  fetchConfig()
})

function handleFileSelected(file) {
  setFile(file)
}

function handleProcessingComplete(data) {
  completeProcessing(data)
}
</script>

<style>
/* Import Inter font from Google Fonts */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

/* Global styles */
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  background: #0a0a0a;
  color: #fff;
  min-height: 100vh;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

#app {
  width: 100%;
  min-height: 100vh;
}
</style>

<style scoped>
.app {
  min-height: 100vh;
  width: 100%;
  display: flex;
  flex-direction: column;
}

.app-header {
  background: rgba(255, 255, 255, 0.02);
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  padding: 1.5rem 2rem;
}

.app-title {
  font-size: 2rem;
  font-weight: 700;
  color: #fff;
  text-align: center;
  margin: 0;
}

.step-content {
  flex: 1;
  width: 100%;
  max-width: 1600px;
  margin: 0 auto;
  padding: 0 1rem 2rem 1rem;
}

@media (max-width: 768px) {
  .app-header {
    padding: 1rem 1.5rem;
  }

  .app-title {
    font-size: 1.5rem;
  }

  .step-content {
    padding: 0 0.5rem 1rem 0.5rem;
  }
}
</style>
