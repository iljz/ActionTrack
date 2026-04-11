<template>
  <div class="video-comparison">
    <div class="video-container">
      <div class="video-wrapper">
        <p class="video-label">Original</p>
        <video
          ref="originalVideo"
          :src="inputVideoUrl"
          controls
          class="video-player"
          @play="syncPlay('original')"
          @pause="syncPause('original')"
          @seeked="syncSeek('original')"
        ></video>
      </div>

      <div class="video-wrapper">
        <p class="video-label">Cropped 9:16</p>
        <video
          ref="croppedVideo"
          :src="outputVideoUrl"
          controls
          class="video-player"
          @play="syncPlay('cropped')"
          @pause="syncPause('cropped')"
          @seeked="syncSeek('cropped')"
        ></video>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'

defineProps({
  inputVideoUrl: {
    type: String,
    required: true
  },
  outputVideoUrl: {
    type: String,
    required: true
  }
})

const originalVideo = ref(null)
const croppedVideo = ref(null)
let isSyncing = false

function syncPlay(source) {
  if (isSyncing) return
  isSyncing = true

  const targetVideo = source === 'original' ? croppedVideo.value : originalVideo.value
  if (targetVideo && targetVideo.paused) {
    targetVideo.play().catch(() => {})
  }

  isSyncing = false
}

function syncPause(source) {
  if (isSyncing) return
  isSyncing = true

  const targetVideo = source === 'original' ? croppedVideo.value : originalVideo.value
  if (targetVideo && !targetVideo.paused) {
    targetVideo.pause()
  }

  isSyncing = false
}

function syncSeek(source) {
  if (isSyncing) return
  isSyncing = true

  const sourceVideo = source === 'original' ? originalVideo.value : croppedVideo.value
  const targetVideo = source === 'original' ? croppedVideo.value : originalVideo.value

  if (sourceVideo && targetVideo) {
    targetVideo.currentTime = sourceVideo.currentTime
  }

  isSyncing = false
}
</script>

<style scoped>
.video-comparison {
  width: 100%;
  padding: 1rem;
}

.video-container {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 2rem;
  max-width: 1400px;
  margin: 0 auto;
}

.video-wrapper {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.video-label {
  font-size: 1rem;
  color: #00e5ff;
  font-weight: 600;
  margin: 0;
  text-align: center;
}

.video-player {
  width: 100%;
  height: auto;
  border-radius: 8px;
  background: #000;
  border: 1px solid rgba(255, 255, 255, 0.08);
}

@media (max-width: 900px) {
  .video-container {
    grid-template-columns: 1fr;
    gap: 2rem;
  }
}
</style>
