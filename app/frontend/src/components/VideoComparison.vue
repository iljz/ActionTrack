<template>
  <div class="video-comparison">
    <div class="video-container">
      <div class="video-wrapper original-wrapper">
        <p class="video-label">Original</p>
        <video
          ref="originalVideo"
          :src="inputVideoUrl"
          class="video-player"
          preload="auto"
          playsinline
          @click="togglePlay"
        ></video>
      </div>

      <div class="video-wrapper cropped-wrapper">
        <p class="video-label">Cropped 9:16</p>
        <video
          ref="croppedVideo"
          :src="outputVideoUrl"
          class="video-player"
          preload="auto"
          playsinline
          @click="togglePlay"
        ></video>
      </div>
    </div>

    <!-- Unified controls -->
    <div class="controls-bar">
      <button class="ctrl-btn play-btn" @click="togglePlay" :title="isPlaying ? 'Pause' : 'Play'">
        <svg v-if="!isPlaying" viewBox="0 0 24 24" fill="currentColor"><polygon points="5,3 19,12 5,21" /></svg>
        <svg v-else viewBox="0 0 24 24" fill="currentColor"><rect x="5" y="3" width="4" height="18" /><rect x="15" y="3" width="4" height="18" /></svg>
      </button>

      <span class="time-label">{{ formatTime(currentTime) }}</span>

      <input
        type="range"
        class="seek-bar"
        min="0"
        :max="duration"
        step="0.01"
        :value="currentTime"
        @input="handleSeek"
      />

      <span class="time-label">{{ formatTime(duration) }}</span>

      <div class="speed-controls">
        <button
          v-for="s in speeds"
          :key="s"
          class="speed-btn"
          :class="{ active: playbackRate === s }"
          @click="setSpeed(s)"
        >
          {{ s }}x
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'

defineProps({
  inputVideoUrl: { type: String, required: true },
  outputVideoUrl: { type: String, required: true },
})

const originalVideo = ref(null)
const croppedVideo = ref(null)

const isPlaying = ref(false)
const currentTime = ref(0)
const duration = ref(0)
const playbackRate = ref(1)
const speeds = [0.25, 0.5, 1, 1.5, 2]

let rafId = null

function startSyncLoop() {
  function tick() {
    const vid = originalVideo.value
    if (vid) {
      currentTime.value = vid.currentTime
      if (!vid.paused && !vid.ended) {
        isPlaying.value = true
      }
      const cropped = croppedVideo.value
      if (cropped && Math.abs(cropped.currentTime - vid.currentTime) > 0.1) {
        cropped.currentTime = vid.currentTime
      }
    }
    rafId = requestAnimationFrame(tick)
  }
  rafId = requestAnimationFrame(tick)
}

function stopSyncLoop() {
  if (rafId) {
    cancelAnimationFrame(rafId)
    rafId = null
  }
}

function togglePlay() {
  const orig = originalVideo.value
  const crop = croppedVideo.value
  if (!orig) return

  if (orig.paused || orig.ended) {
    orig.play().catch(() => {})
    crop?.play().catch(() => {})
    isPlaying.value = true
  } else {
    orig.pause()
    crop?.pause()
    isPlaying.value = false
  }
}

function handleSeek(e) {
  const t = parseFloat(e.target.value)
  const orig = originalVideo.value
  const crop = croppedVideo.value
  if (orig) orig.currentTime = t
  if (crop) crop.currentTime = t
  currentTime.value = t
}

function setSpeed(rate) {
  playbackRate.value = rate
  const orig = originalVideo.value
  const crop = croppedVideo.value
  if (orig) orig.playbackRate = rate
  if (crop) crop.playbackRate = rate
}

function formatTime(sec) {
  if (!sec || isNaN(sec)) return '0:00'
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

function onMetadataLoaded() {
  const vid = originalVideo.value
  if (vid && vid.duration && isFinite(vid.duration)) {
    duration.value = vid.duration
  }
}

function onVideoEnded() {
  isPlaying.value = false
  const crop = croppedVideo.value
  if (crop && !crop.paused) crop.pause()
}

onMounted(() => {
  const orig = originalVideo.value
  if (orig) {
    orig.addEventListener('loadedmetadata', onMetadataLoaded)
    orig.addEventListener('ended', onVideoEnded)
  }
  startSyncLoop()
})

onUnmounted(() => {
  stopSyncLoop()
  const orig = originalVideo.value
  if (orig) {
    orig.removeEventListener('loadedmetadata', onMetadataLoaded)
    orig.removeEventListener('ended', onVideoEnded)
  }
})
</script>

<style scoped>
.video-comparison {
  width: 100%;
  padding: 1rem;
}

.video-container {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 2rem;
  max-width: 1400px;
  margin: 0 auto;
  --cropped-height: min(75vh, 650px);
  --original-height: calc(var(--cropped-height) * 0.55);
}

.video-wrapper {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.original-wrapper {
  flex: 0 1 auto;
  height: calc(var(--original-height) + 2rem);
}

.cropped-wrapper {
  flex: 0 0 auto;
  height: calc(var(--cropped-height) + 2rem);
}

.video-label {
  font-size: 1rem;
  color: #00e5ff;
  font-weight: 600;
  margin: 0;
  text-align: center;
}

.original-wrapper .video-player {
  height: var(--original-height);
}

.cropped-wrapper .video-player {
  height: var(--cropped-height);
}

.video-player {
  width: auto;
  border-radius: 8px;
  background: #000;
  border: 1px solid rgba(255, 255, 255, 0.08);
  object-fit: contain;
  cursor: pointer;
}

/* ── Unified controls bar ─────────────────────────────────────────────── */
.controls-bar {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  max-width: 1400px;
  margin: 1rem auto 0;
  padding: 0.6rem 1rem;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 10px;
}

.ctrl-btn {
  background: none;
  border: none;
  color: #fff;
  cursor: pointer;
  padding: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.play-btn svg {
  width: 22px;
  height: 22px;
}

.play-btn:hover { color: #00e5ff; }

.time-label {
  font-size: 0.75rem;
  color: #999;
  font-variant-numeric: tabular-nums;
  min-width: 3ch;
  flex-shrink: 0;
  user-select: none;
}

.seek-bar {
  flex: 1;
  -webkit-appearance: none;
  appearance: none;
  height: 4px;
  background: rgba(255, 255, 255, 0.15);
  border-radius: 2px;
  outline: none;
  cursor: pointer;
}

.seek-bar::-webkit-slider-thumb {
  -webkit-appearance: none;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: #00e5ff;
  border: none;
  cursor: pointer;
  box-shadow: 0 0 6px rgba(0, 229, 255, 0.4);
}

.seek-bar::-moz-range-thumb {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: #00e5ff;
  border: none;
  cursor: pointer;
}

.speed-controls {
  display: flex;
  gap: 0.25rem;
  flex-shrink: 0;
}

.speed-btn {
  padding: 0.2rem 0.45rem;
  font-size: 0.7rem;
  font-weight: 600;
  color: #888;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.15s ease;
  font-variant-numeric: tabular-nums;
}

.speed-btn:hover {
  color: #ccc;
  border-color: rgba(255, 255, 255, 0.25);
}

.speed-btn.active {
  color: #00e5ff;
  border-color: rgba(0, 229, 255, 0.4);
  background: rgba(0, 229, 255, 0.1);
}

/* ── Responsive ───────────────────────────────────────────────────────── */
@media (max-width: 900px) {
  .video-container {
    flex-direction: column;
    align-items: center;
    --cropped-height: min(55vh, 450px);
    --original-height: min(30vh, 220px);
  }

  .video-wrapper {
    width: 100%;
    height: auto;
    align-items: center;
  }

  .original-wrapper .video-player,
  .cropped-wrapper .video-player {
    max-width: 100%;
  }

  .controls-bar {
    flex-wrap: wrap;
    gap: 0.5rem;
  }

  .speed-controls {
    width: 100%;
    justify-content: center;
  }
}
</style>
