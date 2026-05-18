import * as THREE from 'three'
import { resolveIntroSceneTarget } from './introSceneMath.js'
import { resolveCardMorphState } from './introMotion.js'

export const springOpening = {
  seasonKicker: 'Spring Sequence / 2026',
  eyebrow: '春意引场',
  headlineLines: [
    '让教师与孩子，',
    '走进同一条',
    '学习时间线。',
  ],
  tagline:
    '一个统一的智能教学架构，让 AI 安静地融入每一次教与学，不打扰、不替代，只在需要时轻声出现。',
  quietPromise:
    '让成长被看见，让课堂保持宁静，让学习继续自驱而快乐地发生。',
  wheelLabel: '滚轮轻轻向下',
  wheelHint: '进入同一条被温柔点亮的学习时间线',
  stats: [
    { num: '36+', label: '原子教学能力' },
    { num: '7×24', label: '静默式陪伴' },
    { num: '∞', label: '跨课程延展' },
  ],
  promisePills: ['春日叙事', '非侵入式 AI', '统一时间线', '自驱式学习'],
}

export const storyMonths = [
  { index: 0, label: 'JAN' },
  { index: 1, label: 'FEB' },
  { index: 2, label: 'MAR' },
  { index: 3, label: 'APR' },
  { index: 4, label: 'MAY' },
  { index: 5, label: 'JUN' },
  { index: 6, label: 'JUL' },
  { index: 7, label: 'AUG' },
  { index: 8, label: 'SEP' },
  { index: 9, label: 'OCT' },
  { index: 10, label: 'NOV' },
  { index: 11, label: 'DEC' },
]

export const storyChapters = [
  {
    id: 'opening',
    monthIndex: 0,
    year: '2026',
    monthDisplay: 'Jan',
    eyebrow: 'Opening',
    headline: '让教师与孩子，走进同一条学习时间线',
    subheadline: 'Classrooms stay human, while intelligence stays quietly present.',
    summary:
      '首页不是功能堆叠，而是一次轻柔的引场。教师、孩子与 AI 被放在同一条学习时间线里，AI 不抢夺课堂，只在需要的时候补上一束温柔而准确的光。',
    tone: 'spring-dawn',
    sceneFocus: 'arrival',
    pills: ['统一时间线', '春日入场', '非侵入式 AI', '人始终在前'],
    callout: { num: '同频', text: '教师、孩子、AI 共享一条成长视线' },
    cards: [
      {
        id: 'o-1',
        kind: 'note',
        title: '共学开场',
        meta: 'Opening',
        body: '课堂被作为完整关系来呈现，而不是被拆成孤立功能。',
        anchor: 'left-front',
        accent: '#9CCFA4',
      },
      {
        id: 'o-2',
        kind: 'focus',
        title: '同一条时间线',
        meta: 'Timeline',
        body: '老师看见进度，孩子感到被陪伴，AI 只把细节接住。',
        anchor: 'center-front',
        accent: '#CFE8C7',
        focus: true,
      },
      {
        id: 'o-3',
        kind: 'signal',
        title: '安静地出现',
        meta: 'Quiet AI',
        body: '不打断、不替代、不催促，只在需要时提供下一步支撑。',
        anchor: 'right-front',
        accent: '#A7D7CC',
      },
    ],
  },
  {
    id: 'diagnosis',
    monthIndex: 3,
    year: '2026',
    monthDisplay: 'Apr',
    eyebrow: 'Diagnosis',
    headline: '每一次作业，都是可被温柔读懂的学情信号',
    subheadline: 'Diagnosis becomes feedback, not pressure.',
    summary:
      '精细批改不再是冷冰冰的对错标记，而是连同原因、依据和下一步建议一起出现。学生会知道自己哪里需要努力，也会知道自己怎样继续往前走。',
    tone: 'mint',
    sceneFocus: 'diagnosis',
    pills: ['多模态批改', '错误根因', '鼓励式评语', '学情转译'],
    callout: { num: '98%', text: '批注置信度保持在高可信区间' },
    cards: [
      {
        id: 'd-1',
        kind: 'evidence',
        title: '错误定位',
        meta: 'Evidence',
        body: '定位具体错误点，而不是只给出笼统的失分结论。',
        anchor: 'left-front',
        accent: '#9EDBB7',
      },
      {
        id: 'd-2',
        kind: 'focus',
        title: '可理解评语',
        meta: 'Feedback',
        body: 'AI 评语采用教师语气，解释原因并给出清晰改进方向。',
        anchor: 'center-front',
        accent: '#D5F0D9',
        focus: true,
      },
      {
        id: 'd-3',
        kind: 'path',
        title: '下一步建议',
        meta: 'Action',
        body: '从错误原因自然连接到补救练习，让反馈变成行动。',
        anchor: 'right-front',
        accent: '#A9D7CF',
      },
    ],
  },
  {
    id: 'graph',
    monthIndex: 6,
    year: '2026',
    monthDisplay: 'Jul',
    eyebrow: 'Knowledge',
    headline: '知识图谱把薄弱点，还原成一条可继续前行的路径',
    subheadline: 'Weak points become routes, not labels.',
    summary:
      '跨课程图谱让平台看到知识之间真正的牵引关系。学生不再面对抽象分数，而是能顺着路径重新找回理解，找到与自己节奏相匹配的下一站。',
    tone: 'jade',
    sceneFocus: 'graph',
    pills: ['Neo4j 图谱', 'RAG 检索', '路径规划', '跨课程关联'],
    callout: { num: '<80ms', text: '混合检索快速返回下一步线索' },
    cards: [
      {
        id: 'g-1',
        kind: 'map',
        title: '前置概念',
        meta: 'Prerequisite',
        body: '识别理解断点出现之前，真正缺失的知识连接。',
        anchor: 'left-front',
        accent: '#9FD0C4',
      },
      {
        id: 'g-2',
        kind: 'focus',
        title: '修复路径',
        meta: 'Route',
        body: '把薄弱点、补救练习、知识节点串成一条可走的学习路径。',
        anchor: 'center-front',
        accent: '#D3EACB',
        focus: true,
      },
      {
        id: 'g-3',
        kind: 'graph',
        title: '跨课联动',
        meta: 'Cross-course',
        body: '语文、数学、编程等课程共享同一张被理解的成长地图。',
        anchor: 'right-front',
        accent: '#A8D3D2',
      },
    ],
  },
  {
    id: 'intervention',
    monthIndex: 9,
    year: '2026',
    monthDisplay: 'Oct',
    eyebrow: 'Intervention',
    headline: '预警的终点，不是提醒，而是教师可以立刻执行的行动',
    subheadline: 'Actionable insight replaces anxious alerts.',
    summary:
      '实时预警不应该制造焦虑，而应帮助教师更快、更准、更轻地做出下一步决策。预警、诊断、练习与答疑在这里形成真正连续的教学闭环。',
    tone: 'sage',
    sceneFocus: 'warning',
    pills: ['实时预警', '动态画像', '靶向练习', '闭环干预'],
    callout: { num: '实时', text: '流式检测学习行为变化与风险信号' },
    cards: [
      {
        id: 'w-1',
        kind: 'warning',
        title: '风险捕捉',
        meta: 'Warning',
        body: '实时识别注意力、掌握度与行为节奏的异常变化。',
        anchor: 'left-front',
        accent: '#C7DDA2',
      },
      {
        id: 'w-2',
        kind: 'focus',
        title: '教师行动建议',
        meta: 'Intervention',
        body: '把异常翻译成可执行动作，帮助教师快速进入下一步。',
        anchor: 'center-front',
        accent: '#E1E9C4',
        focus: true,
      },
      {
        id: 'w-3',
        kind: 'exercise',
        title: '增量练习',
        meta: 'Practice',
        body: '用更贴近学生状态的练习，让补救不再打断课堂节奏。',
        anchor: 'right-front',
        accent: '#B6D4AE',
      },
    ],
  },
  {
    id: 'platform',
    monthIndex: 11,
    year: '2026',
    monthDisplay: 'Dec',
    eyebrow: 'Platform',
    headline: '一套架构，承载所有课程的智能教学需求',
    subheadline: 'One architecture, every course, every learner.',
    summary:
      '平台最终落点不是炫技，而是把分散能力安静地嵌入现实教学系统。它可以接入已有平台、支撑多课程协作、沉淀统一能力，并让每位教师只看到真正有用的部分。',
    tone: 'linen',
    sceneFocus: 'delivery',
    pills: ['零侵入接入', 'Agent Studio', '统一架构', '持续扩展'],
    callout: { num: '1 行', text: '代码即可把能力嵌入现有系统' },
    cards: [
      {
        id: 'p-1',
        kind: 'embed',
        title: '零侵入接入',
        meta: 'Embed',
        body: '对接超星、钉钉等教学平台，不改变原有教学习惯。',
        anchor: 'left-front',
        accent: '#C7E2BF',
      },
      {
        id: 'p-2',
        kind: 'focus',
        title: '统一智能底座',
        meta: 'Architecture',
        body: '把批改、图谱、答疑、预警等能力沉淀为稳定而可扩展的底座。',
        anchor: 'center-front',
        accent: '#E3EAD7',
        focus: true,
      },
      {
        id: 'p-3',
        kind: 'studio',
        title: '课程智能体工坊',
        meta: 'Studio',
        body: '让不同课程的教师都能以更低门槛构建自己的智能教学体。',
        anchor: 'right-front',
        accent: '#C1D8D4',
      },
    ],
  },
]

export const springMeteors = [
  {
    id: 'meteor-review',
    icon: '✦',
    label: '细粒度批改',
    title: '多模态作业细粒度批改',
    detail:
      '支持图片、文档、代码等多模态输入，自动定位错误、补上解释、给出鼓励式评语，让批改不再只有分数。',
    evidence: ['错误定位到具体片段', '教师语气的解释性评语', '可以衔接下一步练习'],
    tags: ['PaddleOCR', '多模态', '教师语气'],
    stat: { num: '98%', text: '批注置信度' },
    shimmer: true,
    chapterId: 'diagnosis',
  },
  {
    id: 'meteor-portrait',
    icon: '◉',
    label: '学习画像',
    title: '动态学习画像',
    detail:
      '掌握度、投入度、薄弱点和学习规律被放进同一个动态视图里，帮助教师看见学生随时间发生的变化。',
    evidence: ['掌握度曲线持续更新', '薄弱点自动聚类', '投入度节奏可回看'],
    tags: ['TimescaleDB', 'Feast', '画像建模'],
    stat: { num: '4维', text: '动态画像' },
    shimmer: false,
    chapterId: 'intervention',
  },
  {
    id: 'meteor-graph',
    icon: '◈',
    label: '知识图谱',
    title: '跨课程知识图谱',
    detail:
      '把前置概念、核心节点与补救路径连成一张图，让学生知道自己不是卡住了，而是正在某个节点等待被重新连接。',
    evidence: ['薄弱点映射到图谱节点', '自动推荐相邻补救路线', '不同课程共享同一张关系图'],
    tags: ['Neo4j', 'Cypher', '跨课程'],
    stat: { num: '<80ms', text: '图谱检索响应' },
    shimmer: true,
    chapterId: 'graph',
  },
  {
    id: 'meteor-rag',
    icon: '⟡',
    label: '证据问答',
    title: '带依据的多轮问答',
    detail:
      '答疑不是只给答案，而是结合知识图谱、学习画像和检索结果给出能追溯到知识依据的回答。',
    evidence: ['回答附带知识依据', '延续学生历史上下文', '可追溯到图谱与知识库'],
    tags: ['RAG', 'Kimi', '上下文记忆'],
    stat: { num: '128K', text: '长上下文答疑' },
    shimmer: false,
    chapterId: 'graph',
  },
  {
    id: 'meteor-warning',
    icon: '❋',
    label: '实时预警',
    title: '可执行的学情预警',
    detail:
      '把原本会让人焦虑的预警信号翻译成一份教师真的能用的行动建议，让风险信号变成有温度的提醒。',
    evidence: ['异常行为实时捕捉', '推送教师下一步动作', '与练习推荐形成闭环'],
    tags: ['Flink', 'Kafka', '行为流'],
    stat: { num: '实时', text: '流式监测' },
    shimmer: true,
    chapterId: 'intervention',
  },
  {
    id: 'meteor-practice',
    icon: '✿',
    label: '靶向练习',
    title: '难度自适应练习生成',
    detail:
      '根据薄弱点、知识路径和最近学习状态自动生成练习，让补救与巩固更轻、更准，也更贴合学生当前节奏。',
    evidence: ['练习跟随薄弱点生成', '难度随掌握度变化', '附带过程型解析'],
    tags: ['py-irt', '生成式练习', '掌握度'],
    stat: { num: '∞', text: '练习变体' },
    shimmer: false,
    chapterId: 'intervention',
  },
  {
    id: 'meteor-embed',
    icon: '⬡',
    label: '零侵入接入',
    title: '对现有教学系统的安静嵌入',
    detail:
      '平台能力可被嵌入现有教学平台，不要求学校推翻已有流程，也不要求教师迁移原有习惯。',
    evidence: ['接入成本低', '保持既有平台流程', '支持 H5 与多端分发'],
    tags: ['超星', '钉钉', 'H5'],
    stat: { num: '1行', text: '嵌入式接入' },
    shimmer: false,
    chapterId: 'platform',
  },
  {
    id: 'meteor-studio',
    icon: '◎',
    label: 'Agent 工坊',
    title: '课程智能体低门槛构建',
    detail:
      '课程团队可以通过更轻的方式组合能力、配置流程、构建课程 Agent，把复杂架构隐藏在安静的界面背后。',
    evidence: ['可视化配置智能体', '组合不同教学能力', '支持持续迭代扩展'],
    tags: ['Agent Studio', '低代码', '课程编排'],
    stat: { num: '低代码', text: '快速搭建' },
    shimmer: true,
    chapterId: 'platform',
  },
  {
    id: 'meteor-governance',
    icon: '✺',
    label: '统一治理',
    title: '统一能力治理与编排',
    detail:
      '多种教学能力在同一底座中被治理、编排和复用，平台不再零散，而是稳定支撑不同学科与角色的协作。',
    evidence: ['统一能力注册与调用', '跨课程复用相同原子能力', '减少重复建设'],
    tags: ['微服务', '能力编排', '平台治理'],
    stat: { num: '36+', text: '原子能力模块' },
    shimmer: false,
    chapterId: 'platform',
  },
  {
    id: 'meteor-joy',
    icon: '☉',
    label: '快乐学习',
    title: '学习回到自驱与快乐',
    detail:
      '平台的真正主旨不是提高机器存在感，而是让孩子更愿意继续学，让教师更从容地陪伴学习发生。',
    evidence: ['成长被看见', '反馈不过度打扰', '课堂氛围保持宁静'],
    tags: ['自驱', '陪伴', '快乐学习'],
    stat: { num: 'Spring', text: '宁静氛围' },
    shimmer: true,
    chapterId: 'opening',
  },
]

export const springFinaleFeatures = [
  {
    icon: '✦',
    label: '静默式 AI 协作',
    desc: 'AI 在关键节点出现，在其余时刻退到幕后，让学习关系本身保持完整。',
    tech: ['非侵入式', '教师优先', '安静陪伴'],
  },
  {
    icon: '◈',
    label: '细粒度批改闭环',
    desc: '从批改到解释、从解释到练习，形成连贯且可追溯的反馈闭环。',
    tech: ['多模态', '错误根因', '过程反馈'],
  },
  {
    icon: '◉',
    label: '动态学习画像',
    desc: '把时序变化、掌握度和投入度放在一起，帮助教师读懂长期成长轨迹。',
    tech: ['画像建模', '趋势追踪', '个体差异'],
  },
  {
    icon: '⟡',
    label: '知识路径重建',
    desc: '图谱让学习不再是碎片化知识点堆叠，而是一条能继续走下去的路。',
    tech: ['Neo4j', '路径规划', 'RAG'],
  },
  {
    icon: '❋',
    label: '实时预警干预',
    desc: '预警不制造焦虑，而是帮助教师更及时地把握班级和个体状态。',
    tech: ['Flink', '流处理', '即时建议'],
  },
  {
    icon: '⬡',
    label: '嵌入式平台接入',
    desc: '对接既有教学系统与流程，让智能能力在现实环境中自然落地。',
    tech: ['超星', '钉钉', 'H5'],
  },
  {
    icon: '✿',
    label: '课程 Agent 工坊',
    desc: '不同课程都能以较低门槛拥有自己的智能教学体，并持续迭代。',
    tech: ['低代码', 'Agent Studio', '课程智能体'],
  },
  {
    icon: '☉',
    label: '自驱与快乐',
    desc: '最终目标不是提高技术存在感，而是让学习继续保持自驱、快乐与可持续。',
    tech: ['成长可见', '宁静氛围', '以人为本'],
  },
]

export const springFinaleMilestones = [
  {
    year: '第一步',
    title: '让课堂保有人与人之间的温度',
    body: 'AI 退后半步，课堂前台仍属于教师与孩子。',
  },
  {
    year: '第二步',
    title: '让每一次反馈都成为继续前行的起点',
    body: '批改、诊断、路径与练习被串成一条柔和而稳定的成长链路。',
  },
  {
    year: '第三步',
    title: '让平台真正嵌入现实教学而不是停留在展示里',
    body: '统一架构、跨课协同和低门槛接入，让它既能展示，也能落地。',
  },
]

export const springIntegrations = [
  '超星学习通',
  '钉钉教育',
]

export const springClosingQuote = {
  text: '学习是自驱的，是快乐的。AI 只是让这条路，走得更从容一些。',
  author: 'EduNavigator 设计理念',
}

export function clampStoryProgress(value) {
  return Math.max(0, Math.min(1, Number.isFinite(value) ? value : 0))
}

export function buildStoryProgress(value) {
  const progress = clampStoryProgress(value)
  const activeIndex = Math.min(storyMonths.length - 1, Math.floor(progress * 11.001))
  const activeMonth = storyMonths[activeIndex]
  const linePercent = `${(progress * 100).toFixed(2)}%`
  return { progress, activeIndex, activeMonth, linePercent }
}

export function resolveActiveChapter(progress) {
  const clamped = clampStoryProgress(progress)
  const index = Math.min(
    storyChapters.length - 1,
    Math.floor(clamped * storyChapters.length + 0.00001)
  )
  return storyChapters[index]
}

const anchorMap = {
  'left-front': { x: -34, y: 14, rotate: -9, scale: 0.92, depth: 3 },
  'center-front': { x: 0, y: 6, rotate: -2, scale: 1.06, depth: 6 },
  'right-front': { x: 34, y: 11, rotate: 8, scale: 0.96, depth: 4 },
}

export function buildFloatingCards(chapter, stageProgress = 0) {
  const focusId = chapter?.cards?.find((card) => card.focus)?.id ?? chapter?.cards?.[0]?.id ?? null
  const parallax = (clampStoryProgress(stageProgress) - 0.5) * 20

  return (chapter?.cards ?? []).map((item, index) => {
    const anchor = anchorMap[item.anchor] || anchorMap['center-front']
    const isFocus = item.id === focusId
    const depthDrift = (index - 1) * 1.8

    return {
      ...item,
      isFocus,
      x: anchor.x + parallax * ((anchor.depth + 1) / 13),
      y: anchor.y + depthDrift,
      rotate: anchor.rotate + parallax * 0.05,
      scale: isFocus ? anchor.scale + 0.08 : anchor.scale,
      depth: anchor.depth,
      opacity: isFocus ? 1 : 0.56,
      blur: isFocus ? 0 : 2.5,
      zIndex: isFocus ? 14 : anchor.depth + 2,
    }
  })
}

export function buildMeteorOrbitLayout({
  progress = 0,
  items = springMeteors,
  centerX = 62,
  centerY = 52,
  radiusX = 28,
  radiusY = 10,
}) {
  const clamped = clampStoryProgress(progress)
  const count = Math.max(1, items.length)
  const orbitAngle = clamped * Math.PI * 2

  return items.map((item, index) => {
    const baseAngle = (index / count) * Math.PI * 2
    const theta = baseAngle + orbitAngle
    const x = centerX + radiusX * Math.cos(theta)
    const y = centerY + radiusY * Math.sin(theta)
    const depth = (Math.sin(theta) + 1) / 2
    const scale = 0.72 + depth * 0.38
    const opacity = 0.42 + depth * 0.58

    return {
      ...item,
      left: `${x.toFixed(3)}vw`,
      top: `${y.toFixed(3)}vh`,
      theta,
      depth,
      scale,
      opacity,
      blur: depth < 0.28 ? (0.28 - depth) * 3.2 : 0,
      zIndex: Math.round(depth * 20),
      behind: Math.sin(theta) < 0,
    }
  })
}

/* ═══════════════════════════════════════════════════════════
   COMET LAYOUT — full-page discrete card system.
   Each card occupies 1/count of scroll progress.

   Phases within each card's segment (localT 0→1):
     0.00–0.28  entering  — flies in from the side with trail
     0.28–0.80  settled   — stops center-screen, shows detail
     0.80–1.00  leaving   — accelerates off the opposite side

   Next card starts entering at localT = 0.80 (overlap).
   ═══════════════════════════════════════════════════════════ */
export function buildCometLayout({ progress = 0, items = springMeteors }) {
  const count = items.length
  const clamped = Math.max(0, Math.min(1, progress))

  const activeFloat = clamped * count
  const activeIndex = Math.min(count - 1, Math.floor(activeFloat))
  const localT = activeFloat - Math.floor(activeFloat) // 0→1 within active card

  const easeOut = (t) => 1 - Math.pow(1 - t, 3)
  const easeIn  = (t) => t * t * t

  /* Card resting position — center of screen */
  const CX = 50   // vw
  const CY = 46   // vh

  return items.map((item, index) => {
    const fromRight = index % 2 === 0
    const entryX = fromRight ?  108 : -8   // start off-screen
    const exitX  = fromRight ?  -8  : 108  // exit opposite side

    const diff = index - activeIndex

    let visible = true
    let x = entryX, y = CY
    let opacity = 0, scale = 0.6, rotation = 0
    let showDetail = false, trailOpacity = 0

    if (diff === 0) {
      /* ── Active card ── */
      if (localT < 0.28) {
        const t  = localT / 0.28
        const e  = easeOut(t)
        x          = entryX + (CX - entryX) * e
        y          = CY - Math.sin(e * Math.PI * 0.65) * 16
        opacity    = Math.min(1, t * 3.2)
        scale      = 0.62 + e * 0.38
        rotation   = fromRight ? -9 * (1 - e) : 9 * (1 - e)
        trailOpacity = Math.max(0, 0.9 - t * 1.3)
        showDetail = false
      } else if (localT < 0.80) {
        x = CX; y = CY
        opacity = 1; scale = 1; rotation = 0
        showDetail = true
      } else {
        const t  = (localT - 0.80) / 0.20
        const e  = easeIn(t)
        x        = CX + (exitX - CX) * e
        y        = CY + e * 22
        opacity  = Math.max(0, 1 - t * 1.8)
        scale    = 1 - e * 0.28
        rotation = fromRight ? -7 * e : 7 * e
        showDetail = false
      }
    } else if (diff === 1 && localT >= 0.80) {
      /* ── Next card pre-enters while active card leaves ── */
      const t  = (localT - 0.80) / 0.20
      const e  = easeOut(t)
      x          = entryX + (CX - entryX) * e
      y          = CY - Math.sin(e * Math.PI * 0.65) * 16
      opacity    = Math.min(1, t * 2.8)
      scale      = 0.62 + e * 0.38
      rotation   = fromRight ? -9 * (1 - e) : 9 * (1 - e)
      trailOpacity = Math.max(0, 0.7 - t)
      showDetail = false
    } else {
      visible = false
    }

    return {
      ...item,
      visible,
      x, y,
      opacity:      Math.max(0, Math.min(1, opacity)),
      scale:        Math.max(0.1, scale),
      rotation,
      showDetail,
      trailOpacity: Math.max(0, Math.min(1, trailOpacity)),
      fromRight,
      isFlying: diff === 0 && localT < 0.28,
    }
  })
}

export function buildElegantCometLayout({ progress = 0, items = springMeteors }) {
  const count = Math.max(1, items.length)
  const clamped = clampStoryProgress(progress)
  const activeFloat = clamped * Math.max(1, count - 1)

  // ── helpers ──────────────────────────────────────────────────────────────
  const mix = (a, b, t) => a + (b - a) * t
  const clamp01 = (v) => Math.max(0, Math.min(1, v))
  const invlerp = (a, b, v) => clamp01((v - a) / (b - a))
  const smoothstep = (a, b, v) => { const t = invlerp(a, b, v); return t * t * (3 - 2 * t) }
  const smootherstep = (a, b, v) => { const t = invlerp(a, b, v); return t * t * t * (t * (t * 6 - 15) + 10) }
  const easeOutQuint = (t) => 1 - Math.pow(1 - t, 5)
  const easeOutBack = (t) => { const c1 = 1.70158; const c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2) }
  const easeInQuart = (t) => t * t * t * t
  const easeInOutSine = (t) => -(Math.cos(Math.PI * t) - 1) / 2

  const CX = 50
  const CY = 45.8

  // ── 6-phase time windows ─────────────────────────────────────────────────
  // Phase 0  far-approach   cardT: -1.1 → -0.35   ghost, barely visible
  // Phase 1  fly-in arc     cardT: -0.35 → 0.08   easeOutQuint + arc
  // Phase 2  settle buffer  cardT:  0.08 → 0.20   easeOutBack micro-bounce
  // Phase 3  dwell float    cardT:  0.20 → 0.78   easeInOutSine gentle sway
  // Phase 4  depart accel   cardT:  0.78 → 1.00   easeInQuart
  // Phase 5  afterglow      cardT:  1.00 → 1.30   fade remnant
  //
  // Overlap window: visible range -1.1 → 1.30  (2.4 units wide vs old 2.14)
  // Two adjacent cards co-exist for ~0.6 units (was ~0.38)

  return items.map((item, index) => {
    const fromRight = index % 2 === 0
    const lane = fromRight ? 1 : -1
    const cardT = activeFloat - index

    const visible = cardT > -1.1 && cardT < 1.30

    // ── mixing signals ───────────────────────────────────────────────────
    const ghostMix    = smoothstep(-1.1, -0.35, cardT) * (1 - smoothstep(-0.28, 0.04, cardT))
    const flyInMix    = smootherstep(-0.35, 0.08, cardT)
    const settleMix   = smoothstep(0.08, 0.20, cardT)
    const dwellMix    = smoothstep(0.08, 0.25, cardT) * (1 - smoothstep(0.72, 0.90, cardT))
    const detailMix   = smoothstep(0.02, 0.14, cardT) * (1 - smoothstep(0.54, 0.86, cardT))
    const departMix   = smoothstep(0.78, 1.00, cardT)
    const afterglowMix = smoothstep(1.00, 1.30, cardT)
    const approachMix = smoothstep(-0.35, 0.20, cardT)   // combined fly-in + settle

    // ── position math (6 phases) ─────────────────────────────────────────
    let x, y, rotation

    const settleX = 41.8
    const settleY = CY - 2.1

    if (cardT < -0.35) {
      // Phase 0: far approach — barely on screen edge, trailing ghost
      const t = easeOutQuint(invlerp(-1.1, -0.35, cardT))
      x = fromRight ? mix(126, 108, t) : mix(-26, -8, t)
      y = CY + mix(18, 11, t)
      rotation = lane * mix(20, 12, t)

    } else if (cardT < 0.08) {
      // Phase 1: fly-in arc — long sweeping approach
      const t = easeOutQuint(invlerp(-0.35, 0.08, cardT))
      const arc = Math.sin(t * Math.PI) * 7.8
      x = mix(fromRight ? 108 : -8, settleX + lane * 5.5, t)
      y = mix(CY + 11, settleY - 0.3, t) - arc
      rotation = mix(lane * 12, lane * 2.4, t)

    } else if (cardT < 0.20) {
      // Phase 2: settle with micro-bounce (easeOutBack)
      const t = easeOutBack(invlerp(0.08, 0.20, cardT))
      x = mix(settleX + lane * 5.5, settleX, t)
      y = mix(settleY - 0.3, settleY, t)
      rotation = mix(lane * 2.4, lane * 0.4, t)

    } else if (cardT < 0.78) {
      // Phase 3: dwell — very slow gentle float
      const t = easeInOutSine(invlerp(0.20, 0.78, cardT))
      const breathe = Math.sin((t + index * 0.22) * Math.PI * 2) * 0.55
      x = settleX + Math.sin(t * Math.PI) * lane * 1.25
      y = settleY + breathe
      rotation = lane * Math.sin(t * Math.PI * 0.5) * 0.8

    } else if (cardT < 1.00) {
      // Phase 4: depart — accelerating exit
      const t = easeInQuart(invlerp(0.78, 1.00, cardT))
      x = mix(settleX + lane * 0.8, fromRight ? -18 : 118, t)
      y = mix(settleY + 0.3, CY + 18, t)
      rotation = mix(lane * 0.8, lane * 14, t)

    } else {
      // Phase 5: afterglow — off-screen remnant
      x = fromRight ? -24 : 124
      y = CY + 22
      rotation = lane * 16
    }

    // ── opacity / scale ───────────────────────────────────────────────────
    const opacity = clamp01(
      ghostMix * 0.22 +
      flyInMix * 0.96 +
      settleMix * 0.04 -
      departMix * 0.88 -
      afterglowMix * 0.12
    )
    const scale = Math.max(0.22,
      0.38 +
      approachMix * 0.52 +
      detailMix * 0.10 -
      departMix * 0.20 -
      ghostMix * 0.10
    )

    const cardOpacity  = clamp01(opacity * (1 - detailMix * 0.88))
    const detailOpacity = clamp01(opacity * detailMix)
    const cardScale    = 0.98 + approachMix * 0.18 - detailMix * 0.10
    const detailScale  = 1.02 + detailMix * 0.08
    const cardLift     = mix(14, -2, approachMix) - detailMix * 5
    const detailLift   = mix(22, 0, detailMix) - departMix * 8
    const cardBlur     = Math.max(0, (1 - approachMix) * 2.2 + departMix * 0.8)
    const cardYaw      = mix(lane * 24, lane * 6, approachMix) - detailMix * lane * 2
    const detailYaw    = mix(lane * 10, lane * 2.4, detailMix)
    const cardPitch    = -2.6 + flyInMix * 1.6
    const detailPitch  = -1.2 + detailMix * 0.6

    // ── trail: velocity-linked multi-layer system ────────────────────────
    // flyStrength = how fast the card is moving (peaks during fly-in & depart)
    const flyStrength = clamp01(
      flyInMix * (1 - settleMix) * 1.4 +   // fly-in phase
      departMix * (1 - afterglowMix) * 1.2  // depart phase
    )
    const ghostStrength = ghostMix * 0.5

    // core line: sharp, bright, narrow — most visible during peak flight
    const trailCoreOpacity = clamp01(flyStrength * 0.56 + ghostStrength * 0.10)
    // halo layer: wider, softer — lingers a bit longer
    const trailHaloOpacity = clamp01(flyStrength * 0.44 + ghostStrength * 0.20 - detailMix * 0.34)
    // diffuse outer: very subtle ambient, present even during dwell
    const trailDiffuseOpacity = clamp01(approachMix * 0.26 - departMix * 0.08 - detailMix * 0.06)

    // combined for v-if threshold
    const trailOpacity = Math.max(trailCoreOpacity, trailHaloOpacity, trailDiffuseOpacity)

    // trail geometry: longer during flight, collapses to soft dot at dwell
    const trailLength  = 6 + flyStrength * 18 + ghostStrength * 6
    const trailHeight  = 4 + flyStrength * 4 + dwellMix * 2
    const trailHaloH   = trailHeight * 5.8
    const trailBlur    = mix(2.8, 1.2, flyStrength)
    const trailHaloBlur = 14 + flyStrength * 10
    const trailStretch = 0.96 + flyStrength * 0.28 + ghostStrength * 0.12

    // tilt follows the trajectory angle
    const trailTilt = mix(lane * 9, lane * -1.5, smoothstep(-0.35, 0.20, cardT))

    // head: large glowing dot — big during flight, tiny during dwell
    const headSize = 10 + flyStrength * 18 + dwellMix * 6
    const headGlow = 0.22 + flyStrength * 0.38

    const auraOpacity = clamp01(0.10 + opacity * 0.24 + detailMix * 0.18)
    const auraScale   = 0.82 + detailMix * 0.30 + flyStrength * 0.10
    const auraSize    = 160 + detailMix * 170 + flyStrength * 60

    return {
      ...item,
      visible,
      fromRight,
      x,
      y,
      scale,
      rotation,
      opacity,
      // trail
      trailOpacity,
      trailCoreOpacity,
      trailHaloOpacity,
      trailDiffuseOpacity,
      trailLength,
      trailHeight,
      trailHaloH,
      trailBlur,
      trailHaloBlur,
      trailStretch,
      trailTilt,
      headSize,
      headGlow,
      // card/detail
      cardOpacity,
      detailOpacity,
      cardScale,
      detailScale,
      cardLift,
      detailLift,
      cardBlur,
      cardYaw,
      detailYaw,
      cardPitch,
      detailPitch,
      // aura
      auraOpacity,
      auraScale,
      auraSize,
      // misc
      stackOrder: Math.abs(Math.round(cardT * 10)),
      isFlying: (cardT > -0.35 && cardT < 0.20) || cardT > 0.78,
    }
  })
}

export function buildArchivePanelsLayout({
  progress = 0,
  items = springMeteors,
  viewportWidth = 1440,
  viewportHeight = 900,
  sceneFocus = 'arrival',
}) {
  const count = Math.max(1, items.length)
  const clamped = clampStoryProgress(progress)
  const activeFloat = clamped * Math.max(1, count - 1)

  const clamp01 = (value) => Math.max(0, Math.min(1, value))
  const mix = (a, b, t) => a + (b - a) * t
  const smoothstep = (a, b, value) => {
    const t = clamp01((value - a) / (b - a))
    return t * t * (3 - 2 * t)
  }
  const isCompact = viewportWidth < 900
  const orbit = isCompact
    ? {
        worldCenter: new THREE.Vector3(0.18, 1.15, 0.1),
        radiusX: 4.2,
        radiusY: 0.9,
        radiusZ: 3.6,
        stepAngle: 0.78,
        focusAngle: -0.38,
        visibleAngle: 1.7,
        frontScale: 0.76,
        backScale: 0.28,
        frontPitch: -2.8,
        edgePitch: -13.5,
        yawFactor: 72,
        yawBias: 18,
        rollFactor: 8,
      }
    : {
        worldCenter: new THREE.Vector3(0.18, 1.25, 0.08),
        radiusX: 4.9,
        radiusY: 1.05,
        radiusZ: 4.25,
        stepAngle: 0.8,
        focusAngle: -0.42,
        visibleAngle: 1.82,
        frontScale: 0.72,
        backScale: 0.24,
        frontPitch: -3.2,
        edgePitch: -15.5,
        yawFactor: 82,
        yawBias: 20,
        rollFactor: 9,
      }

  const cameraPose = resolveIntroSceneTarget({ sceneFocus, progress: clamped })
  const camera = new THREE.PerspectiveCamera(
    20,
    Math.max(0.0001, viewportWidth / Math.max(1, viewportHeight)),
    0.1,
    100
  )
  camera.position.set(cameraPose.camX, cameraPose.camY, cameraPose.camZ)
  camera.lookAt(cameraPose.lookX ?? 0, cameraPose.lookY, 0)
  camera.updateProjectionMatrix()
  camera.updateMatrixWorld()
  const cameraPosition = camera.position.clone()

  const getSlotName = (angle) => {
    if (angle <= -1.4) return 'far-left-front'
    if (angle <= -0.55) return 'left-mid'
    if (angle <= 0.18) return 'front-focus'
    if (angle <= 1.08) return 'right-mid'
    return 'far-right-back'
  }

  return items.map((item, index) => {
    const relativeFloat = index - activeFloat
    const orbitAngle = orbit.focusAngle + relativeFloat * orbit.stepAngle
    const worldPoint = new THREE.Vector3(
      orbit.worldCenter.x + Math.sin(orbitAngle) * orbit.radiusX,
      orbit.worldCenter.y + Math.cos(orbitAngle) * orbit.radiusY - Math.sin(orbitAngle) * 0.28,
      orbit.worldCenter.z + Math.cos(orbitAngle) * orbit.radiusZ
    )
    const projectedPoint = worldPoint.clone().project(camera)
    const distance = cameraPosition.distanceTo(worldPoint)
    const focusDelta = Math.abs(relativeFloat)
    const frontInfluence = 1 - smoothstep(0.04, 1.08, focusDelta)
    const depthInfluence = 1 - smoothstep(15.8, 22.2, distance)
    const backInfluence = 1 - frontInfluence
    const leftOrbitBias =
      orbitAngle < 0
        ? smoothstep(0.28, orbit.visibleAngle, Math.abs(orbitAngle)) * (isCompact ? 5.2 : 9.5)
        : 0
    const shoulderSpread =
      Math.sign(relativeFloat) *
      Math.max(0, 1.2 - Math.abs(relativeFloat)) *
      (isCompact ? 3.6 : 5.8)
    const x = (projectedPoint.x * 0.5 + 0.5) * 100 + shoulderSpread + leftOrbitBias
    const y = (-projectedPoint.y * 0.5 + 0.5) * 100
    const depth = mix(-120, 260, depthInfluence)
    const visibleMask = 1 - smoothstep(orbit.visibleAngle - 0.12, orbit.visibleAngle + 0.42, Math.abs(orbitAngle))
    const visible = visibleMask > 0.03
    const focusWeight = 1 - smoothstep(0.0, 0.95, Math.abs(relativeFloat))
    const scale = 0.26 + frontInfluence * 0.17 + focusWeight * 0.11
    const opacity = clamp01(visibleMask * (0.28 + frontInfluence * 0.38) + focusWeight * 0.18)
    const detailOpacity = 0
    const cardOpacity = opacity
    const cardScale = 0.84 + frontInfluence * 0.02 + focusWeight * 0.02 - backInfluence * 0.02
    const detailScale = 1
    const cardLift = 12 - frontInfluence * 5.8 - focusWeight * 1.2
    const detailLift = 0
    const cardBlur = backInfluence * 0.44 + Math.max(0, -depth) * 0.0011
    const cardYaw = -(orbitAngle * orbit.yawFactor) - Math.sign(orbitAngle || 1) * orbit.yawBias
    const detailYaw = 0
    const edgeWeight = smoothstep(0.08, 1.25, Math.abs(orbitAngle))
    const cardPitch = mix(orbit.frontPitch, orbit.edgePitch, edgeWeight)
    const detailPitch = 0
    const rotation = orbitAngle * orbit.rollFactor
    const auraOpacity = clamp01(0.004 + frontInfluence * 0.02)
    const auraScale = 0.78 + frontInfluence * 0.1
    const auraSize = 96 + frontInfluence * 54
    const stackOrder = 180 + Math.round(depth)
    const cardDepth = 16 + frontInfluence * 34
    const detailDepth = cardDepth
    const detailOffsetX = 0
    const depthBand = depth >= 180 ? 'front' : depth > 40 ? 'mid' : 'back'
    const slotName = getSlotName(orbitAngle)

    return {
      ...item,
      visible,
      fromRight: cardYaw < 0,
      slotName,
      orbitAngle,
      x,
      y,
      depth,
      depthBand,
      scale,
      rotation,
      opacity,
      trailOpacity: 0,
      trailCoreOpacity: 0,
      trailHaloOpacity: 0,
      trailDiffuseOpacity: 0,
      trailLength: 0,
      trailHeight: 0,
      trailHaloH: 0,
      trailBlur: 0,
      trailHaloBlur: 0,
      trailStretch: 1,
      trailTilt: 0,
      headSize: 0,
      headGlow: 0,
      cardOpacity: clamp01(cardOpacity),
      detailOpacity: clamp01(detailOpacity),
      cardScale,
      detailScale,
      cardLift,
      detailLift,
      cardBlur,
      cardYaw,
      detailYaw,
      cardPitch,
      detailPitch,
      cardDepth,
      detailDepth,
      detailOffsetX,
      auraOpacity,
      auraScale,
      auraSize,
      stackOrder,
      isFlying: false,
    }
  })
}

export function buildPaperOrbitSceneLayout({
  progress = 0,
  items = springMeteors,
  viewportWidth = 1440,
  viewportHeight = 900,
}) {
  const count = Math.max(1, items.length)
  const clamped = clampStoryProgress(progress)
  const activeFloat = clamped * Math.max(1, count - 1)
  const clamp01 = (value) => Math.max(0, Math.min(1, value))
  const smoothstep = (a, b, value) => {
    const t = clamp01((value - a) / (b - a))
    return t * t * (3 - 2 * t)
  }

  // 龙卷风式螺旋环绕布局 (Tornado Spiral Layout)
  const orbit = viewportWidth < 900
    ? {
        center: new THREE.Vector3(0.0, 1.6, 0.0),
        radiusX: 8.0,
        radiusY: 0.0,
        radiusZ: 8.0,
        helixRise: 1.2,
        helixWave: 0.25,
        stepAngle: 2.0,
        focusAngle: 0.0,
        visibleAngle: 12.0,
        yawMultiplier: 0.0,
        pitchFront: 0.0,
        pitchEdge: 0.0,
        rollMultiplier: 0.0,
        maxVisible: 12,
      }
    : {
        center: new THREE.Vector3(0.0, 1.2, 0.0), 
        radiusX: 12.5, // 再度扩张半径，完全散开
        radiusY: 0.0, 
        radiusZ: 12.5, 
        helixRise: 1.8, // 继续增加上升高度，拉大上下层距离
        helixWave: 0.6,
        stepAngle: 2.0, // 继续增大角度间隔，极度稀疏
        focusAngle: 0.0,
        visibleAngle: 14.0, 
        yawMultiplier: 0.0, 
        pitchFront: 0.0, 
        pitchEdge: 0.0, 
        rollMultiplier: 0.0, 
        maxVisible: 12, 
      }

  const frameFormats = viewportWidth < 900
    ? [
        { name: 'portrait', width: 1.12, height: 1.5 },
        { name: 'landscape', width: 1.56, height: 1.02 },
        { name: 'slim', width: 0.98, height: 1.34 },
      ]
    : [
        { name: 'portrait', width: 1.24, height: 1.68 },
        { name: 'landscape', width: 1.86, height: 1.14 },
        { name: 'slim', width: 1.04, height: 1.48 },
      ]

  const orbitSweep = Math.sin(clamped * Math.PI) * 0.85

  const layout = items.map((item, index) => {
    const lane = index % 2 === 0 ? 1 : -1
    const format =
      frameFormats.find((entry) => entry.name === item.format) ||
      frameFormats[index % frameFormats.length]
    const relativeFloat = index - activeFloat
    const orbitAngle = orbit.focusAngle + relativeFloat * orbit.stepAngle
    const visibleMask = 1 - smoothstep(orbit.visibleAngle - 0.18, orbit.visibleAngle + 0.26, Math.abs(orbitAngle))
    const visible = visibleMask > 0.03
    const frontness = clamp01((Math.cos(orbitAngle) + 1) * 0.5)
    const sideWeight = smoothstep(0.25, 1.3, Math.abs(orbitAngle))
    const detailReadiness = clamp01(smoothstep(0.68, 0.98, frontness) * visibleMask)
    const morph = resolveCardMorphState({
      frontness,
      detailReadiness,
      relativeFloat,
      visibleMask,
    })
    const helixLift =
      -relativeFloat * orbit.helixRise +
      Math.sin(orbitAngle * 1.15) * orbit.helixWave +
      morph.riseOffset

    // Calculate local position relative to the camera's assumed central framing
    const localX = orbit.center.x + Math.sin(orbitAngle) * orbit.radiusX + morph.spiralDrift * (viewportWidth < 900 ? 0.22 : 0.34)
    const localZ = orbit.center.z + Math.cos(orbitAngle) * orbit.radiusZ + morph.entityMix * 0.22

    // Apply orbitSweep to rotate the entire spiral so it tracks the camera's sweeping motion
    const position = {
      x: localX * Math.cos(orbitSweep) + localZ * Math.sin(orbitSweep),
      y: orbit.center.y + helixLift + (format.name === 'landscape' ? 0.01 : 0.08),
      z: -localX * Math.sin(orbitSweep) + localZ * Math.cos(orbitSweep),
    }

    const rotation = {
      x: orbit.pitchFront + (orbit.pitchEdge - orbit.pitchFront) * sideWeight - morph.entityMix * 0.04,
      y: -orbitAngle * orbit.yawMultiplier + orbitSweep,
      z: orbitAngle * orbit.rollMultiplier,
    }

    // 如果卡片在雕像背后 (z < orbit.center.z 且 距离足够远)，需要有被遮挡的效果
    // HeroClassroomScene 中的模型是半透明的，或者有环境光，我们可以通过降低透明度和调整缩放来模拟遮挡
    const isBehind = Math.cos(orbitAngle) < -0.2
    const behindDarken = isBehind ? 0.4 : 1.0 // 在背后时降低不透明度
    
    // 大幅提升基础缩放比例，让卡片内容足够清晰
    const scale =
      (0.75 + frontness * 0.45 + visibleMask * 0.15 + detailReadiness * 0.2) *
      (1.0 + morph.entityMix * 0.3) * (isBehind ? 0.85 : 1.0)
    
    const opacity = clamp01(0.1 + visibleMask * (0.2 + frontness * 0.7) + morph.paperOpacity * 0.1) * behindDarken
    const glassOpacity = morph.glassOpacity * 0.38
    const thickness = 0.008 + morph.entityMix * 0.014
    const edgeBloom = morph.edgeBloom * 0.34
    const glowOpacity = clamp01(0.015 + frontness * 0.07 + detailReadiness * 0.05)
    const isInteractive =
      visible &&
      !isBehind &&
      (detailReadiness > 0.46 || item.focus) &&
      Math.abs(relativeFloat) < 0.9

    return {
      ...item,
      visible,
      format: format.name,
      orbitAngle,
      frontness,
      helixLift,
      spiralDrift: morph.spiralDrift,
      riseOffset: morph.riseOffset,
      position,
      rotation,
      width: format.width,
      height: format.height,
      scale,
      opacity,
      entityMix: morph.entityMix,
      paperOpacity: morph.paperOpacity,
      glassOpacity,
      thickness,
      edgeBloom,
      glowOpacity,
      detailReadiness,
      relativeFloat,
      isInteractive,
      isFocus: true, // 强制高亮在场卡片，保证灰度转全彩，看清内容
    }
  })

  const visibleCandidates = layout
    .map((item, index) => ({
      index,
      score: item.opacity + item.frontness * 0.78 + item.detailReadiness * 0.55 - Math.abs(item.orbitAngle) * 0.06,
    }))
    .filter(({ score }) => score > 0.18)
    .sort((a, b) => b.score - a.score)

  const allowed = new Set(visibleCandidates.slice(0, orbit.maxVisible).map(({ index }) => index))

  return layout.map((item, index) => {
    if (allowed.has(index)) return item
    return {
      ...item,
      visible: false,
      opacity: 0,
      entityMix: 0,
      paperOpacity: 0,
      glassOpacity: 0,
      edgeBloom: 0,
      glowOpacity: 0,
      detailReadiness: 0,
      isInteractive: false,
    }
  })
}

export function resolveOrbitDetailCard(cards = [], selectedId = null) {
  const visibleCards = cards.filter((item) => item?.visible && (item.opacity ?? 0) > 0.12)
  if (!visibleCards.length) return null

  if (selectedId) {
    const selected = visibleCards.find((item) => item.id === selectedId)
    if (selected) return selected
  }

  const interactive = [...visibleCards]
    .filter((item) => item.isInteractive)
    .sort((a, b) =>
      (b.detailReadiness ?? 0) - (a.detailReadiness ?? 0) ||
      (b.position?.z ?? 0) - (a.position?.z ?? 0)
    )

  if (interactive.length) return interactive[0]

  return [...visibleCards].sort((a, b) => (b.position?.z ?? 0) - (a.position?.z ?? 0))[0]
}

export function resolvePaperOrbitOverlayCard(cards = []) {
  const candidates = cards
    .filter((item) => item?.visible && (item.detailReadiness ?? 0) > 0.05)
    .sort((a, b) =>
      (Number(Boolean(b.isFocus)) - Number(Boolean(a.isFocus))) ||
      ((b.detailReadiness ?? 0) - (a.detailReadiness ?? 0)) ||
      ((b.position?.z ?? 0) - (a.position?.z ?? 0)) ||
      (Math.abs(a.relativeFloat ?? 0) - Math.abs(b.relativeFloat ?? 0))
    )

  return candidates[0] ?? null
}

export function resolveOrbitDetailPlacement(card) {
  if (!card) return 'left'
  return (card.orbitAngle ?? 0) > 0.12 ? 'right' : 'left'
}

export function buildTunnelFrames(progress, count = 9) {
  const clamped = clampStoryProgress(progress)
  const total = Math.max(2, count)

  return Array.from({ length: total }, (_, index) => {
    const ratio = index / (total - 1)
    const offset = (ratio + clamped) % 1
    const distance = 1 - offset

    return {
      id: `frame-${index}`,
      distance,
      scale: 0.58 + offset * 0.98,
      opacity: 0.05 + distance * 0.2,
      rotate: -8 + offset * 16,
      lift: -18 + offset * 36,
      strokeWidth: 1.18 - offset * 0.62,
    }
  })
}
