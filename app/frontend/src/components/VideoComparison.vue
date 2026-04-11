<template>
  <div class="video-comparison">
    <div class="video-container">
      <div class="video-wrapper original-wrapper">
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

      <div class="video-wrapper cropped-wrapper">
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
  display: flex;
  align-items: flex-start;
  justify-content: center;
  gap: 2rem;
  max-width: 1400px;
  margin: 0 auto;
  /* Both columns share the same fixed height */
  --video-height: min(70vh, 600px);
}

.video-wrapper {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  height: calc(var(--video-height) + 2rem); /* video + label */
}

.original-wrapper {
  /* 16:9 video at the shared height → width = height * 16/9 */
  flex: 0 1 auto;
}

.cropped-wrapper {
  /* 9:16 video at the shared height → width = height * 9/16 */
  flex: 0 0 auto;
}

.video-label {
  font-size: 1rem;
  color: #00e5ff;
  font-weight: 600;
  margin: 0;
  text-align: center;
}

.video-player {
  height: var(--video-height);
  width: auto;
  border-radius: 8px;
  background: #000;
  border: 1px solid rgba(255, 255, 255, 0.08);
  object-fit: contain;
}

@media (max-width: 900px) {
  .video-container {
    flex-direction: column;
    align-items: center;
    --video-height: min(50vh, 400px);
  }

  .video-wrapper {
    width: 100%;
    height: auto;
    align-items: center;
  }

  .video-player {
    max-width: 100%;
  }
}
</style>
