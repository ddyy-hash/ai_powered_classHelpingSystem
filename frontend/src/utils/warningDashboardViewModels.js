const LEVEL_WEIGHT = {
  high: 3,
  medium: 2,
  low: 1,
}

const LEVEL_TONE = {
  high: 'danger',
  medium: 'warning',
  low: 'info',
}

function toList(value) {
  return Array.isArray(value) ? value : []
}

function normalizeText(value, fallback = '') {
  return typeof value === 'string' && value.trim() ? value.trim() : fallback
}

function normalizeGapPercent(value) {
  const numeric = Number(value)
  if (!Number.isFinite(numeric) || numeric <= 0) {
    return 0
  }

  return numeric <= 1 ? numeric * 100 : numeric
}

function resolveTone(score, levelWeight = 0) {
  if (score >= 60 || levelWeight >= LEVEL_WEIGHT.high) return 'danger'
  if (score >= 30 || levelWeight >= LEVEL_WEIGHT.medium) return 'warning'
  return 'info'
}

function compareByName(left, right) {
  return String(left).localeCompare(String(right), 'zh-Hans-CN')
}

function buildAllCourseOptions(warnings) {
  const seen = new Set()
  const options = [{ label: '全部课程', value: 'all' }]

  warnings.forEach((warning) => {
    const course = normalizeText(warning.course, '未分类课程')
    if (seen.has(course)) return
    seen.add(course)
    options.push({ label: course, value: course })
  })

  return options
}

function createKnowledgeAggregate(knowledgePoint) {
  return {
    knowledgePoint,
    warningCount: 0,
    studentIds: new Set(),
    totalGapPercent: 0,
    gapSamples: 0,
    maxLevelWeight: 0,
    courses: new Set(),
  }
}

export function extractWarningKnowledgeSignals(warning = {}) {
  const signals = new Map()
  const fallbackTrigger = normalizeText(warning.trigger)

  toList(warning.riskFactors || warning.risk_factors).forEach((factor) => {
    const knowledgePoint = normalizeText(factor?.knowledge_point || factor?.label)
    if (!knowledgePoint) return

    const existing = signals.get(knowledgePoint) || {
      knowledgePoint,
      gapPercent: 0,
      evidenceCount: 0,
    }

    existing.gapPercent = Math.max(existing.gapPercent, normalizeGapPercent(factor?.mastery_gap ?? factor?.gap))
    signals.set(knowledgePoint, existing)
  })

  toList(warning.evidence).forEach((evidence) => {
    const knowledgePoint = normalizeText(evidence?.knowledge_point || evidence?.label)
    if (!knowledgePoint) return

    const existing = signals.get(knowledgePoint) || {
      knowledgePoint,
      gapPercent: 0,
      evidenceCount: 0,
    }

    existing.evidenceCount += 1
    signals.set(knowledgePoint, existing)
  })

  if (!signals.size && fallbackTrigger) {
    signals.set(fallbackTrigger, {
      knowledgePoint: fallbackTrigger,
      gapPercent: 0,
      evidenceCount: 0,
    })
  }

  return Array.from(signals.values())
}

function buildKnowledgeOptions(warnings) {
  const aggregateMap = new Map()

  warnings.forEach((warning) => {
    extractWarningKnowledgeSignals(warning).forEach((signal) => {
      const existing = aggregateMap.get(signal.knowledgePoint) || {
        label: signal.knowledgePoint,
        value: signal.knowledgePoint,
        warningCount: 0,
      }
      existing.warningCount += 1
      aggregateMap.set(signal.knowledgePoint, existing)
    })
  })

  return [
    { label: '全部知识点', value: 'all' },
    ...Array.from(aggregateMap.values()).sort(
      (left, right) => right.warningCount - left.warningCount || compareByName(left.label, right.label)
    ),
  ]
}

function warningMatchesFilters(warning, signals, filters) {
  const level = filters.level || 'all'
  const course = filters.course || 'all'
  const knowledgePoint = filters.knowledgePoint || 'all'
  const studentQuery = normalizeText(filters.studentQuery).toLowerCase()

  if (level !== 'all' && warning.level !== level) return false

  const warningCourse = normalizeText(warning.course, '未分类课程')
  if (course !== 'all' && warningCourse !== course) return false

  if (knowledgePoint !== 'all' && !signals.some((item) => item.knowledgePoint === knowledgePoint)) {
    return false
  }

  if (!studentQuery) return true

  const haystack = [
    normalizeText(warning.student),
    warningCourse,
    normalizeText(warning.trigger),
    normalizeText(warning.description),
  ]
    .join(' ')
    .toLowerCase()

  return haystack.includes(studentQuery)
}

function buildKnowledgeSummary(aggregateMap) {
  return Array.from(aggregateMap.values())
    .map((item) => {
      const averageGapPercent = item.gapSamples ? Math.round(item.totalGapPercent / item.gapSamples) : 0
      const riskIndex = Math.round(
        averageGapPercent + item.warningCount * 12 + item.maxLevelWeight * 6 + item.studentIds.size * 18
      )

      return {
        knowledgePoint: item.knowledgePoint,
        warningCount: item.warningCount,
        studentCount: item.studentIds.size,
        averageGapPercent,
        riskIndex,
        courseCount: item.courses.size,
        tone: resolveTone(riskIndex, item.maxLevelWeight),
      }
    })
    .sort(
      (left, right) =>
        right.riskIndex - left.riskIndex ||
        right.warningCount - left.warningCount ||
        compareByName(left.knowledgePoint, right.knowledgePoint)
    )
}

function buildStudentRows(studentMap, knowledgeColumns) {
  return Array.from(studentMap.values())
    .map((student) => {
      const sortedSignals = Array.from(student.knowledgeMap.values()).sort(
        (left, right) =>
          right.severityScore - left.severityScore ||
          right.warningCount - left.warningCount ||
          compareByName(left.knowledgePoint, right.knowledgePoint)
      )

      const cells = knowledgeColumns.map((column) => {
        const cell = student.knowledgeMap.get(column.knowledgePoint)
        if (!cell) {
          return {
            knowledgePoint: column.knowledgePoint,
            warningCount: 0,
            gapPercent: 0,
            tone: 'muted',
            label: '—',
            subtitle: '未触发',
            intensity: 0,
          }
        }

        return {
          knowledgePoint: column.knowledgePoint,
          warningCount: cell.warningCount,
          gapPercent: Math.round(cell.maxGapPercent),
          tone: resolveTone(cell.severityScore, cell.levelWeight),
          label: cell.maxGapPercent > 0 ? `${Math.round(cell.maxGapPercent)}%` : `${cell.warningCount} 次`,
          subtitle: `${cell.warningCount} 条预警`,
          intensity: cell.severityScore,
        }
      })

      const severityScore = sortedSignals.reduce((sum, item) => sum + item.severityScore, 0)

      return {
        studentId: student.studentId,
        student: student.student,
        activeWarningCount: student.activeWarningCount,
        levelTone: resolveTone(severityScore, student.maxLevelWeight),
        coursesLabel: Array.from(student.courses).join(' / '),
        highlightKnowledgePoints: sortedSignals.slice(0, 3).map((item) => item.knowledgePoint),
        latestDate: student.latestDate,
        severityScore,
        cells,
      }
    })
    .sort(
      (left, right) =>
        right.severityScore - left.severityScore ||
        right.activeWarningCount - left.activeWarningCount ||
        compareByName(left.student, right.student)
    )
}

export function buildWarningDashboardViewModel(warnings = [], filters = {}) {
  const list = Array.isArray(warnings) ? warnings : []
  const warningsWithSignals = list.map((warning) => ({
    ...warning,
    course: normalizeText(warning.course, '未分类课程'),
    student: normalizeText(warning.student, '未命名学生'),
    knowledgeSignals: extractWarningKnowledgeSignals(warning),
  }))

  const courseOptions = buildAllCourseOptions(warningsWithSignals)
  const knowledgePointOptions = buildKnowledgeOptions(warningsWithSignals)

  const filteredWarnings = warningsWithSignals.filter((warning) =>
    warningMatchesFilters(warning, warning.knowledgeSignals, filters)
  )

  const knowledgeAggregateMap = new Map()
  const studentMap = new Map()
  const courseRiskMap = new Map()

  filteredWarnings.forEach((warning) => {
    const studentId = normalizeText(warning.studentId, warning.id)
    const levelWeight = LEVEL_WEIGHT[warning.level] || LEVEL_WEIGHT.low
    const studentEntry = studentMap.get(studentId) || {
      studentId,
      student: warning.student,
      activeWarningCount: 0,
      maxLevelWeight: 0,
      latestDate: warning.date || '',
      courses: new Set(),
      knowledgeMap: new Map(),
    }

    studentEntry.activeWarningCount += 1
    studentEntry.maxLevelWeight = Math.max(studentEntry.maxLevelWeight, levelWeight)
    studentEntry.latestDate = warning.date || studentEntry.latestDate
    studentEntry.courses.add(warning.course)

    const courseAggregate = courseRiskMap.get(warning.course) || { course: warning.course, warningCount: 0 }
    courseAggregate.warningCount += 1
    courseRiskMap.set(warning.course, courseAggregate)

    warning.knowledgeSignals.forEach((signal) => {
      const gapPercent = normalizeGapPercent(signal.gapPercent)
      const knowledgeAggregate =
        knowledgeAggregateMap.get(signal.knowledgePoint) || createKnowledgeAggregate(signal.knowledgePoint)

      knowledgeAggregate.warningCount += 1
      knowledgeAggregate.studentIds.add(studentId)
      knowledgeAggregate.maxLevelWeight = Math.max(knowledgeAggregate.maxLevelWeight, levelWeight)
      knowledgeAggregate.courses.add(warning.course)
      if (gapPercent > 0) {
        knowledgeAggregate.totalGapPercent += gapPercent
        knowledgeAggregate.gapSamples += 1
      }
      knowledgeAggregateMap.set(signal.knowledgePoint, knowledgeAggregate)

      const studentKnowledge = studentEntry.knowledgeMap.get(signal.knowledgePoint) || {
        knowledgePoint: signal.knowledgePoint,
        warningCount: 0,
        maxGapPercent: 0,
        levelWeight: 0,
        severityScore: 0,
      }

      studentKnowledge.warningCount += 1
      studentKnowledge.maxGapPercent = Math.max(studentKnowledge.maxGapPercent, gapPercent)
      studentKnowledge.levelWeight = Math.max(studentKnowledge.levelWeight, levelWeight)
      studentKnowledge.severityScore = Math.round(
        studentKnowledge.maxGapPercent + studentKnowledge.warningCount * 12 + studentKnowledge.levelWeight * 10
      )
      studentEntry.knowledgeMap.set(signal.knowledgePoint, studentKnowledge)
    })

    studentMap.set(studentId, studentEntry)
  })

  const topKnowledgePoints = buildKnowledgeSummary(knowledgeAggregateMap)
  const knowledgeColumns = topKnowledgePoints.slice(0, 6)
  const studentRows = buildStudentRows(studentMap, knowledgeColumns)
  const topCourse = Array.from(courseRiskMap.values()).sort(
    (left, right) => right.warningCount - left.warningCount || compareByName(left.course, right.course)
  )[0]

  return {
    courseOptions,
    knowledgePointOptions,
    filteredWarnings,
    matchedWarningCount: filteredWarnings.length,
    matchedStudentCount: studentMap.size,
    topKnowledgePoints,
    knowledgeColumns,
    studentRows,
    overviewCards: [
      {
        title: '筛选结果',
        value: `${filteredWarnings.length} 条`,
        description: `涉及 ${studentMap.size} 名学生`,
      },
      {
        title: '重点知识点',
        value: topKnowledgePoints[0]?.knowledgePoint || '暂无',
        description: topKnowledgePoints[0]
          ? `${topKnowledgePoints[0].warningCount} 条预警涉及该知识点`
          : '当前筛选下暂无知识风险',
      },
      {
        title: '聚焦课程',
        value: topCourse?.course || '暂无',
        description: topCourse ? `${topCourse.warningCount} 条预警来自该课程` : '当前筛选下暂无课程分布',
      },
    ],
  }
}
