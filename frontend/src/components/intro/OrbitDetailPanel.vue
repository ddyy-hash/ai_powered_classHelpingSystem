<script setup>
import { computed } from 'vue'

const props = defineProps({
  card: {
    type: Object,
    default: null,
  },
  placement: {
    type: String,
    default: 'left',
  },
  locked: {
    type: Boolean,
    default: false,
  },
})

defineEmits(['close'])

const evidenceList = computed(() => props.card?.evidence?.slice(0, 3) ?? [])
const tagList = computed(() => props.card?.tags?.slice(0, 3) ?? [])
const placementClass = computed(() => `orbit-detail--${props.placement}`)
</script>

<template>
  <aside
    v-if="card"
    class="orbit-detail"
    :class="[placementClass, { 'orbit-detail--locked': locked }]"
    aria-live="polite"
  >
    <div class="orbit-detail__halo" aria-hidden="true"></div>
    <button
      v-if="locked"
      class="orbit-detail__close"
      type="button"
      aria-label="关闭当前展签详情"
      @click="$emit('close')"
    >
      <span aria-hidden="true">×</span>
    </button>

    <p class="orbit-detail__eyebrow">
      <span>{{ card.label }}</span>
      <span>{{ card.chapterId }}</span>
    </p>

    <h3 class="orbit-detail__title">{{ card.title }}</h3>
    <p class="orbit-detail__body">{{ card.detail }}</p>

    <div class="orbit-detail__stat" v-if="card.stat">
      <strong class="orbit-detail__stat-num">{{ card.stat.num }}</strong>
      <span class="orbit-detail__stat-text">{{ card.stat.text }}</span>
    </div>

    <ul class="orbit-detail__evidence" v-if="evidenceList.length">
      <li v-for="item in evidenceList" :key="item" class="orbit-detail__evidence-item">
        {{ item }}
      </li>
    </ul>

    <div class="orbit-detail__tags" v-if="tagList.length">
      <span v-for="tag in tagList" :key="tag" class="orbit-detail__tag">{{ tag }}</span>
    </div>

    <p class="orbit-detail__hint">
      {{ locked ? '当前前景展签已锁定，可继续滚动或点击其他展签切换。' : '点击前景展签可锁定查看，滚动时会自动切换最前方内容。' }}
    </p>
  </aside>
</template>

<style scoped>
.orbit-detail {
  position: fixed;
  z-index: 26;
  width: min(24rem, calc(100vw - 2rem));
  padding: 1.2rem 1.2rem 1.15rem;
  border-radius: 1.45rem;
  overflow: hidden;
  color: rgba(243, 249, 244, 0.92);
  background:
    linear-gradient(180deg, rgba(17, 28, 18, 0.84) 0%, rgba(9, 15, 10, 0.92) 100%);
  border: 1px solid rgba(215, 234, 216, 0.12);
  box-shadow:
    0 1.25rem 3rem rgba(0, 0, 0, 0.24),
    inset 0 1px 0 rgba(255, 255, 255, 0.06);
  backdrop-filter: blur(20px);
  pointer-events: auto;
}

.orbit-detail--left {
  left: 1rem;
  bottom: 5.25rem;
}

.orbit-detail--right {
  right: 1rem;
  bottom: 5.25rem;
}

.orbit-detail__halo {
  position: absolute;
  inset: auto auto -3rem -3rem;
  width: 11rem;
  height: 11rem;
  border-radius: 50%;
  background:
    radial-gradient(circle, rgba(193, 234, 201, 0.18) 0%, rgba(145, 199, 160, 0.08) 42%, transparent 74%);
  filter: blur(10px);
  pointer-events: none;
}

.orbit-detail__close {
  position: absolute;
  top: 0.75rem;
  right: 0.75rem;
  width: 2rem;
  height: 2rem;
  border: none;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.06);
  color: rgba(255, 255, 255, 0.8);
  cursor: pointer;
  transition: background 0.2s linear, color 0.2s linear;
}

.orbit-detail__close:hover {
  background: rgba(255, 255, 255, 0.12);
  color: rgba(255, 255, 255, 1);
}

.orbit-detail__eyebrow {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  margin: 0 0 0.7rem;
  font-size: 0.58rem;
  letter-spacing: 0.24em;
  text-transform: uppercase;
  color: rgba(214, 232, 214, 0.48);
}

.orbit-detail__title {
  margin: 0 0 0.65rem;
  font-family: var(--f-serif);
  font-size: clamp(1.4rem, 2vw, 2rem);
  font-weight: 500;
  line-height: 1.15;
  color: rgba(251, 253, 251, 0.96);
}

.orbit-detail__body {
  margin: 0 0 0.9rem;
  font-size: 0.74rem;
  line-height: 1.75;
  color: rgba(232, 243, 233, 0.62);
}

.orbit-detail__stat {
  display: flex;
  align-items: baseline;
  gap: 0.55rem;
  margin-bottom: 0.9rem;
}

.orbit-detail__stat-num {
  font-family: var(--f-serif);
  font-size: 1.7rem;
  font-weight: 500;
  line-height: 1;
  color: rgba(221, 246, 227, 0.96);
}

.orbit-detail__stat-text {
  font-size: 0.62rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: rgba(215, 231, 217, 0.38);
}

.orbit-detail__evidence {
  margin: 0 0 0.95rem;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 0.45rem;
}

.orbit-detail__evidence-item {
  position: relative;
  padding-left: 0.9rem;
  font-size: 0.68rem;
  line-height: 1.65;
  color: rgba(239, 245, 240, 0.7);
}

.orbit-detail__evidence-item::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0.55rem;
  width: 0.32rem;
  height: 0.32rem;
  border-radius: 50%;
  background: rgba(190, 235, 203, 0.68);
  box-shadow: 0 0 0 0.22rem rgba(190, 235, 203, 0.08);
}

.orbit-detail__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 0.38rem;
  margin-bottom: 0.85rem;
}

.orbit-detail__tag {
  padding: 0.24rem 0.62rem;
  border-radius: 999px;
  border: 1px solid rgba(206, 233, 210, 0.12);
  background: rgba(255, 255, 255, 0.04);
  font-size: 0.58rem;
  letter-spacing: 0.08em;
  color: rgba(223, 240, 226, 0.7);
}

.orbit-detail__hint {
  margin: 0;
  font-size: 0.62rem;
  line-height: 1.6;
  color: rgba(220, 230, 221, 0.4);
}

@media (min-width: 860px) {
  .orbit-detail--left {
    left: 1.8rem;
    bottom: 2rem;
  }

  .orbit-detail--right {
    right: 1.8rem;
    bottom: 2rem;
  }
}

@media (max-width: 640px) {
  .orbit-detail {
    left: 1rem;
    right: 1rem;
    bottom: 5.6rem;
    width: auto;
    padding: 1rem 1rem 1rem;
  }

  .orbit-detail__title {
    font-size: 1.25rem;
  }
}
</style>
