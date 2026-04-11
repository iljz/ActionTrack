# Implementation Plan: Frontend Overhaul

## Overview

Replace the monolithic `App.vue` with a component-based Vue 3 SPA driven by a 4-step workflow stepper (Upload → Configure → Process → Results). Centralized reactive state via `useAppState` composable. Minimalistic dark theme with turquoise accents. Side-by-side synchronized video comparison. Property-based tests with fast-check + Vitest.

## Tasks

- [x] 1. Set up project dependencies and file structure
  - Install `vitest`, `@vue/test-utils`, `fast-check`, `jsdom` as dev dependencies in `app/frontend/`
  - Add `"test": "vitest --run"` script to `package.json`
  - Create directory structure: `src/composables/`, `src/components/`
  - Create empty placeholder files for all 7 components and the composable
  - _Requirements: 1.1_

- [x] 2. Implement useAppState composable
  - [x] 2.1 Create `src/composables/useAppState.js` with centralized reactive state
    - Define `state` reactive object with all fields: `currentStep`, `completedSteps`, `file`, `filePreviewUrl`, `everyN`, `minConf`, `processing`, `statusMessage`, `error`, `jobId`, `inputVideoUrl`, `outputVideoUrl`, `stats`
    - Define STEPS constant array with key, label, icon for each step
    - Export `useAppState()` returning state + all action functions
    - _Requirements: 1.2, 1.3, 10.1_

  - [x] 2.2 Implement action functions in useAppState
    - `setFile(file)`: validate MIME starts with `video/`, set file + preview URL, reset results via `resetResults()`
    - `updateSettings({ everyN, minConf })`: clamp everyN to [1,30] int, minConf to [0,1] float
    - `goToStep(index)`: only allow if index is in completedSteps or is next step; block if processing
    - `startProcessing()`: set processing=true, error=null, currentStep=2
    - `completeProcessing(data)`: atomically set jobId, stats, inputVideoUrl, outputVideoUrl, currentStep=3, add steps 2,3 to completedSteps
    - `setError(msg)`: set error, processing=false
    - `resetResults()`: clear jobId, stats, inputVideoUrl, outputVideoUrl, error
    - _Requirements: 2.3, 2.4, 2.5, 3.4, 3.6, 4.1, 4.2, 10.2, 10.3_

  - [x]* 2.3 Write property test: Workflow step navigation invariant
    - **Property 1: Workflow step navigation invariant**
    - Generate random sequences of step indices, completedSteps sets, and processing flags
    - Assert: goToStep only succeeds for completed or next step; completing step N adds N to completedSteps and advances currentStep to N+1; processing blocks all navigation
    - **Validates: Requirements 2.3, 2.4, 2.5**

  - [x]* 2.4 Write property test: File MIME type validation
    - **Property 2: File MIME type validation**
    - Generate random strings as MIME types
    - Assert: setFile accepts iff MIME starts with "video/"; rejects otherwise with error; state unchanged on rejection
    - **Validates: Requirements 3.4, 3.6**

  - [x]* 2.5 Write property test: Settings value clamping
    - **Property 3: Settings value clamping**
    - Generate random integers and floats
    - Assert: everyN always in [1,30], minConf always in [0,1] after updateSettings
    - **Validates: Requirements 4.1, 4.2**

  - [x]* 2.6 Write property test: State reset on new file selection
    - **Property 5: State reset on new file selection**
    - Generate random populated state (non-null jobId, stats, outputVideoUrl), then call setFile with a new valid file
    - Assert: all result fields reset to initial values; new file reference preserved; settings preserved
    - **Validates: Requirements 10.2**

  - [x]* 2.7 Write property test: Atomic state update on processing complete
    - **Property 6: Atomic state update on processing complete**
    - Generate random valid ProcessResponse objects, call completeProcessing
    - Assert: all state fields match response data; no partial update observable
    - **Validates: Requirements 10.3**

- [x] 3. Checkpoint - Ensure composable and property tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 4. Implement WorkflowStepper component
  - [x] 4.1 Create `src/components/WorkflowStepper.vue`
    - Render 4 steps from STEPS constant with icons and labels
    - Accept props: `currentStep`, `completedSteps`, `processing`
    - Emit `navigate(stepIndex)` on click of completed steps
    - Apply CSS classes: `.active` (turquoise), `.completed` (dimmed turquoise), `.upcoming` (gray), `.disabled` (while processing)
    - Horizontal layout with step circles connected by lines
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5_

- [x] 5. Implement UploadPanel component
  - [x] 5.1 Create `src/components/UploadPanel.vue`
    - Drag-and-drop zone with `@dragover`, `@drop`, `@dragleave` handlers
    - Hidden file input triggered by click on drop zone, `accept="video/*"`
    - Display file name and size when file selected
    - Display error message for non-video files
    - Show video preview using `filePreviewUrl` from state
    - Emit `fileSelected(file)` on valid file selection
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6_

- [x] 6. Implement SettingsPanel component
  - [x] 6.1 Create `src/components/SettingsPanel.vue`
    - Numeric input for "Every N Frames": default 3, min 1, max 30
    - Numeric input for "Min Confidence": default 0.50, min 0, max 1, step 0.05
    - Brief description text for each parameter
    - Emit `update({ everyN, minConf })` on change
    - Emit `process()` on "Process Video" button click
    - _Requirements: 4.1, 4.2, 4.3, 4.4_

- [x] 7. Implement ProcessingView component
  - [x] 7.1 Create `src/components/ProcessingView.vue`
    - Animated CSS loading spinner when `processing` is true
    - Display `statusMessage` text
    - On mount: build FormData with file + settings, POST to `/api/process-with-stats`
    - On success: call `completeProcessing(data)` with job_id, stats, video URLs
    - On error: call `setError(msg)`, show retry button and back-to-configure button
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_

- [x] 8. Checkpoint - Ensure upload through processing flow works
  - Ensure all tests pass, ask the user if questions arise.

- [x] 9. Implement VideoComparison component
  - [x] 9.1 Create `src/components/VideoComparison.vue`
    - Two `<video>` elements with `ref` for original and cropped
    - Labels: "Original" and "Cropped 9:16"
    - Props: `inputVideoUrl`, `outputVideoUrl`
    - Synchronized playback: mirror play/pause/seeked events between videos using a guard flag to prevent infinite loops
    - Side-by-side layout at ≥900px, stacked below 900px via CSS media query
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 9.1_

  - [x]* 9.2 Write unit test for VideoComparison sync logic (Optional - skipped for MVP)
    - Test that play/pause/seek on one video triggers the same on the other
    - Test guard flag prevents infinite event loops
    - **Validates: Requirements 6.4, 6.5**

- [x] 10. Implement StatsDisplay component
  - [x] 10.1 Create `src/components/StatsDisplay.vue`
    - Props: `stats` object
    - Render metric cards: total frames, detections count, detection rate %, resolution, FPS, crop width
    - Detection rate card gets `.highlight` class with turquoise emphasis
    - Grid layout for cards
    - _Requirements: 7.1, 7.2, 7.3_

- [x] 11. Implement ResultsView component
  - [x] 11.1 Create `src/components/ResultsView.vue`
    - Reads state internally via `useAppState()`
    - Renders `VideoComparison` with inputVideoUrl and outputVideoUrl
    - Renders `StatsDisplay` with stats
    - VideoComparison is primary element, visible without scrolling
    - _Requirements: 6.6, 7.1_

- [x] 12. Wire everything together in App.vue
  - [x] 12.1 Rewrite `src/App.vue` as layout shell
    - Import and use `useAppState`
    - Render `WorkflowStepper` at top with currentStep, completedSteps, processing props
    - Conditionally render step content based on `currentStep`: UploadPanel (0), SettingsPanel (1), ProcessingView (2), ResultsView (3)
    - Wire stepper `navigate` event to `goToStep`
    - Wire UploadPanel `fileSelected` to `setFile` + auto-advance to step 1
    - Wire SettingsPanel `update` to `updateSettings`, `process` to `startProcessing`
    - Remove all old monolithic code (sidebar, trajectory canvas, detections table)
    - _Requirements: 1.1, 1.2, 1.3, 10.1, 10.4_

  - [x] 12.2 Apply global dark theme styles in App.vue
    - Background: #0a0a0a, card backgrounds: #111
    - Text: #fff primary, #ccc secondary
    - Accent: #00e5ff for buttons, active states, focus indicators
    - Borders: rgba(255,255,255,0.08), minimal box shadows
    - System sans-serif font stack, max 3 font weight variations
    - Responsive: content max-width centered, readable at 768px–1920px
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 9.2_

- [x] 13. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Property tests use fast-check + Vitest as specified in the design
- The backend API is unchanged; only the frontend is being overhauled
- No sidebar, trajectory canvas, or detections table in the new design
