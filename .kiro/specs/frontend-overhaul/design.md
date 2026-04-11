# Design Document — Frontend Overhaul

## Overview

This design replaces the current monolithic single-file `App.vue` with a component-based Vue 3 SPA driven by a linear workflow stepper. The app guides users through four steps — Upload, Configure, Process, Results — with a centralized reactive state store.

The backend API (Flask on port 5001, proxied at `/api`) is unchanged. The frontend consumes two endpoints:

| Endpoint | Method | Purpose |
|---|---|---|
| `/process-with-stats` | POST | Upload video + params, returns job_id, stats |
| `/download/<job_id>/<type>` | GET | Stream input or output video for a job |

The visual language is minimalistic dark-mode: black backgrounds, white text, turquoise blue (#00e5ff) accents, flat UI, system sans-serif font stack.

## Architecture

### High-Level Architecture

```
┌───────────────────────────────────────────────┐
│  Browser (Vue 3 SPA, Vite dev server on :3000)│
│                                               │
│  ┌─────────────────────────────────────────┐  │
│  │  App.vue (layout shell)                 │  │
│  │  ┌───────────────────────────────────┐  │  │
│  │  │ WorkflowStepper                   │  │  │
│  │  └───────────────────────────────────┘  │  │
│  │  ┌───────────────────────────────────┐  │  │
│  │  │ Step Content (conditional render) │  │  │
│  │  │  - UploadPanel                    │  │  │
│  │  │  - SettingsPanel                  │  │  │
│  │  │  - ProcessingView                 │  │  │
│  │  │  - ResultsView                    │  │  │
│  │  │    ├ VideoComparison              │  │  │
│  │  │    └ StatsDisplay                 │  │  │
│  │  └───────────────────────────────────┘  │  │
│  └─────────────────────────────────────────┘  │
└───────────────────────────────────────────────┘
         │  fetch /api/*
         ▼
┌───────────────────────────────────────────────┐
│  Flask Backend (:5001)                        │
│  POST /process-with-stats                     │
│  GET  /download/<job_id>/<type>               │
└───────────────────────────────────────────────┘
```

### File Structure

```
src/
  composables/
    useAppState.js      ← centralized reactive state + actions
  components/
    WorkflowStepper.vue
    UploadPanel.vue
    SettingsPanel.vue
    ProcessingView.vue
    ResultsView.vue
    VideoComparison.vue
    StatsDisplay.vue
  App.vue               ← layout shell: stepper + step router
  main.js
```

### Data Flow

```mermaid
flowchart TD
    A[User selects file] -->|setFile| B[UploadPanel]
    B -->|advance step| C[SettingsPanel]
    C -->|set everyN, minConf| D[User clicks Process]
    D -->|POST /process-with-stats| E[ProcessingView]
    E -->|on success: atomic state update| F[ResultsView]
    F --> G[VideoComparison]
    F --> H[StatsDisplay]
    G <-->|sync playback| G
```

All data flows through `useAppState`. Components read from state and call action functions. No component holds processing results in local data.

## Components and Interfaces

### useAppState composable

```js
// src/composables/useAppState.js
import { reactive } from 'vue'

const state = reactive({
  // Workflow
  currentStep: 0,            // 0=Upload, 1=Configure, 2=Processing, 3=Results
  completedSteps: [],         // [0, 1, ...] — indices of completed steps

  // Upload
  file: null,                 // File object
  filePreviewUrl: null,       // blob URL for local preview

  // Settings
  everyN: 3,
  minConf: 0.50,

  // Processing
  processing: false,
  statusMessage: '',
  error: null,

  // Results
  jobId: null,
  inputVideoUrl: null,
  outputVideoUrl: null,
  stats: null,
})
```

### Action functions (exported from useAppState)

| Action | Mutates | Triggered by |
|---|---|---|
| `setFile(file)` | `file`, `filePreviewUrl`, resets results | UploadPanel |
| `updateSettings({ everyN, minConf })` | `everyN`, `minConf` | SettingsPanel |
| `goToStep(index)` | `currentStep` (if step completed or next) | WorkflowStepper, auto-advance |
| `startProcessing()` | `processing=true`, `error=null`, `currentStep=2` | SettingsPanel "Process" button |
| `completeProcessing(data)` | `jobId`, `stats`, `inputVideoUrl`, `outputVideoUrl`, `currentStep=3` | ProcessingView on API success |
| `setError(msg)` | `error`, `processing=false` | ProcessingView on API error |
| `resetResults()` | clears all result fields | `setFile` internally |

### Component Props & Events

| Component | Props (from state) | Emits |
|---|---|---|
| `WorkflowStepper` | `currentStep`, `completedSteps`, `processing` | `navigate(stepIndex)` |
| `UploadPanel` | `file`, `filePreviewUrl` | `fileSelected(file)` |
| `SettingsPanel` | `everyN`, `minConf` | `update(settings)`, `process()` |
| `ProcessingView` | `processing`, `statusMessage`, `error`, `file`, `everyN`, `minConf` | (calls actions directly) |
| `ResultsView` | — (reads state internally) | — |
| `VideoComparison` | `inputVideoUrl`, `outputVideoUrl`, `stats` | — |
| `StatsDisplay` | `stats` | — |

### Video Synchronization (Requirement 6)

`VideoComparison` holds two `<video>` refs. On `play`/`pause`/`seeked` events from either video, it mirrors the action to the other with a guard flag to prevent infinite loops.

```
originalVideo.addEventListener('play',   () => croppedVideo.play())
originalVideo.addEventListener('pause',  () => croppedVideo.pause())
originalVideo.addEventListener('seeked', () => croppedVideo.currentTime = originalVideo.currentTime)
// Mirror listeners on croppedVideo → originalVideo, with a guard flag to prevent loops
```

### Responsive Behavior

| Breakpoint | Layout change |
|---|---|
| ≥ 900px | Video comparison side-by-side |
| < 900px | Video comparison stacked vertically |

Implemented via CSS media queries in each component's `<style scoped>` block. No CSS framework.

## Data Models

### API Response: `POST /process-with-stats`

```ts
interface ProcessResponse {
  job_id: string
  stats: Stats
  detections: Detection[]      // stored but not displayed in this minimal version
  trajectory: TrajectoryPoint[] // stored but not displayed in this minimal version
}

interface Stats {
  total_frames: number
  frames_sampled: number
  detections_count: number
  detection_rate: number      // 0–100
  video_width: number
  video_height: number
  crop_width: number
  fps: number
}
```

### Workflow Step Enum

```js
const STEPS = [
  { key: 'upload',     label: 'Upload',     icon: '📁' },
  { key: 'configure',  label: 'Configure',  icon: '⚙️' },
  { key: 'processing', label: 'Processing', icon: '⏳' },
  { key: 'results',    label: 'Results',    icon: '✅' },
]
```

## Correctness Properties

### Property 1: Workflow step navigation invariant

*For any* sequence of step transitions, the workflow stepper SHALL only allow navigation to a step if that step's index is in the `completedSteps` set, and completing step N SHALL always result in step N being added to `completedSteps` and `currentStep` advancing to N+1 (capped at the last step). While `processing` is true, navigation to any step SHALL be rejected.

**Validates: Requirements 2.3, 2.4, 2.5**

### Property 2: File MIME type validation

*For any* file object, the upload panel SHALL accept it if and only if its MIME type starts with `"video/"`. Files with any other MIME type SHALL be rejected with an error, and the app state SHALL remain unchanged.

**Validates: Requirements 3.4, 3.6**

### Property 3: Settings value clamping

*For any* numeric input value for `everyN`, the stored value SHALL be clamped to the integer range [1, 30]. *For any* numeric input value for `minConf`, the stored value SHALL be clamped to the float range [0, 1]. Values outside these ranges SHALL never appear in the centralized state.

**Validates: Requirements 4.1, 4.2**

### Property 4: Video playback synchronization

*For any* timestamp T within the video duration, when one video (original or cropped) is played or seeked to T, the other video's `currentTime` SHALL equal T (within a tolerance of ±0.05s). This SHALL hold regardless of which video initiated the action.

**Validates: Requirements 6.4, 6.5**

### Property 5: State reset on new file selection

*For any* app state where processing results are populated (jobId, stats, outputVideoUrl are non-null), calling `setFile` with a new file SHALL reset all result fields to their initial empty values while preserving the new file reference and settings.

**Validates: Requirements 10.2**

### Property 6: Atomic state update on processing complete

*For any* valid `ProcessResponse` object, calling `completeProcessing` SHALL set all corresponding state fields in a single operation such that no intermediate state is observable where some fields are updated and others are not.

**Validates: Requirements 10.3**

## Error Handling

| Scenario | Handling |
|---|---|
| Non-video file selected | `setFile` rejects the file, sets `state.error` with message "Only video files are accepted" |
| Network error during upload | `ProcessingView` catches fetch error, sets `state.error`, shows retry button |
| Backend returns 4xx/5xx | `ProcessingView` parses error JSON, displays `error` field from response, offers retry |
| Backend returns malformed JSON | Catch block sets generic error message "Processing failed" |
| Video element fails to load | `VideoComparison` listens for `error` event on `<video>`, displays fallback message |

## Testing Strategy

### Unit Tests (Vitest)

- `useAppState` actions: verify each action mutates state correctly
- Workflow step transitions: specific sequences (complete upload → advance to configure, etc.)
- Error state handling: verify error messages for each error scenario

### Property-Based Tests (fast-check + Vitest)

Library: [fast-check](https://github.com/dubzzz/fast-check)

| Property | What it generates | What it asserts |
|---|---|---|
| P1: Workflow navigation | Random step indices, completion sets, processing flag | Only completed steps navigable; completing N advances to N+1; processing blocks all nav |
| P2: MIME validation | Random strings as MIME types | Accepted iff starts with "video/" |
| P3: Settings clamping | Random integers and floats | everyN in [1,30], minConf in [0,1] |
| P4: Video sync | Random timestamps in [0, duration] | Both videos at same currentTime after sync |
| P5: State reset | Random populated state objects | All result fields cleared after setFile |
| P6: Atomic update | Random ProcessResponse objects | All state fields match response after completeProcessing |

### Component Tests (Vitest + @vue/test-utils)

- `WorkflowStepper`: renders 4 steps, correct CSS classes for active/completed/upcoming
- `UploadPanel`: drop zone renders, file selection updates state
- `SettingsPanel`: inputs render with defaults
- `ProcessingView`: loading indicator visible when processing, error message when error set
- `VideoComparison`: two video elements rendered, labels correct
- `StatsDisplay`: metric cards rendered with correct values
