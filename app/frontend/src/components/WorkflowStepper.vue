<template>
  <div class="workflow-stepper">
    <div
      v-for="(step, index) in STEPS"
      :key="step.key"
      class="step-wrapper"
    >
      <div
        class="step"
        :class="{
          active: index === currentStep,
          completed: completedSteps.includes(index),
          upcoming: index > currentStep && !completedSteps.includes(index),
          disabled: processing
        }"
        @click="handleStepClick(index)"
      >
        <div class="step-circle">
          <component :is="getIconComponent(step.icon)" class="step-icon" />
        </div>
        <div class="step-label">{{ step.label }}</div>
      </div>
      <div v-if="index < STEPS.length - 1" class="step-connector"></div>
    </div>
  </div>
</template>

<script setup>
import IconUpload from './icons/IconUpload.vue'
import IconSettings from './icons/IconSettings.vue'
import IconClock from './icons/IconClock.vue'
import IconCheck from './icons/IconCheck.vue'

const iconMap = {
  upload: IconUpload,
  settings: IconSettings,
  clock: IconClock,
  check: IconCheck
}

defineProps({
  currentStep: {
    type: Number,
    required: true
  },
  completedSteps: {
    type: Array,
    required: true
  },
  processing: {
    type: Boolean,
    required: true
  },
  STEPS: {
    type: Array,
    required: true
  }
})

const emit = defineEmits(['navigate'])

function getIconComponent(iconName) {
  return iconMap[iconName] || IconUpload
}

function handleStepClick(index) {
  emit('navigate', index)
}
</script>

<style scoped>
.workflow-stepper {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2rem 1rem;
  gap: 0;
}

.step-wrapper {
  display: flex;
  align-items: center;
  flex: 0 0 auto;
}

.step {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.5rem;
  cursor: pointer;
  user-select: none;
  transition: all 0.2s ease;
}

.step.disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.step.upcoming {
  cursor: default;
}

.step-circle {
  width: 3rem;
  height: 3rem;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(255, 255, 255, 0.08);
  border: 2px solid rgba(255, 255, 255, 0.15);
  transition: all 0.2s ease;
}

.step.active .step-circle {
  background: #00e5ff;
  border-color: #00e5ff;
  box-shadow: 0 0 20px rgba(0, 229, 255, 0.3);
}

.step.completed .step-circle {
  background: rgba(0, 229, 255, 0.2);
  border-color: rgba(0, 229, 255, 0.5);
}

.step.upcoming .step-circle {
  background: rgba(255, 255, 255, 0.05);
  border-color: rgba(255, 255, 255, 0.08);
}

.step:not(.disabled):not(.upcoming):hover .step-circle {
  transform: scale(1.05);
  border-color: #00e5ff;
}

.step-icon {
  width: 1.5rem;
  height: 1.5rem;
  stroke-width: 2;
}

.step.active .step-icon {
  color: #000;
}

.step-label {
  font-size: 0.875rem;
  color: #ccc;
  font-weight: 500;
  text-align: center;
}

.step.active .step-label {
  color: #00e5ff;
  font-weight: 600;
}

.step.completed .step-label {
  color: rgba(0, 229, 255, 0.8);
}

.step.upcoming .step-label {
  color: rgba(255, 255, 255, 0.3);
}

.step-connector {
  width: 4rem;
  height: 2px;
  background: rgba(255, 255, 255, 0.1);
  margin: 0 0.5rem;
  margin-bottom: 1.5rem;
}

@media (max-width: 768px) {
  .workflow-stepper {
    padding: 1rem 0.5rem;
  }

  .step-circle {
    width: 2.5rem;
    height: 2.5rem;
  }

  .step-icon {
    font-size: 1.25rem;
  }

  .step-label {
    font-size: 0.75rem;
  }

  .step-connector {
    width: 2rem;
  }
}
</style>
