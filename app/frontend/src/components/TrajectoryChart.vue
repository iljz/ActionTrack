<template>
  <div class="trajectory-chart">
    <h3 class="chart-title">Ball Detection &amp; Camera Tracking</h3>
    <p class="chart-subtitle">
      X-axis: horizontal position &nbsp;·&nbsp; Y-axis: time (top → bottom)
    </p>
    <div class="canvas-container" ref="containerRef">
      <canvas ref="canvasRef"></canvas>
    </div>
    <div class="legend">
      <span class="legend-item">
        <span class="legend-dot detection-dot"></span> Ball detections
      </span>
      <span class="legend-item">
        <span class="legend-line"></span> Camera path
      </span>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick } from 'vue'

const props = defineProps({
  detections: { type: Array, default: () => [] },
  trajectory: { type: Array, default: () => [] },
  stats: { type: Object, default: () => ({}) },
})

const canvasRef = ref(null)
const containerRef = ref(null)
let animationId = null
let resizeObserver = null

// Layout constants
const PAD = { top: 30, right: 30, bottom: 40, left: 55 }
const ANIM_DURATION_MS = 2500

function draw() {
  const canvas = canvasRef.value
  const container = containerRef.value
  if (!canvas || !container) return

  const dpr = window.devicePixelRatio || 1
  const rect = container.getBoundingClientRect()
  const W = rect.width
  const H = Math.min(W * 0.75, 600)

  canvas.width = W * dpr
  canvas.height = H * dpr
  canvas.style.width = W + 'px'
  canvas.style.height = H + 'px'

  const ctx = canvas.getContext('2d')
  ctx.scale(dpr, dpr)

  const totalFrames = props.stats?.total_frames || 1
  const videoWidth = props.stats?.video_width || 1

  const plotW = W - PAD.left - PAD.right
  const plotH = H - PAD.top - PAD.bottom

  const xScale = (x) => PAD.left + (x / videoWidth) * plotW
  const yScale = (frame) => PAD.top + (frame / totalFrames) * plotH

  // --- Animate ---
  const startTime = performance.now()

  function frame(now) {
    const elapsed = now - startTime
    const progress = Math.min(elapsed / ANIM_DURATION_MS, 1)
    // Ease-out cubic
    const t = 1 - Math.pow(1 - progress, 3)

    ctx.clearRect(0, 0, W, H)

    // Background
    ctx.fillStyle = '#0a0a0a'
    ctx.fillRect(0, 0, W, H)

    // Grid lines
    drawGrid(ctx, W, H, plotW, plotH, totalFrames, videoWidth, xScale, yScale)

    // Trajectory line (camera path) — draw up to t
    drawTrajectory(ctx, t, xScale, yScale, totalFrames)

    // Detection dots — fade in as timeline reaches them
    drawDetections(ctx, t, xScale, yScale, totalFrames)

    // Playhead line
    if (t < 1) {
      const headY = yScale(t * totalFrames)
      ctx.strokeStyle = 'rgba(0, 229, 255, 0.4)'
      ctx.lineWidth = 1
      ctx.setLineDash([4, 4])
      ctx.beginPath()
      ctx.moveTo(PAD.left, headY)
      ctx.lineTo(W - PAD.right, headY)
      ctx.stroke()
      ctx.setLineDash([])
    }

    if (progress < 1) {
      animationId = requestAnimationFrame(frame)
    }
  }

  animationId = requestAnimationFrame(frame)
}

function drawGrid(ctx, W, H, plotW, plotH, totalFrames, videoWidth, xScale, yScale) {
  ctx.strokeStyle = 'rgba(255,255,255,0.06)'
  ctx.lineWidth = 1
  ctx.fillStyle = 'rgba(255,255,255,0.35)'
  ctx.font = '11px Inter, sans-serif'

  // Horizontal grid (time ticks)
  const yTicks = 5
  for (let i = 0; i <= yTicks; i++) {
    const f = Math.round((i / yTicks) * totalFrames)
    const y = yScale(f)
    ctx.beginPath()
    ctx.moveTo(PAD.left, y)
    ctx.lineTo(W - PAD.right, y)
    ctx.stroke()
    ctx.textAlign = 'right'
    ctx.fillText(`f${f}`, PAD.left - 8, y + 4)
  }

  // Vertical grid (position ticks)
  const xTicks = 5
  for (let i = 0; i <= xTicks; i++) {
    const px = Math.round((i / xTicks) * videoWidth)
    const x = xScale(px)
    ctx.beginPath()
    ctx.moveTo(x, PAD.top)
    ctx.lineTo(x, H - PAD.bottom)
    ctx.stroke()
    ctx.textAlign = 'center'
    ctx.fillText(`${px}`, x, H - PAD.bottom + 16)
  }

  // Axis labels
  ctx.fillStyle = 'rgba(255,255,255,0.5)'
  ctx.font = '12px Inter, sans-serif'
  ctx.textAlign = 'center'
  ctx.fillText('Position (px)', PAD.left + plotW / 2, H - 4)

  ctx.save()
  ctx.translate(14, PAD.top + plotH / 2)
  ctx.rotate(-Math.PI / 2)
  ctx.fillText('Frame (time →)', 0, 0)
  ctx.restore()
}

function drawTrajectory(ctx, t, xScale, yScale, totalFrames) {
  const traj = props.trajectory
  if (!traj || traj.length < 2) return

  const maxFrame = t * totalFrames

  ctx.strokeStyle = '#00e5ff'
  ctx.lineWidth = 2
  ctx.lineJoin = 'round'
  ctx.beginPath()

  let started = false
  for (let i = 0; i < traj.length; i++) {
    if (traj[i].frame > maxFrame) break
    const x = xScale(traj[i].x)
    const y = yScale(traj[i].frame)
    if (!started) {
      ctx.moveTo(x, y)
      started = true
    } else {
      ctx.lineTo(x, y)
    }
  }
  ctx.stroke()

  // Glow effect
  ctx.strokeStyle = 'rgba(0, 229, 255, 0.15)'
  ctx.lineWidth = 6
  ctx.beginPath()
  started = false
  for (let i = 0; i < traj.length; i++) {
    if (traj[i].frame > maxFrame) break
    const x = xScale(traj[i].x)
    const y = yScale(traj[i].frame)
    if (!started) {
      ctx.moveTo(x, y)
      started = true
    } else {
      ctx.lineTo(x, y)
    }
  }
  ctx.stroke()
}

function drawDetections(ctx, t, xScale, yScale, totalFrames) {
  const dets = props.detections
  if (!dets || dets.length === 0) return

  const maxFrame = t * totalFrames

  for (const det of dets) {
    if (det.frame > maxFrame) continue

    // Fade in: full opacity once revealed, slight fade at the edge
    const age = (maxFrame - det.frame) / totalFrames
    const alpha = Math.min(1, age * 20 + 0.3)

    const x = xScale(det.x)
    const y = yScale(det.frame)
    const r = 3 + det.confidence * 3 // radius 3–6 based on confidence

    // Outer glow
    ctx.beginPath()
    ctx.arc(x, y, r + 3, 0, Math.PI * 2)
    ctx.fillStyle = `rgba(255, 170, 0, ${alpha * 0.2})`
    ctx.fill()

    // Dot
    ctx.beginPath()
    ctx.arc(x, y, r, 0, Math.PI * 2)
    ctx.fillStyle = `rgba(255, 170, 0, ${alpha})`
    ctx.fill()
  }
}

function handleResize() {
  if (animationId) cancelAnimationFrame(animationId)
  draw()
}

onMounted(() => {
  nextTick(() => {
    draw()
    resizeObserver = new ResizeObserver(handleResize)
    if (containerRef.value) resizeObserver.observe(containerRef.value)
  })
})

onUnmounted(() => {
  if (animationId) cancelAnimationFrame(animationId)
  if (resizeObserver) resizeObserver.disconnect()
})

watch(() => [props.detections, props.trajectory, props.stats], () => {
  if (animationId) cancelAnimationFrame(animationId)
  nextTick(draw)
}, { deep: true })
</script>

<style scoped>
.trajectory-chart {
  max-width: 1400px;
  margin: 2rem auto;
  padding: 1rem;
}

.chart-title {
  font-size: 1.25rem;
  color: #fff;
  margin-bottom: 0.25rem;
  text-align: center;
  font-weight: 600;
}

.chart-subtitle {
  font-size: 0.8rem;
  color: #888;
  text-align: center;
  margin: 0 0 1rem 0;
}

.canvas-container {
  width: 100%;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.08);
  background: #0a0a0a;
}

canvas {
  display: block;
}

.legend {
  display: flex;
  justify-content: center;
  gap: 2rem;
  margin-top: 0.75rem;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.8rem;
  color: #aaa;
}

.detection-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #ffaa00;
}

.legend-line {
  width: 20px;
  height: 2px;
  background: #00e5ff;
  border-radius: 1px;
}
</style>
