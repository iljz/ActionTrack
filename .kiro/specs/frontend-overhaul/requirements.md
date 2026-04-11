# Requirements Document

## Introduction

Frontend overhaul of the Ball Tracker video clipper application. The current app is a single-file Vue 3 SPA that handles video upload, YOLO-based ball detection processing, and result display. This overhaul redesigns the frontend with an intentional data flow and step-by-step workflow — from video input through processing to side-by-side comparison output — replacing the current monolithic layout with a structured, minimal multi-step experience.

## Glossary

- **App**: The Ball Tracker Vue 3 single-page application
- **Upload_Panel**: The UI region where users select or drag-and-drop a video file for processing
- **Settings_Panel**: The UI region where users configure detection parameters (frame sampling rate, minimum confidence threshold)
- **Processing_View**: The UI state displayed while the backend is actively processing a video, showing progress feedback
- **Results_View**: The UI state displayed after processing completes, containing video comparison and statistics
- **Video_Comparison**: The side-by-side display of the original input video and the cropped 9:16 output video
- **Stats_Display**: The UI component that renders detection statistics (total frames, detection count, detection rate, resolution, FPS, crop width)
- **Workflow_Stepper**: The visual indicator showing the user's current position in the upload → configure → process → review pipeline
- **Backend_API**: The Flask server exposing endpoints for video processing, file download, and storage listing

## Requirements

### Requirement 1: Component Architecture

**User Story:** As a developer, I want the frontend decomposed into focused single-responsibility Vue components, so that the codebase is maintainable and each piece of the workflow can evolve independently.

#### Acceptance Criteria

1. THE App SHALL be structured as a set of Vue single-file components organized under `src/components/`, with each workflow step (upload, settings, processing, results) as a separate component
2. THE App SHALL use a central reactive state object (Vue `reactive` or `ref`) to share data between components instead of deeply nested prop chains
3. WHEN a component emits a state change, THE App SHALL propagate that change through the shared state so all dependent components reflect the update within the same render cycle

### Requirement 2: Workflow Stepper

**User Story:** As a user, I want to see where I am in the video processing pipeline, so that I understand what steps remain before I get my result.

#### Acceptance Criteria

1. THE Workflow_Stepper SHALL display the sequential steps: Upload, Configure, Processing, Results
2. THE Workflow_Stepper SHALL visually distinguish the current active step from completed and upcoming steps using color and icon differentiation
3. WHEN a step is completed, THE Workflow_Stepper SHALL mark that step as complete and advance the active indicator to the next step
4. WHEN the user clicks a completed step in the Workflow_Stepper, THE App SHALL navigate back to that step, preserving any data already entered
5. WHILE the Processing step is active, THE Workflow_Stepper SHALL disable navigation to other steps

### Requirement 3: Video Upload

**User Story:** As a user, I want to upload a video file via drag-and-drop or file picker, so that I can submit it for ball tracking and cropping.

#### Acceptance Criteria

1. THE Upload_Panel SHALL accept video files via drag-and-drop onto a designated drop zone
2. THE Upload_Panel SHALL accept video files via a native file picker triggered by clicking the drop zone
3. WHEN a video file is selected, THE Upload_Panel SHALL display the file name and file size
4. WHEN a non-video file is dropped or selected, THE Upload_Panel SHALL display an error message stating that only video files are accepted
5. WHEN a video file is selected, THE Upload_Panel SHALL generate a local preview URL and display a video thumbnail or playable preview
6. THE Upload_Panel SHALL accept files with MIME types starting with "video/"

### Requirement 4: Processing Settings

**User Story:** As a user, I want to configure detection parameters before processing, so that I can tune accuracy and speed for my specific video.

#### Acceptance Criteria

1. THE Settings_Panel SHALL provide a numeric input for "Every N Frames" with a default value of 3, a minimum of 1, and a maximum of 30
2. THE Settings_Panel SHALL provide a numeric input for "Min Confidence" with a default value of 0.50, a minimum of 0, a maximum of 1, and a step of 0.05
3. WHEN the user modifies a setting value, THE Settings_Panel SHALL update the shared state immediately
4. THE Settings_Panel SHALL display a brief description of each parameter explaining its effect on processing

### Requirement 5: Video Processing and Progress Feedback

**User Story:** As a user, I want to see that my video is being processed and get feedback on progress, so that I know the system is working and can estimate wait time.

#### Acceptance Criteria

1. WHEN the user initiates processing, THE App SHALL send the video file and configured parameters to the Backend_API `POST /process-with-stats` endpoint
2. WHILE the Backend_API is processing, THE Processing_View SHALL display an animated loading indicator
3. WHILE the Backend_API is processing, THE Processing_View SHALL display a text status message (e.g., "Processing your video...")
4. IF the Backend_API returns an error response, THEN THE Processing_View SHALL display the error message from the response and allow the user to retry or go back to the Configure step
5. WHEN processing completes successfully, THE App SHALL transition to the Results step automatically

### Requirement 6: Side-by-Side Video Comparison

**User Story:** As a user, I want to see the original and cropped videos side by side after processing, so that I can evaluate the quality of the automated tracking and crop.

#### Acceptance Criteria

1. THE Video_Comparison SHALL display the original input video and the cropped 9:16 output video side by side in a two-column layout
2. THE Video_Comparison SHALL label each video clearly as "Original" and "Cropped 9:16"
3. THE Video_Comparison SHALL provide standard playback controls (play, pause, seek) on each video independently
4. WHEN the user plays one video, THE Video_Comparison SHALL synchronize playback of the other video so both play from the same timestamp
5. WHEN the user seeks in one video, THE Video_Comparison SHALL seek the other video to the same timestamp
6. THE Video_Comparison SHALL be displayed as the primary element in the Results_View, visible without scrolling on a standard 1080p display

### Requirement 7: Detection Statistics Display

**User Story:** As a user, I want to see detection statistics after processing, so that I can assess how well the tracker performed on my video.

#### Acceptance Criteria

1. WHEN processing completes, THE Stats_Display SHALL render the following metrics: total frames, detections count, detection rate percentage, video resolution, FPS, and crop width
2. THE Stats_Display SHALL present each metric as a labeled card with the value prominently displayed
3. THE Stats_Display SHALL highlight the detection rate metric with distinct visual emphasis

### Requirement 8: Visual Design and Color Scheme

**User Story:** As a user, I want a clean, minimalistic interface with a cohesive dark color scheme, so that the app feels modern and the video content remains the visual focus.

#### Acceptance Criteria

1. THE App SHALL use a minimalistic visual design with ample whitespace, flat UI elements, and no unnecessary decorative elements
2. THE App SHALL use a color palette based on black (#0a0a0a background, #111 cards), white (#fff primary text, #ccc secondary text), and turquoise blue (#00e5ff accents, active states, and interactive highlights)
3. THE App SHALL apply turquoise blue (#00e5ff) consistently for all interactive elements including buttons, active stepper steps, and focus indicators
4. THE App SHALL use subtle borders (rgba(255,255,255,0.08)) and minimal box shadows to separate content sections rather than heavy visual dividers
5. THE App SHALL use a single sans-serif font family (system font stack) with no more than three font weight variations across the entire interface

### Requirement 9: Responsive Layout

**User Story:** As a user, I want the application to be usable on different screen sizes, so that I can use it on both desktop and smaller laptop displays.

#### Acceptance Criteria

1. THE App SHALL use a responsive layout that adapts the Video_Comparison from side-by-side to stacked when the viewport width is below 900px
2. THE App SHALL maintain readable text sizes and usable control sizes at viewport widths from 768px to 1920px

### Requirement 10: Data Flow Integrity

**User Story:** As a developer, I want a clear, unidirectional data flow from upload through processing to results, so that the application state is predictable and debuggable.

#### Acceptance Criteria

1. THE App SHALL maintain a single source of truth for the current workflow state (selected file, settings, job ID, stats, video URLs) in a centralized state store
2. WHEN the user starts a new upload, THE App SHALL reset all processing results (stats, output video URL) to their initial empty state
3. WHEN the Backend_API returns processing results, THE App SHALL update the centralized state store with stats and video URLs in a single atomic operation
4. THE App SHALL derive all displayed data from the centralized state store rather than from local component state
