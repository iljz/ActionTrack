<template>
  <div class="stats-display">
    <h3 class="stats-title">Detection Statistics</h3>
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-label">Total Frames</div>
        <div class="stat-value">{{ stats.total_frames }}</div>
      </div>

      <div class="stat-card">
        <div class="stat-label">Frames Sampled</div>
        <div class="stat-value">{{ stats.frames_sampled }}</div>
      </div>

      <div class="stat-card">
        <div class="stat-label">Detections</div>
        <div class="stat-value">{{ stats.detections_count }}</div>
      </div>

      <div class="stat-card highlight">
        <div class="stat-label">Detection Rate</div>
        <div class="stat-value">{{ stats.detection_rate.toFixed(1) }}%</div>
      </div>

      <div class="stat-card">
        <div class="stat-label">Resolution</div>
        <div class="stat-value">{{ stats.video_width }} × {{ stats.video_height }}</div>
      </div>

      <div class="stat-card">
        <div class="stat-label">FPS</div>
        <div class="stat-value">{{ stats.fps.toFixed(1) }}</div>
      </div>

      <div class="stat-card">
        <div class="stat-label">Crop Width</div>
        <div class="stat-value">{{ stats.crop_width }}px</div>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  stats: {
    type: Object,
    required: true
  }
})
</script>

<style scoped>
.stats-display {
  max-width: 1400px;
  margin: 2rem auto;
  padding: 1rem;
}

.stats-title {
  font-size: 1.25rem;
  color: #fff;
  margin-bottom: 1.5rem;
  text-align: center;
  font-weight: 600;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 1rem;
}

.stat-card {
  padding: 1.5rem 1rem;
  background: rgba(255, 255, 255, 0.02);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 8px;
  text-align: center;
  transition: all 0.2s ease;
}

.stat-card:hover {
  background: rgba(255, 255, 255, 0.04);
  transform: translateY(-2px);
}

.stat-card.highlight {
  background: rgba(0, 229, 255, 0.1);
  border-color: rgba(0, 229, 255, 0.3);
}

.stat-card.highlight:hover {
  background: rgba(0, 229, 255, 0.15);
  box-shadow: 0 4px 12px rgba(0, 229, 255, 0.2);
}

.stat-label {
  font-size: 0.875rem;
  color: #ccc;
  margin-bottom: 0.5rem;
  font-weight: 500;
}

.stat-card.highlight .stat-label {
  color: #00e5ff;
}

.stat-value {
  font-size: 1.75rem;
  color: #fff;
  font-weight: 700;
}

.stat-card.highlight .stat-value {
  color: #00e5ff;
  font-size: 2rem;
}

@media (max-width: 768px) {
  .stats-grid {
    grid-template-columns: repeat(2, 1fr);
  }

  .stat-card {
    padding: 1rem 0.75rem;
  }

  .stat-value {
    font-size: 1.5rem;
  }

  .stat-card.highlight .stat-value {
    font-size: 1.75rem;
  }
}
</style>
