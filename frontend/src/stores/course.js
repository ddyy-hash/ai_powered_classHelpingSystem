import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import { courseApi } from '@/api'

const STORAGE_KEY = 'selectedCourseId'

// slug → 中文全名（兜底映射，API 未加载时使用）
const SLUG_TO_NAME = {
  'java-oop':        '面向对象程序设计（Java）',
  'intro-cs':        '计算机科学与技术专业导论',
  'data-structures': '数据结构',
}

export const useCourseStore = defineStore('course', () => {
  const courseList   = ref([])
  const selectedId   = ref(localStorage.getItem(STORAGE_KEY) || 'java-oop')
  const loading      = ref(false)

  const selectedCourse = computed(() =>
    courseList.value.find(c => c.course_id === selectedId.value) || null
  )

  // courseName 优先用 API 返回的完整名称，API 未加载时用本地 slug 映射
  const courseName = computed(() =>
    selectedCourse.value?.name || SLUG_TO_NAME[selectedId.value] || selectedId.value
  )

  async function fetchCourses() {
    if (courseList.value.length) return
    loading.value = true
    try {
      const res = await courseApi.list()
      if (res?.code === 200 && Array.isArray(res.data)) {
        courseList.value = res.data
        if (courseList.value.length && !courseList.value.find(c => c.course_id === selectedId.value)) {
          selectCourse(courseList.value[0].course_id)
        }
      }
    } catch (e) {
      console.warn('[CourseStore] fetchCourses failed:', e)
    } finally {
      loading.value = false
    }
  }

  function selectCourse(courseId) {
    selectedId.value = courseId
    localStorage.setItem(STORAGE_KEY, courseId)
  }

  return { courseList, selectedId, selectedCourse, courseName, loading, fetchCourses, selectCourse }
})
