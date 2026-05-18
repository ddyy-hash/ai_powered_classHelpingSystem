<template>
  <div class="story-timeline" role="navigation" aria-label="Story Timeline">
    <span class="story-timeline__edge">{{ months[0]?.label }}</span>
    <div class="story-timeline__track">
      <span class="story-timeline__line"></span>
      <span class="story-timeline__progress" :style="{ width: linePercent }"></span>
      <button
        v-for="month in months"
        :key="month.label"
        type="button"
        class="story-timeline__dot"
        :class="{ 'story-timeline__dot--active': activeMonth?.index === month.index }"
        :style="{ left: month.position }"
        :aria-label="month.label"
        @click="$emit('select', month.index)"
      >
        <span class="story-timeline__tooltip">{{ month.label }}</span>
      </button>
    </div>
    <span class="story-timeline__edge">{{ months[months.length - 1]?.label }}</span>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  months: {
    type: Array,
    default: () => [],
  },
  progress: {
    type: Number,
    default: 0,
  },
  activeMonth: {
    type: Object,
    default: null,
  },
})

defineEmits(['select'])

const months = computed(() => {
  const total = Math.max(1, props.months.length - 1)
  return props.months.map((month, index) => ({
    ...month,
    position: `${(index / total) * 100}%`,
  }))
})

const linePercent = computed(() => `${Math.max(0, Math.min(100, props.progress * 100))}%`)
</script>

<style scoped>
.story-timeline {
  display: inline-grid;
  grid-template-columns: auto minmax(16rem, 24vw) auto;
  align-items: center;
  gap: 1.2rem;
  min-width: min(40rem, 52vw);
}

.story-timeline__edge {
  font-size: 0.84rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  color: rgba(255, 255, 255, 0.9);
}

.story-timeline__track {
  position: relative;
  height: 1.1rem;
}

.story-timeline__line,
.story-timeline__progress {
  position: absolute;
  top: 50%;
  left: 0;
  height: 1px;
  transform: translateY(-50%);
}

.story-timeline__line {
  width: 100%;
  background: rgba(255, 255, 255, 0.26);
}

.story-timeline__progress {
  background: linear-gradient(90deg, rgba(255, 255, 255, 0.68), #49c5b6);
  box-shadow: 0 0 22px rgba(73, 197, 182, 0.26);
}

.story-timeline__dot {
  position: absolute;
  top: 50%;
  width: 0.55rem;
  height: 0.55rem;
  padding: 0;
  border: none;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.18);
  transform: translate(-50%, -50%);
  transition:
    transform 180ms ease,
    background 180ms ease,
    box-shadow 180ms ease;
}

.story-timeline__dot:hover,
.story-timeline__dot--active {
  background: #49c5b6;
  box-shadow: 0 0 0 6px rgba(73, 197, 182, 0.14);
}

.story-timeline__dot--active {
  transform: translate(-50%, -50%) scale(1.06);
}

.story-timeline__tooltip {
  position: absolute;
  left: 50%;
  bottom: calc(100% + 0.8rem);
  padding: 0.35rem 0.52rem;
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: 999px;
  background: rgba(14, 19, 15, 0.78);
  color: rgba(255, 255, 255, 0.88);
  font-size: 0.68rem;
  letter-spacing: 0.12em;
  transform: translateX(-50%);
  opacity: 0;
  pointer-events: none;
}

.story-timeline__dot:hover .story-timeline__tooltip,
.story-timeline__dot--active .story-timeline__tooltip {
  opacity: 1;
}

@media (max-width: 960px) {
  .story-timeline {
    grid-template-columns: auto minmax(10rem, 1fr) auto;
    min-width: 0;
    gap: 0.8rem;
  }
}
</style>
