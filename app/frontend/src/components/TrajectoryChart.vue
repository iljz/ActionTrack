<template>
  <div class="trajectory-chart">
    <div class="chart-header">
      <div>
        <h3 class="chart-title">Ball Detection &amp; Camera Tracking</h3>
        <p class="chart-subtitle">
          X-axis: horizontal position &nbsp;·&nbsp; Y-axis: time (top → bottom)
        </p>
      </div>
      <button class="replay-btn" :class="{ animating: isAnimating }" @click="replay">
        <svg class="replay-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="1 4 1 10 7 10" />
          <path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10" />
        </svg>
        <span>{{ isAnimating ? 'Playing…' : 'Replay' }}</span>
      </button>
    </div>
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
const isAnimating = ref(false)
let animationId = null
let resizeObserver = null

const PAD = { top: 30, right: 30, bottom: 40, left: 55 }
const ANIM_DURATION_MS = 2500

// ── Shared layout helpers (recomputed each draw) ─────────────────────────
let W = 0, H = 0, plotW = 0, plotH = 0, totalFrames = 1, videoWidth = 1
let xScale = (x) => x
let yScale = (f) => f

function setupLayout() {
  const container = containerRef.value
  const canvas = canvasRef.value
  if (!container || !canvas) return false

  const dpr = window.devicePixelRatio || 1
  const rect = container.getBoundingClientRect()
  W = rect.width
  H = Math.min(W * 0.75, 600)

  canvas.width = W * dpr
  canvas.height = H * dpr
  canvas.style.width = W + 'px'
  canvas.style.height = H + 'px'

  const ctx = canvas.getContext('2d')
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

  totalFrames = props.stats?.total_frames || 1
  videoWidth = props.stats?.video_width || 1
  plotW = W - PAD.left - PAD.right
  plotH = H - PAD.top - PAD.bottom
  xScale = (x) => PAD.left + (x / videoWidth) * plotW
  yScale = (frame) => PAD.top + (frame / totalFrames) * plotH

  return true
}

// ── Draw a single frame at progress t (0–1) ─────────────────────────────
function renderFrame(t) {
  const canvas = canvasRef.value
  if (!canvas) return
  const ctx = canvas.getContext('2d')

  ctx.clearRect(0, 0, W, H)
  ctx.fillStyle = '#0a0a0a'
  ctx.fillRect(0, 0, W, H)

  drawGrid(ctx)
  drawTrajectory(ctx, t)
  drawDetections(ctx, t)

  // Playhead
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
}

// ── Animated draw ────────────────────────────────────────────────────────
function animateDraw() {
  if (!setupLayout()) return
  stopAnimation()
  isAnimating.value = true

  const startTime = performance.now()

  function tick(now) {
    const elapsed = now - startTime
    const progress = Math.min(elapsed / ANIM_DURATION_MS, 1)
    const t = 1 - Math.pow(1 - progress, 3) // ease-out cubic

    renderFrame(t)

    if (progress < 1) {
      animationId = requestAnimationFrame(tick)
    } else {
      isAnimating.value = false
    }
  }

  animationId = requestAnimationFrame(tick)
}

// ── Static draw (full chart, no animation) ───────────────────────────────
function drawStatic() {
  if (!setupLayout()) return
  stopAnimation()
  renderFrame(1)
}

function stopAnimation() {
  if (animationId) {
    cancelAnimationFrame(animationId)
    animationId = null
  }
  isAnimating.value = false
}

// ── Public replay ────────────────────────────────────────────────────────
function replay() {
  animateDraw()
}

// ── Grid ─────────────────────────────────────────────────────────────────
function drawGrid(ctx) {
  ctx.strokeStyle = 'rgba(255,255,255,0.06)'
  ctx.lineWidth = 1
  ctx.fillStyle = 'rgba(255,255,255,0.35)'
  ctx.font = '11px Inter, sans-serif'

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

// ── Trajectory line ──────────────────────────────────────────────────────
function drawTrajectory(ctx, t) {
  const traj = props.trajectory
  if (!traj || traj.length < 2) return
  const maxFrame = t * totalFrames

  // Glow pass
  ctx.strokeStyle = 'rgba(0, 229, 255, 0.15)'
  ctx.lineWidth = 6
  ctx.lineJoin = 'round'
  tracePath(ctx, traj, maxFrame)
  ctx.stroke()

  // Main line
  ctx.strokeStyle = '#00e5ff'
  ctx.lineWidth = 2
  tracePath(ctx, traj, maxFrame)
  ctx.stroke()
}

function tracePath(ctx, traj, maxFrame) {
  ctx.beginPath()
  let started = false
  for (let i = 0; i < traj.length; i++) {
    if (traj[i].frame > maxFrame) break
    const x = xScale(traj[i].x)
    const y = yScale(traj[i].frame)
    if (!started) { ctx.moveTo(x, y); started = true }
    else { ctx.lineTo(x, y) }
  }
}

// ── Detection dots ───────────────────────────────────────────────────────
function drawDetections(ctx, t) {
  const dets = props.detections
  if (!dets || dets.length === 0) return
  const maxFrame = t * totalFrames

  for (const det of dets) {
    if (det.frame > maxFrame) continue
    const age = (maxFrame - det.frame) / totalFrames
    const alpha = Math.min(1, age * 20 + 0.3)
    const x = xScale(det.x)
    const y = yScale(det.frame)
    const r = 3 + det.confidence * 3

    ctx.beginPath()
    ctx.arc(x, y, r + 3, 0, Math.PI * 2)
    ctx.fillStyle = `rgba(255, 170, 0, ${alpha * 0.2})`
    ctx.fill()

    ctx.beginPath()
    ctx.arc(x, y, r, 0, Math.PI * 2)
    ctx.fillStyle = `rgba(255, 170, 0, ${alpha})`
    ctx.fill()
  }
}

// ── Lifecycle ────────────────────────────────────────────────────────────
function handleResize() {
  // On resize, just redraw static (don't re-animate)
  drawStatic()
}

onMounted(() => {
  nextTick(() => {
    animateDraw() // initial animated reveal
    resizeObserver = new ResizeObserver(handleResize)
    if (containerRef.value) resizeObserver.observe(containerRef.value)
  })
})

onUnmounted(() => {
  stopAnimation()
  if (resizeObserver) resizeObserver.disconnect()
})

watch(() => [props.detections, props.trajectory, props.stats], () => {
  stopAnimation()
  nextTick(animateDraw)
}, { deep: true })
</script>

<style scoped>
.trajectory-chart {
  max-width: 1400px;
  margin: 2rem auto;
  padding: 1rem;
}

.chart-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 1rem;
}

.chart-title {
  font-size: 1.25rem;
  color: #fff;
  margin: 0 0 0.25rem 0;
  font-weight: 600;
}

.chart-subtitle {
  font-size: 0.8rem;
  color: #888;
  margin: 0;
}

.replay-btn {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.45rem 0.9rem;
  font-size: 0.8rem;
  font-weight: 600;
  color: #00e5ff;
  background: rgba(0, 229, 255, 0.08);
  border: 1px solid rgba(0, 229, 255, 0.25);
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.2s ease;
  white-space: nowrap;
  flex-shrink: 0;
}

.replay-btn:hover {
  background: rgba(0, 229, 255, 0.15);
  border-color: rgba(0, 229, 255, 0.5);
  transform: translateY(-1px);
}

.replay-btn.animating {
  opacity: 0.5;
  pointer-events: none;
}

.replay-icon {
  width: 14px;
  height: 14px;
}

.replay-btn.animating .replay-icon {
  animation: spin-replay 1s linear infinite;
}

@keyframes spin-replay {
  to { transform: rotate(-360deg); }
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

@media (max-width: 768px) {
  .chart-header {
    flex-direction: column;
    align-items: center;
    gap: 0.75rem;
    text-align: center;
  }
}
</style>
