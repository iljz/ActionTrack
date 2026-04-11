import { describe, it, expect, beforeEach } from 'vitest'
import * as fc from 'fast-check'
import { useAppState } from '../composables/useAppState.js'

describe('useAppState', () => {
  let appState

  beforeEach(() => {
    // Get a fresh instance for each test
    appState = useAppState()
    // Reset state to initial values
    appState.state.currentStep = 0
    appState.state.completedSteps = []
    appState.state.file = null
    appState.state.filePreviewUrl = null
    appState.state.everyN = 3
    appState.state.minConf = 0.50
    appState.state.processing = false
    appState.state.statusMessage = ''
    appState.state.error = null
    appState.state.jobId = null
    appState.state.inputVideoUrl = null
    appState.state.outputVideoUrl = null
    appState.state.stats = null
  })

  describe('Property 1: Workflow step navigation invariant', () => {
    it('should only allow navigation to completed steps', () => {
      fc.assert(
        fc.property(
          fc.integer({ min: 0, max: 3 }),
          fc.array(fc.integer({ min: 0, max: 3 }), { maxLength: 4 }),
          (targetStep, completedSteps) => {
            // Setup: mark steps as completed
            appState.state.completedSteps = [...new Set(completedSteps)]
            appState.state.currentStep = 0
            appState.state.processing = false

            const result = appState.goToStep(targetStep)

            const isCompleted = appState.state.completedSteps.includes(targetStep)
            const isNextStep = targetStep === 0 + 1 // currentStep was 0

            // Should succeed only if target is completed or is next step
            if (isCompleted || isNextStep) {
              expect(result).toBe(true)
              expect(appState.state.currentStep).toBe(targetStep)
            } else {
              expect(result).toBe(false)
              expect(appState.state.currentStep).toBe(0)
            }
          }
        )
      )
    })

    it('should block all navigation when processing is true', () => {
      fc.assert(
        fc.property(
          fc.integer({ min: 0, max: 3 }),
          (targetStep) => {
            appState.state.processing = true
            appState.state.currentStep = 2
            appState.state.completedSteps = [0, 1, 2]

            const result = appState.goToStep(targetStep)

            expect(result).toBe(false)
            expect(appState.state.currentStep).toBe(2) // Should remain unchanged
          }
        )
      )
    })

    it('should advance currentStep and add to completedSteps when completing a step', () => {
      // Simulate completing upload (step 0)
      const mockFile = new File(['test'], 'test.mp4', { type: 'video/mp4' })

      appState.setFile(mockFile)

      expect(appState.state.completedSteps).toContain(0)
      expect(appState.state.completedSteps).toContain(1)
      expect(appState.state.currentStep).toBe(1)
    })
  })

  describe('Property 2: File MIME type validation', () => {
    it('should accept files with MIME type starting with "video/"', () => {
      fc.assert(
        fc.property(
          fc.constantFrom('video/mp4', 'video/avi', 'video/quicktime', 'video/x-matroska'),
          fc.string({ minLength: 1, maxLength: 20 }),
          (mimeType, filename) => {
            const mockFile = new File(['test'], filename, { type: mimeType })
            const result = appState.setFile(mockFile)

            expect(result).toBe(true)
            expect(appState.state.file).toBe(mockFile)
            expect(appState.state.error).toBe(null)
            expect(appState.state.filePreviewUrl).toBeTruthy()
          }
        )
      )
    })

    it('should reject files without "video/" MIME type prefix', () => {
      fc.assert(
        fc.property(
          fc.constantFrom('image/png', 'audio/mp3', 'text/plain', 'application/pdf'),
          fc.string({ minLength: 1, maxLength: 20 }),
          (mimeType, filename) => {
            const mockFile = new File(['test'], filename, { type: mimeType })
            const previousState = { ...appState.state }

            const result = appState.setFile(mockFile)

            expect(result).toBe(false)
            expect(appState.state.error).toBe('Only video files are accepted')
            expect(appState.state.file).toBe(previousState.file)
          }
        )
      )
    })
  })

  describe('Property 3: Settings value clamping', () => {
    it('should clamp everyN to integer range [1, 30]', () => {
      fc.assert(
        fc.property(
          fc.integer({ min: -100, max: 100 }),
          (value) => {
            appState.updateSettings({ everyN: value })

            expect(appState.state.everyN).toBeGreaterThanOrEqual(1)
            expect(appState.state.everyN).toBeLessThanOrEqual(30)
            expect(Number.isInteger(appState.state.everyN)).toBe(true)
          }
        )
      )
    })

    it('should clamp minConf to float range [0, 1]', () => {
      fc.assert(
        fc.property(
          fc.float({ min: -10, max: 10 }),
          (value) => {
            appState.updateSettings({ minConf: value })

            expect(appState.state.minConf).toBeGreaterThanOrEqual(0)
            expect(appState.state.minConf).toBeLessThanOrEqual(1)
          }
        )
      )
    })
  })

  describe('Property 5: State reset on new file selection', () => {
    it('should reset all result fields while preserving new file and settings', () => {
      fc.assert(
        fc.property(
          fc.record({
            jobId: fc.string({ minLength: 5, maxLength: 20 }),
            everyN: fc.integer({ min: 1, max: 30 }),
            minConf: fc.float({ min: 0, max: 1 }),
          }),
          (initialState) => {
            // Populate state with results
            appState.state.jobId = initialState.jobId
            appState.state.stats = { total_frames: 100 }
            appState.state.inputVideoUrl = '/api/download/123/input'
            appState.state.outputVideoUrl = '/api/download/123/output'
            appState.state.everyN = initialState.everyN
            appState.state.minConf = initialState.minConf

            // Select a new file
            const newFile = new File(['new'], 'new.mp4', { type: 'video/mp4' })
            appState.setFile(newFile)

            // Assert: results cleared, file updated, settings preserved
            expect(appState.state.jobId).toBe(null)
            expect(appState.state.stats).toBe(null)
            expect(appState.state.inputVideoUrl).toBe(null)
            expect(appState.state.outputVideoUrl).toBe(null)
            expect(appState.state.file).toBe(newFile)
            expect(appState.state.everyN).toBe(initialState.everyN)
            expect(appState.state.minConf).toBe(initialState.minConf)
          }
        )
      )
    })
  })

  describe('Property 6: Atomic state update on processing complete', () => {
    it('should update all state fields atomically from ProcessResponse', () => {
      fc.assert(
        fc.property(
          fc.record({
            job_id: fc.string({ minLength: 5, maxLength: 20 }),
            stats: fc.record({
              total_frames: fc.integer({ min: 1, max: 10000 }),
              frames_sampled: fc.integer({ min: 1, max: 1000 }),
              detections_count: fc.integer({ min: 0, max: 1000 }),
              detection_rate: fc.float({ min: 0, max: 100 }),
              video_width: fc.integer({ min: 320, max: 3840 }),
              video_height: fc.integer({ min: 240, max: 2160 }),
              crop_width: fc.integer({ min: 100, max: 1000 }),
              fps: fc.float({ min: 1, max: 120 }),
            }),
          }),
          (responseData) => {
            appState.completeProcessing(responseData)

            // Assert: all fields match response data
            expect(appState.state.jobId).toBe(responseData.job_id)
            expect(appState.state.stats).toStrictEqual(responseData.stats)
            expect(appState.state.inputVideoUrl).toBe(`/api/download/${responseData.job_id}/input`)
            expect(appState.state.outputVideoUrl).toBe(`/api/download/${responseData.job_id}/output`)
            expect(appState.state.processing).toBe(false)
            expect(appState.state.statusMessage).toBe('')
            expect(appState.state.currentStep).toBe(3)
            expect(appState.state.completedSteps).toContain(2)
            expect(appState.state.completedSteps).toContain(3)
          }
        )
      )
    })
  })

  describe('Unit tests for action functions', () => {
    it('setError should set error message and stop processing', () => {
      appState.state.processing = true
      appState.state.statusMessage = 'Processing...'

      appState.setError('Something went wrong')

      expect(appState.state.error).toBe('Something went wrong')
      expect(appState.state.processing).toBe(false)
      expect(appState.state.statusMessage).toBe('')
    })

    it('startProcessing should set processing state and advance to step 2', () => {
      appState.state.currentStep = 1
      appState.state.error = 'Previous error'

      appState.startProcessing()

      expect(appState.state.processing).toBe(true)
      expect(appState.state.error).toBe(null)
      expect(appState.state.currentStep).toBe(2)
      expect(appState.state.statusMessage).toBe('Processing your video...')
      expect(appState.state.completedSteps).toContain(1)
    })

    it('resetResults should clear all result fields', () => {
      appState.state.jobId = '123'
      appState.state.inputVideoUrl = '/api/download/123/input'
      appState.state.outputVideoUrl = '/api/download/123/output'
      appState.state.stats = { total_frames: 100 }
      appState.state.error = 'Error'

      appState.resetResults()

      expect(appState.state.jobId).toBe(null)
      expect(appState.state.inputVideoUrl).toBe(null)
      expect(appState.state.outputVideoUrl).toBe(null)
      expect(appState.state.stats).toBe(null)
      expect(appState.state.error).toBe(null)
    })
  })
})
