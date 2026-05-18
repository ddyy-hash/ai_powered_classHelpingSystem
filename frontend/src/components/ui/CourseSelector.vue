<template>
  <div class="course-selector">
    <label class="course-selector__label">当前课程</label>
    <div class="course-selector__control" @click="open = !open" ref="triggerRef">
      <span class="course-selector__name">{{ store.selectedCourse?.short_name || store.courseName || '选择课程' }}</span>
      <svg width="12" height="12" viewBox="0 0 12 12" fill="none" :class="{ rotated: open }">
        <path d="M2 4l4 4 4-4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>
    </div>

    <Teleport to="body">
      <div v-if="open" class="course-dropdown" :style="dropdownStyle" ref="dropdownRef">
        <div v-if="store.loading" class="course-dropdown__empty">加载中…</div>
        <template v-else>
          <button
            v-for="c in store.courseList"
            :key="c.course_id"
            class="course-dropdown__item"
            :class="{ active: c.course_id === store.selectedId }"
            @click="select(c.course_id)"
          >
            <span class="course-dropdown__item-name">{{ c.short_name || c.name }}</span>
            <span v-if="c.course_id === store.selectedId" class="course-dropdown__check">✓</span>
          </button>
        </template>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useCourseStore } from '@/stores/course'

const store = useCourseStore()
const open       = ref(false)
const triggerRef = ref(null)
const dropdownRef = ref(null)

const dropdownStyle = computed(() => {
  if (!triggerRef.value) return {}
  const rect = triggerRef.value.getBoundingClientRect()
  return {
    top:   `${rect.bottom + 6}px`,
    left:  `${rect.left}px`,
    width: `${rect.width}px`,
  }
})

function select(courseId) {
  store.selectCourse(courseId)
  open.value = false
}

function onOutside(e) {
  if (
    open.value &&
    !triggerRef.value?.contains(e.target) &&
    !dropdownRef.value?.contains(e.target)
  ) {
    open.value = false
  }
}

onMounted(() => {
  document.addEventListener('mousedown', onOutside)
  store.fetchCourses()
})
onBeforeUnmount(() => document.removeEventListener('mousedown', onOutside))
</script>

<style scoped>
.course-selector {
  padding: 0 4px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.course-selector__label {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--warm-ink-48);
  padding: 0 8px;
}
.course-selector__control {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 12px;
  border-radius: var(--r-lg);
  border: 1px solid var(--premium-border);
  background: rgba(20, 184, 166, 0.05);
  cursor: pointer;
  transition: all var(--t-base) ease;
  color: var(--warm-ink);
}
.course-selector__control:hover {
  background: rgba(20, 184, 166, 0.10);
  border-color: rgba(20, 184, 166, 0.25);
}
.course-selector__name {
  font-size: 13px;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
  color: #0d9488;
}
svg { flex-shrink: 0; color: var(--warm-ink-48); transition: transform 0.15s ease; }
svg.rotated { transform: rotate(180deg); }

/* Dropdown rendered via Teleport to body */
.course-dropdown {
  position: fixed;
  z-index: 9999;
  background: rgba(255, 255, 255, 0.98);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(20, 184, 166, 0.2);
  border-radius: var(--r-lg);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.12);
  padding: 4px;
  max-height: 240px;
  overflow-y: auto;
}
.course-dropdown__empty {
  padding: 12px;
  text-align: center;
  color: var(--warm-ink-48);
  font-size: 13px;
}
.course-dropdown__item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding: 9px 12px;
  border-radius: 8px;
  font-size: 13px;
  color: var(--warm-ink);
  transition: background var(--t-fast) ease;
  cursor: pointer;
}
.course-dropdown__item:hover { background: rgba(0, 0, 0, 0.04); }
.course-dropdown__item.active {
  background: rgba(20, 184, 166, 0.08);
  color: #0d9488;
  font-weight: 600;
}
.course-dropdown__item-name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.course-dropdown__check { color: #0d9488; font-size: 12px; margin-left: 6px; }
</style>
