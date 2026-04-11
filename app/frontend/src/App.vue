<template>
  <div class="app-container">
    <!-- Collapsible Sidebar -->
    <div class="sidebar" :class="{ collapsed: sidebarCollapsed }">
      <div class="sidebar-header">
        <h3>Storage</h3>
        <button class="sidebar-toggle" @click="sidebarCollapsed = !sidebarCollapsed">
          <span v-if="sidebarCollapsed">›</span>
          <span v-else>‹</span>
        </button>
      </div>

      <div class="sidebar-content">
        <div v-if="loadingVideos" class="loading-spinner">Loading...</div>

        <div v-else>
          <!-- Uploaded Videos -->
          <div class="video-category" v-if="storedVideos.uploads.length">
            <h4>Uploads</h4>
            <div class="video-list">
              <div v-for="video in storedVideos.uploads" :key="video.url" class="video-item">
                <div class="video-info">
                  <span class="video-name">{{ video.filename }}</span>
                  <span class="video-size">{{ formatSize(video.size) }}</span>
                </div>
                <button class="load-btn" @click="loadStoredVideo(video, 'upload')">Load</button>
              </div>
            </div>
          </div>

          <!-- Processed Videos -->
          <div class="video-category" v-if="storedVideos.outputs.length">
            <h4>Processed</h4>
            <div class="video-list">
              <div v-for="video in storedVideos.outputs" :key="video.url" class="video-item">
                <div class="video-info">
                  <span class="video-name">{{ video.filename }}</span>
                  <span class="video-size">{{ formatSize(video.size) }}</span>
                </div>
                <button class="load-btn" @click="loadStoredVideo(video, 'output')">Load</button>
              </div>
            </div>
          </div>

          <div v-if="!storedVideos.uploads.length && !storedVideos.outputs.length" class="empty-state">
            No stored videos
          </div>
        </div>
      </div>
    </div>

    <!-- Main Content -->
    <div class="app" :class="{ 'sidebar-open': !sidebarCollapsed }">
      <h1>Ball Tracker</h1>

      <!-- Upload Section -->
    <div class="upload-section">
      <div 
        class="drop-zone" 
        :class="{ dragover: isDragging }"
        @dragover.prevent="isDragging = true"
        @dragleave="isDragging = false"
        @drop.prevent="handleDrop"
        @click="$refs.fileInput.click()"
      >
        <input
          ref="fileInput"
          type="file"
          accept="video/*"
          @change="handleFileSelect"
          hidden
        >
        <p v-if="!selectedFile">Drop video here or click to upload</p>
        <p v-else>{{ selectedFile.name }}</p>
      </div>

      <div class="settings">
        <div class="setting">
          <label>Every N Frames</label>
          <input type="number" v-model.number="everyN" min="1" max="30">
        </div>
        <div class="setting">
          <label>Min Confidence</label>
          <input type="number" v-model.number="minConf" min="0" max="1" step="0.05">
        </div>
      </div>

      <button @click="processVideo" :disabled="!selectedFile || processing">
        {{ processing ? 'Processing...' : 'Process Video' }}
      </button>
    </div>

    <!-- Status -->
    <div v-if="status" :class="['status', statusType]">{{ status }}</div>

    <!-- Video Comparison -->
    <div v-if="inputVideoUrl" class="video-section">
      <h2>Video Comparison</h2>
      <div class="video-grid">
        <div class="video-box original">
          <h3>Original (16:9)</h3>
          <video ref="originalVideo" :src="inputVideoUrl" controls @timeupdate="syncVideos"></video>
        </div>
        <div class="video-box cropped">
          <h3>Cropped (9:16)</h3>
          <video ref="croppedVideo" :src="outputVideoUrl" controls></video>
        </div>
      </div>
    </div>

    <!-- Stats Section -->
    <div v-if="stats" class="stats-section">
      <h2>Detection Statistics</h2>
      <div class="stats-grid">
        <div class="stat">
          <span class="label">Total Frames</span>
          <span class="value">{{ stats.total_frames }}</span>
        </div>
        <div class="stat">
          <span class="label">Frames Sampled</span>
          <span class="value">{{ stats.frames_sampled }}</span>
        </div>
        <div class="stat">
          <span class="label">Detections</span>
          <span class="value">{{ stats.detections_count }}</span>
        </div>
        <div class="stat">
          <span class="label">Detection Rate</span>
          <span class="value">{{ stats.detection_rate }}%</span>
        </div>
        <div class="stat">
          <span class="label">Resolution</span>
          <span class="value">{{ stats.video_width }}x{{ stats.video_height }}</span>
        </div>
        <div class="stat">
          <span class="label">FPS</span>
          <span class="value">{{ stats.fps?.toFixed(1) }}</span>
        </div>
      </div>
    </div>

    <!-- Ball Trajectory Visualization -->
    <div v-if="(trajectory.length || detections.length) && stats" class="trajectory-section">
      <h2>Ball Trajectory</h2>
      <div class="trajectory-container">
        <canvas 
          ref="trajectoryCanvas" 
          class="trajectory-canvas"
          @mousemove="handleCanvasHover"
          @mouseleave="hoveredDetection = null"
          @click="handleCanvasClick"
        ></canvas>
        <div v-if="hoveredDetection" class="trajectory-tooltip" :style="tooltipStyle">
          Frame: {{ hoveredDetection.frame }}<br>
          X: {{ hoveredDetection.x }}<br>
          Conf: {{ hoveredDetection.confidence }}
        </div>
      </div>
      <div class="trajectory-controls">
        <label>
          <input type="checkbox" v-model="showCropZone"> Show Crop Zone
        </label>
        <label>
          <input type="checkbox" v-model="showRawDetections"> Show Raw Detections
        </label>
        <label>
          <input type="checkbox" v-model="animateTrajectory"> Animate
        </label>
        <button v-if="animateTrajectory" @click="resetAnimation" class="small">Reset</button>
      </div>
    </div>

    <!-- Detections Table -->
    <div v-if="detections.length" class="detections-section">
      <h2>Frame-by-Frame Detections</h2>
      
      <div class="detection-controls">
        <button @click="jumpToFrame(currentDetectionIndex - 1)" :disabled="currentDetectionIndex <= 0">
          ← Prev
        </button>
        <span>{{ currentDetectionIndex + 1 }} / {{ detections.length }}</span>
        <button @click="jumpToFrame(currentDetectionIndex + 1)" :disabled="currentDetectionIndex >= detections.length - 1">
          Next →
        </button>
      </div>

      <div class="detection-viz">
        <div class="frame-indicator">
          Frame {{ detections[currentDetectionIndex]?.frame }} | 
          X: {{ detections[currentDetectionIndex]?.x }} | 
          Confidence: {{ detections[currentDetectionIndex]?.confidence }}
        </div>
        
        <!-- Visual representation -->
        <div class="position-viz">
          <div class="track">
            <div 
              class="ball-marker" 
              :style="{ left: getBallPosition(detections[currentDetectionIndex]?.x) + '%' }"
            ></div>
            <div 
              class="crop-zone"
              :style="{ 
                left: getCropLeft(detections[currentDetectionIndex]?.x) + '%',
                width: getCropWidth() + '%'
              }"
            ></div>
          </div>
          <div class="track-labels">
            <span>0</span>
            <span>{{ stats?.video_width }}</span>
          </div>
        </div>
      </div>

      <div class="detections-table-wrapper">
        <table class="detections-table">
          <thead>
            <tr>
              <th>Frame</th>
              <th>X Position</th>
              <th>Confidence</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            <tr 
              v-for="(det, idx) in detections" 
              :key="det.frame"
              :class="{ active: idx === currentDetectionIndex }"
              @click="jumpToFrame(idx)"
            >
              <td>{{ det.frame }}</td>
              <td>{{ det.x }}</td>
              <td>
                <span :class="getConfidenceClass(det.confidence)">
                  {{ det.confidence }}
                </span>
              </td>
              <td>
                <button class="small" @click.stop="seekToFrame(det.frame)">Go</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
  </div>
</template>

<script>
const API_URL = '/api'

export default {
  data() {
    return {
      selectedFile: null,
      isDragging: false,
      everyN: 3,
      minConf: 0.5,
      processing: false,
      status: '',
      statusType: '',
      jobId: null,
      inputVideoUrl: null,
      outputVideoUrl: null,
      stats: null,
      detections: [],
      trajectory: [],  // Interpolated/smoothed positions from backend
      currentDetectionIndex: 0,
      // Trajectory visualization
      showCropZone: true,
      showRawDetections: true,
      animateTrajectory: false,
      animationFrame: 0,
      animationId: null,
      hoveredDetection: null,
      tooltipStyle: { left: '0px', top: '0px' },
      // Sidebar
      sidebarCollapsed: false,
      loadingVideos: false,
      storedVideos: {
        uploads: [],
        outputs: []
      }
    }
  },
  mounted() {
    this.fetchStoredVideos()
  },
  watch: {
    trajectory() {
      this.$nextTick(() => this.drawTrajectory())
    },
    detections() {
      this.$nextTick(() => this.drawTrajectory())
    },
    showCropZone() {
      this.drawTrajectory()
    },
    showRawDetections() {
      this.drawTrajectory()
    },
    animateTrajectory(val) {
      if (val) {
        this.startAnimation()
      } else {
        this.stopAnimation()
        this.drawTrajectory()
      }
    },
    currentDetectionIndex() {
      if (!this.animateTrajectory) {
        this.drawTrajectory()
      }
    }
  },
  methods: {
    handleDrop(e) {
      this.isDragging = false
      const file = e.dataTransfer.files[0]
      if (file && file.type.startsWith('video/')) {
        this.selectedFile = file
        this.inputVideoUrl = URL.createObjectURL(file)
      }
    },
    handleFileSelect(e) {
      const file = e.target.files[0]
      if (file) {
        this.selectedFile = file
        this.inputVideoUrl = URL.createObjectURL(file)
      }
    },
    async processVideo() {
      if (!this.selectedFile) return

      this.processing = true
      this.status = 'Processing video... This may take a while.'
      this.statusType = 'processing'
      this.outputVideoUrl = null
      this.stats = null
      this.detections = []
      this.trajectory = []

      const formData = new FormData()
      formData.append('video', this.selectedFile)

      try {
        const response = await fetch(
          `${API_URL}/process-with-stats?every=${this.everyN}&min_confidence=${this.minConf}`,
          { method: 'POST', body: formData }
        )

        if (!response.ok) {
          const err = await response.json()
          throw new Error(err.error || 'Processing failed')
        }

        const data = await response.json()
        this.jobId = data.job_id
        this.stats = data.stats
        this.detections = data.detections
        this.trajectory = data.trajectory || []
        this.currentDetectionIndex = 0

        this.outputVideoUrl = `${API_URL}/download/${this.jobId}/output`

        this.status = 'Done!'
        this.statusType = 'success'
      } catch (err) {
        this.status = `Error: ${err.message}`
        this.statusType = 'error'
      } finally {
        this.processing = false
      }
    },
    syncVideos() {
      if (this.$refs.croppedVideo && this.$refs.originalVideo) {
        // Optional: sync playback
      }
    },
    jumpToFrame(idx) {
      if (idx >= 0 && idx < this.detections.length) {
        this.currentDetectionIndex = idx
        this.seekToFrame(this.detections[idx].frame)
      }
    },
    seekToFrame(frame) {
      if (this.$refs.originalVideo && this.stats) {
        const time = frame / this.stats.fps
        this.$refs.originalVideo.currentTime = time
        if (this.$refs.croppedVideo) {
          this.$refs.croppedVideo.currentTime = time
        }
      }
    },
    getBallPosition(x) {
      if (!this.stats || !x) return 50
      return (x / this.stats.video_width) * 100
    },
    getCropLeft(x) {
      if (!this.stats || !x) return 25
      const cropW = this.stats.crop_width
      const left = x - cropW / 2
      const clampedLeft = Math.max(0, Math.min(left, this.stats.video_width - cropW))
      return (clampedLeft / this.stats.video_width) * 100
    },
    getCropWidth() {
      if (!this.stats) return 50
      return (this.stats.crop_width / this.stats.video_width) * 100
    },
    getConfidenceClass(conf) {
      if (conf >= 0.8) return 'high'
      if (conf >= 0.6) return 'medium'
      return 'low'
    },
    // Trajectory visualization methods
    drawTrajectory() {
      const canvas = this.$refs.trajectoryCanvas
      if (!canvas || !this.stats) return
      if (!this.trajectory.length && !this.detections.length) return

      const ctx = canvas.getContext('2d')
      const container = canvas.parentElement
      const width = container.clientWidth
      const height = width * (9 / 16) // 16:9 aspect ratio

      canvas.width = width
      canvas.height = height

      // Clear with black background
      ctx.fillStyle = '#000'
      ctx.fillRect(0, 0, width, height)

      const scaleX = width / this.stats.video_width

      // Get current frame for crop zone
      const currentFrame = this.animateTrajectory 
        ? this.animationFrame 
        : (this.trajectory.length > 0 ? this.trajectory[this.trajectory.length - 1].frame : 0)

      // Find interpolated X for current frame
      let currentX = this.stats.video_width / 2
      if (this.trajectory.length > 0) {
        // Find the trajectory point closest to current frame
        for (let i = 0; i < this.trajectory.length; i++) {
          if (this.trajectory[i].frame >= currentFrame) {
            currentX = this.trajectory[i].x
            break
          }
          currentX = this.trajectory[i].x
        }
      }

      // Draw crop zone if enabled
      if (this.showCropZone) {
        const cropW = this.stats.crop_width
        let cropLeft = currentX - cropW / 2
        cropLeft = Math.max(0, Math.min(cropLeft, this.stats.video_width - cropW))

        ctx.fillStyle = 'rgba(255, 255, 255, 0.08)'
        ctx.fillRect(cropLeft * scaleX, 0, cropW * scaleX, height)

        ctx.strokeStyle = 'rgba(255, 255, 255, 0.2)'
        ctx.lineWidth = 1
        ctx.strokeRect(cropLeft * scaleX, 0, cropW * scaleX, height)
      }

      // Determine how many trajectory points to draw based on animation
      const maxFrame = this.animateTrajectory ? this.animationFrame : this.stats.total_frames

      // Draw the interpolated/smoothed trajectory line (the actual algorithm output)
      if (this.trajectory.length > 1) {
        ctx.beginPath()
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.6)'
        ctx.lineWidth = 2

        let started = false
        for (const point of this.trajectory) {
          if (point.frame > maxFrame) break

          const x = point.x * scaleX
          const y = (point.frame / this.stats.total_frames) * height

          if (!started) {
            ctx.moveTo(x, y)
            started = true
          } else {
            ctx.lineTo(x, y)
          }
        }
        ctx.stroke()
      }

      // Draw raw detection points if enabled
      if (this.showRawDetections && this.detections.length > 0) {
        for (const det of this.detections) {
          if (det.frame > maxFrame) continue
          
          const x = det.x * scaleX
          const y = (det.frame / this.stats.total_frames) * height
          const isActive = det.frame === this.detections[this.currentDetectionIndex]?.frame

          // Point size based on confidence
          const radius = isActive ? 8 : 3 + det.confidence * 4

          ctx.beginPath()
          ctx.arc(x, y, radius, 0, Math.PI * 2)
          
          // Color based on confidence (Apple system colors)
          if (isActive) {
            ctx.fillStyle = '#fff'
          } else if (det.confidence >= 0.8) {
            ctx.fillStyle = '#30D158'  // Apple green
          } else if (det.confidence >= 0.6) {
            ctx.fillStyle = '#FFD60A'  // Apple yellow
          } else {
            ctx.fillStyle = '#FF453A'  // Apple red
          }
          ctx.fill()

          // Highlight current point
          if (isActive) {
            ctx.strokeStyle = '#fff'
            ctx.lineWidth = 2
            ctx.stroke()
          }
        }
      }

      // Draw current position marker on the trajectory
      if (this.trajectory.length > 0) {
        const currentY = (currentFrame / this.stats.total_frames) * height
        ctx.beginPath()
        ctx.arc(currentX * scaleX, currentY, 6, 0, Math.PI * 2)
        ctx.fillStyle = '#fff'
        ctx.fill()
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.5)'
        ctx.lineWidth = 2
        ctx.stroke()
      }

      // Draw frame labels on Y axis
      ctx.fillStyle = 'rgba(255, 255, 255, 0.4)'
      ctx.font = '11px -apple-system, sans-serif'
      ctx.fillText('Frame 0', 5, 15)
      ctx.fillText(`Frame ${this.stats.total_frames}`, 5, height - 5)

      // Legend
      ctx.fillStyle = 'rgba(255, 255, 255, 0.6)'
      ctx.fillRect(width - 150, 10, 12, 12)
      ctx.fillStyle = 'rgba(255, 255, 255, 0.5)'
      ctx.fillText('Smoothed path', width - 130, 20)

      if (this.showRawDetections) {
        ctx.fillStyle = '#30D158'
        ctx.beginPath()
        ctx.arc(width - 144, 35, 5, 0, Math.PI * 2)
        ctx.fill()
        ctx.fillStyle = 'rgba(255, 255, 255, 0.5)'
        ctx.fillText('Raw detections', width - 130, 40)
      }
    },
    startAnimation() {
      this.animationFrame = 0
      const fps = this.stats?.fps || 30
      const frameDelay = 1000 / fps  // Match video FPS
      
      const animate = () => {
        if (!this.animateTrajectory) return
        
        this.animationFrame++
        this.drawTrajectory()
        
        if (this.animationFrame < this.stats.total_frames) {
          this.animationId = setTimeout(() => requestAnimationFrame(animate), frameDelay / 2)
        }
      }
      requestAnimationFrame(animate)
    },
    stopAnimation() {
      if (this.animationId) {
        clearTimeout(this.animationId)
        this.animationId = null
      }
    },
    resetAnimation() {
      this.stopAnimation()
      this.animationFrame = 0
      this.startAnimation()
    },
    handleCanvasHover(e) {
      const canvas = this.$refs.trajectoryCanvas
      if (!canvas || !this.stats) return

      const rect = canvas.getBoundingClientRect()
      const mouseX = e.clientX - rect.left
      const mouseY = e.clientY - rect.top

      const scaleX = canvas.width / this.stats.video_width
      const scaleY = canvas.height / this.stats.video_height

      // Find closest detection
      let closest = null
      let minDist = 20 // Max distance to detect hover

      for (const det of this.detections) {
        const x = det.x * scaleX
        const y = (det.frame / this.stats.total_frames) * canvas.height
        const dist = Math.sqrt((mouseX - x) ** 2 + (mouseY - y) ** 2)
        
        if (dist < minDist) {
          minDist = dist
          closest = det
        }
      }

      this.hoveredDetection = closest
      if (closest) {
        this.tooltipStyle = {
          left: (e.clientX - rect.left + 10) + 'px',
          top: (e.clientY - rect.top - 10) + 'px'
        }
      }
    },
    handleCanvasClick(e) {
      if (this.hoveredDetection) {
        const idx = this.detections.findIndex(d => d.frame === this.hoveredDetection.frame)
        if (idx >= 0) {
          this.jumpToFrame(idx)
        }
      }
    },
    // Sidebar methods
    async fetchStoredVideos() {
      this.loadingVideos = true
      try {
        const response = await fetch(`${API_URL}/videos`)
        if (response.ok) {
          const data = await response.json()
          this.storedVideos = data
        }
      } catch (err) {
        console.error('Failed to fetch stored videos:', err)
      } finally {
        this.loadingVideos = false
      }
    },
    loadStoredVideo(video, type) {
      if (type === 'upload') {
        this.inputVideoUrl = `${API_URL}${video.url}`
        this.selectedFile = { name: video.filename }
      } else if (type === 'output') {
        this.outputVideoUrl = `${API_URL}${video.url}`
      }
    },
    formatSize(bytes) {
      if (bytes < 1024) return bytes + ' B'
      if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
      return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
    }
  },
  beforeUnmount() {
    this.stopAnimation()
  }
}
</script>

<style>
* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}

body {
  background: #000;
  background-attachment: fixed;
  overflow-x: hidden;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

.app-container {
  display: flex;
  min-height: 100vh;
  position: relative;
}

/* Sidebar Styles */
.sidebar {
  position: fixed;
  left: 0;
  top: 0;
  height: 100vh;
  width: 280px;
  background: rgba(18, 18, 18, 0.95);
  backdrop-filter: blur(40px) saturate(180%);
  border-right: 1px solid rgba(255, 255, 255, 0.08);
  transition: transform 0.35s cubic-bezier(0.4, 0, 0.2, 1);
  z-index: 100;
  overflow: hidden;
}

.sidebar.collapsed {
  transform: translateX(-240px);
}

.sidebar-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 1.25rem 1.5rem;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}

.sidebar-header h3 {
  color: #fff;
  font-size: 1.125rem;
  font-weight: 600;
  letter-spacing: -0.02em;
}

.sidebar-toggle {
  background: transparent;
  color: #fff;
  border: none;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 1.25rem;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
}

.sidebar-toggle:hover {
  background: rgba(255, 255, 255, 0.1);
}

.sidebar-toggle:active {
  transform: scale(0.95);
}

.sidebar-content {
  padding: 1rem 0.75rem;
  overflow-y: auto;
  height: calc(100vh - 70px);
}

.loading-spinner {
  text-align: center;
  color: rgba(255, 255, 255, 0.6);
  padding: 2rem;
  font-size: 0.875rem;
}

.video-category {
  margin-bottom: 1.5rem;
}

.video-category h4 {
  color: rgba(255, 255, 255, 0.5);
  font-size: 0.6875rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  margin-bottom: 0.625rem;
  padding-left: 0.75rem;
  font-weight: 600;
}

.video-list {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.video-item {
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 8px;
  padding: 0.625rem 0.75rem;
  display: flex;
  justify-content: space-between;
  align-items: center;
  transition: all 0.2s ease;
}

.video-item:hover {
  background: rgba(255, 255, 255, 0.08);
  border-color: rgba(255, 255, 255, 0.12);
}

.video-item:active {
  transform: scale(0.98);
}

.video-info {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  flex: 1;
  min-width: 0;
}

.video-name {
  color: #fff;
  font-size: 0.8125rem;
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  letter-spacing: -0.01em;
}

.video-size {
  color: rgba(255, 255, 255, 0.5);
  font-size: 0.6875rem;
}

.load-btn {
  background: rgba(255, 255, 255, 0.1);
  color: #fff;
  border: none;
  padding: 0.375rem 0.75rem;
  border-radius: 6px;
  font-size: 0.75rem;
  cursor: pointer;
  transition: all 0.2s ease;
  font-weight: 500;
  letter-spacing: -0.01em;
}

.load-btn:hover {
  background: rgba(255, 255, 255, 0.15);
}

.load-btn:active {
  transform: scale(0.95);
}

.empty-state {
  text-align: center;
  color: rgba(255, 255, 255, 0.3);
  padding: 2rem 1rem;
  font-size: 0.875rem;
}

/* Main App Styles */
.app {
  font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Segoe UI', Roboto, sans-serif;
  color: #fff;
  min-height: 100vh;
  padding: 3rem 2rem;
  max-width: 1200px;
  margin: 0 auto;
  transition: margin-left 0.35s cubic-bezier(0.4, 0, 0.2, 1);
  width: 100%;
}

.app.sidebar-open {
  margin-left: 280px;
}

h1 {
  text-align: center;
  margin-bottom: 3rem;
  font-size: 2.75rem;
  color: #fff;
  font-weight: 700;
  letter-spacing: -0.04em;
}

h2 {
  margin: 3rem 0 1.25rem;
  color: #fff;
  font-size: 1.5rem;
  font-weight: 600;
  letter-spacing: -0.03em;
}

.upload-section {
  margin-bottom: 2.5rem;
}

.drop-zone {
  border: 2px dashed rgba(255, 255, 255, 0.15);
  border-radius: 12px;
  padding: 4rem 2rem;
  text-align: center;
  cursor: pointer;
  transition: all 0.2s ease;
  margin-bottom: 1.5rem;
  background: rgba(255, 255, 255, 0.03);
  backdrop-filter: blur(40px) saturate(180%);
}

.drop-zone p {
  color: rgba(255, 255, 255, 0.6);
  font-size: 0.9375rem;
  font-weight: 500;
  letter-spacing: -0.01em;
}

.drop-zone:hover,
.drop-zone.dragover {
  border-color: rgba(255, 255, 255, 0.25);
  background: rgba(255, 255, 255, 0.05);
}

.settings {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1rem;
  margin-bottom: 1.5rem;
}

.setting {
  background: rgba(255, 255, 255, 0.03);
  backdrop-filter: blur(40px) saturate(180%);
  padding: 1.125rem;
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  transition: all 0.2s ease;
}

.setting:hover {
  border-color: rgba(255, 255, 255, 0.12);
  background: rgba(255, 255, 255, 0.05);
}

.setting label {
  display: block;
  margin-bottom: 0.625rem;
  color: rgba(255, 255, 255, 0.7);
  font-size: 0.8125rem;
  font-weight: 600;
  letter-spacing: -0.01em;
}

.setting input {
  width: 100%;
  padding: 0.625rem 0.75rem;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.05);
  color: #fff;
  transition: all 0.2s ease;
  font-size: 0.9375rem;
  letter-spacing: -0.01em;
}

.setting input:focus {
  outline: none;
  border-color: rgba(255, 255, 255, 0.2);
  background: rgba(255, 255, 255, 0.08);
}

button {
  width: 100%;
  padding: 0.875rem;
  background: #fff;
  color: #000;
  border: none;
  border-radius: 10px;
  font-size: 0.9375rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
  letter-spacing: -0.01em;
}

button:hover {
  transform: scale(1.01);
  opacity: 0.9;
}

button:active {
  transform: scale(0.98);
}

button:disabled {
  background: rgba(255, 255, 255, 0.2);
  color: rgba(255, 255, 255, 0.5);
  cursor: not-allowed;
  transform: none;
}

button:disabled:hover {
  opacity: 1;
}

button.small {
  width: auto;
  padding: 0.5rem 0.875rem;
  font-size: 0.8125rem;
}

.status {
  text-align: center;
  padding: 0.875rem;
  border-radius: 10px;
  margin: 1.5rem 0;
  backdrop-filter: blur(40px) saturate(180%);
  font-weight: 500;
  font-size: 0.9375rem;
  letter-spacing: -0.01em;
}

.status.processing {
  background: rgba(255, 204, 0, 0.1);
  color: #FFD60A;
  border: 1px solid rgba(255, 204, 0, 0.2);
}

.status.success {
  background: rgba(52, 199, 89, 0.1);
  color: #30D158;
  border: 1px solid rgba(52, 199, 89, 0.2);
}

.status.error {
  background: rgba(255, 69, 58, 0.1);
  color: #FF453A;
  border: 1px solid rgba(255, 69, 58, 0.2);
}

.video-section {
  margin: 3rem 0;
}

.video-grid {
  display: flex;
  gap: 1.25rem;
  height: 50vh;
  align-items: stretch;
}

.video-box {
  background: rgba(255, 255, 255, 0.03);
  backdrop-filter: blur(40px) saturate(180%);
  border-radius: 12px;
  padding: 1.125rem;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.08);
  transition: all 0.2s ease;
}

.video-box:hover {
  border-color: rgba(255, 255, 255, 0.12);
  background: rgba(255, 255, 255, 0.05);
}

.video-box.original {
  flex: 16;
}

.video-box.cropped {
  flex: 9;
}

.video-box h3 {
  margin-bottom: 0.75rem;
  font-size: 0.8125rem;
  color: rgba(255, 255, 255, 0.7);
  flex-shrink: 0;
  font-weight: 600;
  letter-spacing: -0.01em;
}

.video-box video {
  flex: 1;
  min-height: 0;
  width: 100%;
  height: 100%;
  object-fit: contain;
  border-radius: 8px;
  background: #000;
}

.stats-section {
  margin: 3rem 0;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 1rem;
}

.stat {
  background: rgba(255, 255, 255, 0.03);
  backdrop-filter: blur(40px) saturate(180%);
  padding: 1.25rem 1rem;
  border-radius: 10px;
  text-align: center;
  border: 1px solid rgba(255, 255, 255, 0.08);
  transition: all 0.2s ease;
}

.stat:hover {
  border-color: rgba(255, 255, 255, 0.12);
  background: rgba(255, 255, 255, 0.05);
}

.stat .label {
  display: block;
  color: rgba(255, 255, 255, 0.5);
  font-size: 0.6875rem;
  margin-bottom: 0.5rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

.stat .value {
  font-size: 1.75rem;
  font-weight: 700;
  color: #fff;
  letter-spacing: -0.03em;
}

/* Trajectory Visualization */
.trajectory-section {
  margin: 3rem 0;
}

.trajectory-container {
  position: relative;
  width: 100%;
  background: rgba(255, 255, 255, 0.02);
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.08);
  backdrop-filter: blur(40px) saturate(180%);
}

.trajectory-canvas {
  display: block;
  width: 100%;
  cursor: crosshair;
}

.trajectory-tooltip {
  position: absolute;
  background: rgba(18, 18, 18, 0.95);
  backdrop-filter: blur(40px) saturate(180%);
  border: 1px solid rgba(255, 255, 255, 0.15);
  padding: 0.625rem 0.75rem;
  border-radius: 8px;
  font-size: 0.75rem;
  pointer-events: none;
  z-index: 10;
  color: #fff;
  font-weight: 500;
  letter-spacing: -0.01em;
}

.trajectory-controls {
  display: flex;
  gap: 1.5rem;
  margin-top: 1rem;
  align-items: center;
  flex-wrap: wrap;
}

.trajectory-controls label {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  color: rgba(255, 255, 255, 0.7);
  cursor: pointer;
  transition: color 0.2s;
  font-weight: 500;
  font-size: 0.875rem;
  letter-spacing: -0.01em;
}

.trajectory-controls label:hover {
  color: #fff;
}

.trajectory-controls input[type="checkbox"] {
  width: 17px;
  height: 17px;
  cursor: pointer;
  accent-color: #fff;
}

.detections-section {
  margin: 3rem 0;
}

.detection-controls {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.75rem;
  margin-bottom: 1.25rem;
  flex-wrap: wrap;
}

.detection-controls button {
  width: auto;
  padding: 0.5rem 1rem;
  background: rgba(255, 255, 255, 0.1);
  color: #fff;
  font-size: 0.875rem;
}

.detection-controls button:disabled {
  background: rgba(255, 255, 255, 0.05);
  color: rgba(255, 255, 255, 0.3);
}

.detection-controls span {
  color: rgba(255, 255, 255, 0.7);
  font-size: 0.875rem;
  font-weight: 500;
  letter-spacing: -0.01em;
}

.detection-viz {
  background: rgba(255, 255, 255, 0.03);
  backdrop-filter: blur(40px) saturate(180%);
  padding: 1.5rem;
  border-radius: 10px;
  margin-bottom: 1.25rem;
  border: 1px solid rgba(255, 255, 255, 0.08);
}

.frame-indicator {
  text-align: center;
  margin-bottom: 1.125rem;
  color: rgba(255, 255, 255, 0.9);
  font-weight: 600;
  font-size: 0.9375rem;
  letter-spacing: -0.01em;
}

.position-viz {
  position: relative;
}

.track {
  height: 48px;
  background: rgba(255, 255, 255, 0.05);
  border-radius: 8px;
  position: relative;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.1);
}

.ball-marker {
  position: absolute;
  top: 50%;
  transform: translate(-50%, -50%);
  width: 18px;
  height: 18px;
  background: #FF453A;
  border-radius: 50%;
  z-index: 2;
  border: 2px solid rgba(255, 255, 255, 0.5);
}

.crop-zone {
  position: absolute;
  top: 0;
  height: 100%;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.15);
}

.track-labels {
  display: flex;
  justify-content: space-between;
  margin-top: 0.625rem;
  color: rgba(255, 255, 255, 0.4);
  font-size: 0.75rem;
  font-weight: 600;
}

.detections-table-wrapper {
  max-height: 400px;
  overflow-y: auto;
  background: rgba(255, 255, 255, 0.03);
  backdrop-filter: blur(40px) saturate(180%);
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.08);
}

.detections-table {
  width: 100%;
  border-collapse: collapse;
}

.detections-table th,
.detections-table td {
  padding: 0.875rem 1.125rem;
  text-align: left;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}

.detections-table th {
  background: rgba(255, 255, 255, 0.03);
  position: sticky;
  top: 0;
  color: rgba(255, 255, 255, 0.5);
  font-weight: 600;
  text-transform: uppercase;
  font-size: 0.6875rem;
  letter-spacing: 0.08em;
  z-index: 10;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.detections-table td {
  color: rgba(255, 255, 255, 0.9);
  font-size: 0.875rem;
  letter-spacing: -0.01em;
}

.detections-table tr {
  cursor: pointer;
  transition: all 0.2s ease;
}

.detections-table tr:hover {
  background: rgba(255, 255, 255, 0.05);
}

.detections-table tr.active {
  background: rgba(255, 255, 255, 0.08);
}

.high {
  color: #30D158;
  font-weight: 600;
}

.medium {
  color: #FFD60A;
  font-weight: 600;
}

.low {
  color: #FF453A;
  font-weight: 600;
}

/* Scrollbar styling */
.detections-table-wrapper::-webkit-scrollbar,
.sidebar-content::-webkit-scrollbar {
  width: 6px;
}

.detections-table-wrapper::-webkit-scrollbar-track,
.sidebar-content::-webkit-scrollbar-track {
  background: transparent;
}

.detections-table-wrapper::-webkit-scrollbar-thumb,
.sidebar-content::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.2);
  border-radius: 10px;
}

.detections-table-wrapper::-webkit-scrollbar-thumb:hover,
.sidebar-content::-webkit-scrollbar-thumb:hover {
  background: rgba(255, 255, 255, 0.3);
}
</style>
