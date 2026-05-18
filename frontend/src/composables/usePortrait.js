import { ref, computed } from 'vue'
import { portraitApi } from '@/api'
import { ElMessage } from 'element-plus'

/**
 * 全景式学生能力画像组合式 API
 * 管理数据加载、状态和雷达图对比模式切换
 */
export function usePortrait(studentId, courseId) {
  const panoramicData = ref({})
  const radarData = ref(null)
  const loading = ref(false)
  const loadingRadar = ref(false)
  const error = ref(null)

  const hasData = computed(() => !!panoramicData.value?.overall)

  async function loadPanoramic(sid, cid) {
    const id = sid ?? (typeof studentId === 'object' ? studentId.value : studentId)
    if (!id) return

    loading.value = true
    error.value = null
    try {
      const res = await portraitApi.panoramic(id, cid ?? (typeof courseId === 'object' ? courseId?.value : courseId))
      panoramicData.value = res?.data ?? {}
    } catch (err) {
      error.value = err?.message ?? '加载失败'
      panoramicData.value = {}
    } finally {
      loading.value = false
    }
  }

  async function loadRadarData(sid, compareWith = 'target', historyDate) {
    const id = sid ?? (typeof studentId === 'object' ? studentId.value : studentId)
    if (!id) return

    loadingRadar.value = true
    try {
      const res = await portraitApi.radarData(id, {
        courseId: typeof courseId === 'object' ? courseId?.value : courseId,
        compareWith,
        historyDate
      })
      radarData.value = res?.data ?? null
    } catch {
      // 雷达图加载失败不影响主视图，静默降级
      radarData.value = null
    } finally {
      loadingRadar.value = false
    }
  }

  async function updateWeeklyGoal(sid, total) {
    const id = sid ?? (typeof studentId === 'object' ? studentId.value : studentId)
    if (!id) return

    try {
      await portraitApi.updateWeeklyGoal(id, total, typeof courseId === 'object' ? courseId?.value : courseId)
      ElMessage.success('本周目标已更新')
      // 刷新聚合数据
      await loadPanoramic(id)
    } catch {
      ElMessage.error('更新本周目标失败')
    }
  }

  async function refresh(sid, cid) {
    await Promise.all([
      loadPanoramic(sid, cid),
      loadRadarData(sid, 'target')
    ])
  }

  return {
    panoramicData,
    radarData,
    loading,
    loadingRadar,
    error,
    hasData,
    loadPanoramic,
    loadRadarData,
    updateWeeklyGoal,
    refresh
  }
}
