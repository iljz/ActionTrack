<template>
  <div class="upload-panel">
    <div
      class="drop-zone"
      :class="{ 'drag-over': isDragOver, 'has-file': file }"
      @dragover.prevent="handleDragOver"
      @dragleave="handleDragLeave"
      @drop.prevent="handleDrop"
      @click="triggerFileInput"
    >
      <input
        ref="fileInput"
        type="file"
        accept="video/*"
        @change="handleFileSelect"
        style="display: none"
      />

      <div v-if="!file" class="drop-zone-content">
        <IconUpload class="upload-icon" />
        <div class="upload-text">
          <p class="primary-text">Drag and drop a video file here</p>
          <p class="secondary-text">or click to browse</p>
        </div>
      </div>

      <div v-else class="file-info">
        <IconVideo class="file-icon" />
        <div class="file-details">
          <p class="file-name">{{ file.name }}</p>
          <p class="file-size">{{ formatFileSize(file.size) }}</p>
        </div>
      </div>
    </div>

    <div v-if="error" class="error-message">
      {{ error }}
    </div>

    <div v-if="filePreviewUrl" class="video-preview">
      <p class="preview-label">Preview</p>
      <video :src="filePreviewUrl" controls class="preview-video"></video>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import IconUpload from './icons/IconUpload.vue'
import IconVideo from './icons/IconVideo.vue'

const props = defineProps({
  file: {
    type: File,
    default: null
  },
  filePreviewUrl: {
    type: String,
    default: null
  },
  error: {
    type: String,
    default: null
  }
})

const emit = defineEmits(['fileSelected'])

const isDragOver = ref(false)
const fileInput = ref(null)

function handleDragOver(e) {
  isDragOver.value = true
}

function handleDragLeave(e) {
  isDragOver.value = false
}

function handleDrop(e) {
  isDragOver.value = false
  const files = e.dataTransfer.files
  if (files.length > 0) {
    emit('fileSelected', files[0])
  }
}

function triggerFileInput() {
  fileInput.value?.click()
}

function handleFileSelect(e) {
  const files = e.target.files
  if (files.length > 0) {
    emit('fileSelected', files[0])
  }
}

function formatFileSize(bytes) {
  if (bytes === 0) return '0 Bytes'
  const k = 1024
  const sizes = ['Bytes', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i]
}
</script>

<style scoped>
.upload-panel {
  max-width: 600px;
  margin: 2rem auto;
  padding: 1rem;
}

.drop-zone {
  border: 2px dashed rgba(255, 255, 255, 0.15);
  border-radius: 12px;
  padding: 3rem 2rem;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s ease;
  background: rgba(255, 255, 255, 0.02);
}

.drop-zone:hover {
  border-color: #00e5ff;
  background: rgba(0, 229, 255, 0.05);
}

.drop-zone.drag-over {
  border-color: #00e5ff;
  background: rgba(0, 229, 255, 0.1);
  transform: scale(1.02);
}

.drop-zone.has-file {
  border-style: solid;
  border-color: rgba(0, 229, 255, 0.3);
  background: rgba(0, 229, 255, 0.05);
}

.drop-zone-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1rem;
}

.upload-icon {
  width: 4rem;
  height: 4rem;
  opacity: 0.5;
  stroke-width: 1.5;
}

.upload-text {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.primary-text {
  font-size: 1.125rem;
  color: #fff;
  font-weight: 500;
  margin: 0;
}

.secondary-text {
  font-size: 0.875rem;
  color: #ccc;
  margin: 0;
}

.file-info {
  display: flex;
  align-items: center;
  gap: 1rem;
  justify-content: center;
}

.file-icon {
  width: 3rem;
  height: 3rem;
  stroke-width: 1.5;
  color: #00e5ff;
}

.file-details {
  text-align: left;
}

.file-name {
  font-size: 1rem;
  color: #fff;
  font-weight: 500;
  margin: 0 0 0.25rem 0;
  word-break: break-word;
}

.file-size {
  font-size: 0.875rem;
  color: #ccc;
  margin: 0;
}

.error-message {
  margin-top: 1rem;
  padding: 0.75rem 1rem;
  background: rgba(255, 100, 100, 0.1);
  border: 1px solid rgba(255, 100, 100, 0.3);
  border-radius: 8px;
  color: #ff6464;
  font-size: 0.875rem;
  text-align: center;
}

.video-preview {
  margin-top: 2rem;
}

.preview-label {
  font-size: 0.875rem;
  color: #ccc;
  margin-bottom: 0.5rem;
  font-weight: 500;
}

.preview-video {
  width: 100%;
  max-height: 300px;
  border-radius: 8px;
  background: #000;
  border: 1px solid rgba(255, 255, 255, 0.08);
}

@media (max-width: 768px) {
  .upload-panel {
    padding: 0.5rem;
  }

  .drop-zone {
    padding: 2rem 1rem;
  }

  .upload-icon {
    font-size: 3rem;
  }

  .primary-text {
    font-size: 1rem;
  }
}
</style>
