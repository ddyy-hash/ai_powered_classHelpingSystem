<script setup>
import { ref, computed, onUnmounted } from 'vue'
import { homeworkApi, reviewApi } from '@/api'
import { useAuthStore } from '@/stores/auth'

const props = defineProps({
  homework: { type: Array, default: () => [] },
  courses: { type: Array, default: () => [] },
  hasSession: { type: Boolean, default: false },
})

const emit = defineEmits(['imported'])
const authStore = useAuthStore()

const importing = ref({})
const grading = ref({})
const importResults = ref({})
const dragOver = ref(null)
const selectedCourse = ref('')

// 轮询 timers，key=workId，value=intervalId
const _pollTimers = {}

onUnmounted(() => {
  Object.values(_pollTimers).forEach(clearInterval)
})

const courseOptions = computed(() => {
  const seen = new Set()
  return props.courses
    .filter((c) => {
      if (seen.has(c.id)) return false
      seen.add(c.id)
      return true
    })
    .map((c) => ({ id: c.id, classId: c.classId, title: c.title }))
})

const groupedHomework = computed(() => {
  const map = {}
  for (const hw of props.homework) {
    const key = hw.courseName || '未分类'
    if (!map[key]) map[key] = []
    map[key].push(hw)
  }
  return map
})

function chaoxingWorkUrl(hw) {
  if (hw.courseId && hw.classId) {
    return `https://mooc1.chaoxing.com/work/getAllWork?courseId=${hw.courseId}&classId=${hw.classId}&view=stu`
  }
  return ''
}

function scoreLabel(hw) {
  if (hw.score === null || hw.score === undefined || hw.score === '') return '未评分'
  return `${hw.score} / ${hw.fullScore}`
}

function handleDragOver(e, workId) {
  e.preventDefault()
  dragOver.value = workId
}

function handleDragLeave(workId) {
  if (dragOver.value === workId) dragOver.value = null
}

async function handleDrop(e, hw) {
  e.preventDefault()
  dragOver.value = null
  const files = e.dataTransfer?.files
  if (!files?.length) return
  await importAndGrade(files[0], hw)
}

async function handleFileSelect(e, hw) {
  const file = e.target?.files?.[0]
  if (!file) return
  await importAndGrade(file, hw)
  e.target.value = ''
}

function _startPolling(key, homeworkId) {
  if (_pollTimers[key]) clearInterval(_pollTimers[key])
  let attempts = 0
  const MAX_ATTEMPTS = 60  // 最多轮询 5 分钟（5s * 60）

  _pollTimers[key] = setInterval(async () => {
    attempts++
    if (attempts > MAX_ATTEMPTS) {
      clearInterval(_pollTimers[key])
      delete _pollTimers[key]
      importResults.value[key] = {
        ...importResults.value[key],
        status: 'timeout',
      }
      grading.value[key] = false
      return
    }
    try {
      const res = await reviewApi.gradeBackgroundStatus(homeworkId)
      const status = res?.data?.status
      if (status === 'completed') {
        clearInterval(_pollTimers[key])
        delete _pollTimers[key]
        const result = res?.data?.result || {}
        importResults.value[key] = {
          ...importResults.value[key],
          status: 'done',
          score: result.score,
          total_score: result.total_score,
          issue_count: result.issues?.length ?? 0,
          graded_file_url: result.graded_file_url,
          review_id: result.review_id,
        }
        grading.value[key] = false
        emit('imported', {
          homeworkId,
          chaoxingWorkId: key,
          reviewResult: result,
        })
      } else if (status === 'failed') {
        clearInterval(_pollTimers[key])
        delete _pollTimers[key]
        importResults.value[key] = {
          ...importResults.value[key],
          status: 'grade_failed',
          message: res?.data?.error || '批改失败，请重试',
        }
        grading.value[key] = false
      }
      // status === 'running'：继续等待
    } catch {
      // 网络错误继续轮询，不中断
    }
  }, 5000)
}

async function importAndGrade(file, hw) {
  // P0-3：确保登录，拒绝 anonymous
  if (!authStore.user?.id) {
    importResults.value[hw.workId] = { status: 'error', message: '请先登录后再导入作业' }
    return
  }

  const key = hw.workId
  importing.value[key] = true
  importResults.value[key] = null
  try {
    const homeworkId = crypto.randomUUID()
    // 超星课程名 → 平台标准课程名映射
    const CHAOXING_COURSE_MAP = {
      'java': '面向对象程序设计（Java）',
      'oop':  '面向对象程序设计（Java）',
      '导论': '计算机科学与技术专业导论',
      '专业导论': '计算机科学与技术专业导论',
      '数据结构': '数据结构',
    }
    const rawCourseName = hw.courseName || selectedCourse.value || ''
    const resolvedCourse = (() => {
      if (!rawCourseName) return ''
      const lower = rawCourseName.toLowerCase()
      for (const [kw, name] of Object.entries(CHAOXING_COURSE_MAP)) {
        if (lower.includes(kw.toLowerCase())) return name
      }
      return rawCourseName  // 无法匹配时原样传入，后端 _infer_course_from_context 兜底
    })()
    const formData = new FormData()
    formData.append('file', file)
    formData.append('homework_id', homeworkId)
    formData.append('student_id', authStore.user.id)
    formData.append('course', resolvedCourse)
    formData.append('note', `超星作业导入: ${hw.title}`)
    const uploadRes = await homeworkApi.upload(formData)
    const uploadedId = uploadRes?.data?.homework_id || homeworkId
    importResults.value[key] = { homeworkId: uploadedId, status: 'uploaded', filename: file.name }
    importing.value[key] = false

    // 触发后台批改
    grading.value[key] = true
    importResults.value[key].status = 'grading'
    try {
      await reviewApi.gradeBackground(uploadedId)
    } catch {
      importResults.value[key] = { status: 'grade_failed', message: '启动批改失败，请重试' }
      grading.value[key] = false
      return
    }

    // P0-1：轮询批改完成状态，不再永远显示"进行中"
    _startPolling(key, uploadedId)
  } catch (err) {
    importResults.value[key] = { status: 'error', message: err?.response?.data?.detail || '导入失败' }
    importing.value[key] = false
  }
}

function quickUploadForCourse(courseTitle) {
  selectedCourse.value = courseTitle
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = '.doc,.docx,.pdf,.xls,.xlsx,.ppt,.pptx,.zip,.rar,.java,.py,.c,.cpp,.txt'
  input.onchange = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    const fakeHw = {
      workId: `quick_${Date.now()}`,
      title: file.name,
      courseName: courseTitle,
      courseId: '',
      classId: '',
    }
    await importAndGrade(file, fakeHw)
  }
  input.click()
}
</script>

<template>
  <div v-if="hasSession && (homework.length || courses.length)" class="workspace-stack">
    <h4>作业数据 · 快速导入</h4>
    <p class="hint-text">
      从超星下载作业文件后，拖拽到对应作业条目上即可一键导入并自动触发 AI 批改。
    </p>

    <!-- Homework items grouped by course -->
    <div v-if="Object.keys(groupedHomework).length" class="homework-groups">
      <div v-for="(items, courseName) in groupedHomework" :key="courseName" class="homework-group">
        <div class="group-header">
          <strong>{{ courseName }}</strong>
          <button type="button" class="btn-inline" @click="quickUploadForCourse(courseName)">
            上传作业文件
          </button>
        </div>
        <div
          v-for="hw in items"
          :key="hw.workId"
          :class="['homework-item', { 'drag-active': dragOver === hw.workId }]"
          @dragover="handleDragOver($event, hw.workId)"
          @dragleave="handleDragLeave(hw.workId)"
          @drop="handleDrop($event, hw)"
        >
          <div class="hw-info">
            <span class="hw-title">{{ hw.title }}</span>
            <span class="hw-meta">
              {{ hw.workType === 'exam' ? '考试' : '作业' }}
              · {{ scoreLabel(hw) }}
              <template v-if="hw.endTime"> · 截止 {{ hw.endTime }}</template>
            </span>
          </div>
          <div class="hw-actions">
            <a
              v-if="chaoxingWorkUrl(hw)"
              :href="chaoxingWorkUrl(hw)"
              target="_blank"
              rel="noreferrer"
              class="btn-inline"
            >
              打开超星 →
            </a>
            <label :class="['btn-inline', { disabled: importing[hw.workId] || grading[hw.workId] }]">
              {{ importing[hw.workId] ? '导入中…' : '选择文件' }}
              <input
                type="file"
                hidden
                accept=".doc,.docx,.pdf,.xls,.xlsx,.ppt,.pptx,.zip,.java,.py,.c,.cpp,.txt"
                :disabled="importing[hw.workId] || grading[hw.workId]"
                @change="handleFileSelect($event, hw)"
              />
            </label>
          </div>
          <div v-if="importResults[hw.workId]" class="hw-result">
            <span v-if="importResults[hw.workId].status === 'uploaded'" class="result-ok">
              ✓ 已导入 {{ importResults[hw.workId].filename }}
            </span>
            <span v-else-if="importResults[hw.workId].status === 'grading'" class="result-pending">
              ⏳ AI 批改中，请稍候…
            </span>
            <span v-else-if="importResults[hw.workId].status === 'done'" class="result-ok">
              ✓ 批改完成 · 得分 {{ importResults[hw.workId].score }} / {{ importResults[hw.workId].total_score }}
              · {{ importResults[hw.workId].issue_count }} 条批注
              <a
                v-if="importResults[hw.workId].graded_file_url"
                :href="importResults[hw.workId].graded_file_url"
                target="_blank"
                class="btn-inline"
              >下载批改结果</a>
            </span>
            <span v-else-if="importResults[hw.workId].status === 'timeout'" class="result-warn">
              ⚠ 批改耗时较长，请前往作业页面查看结果
            </span>
            <span v-else-if="importResults[hw.workId].status === 'grade_failed'" class="result-err">
              {{ importResults[hw.workId].message || '批改失败，请重试' }}
            </span>
            <span v-else-if="importResults[hw.workId].status === 'error'" class="result-err">
              {{ importResults[hw.workId].message }}
            </span>
          </div>
        </div>
      </div>
    </div>

    <!-- Quick upload for courses without homework items -->
    <div v-else-if="courses.length" class="no-homework">
      <p>暂未从超星获取到作业数据，可手动上传作业文件到对应课程：</p>
      <div class="course-upload-grid">
        <div v-for="course in courseOptions.slice(0, 8)" :key="course.id" class="course-upload-card">
          <span>{{ course.title }}</span>
          <button type="button" class="btn-inline" @click="quickUploadForCourse(course.title)">
            上传作业
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.hint-text {
  color: var(--text-secondary);
  font-size: 0.875rem;
}

.homework-groups {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.group-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 6px 0;
  border-bottom: 1px solid rgba(15, 23, 42, 0.08);
}

.homework-item {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-radius: 12px;
  border: 2px dashed transparent;
  background: rgba(248, 250, 252, 0.6);
  transition: border-color 0.15s, background 0.15s;
}

.homework-item.drag-active {
  border-color: var(--accent, #0d9488);
  background: rgba(13, 148, 136, 0.06);
}

.hw-info {
  flex: 1;
  min-width: 200px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.hw-title { font-weight: 500; }

.hw-meta {
  font-size: 0.8rem;
  color: var(--text-secondary);
}

.hw-actions {
  display: flex;
  gap: 8px;
  align-items: center;
}

.hw-result {
  width: 100%;
  font-size: 0.8rem;
  padding-top: 4px;
}

.result-ok { color: #059669; }
.result-pending { color: #d97706; }
.result-warn { color: #b45309; }
.result-err { color: #dc2626; }

.btn-inline {
  font-size: 0.8rem;
  color: var(--accent, #0d9488);
  cursor: pointer;
  background: none;
  border: none;
  padding: 2px 6px;
  white-space: nowrap;
}

.btn-inline:hover { text-decoration: underline; }

.btn-inline.disabled {
  opacity: 0.5;
  pointer-events: none;
}

.no-homework p {
  color: var(--text-secondary);
  font-size: 0.875rem;
}

.course-upload-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 10px;
  margin-top: 8px;
}

.course-upload-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  border-radius: 10px;
  background: rgba(248, 250, 252, 0.8);
  border: 1px solid rgba(15, 23, 42, 0.08);
}
</style>
