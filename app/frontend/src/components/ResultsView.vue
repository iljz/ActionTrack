<template>
  <div class="results-view">
    <h2 class="results-title">Processing Complete</h2>

    <VideoComparison
      v-if="inputVideoUrl && outputVideoUrl"
      :inputVideoUrl="inputVideoUrl"
      :outputVideoUrl="outputVideoUrl"
    />

    <StatsDisplay
      v-if="stats"
      :stats="stats"
    />
  </div>
</template>

<script setup>
import { useAppState } from '../composables/useAppState.js'
import VideoComparison from './VideoComparison.vue'
import StatsDisplay from './StatsDisplay.vue'

const { state } = useAppState()

// Expose state values
const { inputVideoUrl, outputVideoUrl, stats } = state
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

@media (max-width: 768px) {
  .results-title {
    font-size: 1.5rem;
    margin: 1.5rem 0;
  }
}
</style>
