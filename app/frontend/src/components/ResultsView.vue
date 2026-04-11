<template>
  <div class="results-view">
    <h2 class="results-title">Processing Complete</h2>

    <VideoComparison
      v-if="state.inputVideoUrl && state.outputVideoUrl"
      :inputVideoUrl="state.inputVideoUrl"
      :outputVideoUrl="state.outputVideoUrl"
    />

    <TrajectoryChart
      v-if="state.stats && (state.detections?.length || state.trajectory?.length)"
      :detections="state.detections"
      :trajectory="state.trajectory"
      :stats="state.stats"
    />

    <StatsDisplay
      v-if="state.stats"
      :stats="state.stats"
    />

    <div class="new-session">
      <button class="new-session-btn" @click="startNewSession">
        Process New Video
      </button>
    </div>
  </div>
</template>

<script setup>
import { useAppState } from '../composables/useAppState.js'
import VideoComparison from './VideoComparison.vue'
import TrajectoryChart from './TrajectoryChart.vue'
import StatsDisplay from './StatsDisplay.vue'

const { state, startNewSession } = useAppState()
</script>

<style scoped>
.results-view {
  width: 100%;
  padding: 1rem 0;
}

.results-title {
  font-size: 1.75rem;
  color: #fff;
  margin: 2rem 0;
  text-align: center;
  font-weight: 600;
}

.new-session {
  display: flex;
  justify-content: center;
  margin: 2rem 0 1rem;
}

.new-session-btn {
  padding: 0.75rem 2rem;
  font-size: 1rem;
  font-weight: 600;
  color: #fff;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.new-session-btn:hover {
  background: rgba(255, 255, 255, 0.12);
  border-color: rgba(0, 229, 255, 0.4);
  transform: translateY(-2px);
}

@media (max-width: 768px) {
  .results-title {
    font-size: 1.5rem;
    margin: 1.5rem 0;
  }
}
</style>
