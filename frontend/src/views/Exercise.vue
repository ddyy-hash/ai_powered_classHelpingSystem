<template>
  <div class="exercise-page">
    <div class="app-workspace">

      <!-- Toolbar -->
      <div class="toolbar" role="toolbar" aria-label="练习中心工具栏">
        <!-- 模式切换 -->
        <div class="segmented" role="tablist" aria-label="功能模式">
          <button
            v-for="m in modes" :key="m.value" type="button"
            :aria-pressed="activeMode === m.value ? 'true' : 'false'"
            @click="activeMode = m.value"
          >{{ m.label }}</button>
        </div>

        <!-- 上传 DOCX 批注文件 -->
        <button type="button" class="tb-btn tb-btn--upload" @click="triggerDocxUpload">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
            <polyline points="17,8 12,3 7,8"/>
            <line x1="12" y1="3" x2="12" y2="15"/>
          </svg>
          上传批注作业
        </button>

        <!-- 快速生成 -->
        <button type="button" class="tb-btn tb-btn--primary" @click="showQuickGenDialog = true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
          </svg>
          快速生成
        </button>

        <div class="toolbar-spacer"></div>

        <!-- 搜索 -->
        <div class="search-field">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/>
          </svg>
          <input v-model="searchQuery" type="search" placeholder="搜索题目、知识点…" autocomplete="off"/>
        </div>

        <button type="button" class="tb-btn" @click="handleRefresh" title="刷新推荐">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M23 4v6h-6"/><path d="M20.49 15a9 9 0 11-2.12-9.36L23 10"/>
          </svg>
          刷新
        </button>
      </div>

      <!-- Main: 三栏布局 -->
      <div class="split-root">

        <!-- LEFT: 筛选 / 状态面板 -->
        <aside class="sidebar" aria-label="练习配置">
          <div class="sidebar-header">
            <span class="sidebar-title">练习状态</span>
          </div>

          <!-- 模式说明卡片 -->
          <div class="mode-card" :class="`mode-card--${activeMode}`">
            <div class="mode-card-icon">
              <template v-if="activeMode === 'docx'">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                  <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                  <polyline points="14 2 14 8 20 8"/>
                  <path d="M9 13h6M9 17h4"/>
                </svg>
              </template>
              <template v-else-if="activeMode === 'quick'">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                  <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
                </svg>
              </template>
              <template v-else>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                  <path d="M12 12 20 7"/><path d="M12 12 18 18"/>
                  <circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="2"/>
                </svg>
              </template>
            </div>
            <div class="mode-card-body">
              <div class="mode-card-title">
                {{ activeMode === 'docx' ? '批注驱动生成'
                  : activeMode === 'quick' ? '快速自由生成'
                  : activeMode === 'course' ? '按课程增量练习'
                  : '个性化推荐' }}
              </div>
              <div class="mode-card-desc">
                {{ activeMode === 'docx'
                  ? '上传带批注的作业，AI 分析薄弱点，生成靶向练习'
                  : activeMode === 'quick'
                  ? '选择课程与知识点，快速生成指定难度题目'
                  : activeMode === 'course'
                  ? '按章节顺序学习，聚焦未掌握知识点增量练习'
                  : '基于学情画像，自动推荐补救练习题' }}
              </div>
            </div>
          </div>

          <!-- 进度环 + 正确率 -->
          <div v-if="exercises.length > 0" class="progress-ring-wrap">
            <svg class="progress-ring" viewBox="0 0 80 80">
              <!-- 背景圆 -->
              <circle cx="40" cy="40" r="32" fill="none" stroke="rgba(0,0,0,0.07)" stroke-width="7"/>
              <!-- 进度弧（已答） -->
              <circle cx="40" cy="40" r="32" fill="none"
                stroke="#0d9488" stroke-width="7"
                stroke-linecap="round"
                :stroke-dasharray="ringCircum"
                :stroke-dashoffset="ringAnsweredOffset"
                transform="rotate(-90 40 40)"
                style="transition: stroke-dashoffset .5s ease"
              />
              <!-- 正确弧（叠加在上） -->
              <circle cx="40" cy="40" r="32" fill="none"
                stroke="#22c55e" stroke-width="3"
                stroke-linecap="round"
                :stroke-dasharray="ringCircum"
                :stroke-dashoffset="ringCorrectOffset"
                transform="rotate(-90 40 40)"
                style="transition: stroke-dashoffset .5s ease; opacity:.7"
              />
            </svg>
            <div class="ring-center">
              <span class="ring-pct">{{ answeredCount > 0 ? Math.round(correctCount / answeredCount * 100) : '—' }}</span>
              <span class="ring-unit" v-if="answeredCount > 0">%</span>
            </div>
            <div class="ring-legend">
              <span class="legend-dot" style="background:#0d9488"></span>已答 {{ answeredCount }}/{{ exercises.length }}
              <span class="legend-dot" style="background:#22c55e; margin-left:8px"></span>答对 {{ correctCount }}
            </div>
          </div>

          <!-- 自适应难度提示 -->
          <div v-if="genSummary?.adaptive_difficulty" class="adapt-card">
            <div class="adapt-label">自适应难度</div>
            <div class="adapt-row">
              <div class="adapt-dots">
                <span class="adapt-dot" :class="{ active: genSummary.adaptive_difficulty !== 'easy' || true }"></span>
                <span class="adapt-dot" :class="{ active: ['medium','hard'].includes(genSummary.adaptive_difficulty) }"></span>
                <span class="adapt-dot" :class="{ active: genSummary.adaptive_difficulty === 'hard' }"></span>
              </div>
              <span class="adapt-text">{{ genSummary.difficulty_label }}</span>
            </div>
            <div v-if="genSummary.history_total > 0" class="adapt-hint">
              基于 {{ genSummary.history_total }} 道历史记录推断
            </div>
          </div>

          <!-- 薄弱点 tags -->
          <div v-if="genSummary?.weak_points?.length" class="sidebar-section">
            <div class="sidebar-section-label">本轮针对知识点</div>
            <div class="tag-cloud">
              <span
                v-for="wp in genSummary.weak_points.slice(0, 8)"
                :key="wp"
                class="tag"
              >{{ wp }}</span>
            </div>
          </div>

          <!-- 快速配置（快速生成模式显示） -->
          <div v-if="activeMode === 'quick'" class="sidebar-section">
            <div class="sidebar-section-label">当前配置</div>
            <div class="config-pills">
              <span class="config-pill">{{ quickGen.course_name.includes('Java') ? 'Java' : '导论' }}</span>
              <span class="config-pill">{{ diffLabel(quickGen.difficulty) }}</span>
              <span class="config-pill">{{ typeLabel(quickGen.exercise_type) }}</span>
              <span class="config-pill">×{{ quickGen.count }}</span>
            </div>
          </div>

          <!-- 按课程模式：当前章节信息 -->
          <div v-if="activeMode === 'course' && activeChapter" class="sidebar-section">
            <div class="sidebar-section-label">当前章节</div>
            <div class="config-pills">
              <span class="config-pill">第{{ activeChapter.chapter }}章</span>
              <span class="config-pill">{{ activeChapter.title }}</span>
            </div>
            <div class="adapt-hint" style="margin-top:6px">
              已掌握 {{ activeChapter.mastered_count || 0 }} / {{ activeChapter.total_kps || activeChapter.kps?.length || 0 }} 个知识点
            </div>
          </div>
        </aside>

        <!-- CENTER: 练习题列表 -->
        <section class="canvas-pane" aria-label="练习题列表">
          <div class="canvas-toolbar">
            <span class="canvas-title">
              {{ activeMode === 'docx' ? '批注练习包'
                : activeMode === 'quick' ? '快速生成'
                : activeMode === 'history' ? '答题历史'
                : activeMode === 'bank' ? '题库练习'
                : activeMode === 'worksheet' ? '补救练习包'
                : activeMode === 'course' ? '课程章节导航'
                : '推荐练习' }}
            </span>
            <span v-if="activeMode === 'history' && historyTotal" class="canvas-count">共 {{ historyTotal }} 条</span>
            <span v-else-if="filteredExercises.length" class="canvas-count">{{ filteredExercises.length }} 题</span>
            <!-- 历史筛选 -->
            <label v-if="activeMode === 'history'" class="history-filter-label">
              <input type="checkbox" v-model="historyOnlyWrong" @change="loadHistory(1)" />
              只看错题
            </label>
          </div>

          <div class="canvas-body">

            <!-- ===== 按课程增量练习视图 ===== -->
            <template v-if="activeMode === 'course'">
              <!-- 课程选择器 -->
              <div class="course-selector-bar">
                <span class="course-sel-label">选择课程：</span>
                <button
                  v-for="c in courseList" :key="c"
                  type="button"
                  class="course-sel-btn"
                  :class="{ 'course-sel-btn--active': selectedCourse === c }"
                  @click="selectExerciseCourse(c); loadCourseProgress(c)"
                >{{ c.includes('Java') ? '面向对象·Java' : '计算机导论' }}</button>
              </div>

              <!-- 加载中 -->
              <div v-if="courseLoading" class="loading-wrap">
                <span class="loading-dot"></span>
                <span>正在加载课程进度…</span>
              </div>

              <!-- 课程总进度 -->
              <div v-else-if="courseProgress" class="course-overview">
                <div class="course-overview-name">{{ courseProgress.course_name }}</div>
                <div class="course-overview-bar">
                  <div class="course-bar-track">
                    <div class="course-bar-fill" :style="{ width: Math.round((courseProgress.overall_mastery || 0) * 100) + '%' }"></div>
                  </div>
                  <span class="course-bar-pct">{{ Math.round((courseProgress.overall_mastery || 0) * 100) }}% 已掌握</span>
                  <span class="course-bar-detail">{{ courseProgress.mastered_kps || 0 }} / {{ courseProgress.total_kps || 0 }} 知识点</span>
                </div>

                <!-- 章节卡片列表 -->
                <div class="chapter-list">
                  <div
                    v-for="ch in courseProgress.chapters"
                    :key="ch.chapter"
                    class="chapter-card"
                    :class="{
                      'chapter-card--active': activeChapter && activeChapter.chapter === ch.chapter,
                      'chapter-card--mastered': ch.mastery_rate >= 1,
                      'chapter-card--started': ch.total_attempts > 0 && ch.mastery_rate < 1,
                    }"
                    @click="generateChapterExercises(ch)"
                  >
                    <div class="ch-left">
                      <div class="ch-num">第{{ ch.chapter }}章</div>
                      <div class="ch-title">{{ ch.title }}</div>
                      <div class="ch-kps">
                        <span
                          v-for="kp in ch.kp_details || ch.kps.map(k => ({ name: k, mastered: false }))"
                          :key="kp.name || kp"
                          class="ch-kp-tag"
                          :class="kp.mastered ? 'ch-kp-tag--ok' : 'ch-kp-tag--todo'"
                        >{{ kp.name || kp }}</span>
                      </div>
                    </div>
                    <div class="ch-right">
                      <div class="ch-progress-wrap">
                        <svg viewBox="0 0 36 36" class="ch-ring">
                          <circle cx="18" cy="18" r="14" fill="none" stroke="rgba(0,0,0,0.07)" stroke-width="4"/>
                          <circle cx="18" cy="18" r="14" fill="none"
                            :stroke="ch.mastery_rate >= 1 ? '#22c55e' : ch.mastery_rate > 0 ? '#0d9488' : 'rgba(0,0,0,0.12)'"
                            stroke-width="4"
                            stroke-linecap="round"
                            :stroke-dasharray="2 * Math.PI * 14"
                            :stroke-dashoffset="2 * Math.PI * 14 * (1 - (ch.mastery_rate || 0))"
                            transform="rotate(-90 18 18)"
                          />
                        </svg>
                        <span class="ch-pct">{{ Math.round((ch.mastery_rate || 0) * 100) }}%</span>
                      </div>
                      <button type="button" class="ch-start-btn" :disabled="isGenerating">
                        {{ ch.mastery_rate >= 1 ? '复习' : ch.total_attempts > 0 ? '继续' : '开始' }}
                      </button>
                    </div>
                  </div>
                </div>

                <!-- 当前章节生成的题目（在course模式也展示题目列表和生成状态） -->
                <div v-if="isGenerating" class="generating-state" style="margin-top:16px">
                  <div class="spin-wrap">
                    <svg class="spin-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>
                    </svg>
                  </div>
                  <p class="gen-text">{{ generatingText }}</p>
                </div>
              </div>

              <!-- 无数据 / 加载失败 -->
              <div v-else class="empty-state">
                <div class="empty-icon-wrap">
                  <svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.5">
                    <rect x="8" y="4" width="32" height="40" rx="3"/><path d="M16 14h16M16 20h16M16 26h10"/>
                  </svg>
                </div>
                <p class="empty-title">点击下方加载课程进度</p>
                <button class="bp-start-btn" style="margin-top:12px" @click="loadCourseProgress(selectedCourse)">
                  加载 {{ selectedCourse.includes('Java') ? '面向对象·Java' : '计算机导论' }} 进度
                </button>
              </div>
            </template>

            <!-- ===== 答题历史视图 ===== -->
            <template v-else-if="activeMode === 'history'">
              <!-- 统计概览 -->
              <div v-if="historyStats" class="history-stats-bar">
                <div class="hstat-item">
                  <span class="hstat-num">{{ historyStats.total || 0 }}</span>
                  <span class="hstat-lbl">总答题</span>
                </div>
                <div class="hstat-item hstat-correct">
                  <span class="hstat-num">{{ historyStats.correct || 0 }}</span>
                  <span class="hstat-lbl">答对</span>
                </div>
                <div class="hstat-item hstat-wrong">
                  <span class="hstat-num">{{ historyStats.wrong || 0 }}</span>
                  <span class="hstat-lbl">答错</span>
                </div>
                <div class="hstat-item hstat-rate">
                  <span class="hstat-num">{{ ((historyStats.accuracy || 0) * 100).toFixed(0) }}%</span>
                  <span class="hstat-lbl">正确率</span>
                </div>
              </div>

              <!-- 加载中 -->
              <div v-if="historyLoading" class="loading-wrap">
                <span class="loading-dot"></span>
                <span>加载答题历史中…</span>
              </div>

              <!-- 历史列表 -->
              <div v-else-if="historyItems.length" class="history-list">
                <div
                  v-for="(item, idx) in historyItems" :key="item.exercise_id + idx"
                  class="history-item"
                  :class="{ 'history-item--wrong': !item.is_correct, 'history-item--active': historySelectedItem === item }"
                  @click="historySelectedItem = item"
                >
                  <span class="hitem-badge" :class="item.is_correct ? 'hitem-badge--ok' : 'hitem-badge--err'">
                    {{ item.is_correct ? '✓' : '✗' }}
                  </span>
                  <div class="hitem-body">
                    <div class="hitem-q">{{ (item.question || '').slice(0, 60) }}…</div>
                    <div class="hitem-meta">
                      <span class="hitem-kp" v-for="kp in (item.knowledge_points || []).slice(0,2)" :key="kp">{{ kp }}</span>
                      <span class="hitem-time">{{ item.submitted_at ? item.submitted_at.slice(0, 16).replace('T',' ') : '' }}</span>
                    </div>
                  </div>
                </div>
              </div>

              <!-- 空态 -->
              <div v-else class="empty-state">
                <div class="empty-icon-wrap">
                  <svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.5">
                    <circle cx="24" cy="24" r="18"/><path d="M24 14v10l6 4"/>
                  </svg>
                </div>
                <p class="empty-title">暂无答题记录</p>
                <p class="empty-desc">完成练习题后，答题历史会在这里显示</p>
              </div>

              <!-- 分页 -->
              <div v-if="historyTotal > 20" class="history-pager">
                <button :disabled="historyPage <= 1" @click="loadHistory(historyPage - 1)">上一页</button>
                <span>第 {{ historyPage }} 页</span>
                <button :disabled="historyPage * 20 >= historyTotal" @click="loadHistory(historyPage + 1)">下一页</button>
              </div>
            </template>

            <!-- ===== 普通题目视图（保持原有逻辑）===== -->
            <template v-else>
              <!-- 智能推荐：蓝图预览卡（未生成时显示） -->
              <div
                v-if="activeMode === 'recommend' && filteredExercises.length === 0 && !isGenerating"
                class="blueprint-card"
              >
                <!-- 蓝图加载中 -->
                <div v-if="blueprintLoading" class="bp-loading">
                  <svg class="spin-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>
                  </svg>
                  <span>正在分析学情…</span>
                </div>
                <!-- 蓝图内容 -->
                <template v-else-if="recBlueprint">
                  <div class="bp-header">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                      <path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/>
                    </svg>
                    <div>
                      <div class="bp-title">个性化推荐方案已就绪</div>
                      <div class="bp-subtitle">{{ recBlueprint.courseName }}</div>
                    </div>
                  </div>
                  <div class="bp-section-label">检测到的薄弱知识点</div>
                  <div class="bp-chips">
                    <span v-for="kp in recBlueprint.weakPoints" :key="kp" class="bp-chip">{{ kp }}</span>
                  </div>
                  <div
                    v-if="recBlueprint.weakPointDetails.length"
                    class="bp-detail-list"
                  >
                    <div
                      v-for="item in recBlueprint.weakPointDetails.slice(0, 4)"
                      :key="item.knowledgePoint"
                      class="bp-detail-item"
                    >
                      <div class="bp-detail-main">
                        <span class="bp-detail-name">{{ item.knowledgePoint }}</span>
                        <span v-if="item.latestSource" class="bp-detail-source">{{ item.latestSource }}</span>
                      </div>
                      <div class="bp-detail-meta">
                        <span v-if="item.currentMasteryPercent !== null">掌握 {{ Math.round(item.currentMasteryPercent) }}%</span>
                        <span v-if="item.issueCount">错因 {{ item.issueCount }} 次</span>
                      </div>
                    </div>
                  </div>
                  <div class="bp-hint">AI 将针对以上知识点生成 {{ Math.min(recBlueprint.weakPoints.length * 2, 10) }} 道练习题</div>
                  <div
                    v-if="recBlueprint.personalization.studentDataConnected"
                    class="bp-persona"
                  >
                    已接入 {{ recBlueprint.personalization.historyTotal }} 道历史练习记录，
                    当前按低掌握知识点做增量推荐
                  </div>
                  <button class="bp-start-btn" :disabled="isGenerating" @click="generateFromBlueprint">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
                    </svg>
                    开始生成练习题
                  </button>
                </template>
                <!-- 无蓝图时兜底 -->
                <template v-else>
                  <div class="bp-header">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                      <circle cx="12" cy="12" r="10"/><path d="M12 8v4l3 3"/>
                    </svg>
                    <div>
                      <div class="bp-title">智能推荐练习</div>
                      <div class="bp-subtitle">基于学情画像生成个性化题目</div>
                    </div>
                  </div>
                  <button class="bp-start-btn" :disabled="isGenerating" @click="generateFromBlueprint">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
                    </svg>
                    开始生成练习题
                  </button>
                </template>
              </div>

              <!-- 其他模式的空态 -->
              <div v-else-if="filteredExercises.length === 0 && !isGenerating" class="empty-state">
                <div class="empty-icon-wrap">
                  <svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.5">
                    <rect x="8" y="4" width="32" height="40" rx="3"/>
                    <path d="M16 14h16M16 20h16M16 26h10"/>
                    <circle cx="35" cy="37" r="7" fill="white" stroke="currentColor"/>
                    <path d="M33 37l1.5 1.5L37 35"/>
                  </svg>
                </div>
                <p class="empty-title">还没有练习题</p>
                <p class="empty-desc">
                  {{ activeMode === 'docx'
                    ? '上传带批注的 .docx 作业，AI 将分析错误并生成靶向练习'
                    : activeMode === 'quick'
                    ? '点击上方「快速生成」，选择课程与知识点'
                    : activeMode === 'bank'
                    ? '点击「刷新」从题库智能匹配练习题'
                    : activeMode === 'worksheet'
                    ? '点击「刷新」生成针对薄弱点的补救练习包'
                    : activeMode === 'course'
                    ? '点击左侧章节卡片，为该章节生成练习题'
                    : '点击「刷新」加载推荐蓝图，再点「开始生成练习题」' }}
                </p>
              </div>
            </template><!-- end v-else空态 -->

            <!-- 生成中 -->
            <div v-if="isGenerating" class="generating-state">
              <div class="spin-wrap">
                <svg class="spin-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>
                </svg>
              </div>
              <p class="gen-text">{{ generatingText }}</p>
              <div class="gen-progress-bar"><div class="gen-progress-fill"></div></div>
            </div>

            <!-- 摘要 Banner -->
            <div v-if="!isGenerating && genSummary && filteredExercises.length" class="summary-banner">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/>
              </svg>
              <span class="summary-title">{{ genSummary.homework_title || '生成完成' }}</span>
              <!-- 个性化难度标签 -->
              <span v-if="genSummary.difficulty_label" class="gen-badge gen-badge--diff">
                {{ genSummary.difficulty_label }}难度
              </span>
              <span v-if="genSummary.generation_mode" class="gen-badge">
                {{ genSummary.generation_mode === 'kimi_batch' ? 'Kimi 批量' : 'AI 生成' }}
              </span>
              <!-- 历史记录 & 已掌握 -->
              <span v-if="genSummary.history_total > 0" class="summary-desc">
                已做 {{ genSummary.history_total }} 题 ·
                <template v-if="genSummary.accuracy_rate !== null && genSummary.accuracy_rate !== undefined">
                  历史正确率 {{ Math.round(genSummary.accuracy_rate * 100) }}% ·
                </template>
                已掌握 {{ genSummary.mastered_count }} 个知识点
              </span>
              <span v-else-if="genSummary.homework_summary" class="summary-desc">{{ genSummary.homework_summary }}</span>
              <!-- 薄弱点标签 -->
              <span
                v-for="kp in (genSummary.weak_points || []).slice(0,3)"
                :key="kp"
                class="kp-chip"
              >{{ kp }}</span>
            </div>

            <!-- 题目列表 -->
            <div v-if="!isGenerating && filteredExercises.length" class="exercise-list">
              <div
                v-for="(ex, idx) in filteredExercises"
                :key="ex.exercise_id || idx"
                class="exercise-card"
                :class="{
                  'exercise-card--active': selectedIdx === idx,
                  'exercise-card--correct': ex.is_correct === 1,
                  'exercise-card--wrong': ex.is_correct === 0
                }"
                @click="selectExercise(ex, idx)"
              >
                <div class="ex-meta">
                  <span class="ex-num">Q{{ idx + 1 }}</span>
                  <span class="ex-type">{{ typeLabel(ex.type) }}</span>
                  <span v-if="ex.knowledge_point || ex.knowledge_points?.[0]" class="ex-kp">
                    {{ ex.knowledge_point || ex.knowledge_points?.[0] }}
                  </span>
                  <span v-if="ex.is_correct === 1" class="status-dot status-dot--ok"></span>
                  <span v-else-if="ex.is_correct === 0" class="status-dot status-dot--err"></span>
                </div>
                <div class="ex-q">{{ ex.question }}</div>
                <div v-if="ex.difficulty_score" class="ex-diff">
                  <span class="diff-label">{{ ex.difficulty_score.level }}</span>
                  <div class="diff-track"><div class="diff-fill" :style="{ width: ex.difficulty_score.total_score + '%' }"></div></div>
                  <span class="diff-score">{{ ex.difficulty_score.total_score }}分</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        <!-- RIGHT: 题目详情 / 作答区 -->
        <aside class="inspector" aria-label="题目详情与作答">

          <!-- 答题历史详情面板 -->
          <template v-if="activeMode === 'history'">
            <div v-if="!historySelectedItem" class="inspector-empty">
              <div class="empty-icon-wrap">
                <svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.5" style="opacity:.3">
                  <circle cx="24" cy="24" r="18"/><path d="M24 14v10l6 4"/>
                </svg>
              </div>
              <p>点击左侧历史记录查看详情</p>
            </div>
            <div v-else class="inspector-body">
              <div class="inspector-header">
                <span class="inspector-label">答题记录</span>
                <span class="ex-badge" :class="historySelectedItem.is_correct ? 'ex-badge--ok' : 'ex-badge--err'">
                  {{ historySelectedItem.is_correct ? '答对了' : '答错了' }}
                </span>
              </div>
              <div class="q-text">{{ historySelectedItem.question }}</div>
              <div v-if="historySelectedItem.options?.length" class="options-list">
                <div v-for="opt in historySelectedItem.options" :key="opt"
                  class="option-item"
                  :class="{
                    'option--correct': opt[0] === historySelectedItem.answer,
                    'option--wrong': opt[0] === historySelectedItem.submitted_answer && opt[0] !== historySelectedItem.answer
                  }">
                  {{ opt }}
                </div>
              </div>
              <div class="result-card">
                <div class="result-row">
                  <span class="result-label">你的答案</span>
                  <span :class="historySelectedItem.is_correct ? 'answer-correct' : 'answer-wrong'">
                    {{ historySelectedItem.submitted_answer || '—' }}
                  </span>
                </div>
                <div class="result-row">
                  <span class="result-label">正确答案</span>
                  <span class="answer-correct">{{ historySelectedItem.answer }}</span>
                </div>
              </div>
              <div v-if="historySelectedItem.explanation" class="explanation-card">
                <div class="exp-title">解析</div>
                <div class="exp-body">{{ historySelectedItem.explanation }}</div>
              </div>
              <div class="kp-tags">
                <span v-for="kp in (historySelectedItem.knowledge_points || [])" :key="kp" class="kp-tag">{{ kp }}</span>
              </div>
            </div>
          </template>

          <!-- 普通练习详情（原有逻辑）-->
          <template v-else>

          <!-- 未选中 -->
          <div v-if="selectedIdx === null" class="inspector-empty">
            <div class="empty-icon-wrap">
              <svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.5" style="opacity:.3">
                <path d="M24 6v12M24 30v12M6 24h12M30 24h12"/>
                <circle cx="24" cy="24" r="4"/>
              </svg>
            </div>
            <p>点击左侧题目查看详情并作答</p>
          </div>

          <!-- 题目详情 -->
          <div v-else-if="selectedExercise" class="inspector-body">
            <div class="inspector-header">
              <span class="inspector-label">第 {{ selectedIdx + 1 }} / {{ filteredExercises.length }} 题</span>
              <span class="ex-type">{{ typeLabel(selectedExercise.type) }}</span>
              <div class="inspector-nav">
                <button type="button" class="nav-btn" :disabled="selectedIdx === 0" @click="selectExercise(filteredExercises[selectedIdx - 1], selectedIdx - 1)">‹</button>
                <button type="button" class="nav-btn" :disabled="selectedIdx >= filteredExercises.length - 1" @click="selectExercise(filteredExercises[selectedIdx + 1], selectedIdx + 1)">›</button>
              </div>
            </div>

            <!-- 题干 -->
            <div class="question-block">
              <p class="question-text">{{ selectedExercise.question }}</p>
              <!-- 知识点标签 -->
              <div v-if="selectedExercise.knowledge_points?.length" class="q-kp-row">
                <span v-for="kp in selectedExercise.knowledge_points" :key="kp" class="q-kp-tag">{{ kp }}</span>
              </div>
            </div>

            <!-- 选择题选项 -->
            <div v-if="selectedExercise.options?.length" class="options-list">
              <button
                v-for="opt in selectedExercise.options" :key="opt"
                type="button"
                class="option-item"
                :class="{
                  'option-item--selected': userAnswer === opt[0] && !showResult,
                  'option-item--correct':  showResult && opt[0] === selectedExercise.answer,
                  'option-item--wrong':    showResult && userAnswer === opt[0] && opt[0] !== selectedExercise.answer,
                  'option-item--dimmed':   showResult && opt[0] !== selectedExercise.answer && userAnswer !== opt[0],
                  'option-item--disabled': showResult
                }"
                :disabled="showResult"
                @click="userAnswer = opt[0]"
              >
                <span class="opt-bubble"
                  :class="{
                    'opt-bubble--selected': userAnswer === opt[0] && !showResult,
                    'opt-bubble--correct':  showResult && opt[0] === selectedExercise.answer,
                    'opt-bubble--wrong':    showResult && userAnswer === opt[0] && opt[0] !== selectedExercise.answer,
                  }"
                >{{ opt[0] }}</span>
                <span class="opt-text">{{ opt.slice(3) }}</span>
                <!-- 对/错图标 -->
                <svg v-if="showResult && opt[0] === selectedExercise.answer"
                  class="opt-icon opt-icon--ok" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
                  <polyline points="20 6 9 17 4 12"/>
                </svg>
                <svg v-else-if="showResult && userAnswer === opt[0] && opt[0] !== selectedExercise.answer"
                  class="opt-icon opt-icon--err" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
                  <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                </svg>
              </button>
              <!-- 键盘提示 -->
              <div v-if="!showResult" class="kbd-hint">按 A / B / C / D 快速选择</div>
            </div>

            <!-- 文字作答（填空/简答/编程）-->
            <div v-else class="text-answer-wrap">
              <textarea
                v-model="userAnswer"
                :placeholder="selectedExercise.type === 'coding' ? '在此输入代码…' : '在此输入答案…'"
                :rows="selectedExercise.type === 'coding' ? 8 : 4"
                :class="{ 'is-code': selectedExercise.type === 'coding' }"
                :disabled="showResult"
              ></textarea>
            </div>

            <!-- 操作区 -->
            <div class="answer-actions">
              <!-- 未提交 -->
              <button
                v-if="!showResult"
                type="button" class="tb-btn tb-btn--primary"
                :disabled="!userAnswer.trim() || isSubmitting"
                @click="submitAnswer"
              >{{ isSubmitting ? '提交中…' : '提交答案' }}</button>

              <!-- 已提交 -->
              <template v-else>
                <div class="result-badge" :class="lastResult?.correct ? 'result-badge--ok' : 'result-badge--err'">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
                    <template v-if="lastResult?.correct">
                      <path d="M22 11.08V12a10 10 0 11-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>
                    </template>
                    <template v-else>
                      <circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/>
                    </template>
                  </svg>
                  <span>{{ lastResult?.correct ? '回答正确！' : `答案是 ${lastResult?.correct_answer}` }}</span>
                  <span v-if="lastResult?.mastery_change" class="mastery-delta-inline"
                    :class="lastResult.mastery_change > 0 ? 'delta-pos' : 'delta-neg'">
                    {{ lastResult.mastery_change > 0 ? '+' : '' }}{{ (lastResult.mastery_change * 100).toFixed(0) }}%
                  </span>
                </div>

                <!-- 解析卡片 -->
                <div v-if="selectedExercise.explanation" class="explanation-card">
                  <div class="explanation-header">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="width:14px;height:14px">
                      <circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>
                    </svg>
                    解题解析
                  </div>
                  <p class="explanation-text">{{ selectedExercise.explanation }}</p>
                </div>

                <div class="action-grid">
                  <button type="button" class="action-btn" @click="nextExercise">下一题 →</button>
                  <button type="button" class="action-btn action-btn-primary" @click="resetAnswer">重新作答</button>
                </div>
              </template>
            </div>

            <!-- 完成报告 -->
            <div v-if="allAnswered && exercises.length > 0" class="report-card">
              <div class="report-header">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
                </svg>
                本轮练习报告
              </div>
              <div class="report-stats">
                <div class="report-stat">
                  <span class="rs-val">{{ exercises.length }}</span>
                  <span class="rs-label">总题数</span>
                </div>
                <div class="report-stat">
                  <span class="rs-val" style="color:#22c55e">{{ correctCount }}</span>
                  <span class="rs-label">答对</span>
                </div>
                <div class="report-stat">
                  <span class="rs-val" style="color:#f56c6c">{{ answeredCount - correctCount }}</span>
                  <span class="rs-label">答错</span>
                </div>
                <div class="report-stat">
                  <span class="rs-val" style="color:#0d9488">
                    {{ answeredCount > 0 ? Math.round(correctCount / answeredCount * 100) : 0 }}%
                  </span>
                  <span class="rs-label">正确率</span>
                </div>
              </div>
              <!-- 评级 -->
              <div class="report-grade"
                :style="{ color: correctCount/exercises.length >= 0.8 ? '#22c55e' : correctCount/exercises.length >= 0.6 ? '#f59e0b' : '#f56c6c' }">
                {{ correctCount/exercises.length >= 0.8 ? '🎉 优秀！知识掌握扎实' :
                   correctCount/exercises.length >= 0.6 ? '📖 良好，继续巩固练习' :
                   '💪 需要加强，建议重新学习薄弱知识点' }}
              </div>
              <button class="report-refresh-btn" @click="handleRefresh">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="width:14px;height:14px">
                  <path d="M23 4v6h-6"/><path d="M20.49 15a9 9 0 11-2.12-9.36L23 10"/>
                </svg>
                生成下一组练习
              </button>
            </div>
          </div>
          </template><!-- end v-else普通练习 -->
        </aside>
      </div>

      <!-- Status Bar -->
      <div class="statusline">
        <span class="status-dot status-dot--ok"></span>
        <span>练习中心</span>
        <span class="statusline-sep">·</span>
        <span>{{ exercises.length }} 题</span>
        <span v-if="answeredCount" class="statusline-sep">·</span>
        <span v-if="answeredCount">已答 {{ answeredCount }}</span>
        <span v-if="correctCount" class="statusline-sep">·</span>
        <span v-if="correctCount" style="color:var(--green)">✓ {{ correctCount }}</span>
        <div class="statusline-right">
          <span>{{ isTeacher ? '教师模式' : '学生模式' }}</span>
        </div>
      </div>
    </div>

    <!-- 隐藏文件输入 -->
    <input ref="docxInput" type="file" accept=".docx" style="display:none" @change="onDocxSelected"/>

    <!-- 快速生成对话框 -->
    <Transition name="modal-fade">
      <div v-if="showQuickGenDialog" class="modal-backdrop" @click.self="showQuickGenDialog = false">
        <div class="eval-modal">
          <div class="eval-modal-header">
            <span>快速生成练习题</span>
            <button type="button" class="close-btn" @click="showQuickGenDialog = false">×</button>
          </div>
          <div class="eval-modal-body">
            <div class="form-row">
              <label>课程</label>
              <select v-model="quickGen.course_name">
                <option v-for="c in supportedCourses" :key="c" :value="c">{{ c }}</option>
              </select>
            </div>
            <div class="form-row">
              <label>知识点（多个用逗号分隔）</label>
              <input v-model="quickGen.knowledge_points_text" placeholder="如：继承, 多态, 异常处理"/>
            </div>
            <div class="form-row">
              <label>难度</label>
              <div class="segmented">
                <button v-for="d in difficulties" :key="d.value" type="button"
                  :aria-pressed="quickGen.difficulty === d.value ? 'true' : 'false'"
                  @click="quickGen.difficulty = d.value">{{ d.label }}</button>
              </div>
            </div>
            <div class="form-row">
              <label>题型</label>
              <div class="segmented">
                <button v-for="t in exerciseTypes" :key="t.value" type="button"
                  :aria-pressed="quickGen.exercise_type === t.value ? 'true' : 'false'"
                  @click="quickGen.exercise_type = t.value">{{ t.label }}</button>
              </div>
            </div>
            <div class="form-row">
              <label>数量（1–10）</label>
              <input v-model.number="quickGen.count" type="number" min="1" max="10"/>
            </div>
          </div>
          <div class="eval-modal-footer">
            <button type="button" class="btn" @click="showQuickGenDialog = false">取消</button>
            <button type="button" class="btn btn-primary" :disabled="isGenerating" @click="runQuickGen">
              {{ isGenerating ? '生成中…' : '开始生成' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- DOCX 配置对话框 -->
    <Transition name="modal-fade">
      <div v-if="showDocxConfig" class="modal-backdrop" @click.self="showDocxConfig = false">
        <div class="eval-modal">
          <div class="eval-modal-header">
            <span>配置批注练习生成</span>
            <button type="button" class="close-btn" @click="showDocxConfig = false">×</button>
          </div>
          <div class="eval-modal-body">
            <div v-if="pendingDocxFile" class="file-info-row">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                <polyline points="14 2 14 8 20 8"/>
              </svg>
              <span>{{ pendingDocxFile.name }}</span>
              <span class="file-size">{{ (pendingDocxFile.size / 1024).toFixed(0) }} KB</span>
            </div>
            <div class="form-row">
              <label>课程</label>
              <select v-model="docxConfig.course_name">
                <option v-for="c in supportedCourses" :key="c" :value="c">{{ c }}</option>
              </select>
            </div>
            <div class="form-row">
              <label>难度</label>
              <div class="segmented">
                <button v-for="d in difficulties" :key="d.value" type="button"
                  :aria-pressed="docxConfig.difficulty === d.value ? 'true' : 'false'"
                  @click="docxConfig.difficulty = d.value">{{ d.label }}</button>
              </div>
            </div>
            <div class="form-row">
              <label>生成数量（1–20）</label>
              <input v-model.number="docxConfig.count" type="number" min="1" max="20"/>
            </div>
          </div>
          <div class="eval-modal-footer">
            <button type="button" class="btn" @click="showDocxConfig = false">取消</button>
            <button type="button" class="btn btn-primary" :disabled="isGenerating" @click="runDocxGenerate">
              {{ isGenerating ? 'AI 分析中…' : '开始生成' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { exerciseApi } from '@/api/index.js'
import { useAuthStore } from '@/stores/auth'
import { useCourseStore } from '@/stores/course'
import {
  buildRecommendationBlueprint,
  normalizeExercisePersonalization,
} from '@/utils/exerciseRecommendationViewModels.js'

const route = useRoute()
const authStore = useAuthStore()
const courseStore = useCourseStore()
const isTeacher = computed(() => ['teacher', 'admin'].includes(authStore.user?.role))
const currentUserId = computed(() => authStore.user?.id || authStore.user?.user_id || '')

// ===== 模式与常量 =====
const modes = [
  { value: 'docx',      label: '批注生成' },
  { value: 'quick',     label: '快速生成' },
  { value: 'recommend', label: '智能推荐' },
  { value: 'course',    label: '按课程' },
  { value: 'bank',      label: '题库练习' },
  { value: 'worksheet', label: '补救练习' },
  { value: 'history',   label: '答题历史' },
]
const difficulties = [
  { value: 'easy',   label: '简单' },
  { value: 'medium', label: '中等' },
  { value: 'hard',   label: '困难' }
]
const exerciseTypes = [
  { value: 'choice',       label: '选择' },
  { value: 'blank',        label: '填空' },
  { value: 'short_answer', label: '简答' },
  { value: 'coding',       label: '编程' }
]
const supportedCourses = computed(() =>
  courseStore.courseList.map(c => c.name)
)

// ===== 状态 =====
const activeMode    = ref('recommend')
const searchQuery   = ref('')
const exercises     = ref([])
const selectedIdx   = ref(null)
const isGenerating  = ref(false)
const generatingText= ref('AI 正在生成…')
const genSummary    = ref(null)
const personalization = ref(null)   // 增量个性化元数据

// ===== 推荐蓝图（轻量预加载，不触发 AI 生成）=====
const recBlueprint  = ref(null)   // { weak_points, recommendations, course_name }
const blueprintLoading = ref(false)

// ===== 按课程增量练习状态 =====
const courseList = computed(() => courseStore.courseList.map(c => c.name))
const selectedCourse  = computed(() => courseStore.courseName)
function selectExerciseCourse(name) {
  const found = courseStore.courseList.find(c => c.name === name)
  if (found) courseStore.selectCourse(found.course_id)
}
const courseProgress  = ref(null)   // { chapters, overall_mastery, … }
const courseLoading   = ref(false)
const activeChapter   = ref(null)   // 当前选中的章节 object

// ===== 答题历史状态 =====
const historyItems     = ref([])
const historyStats     = ref(null)
const historyTotal     = ref(0)
const historyPage      = ref(1)
const historyLoading   = ref(false)
const historyOnlyWrong = ref(false)
const historySelectedItem = ref(null)

// ===== 进度环计算属性 =====
const ringCircum = computed(() => 2 * Math.PI * 32)  // r=32
const ringAnsweredOffset = computed(() => {
  if (!exercises.value.length) return ringCircum.value
  return ringCircum.value * (1 - answeredCount.value / exercises.value.length)
})
const ringCorrectOffset = computed(() => {
  if (!exercises.value.length) return ringCircum.value
  return ringCircum.value * (1 - correctCount.value / exercises.value.length)
})

const userAnswer    = ref('')
const showResult    = ref(false)
const lastResult    = ref(null)
const isSubmitting  = ref(false)

const showQuickGenDialog = ref(false)
const showDocxConfig     = ref(false)
const pendingDocxFile    = ref(null)
const docxInput          = ref(null)

const quickGen = ref({
  course_name: courseStore.courseName,
  knowledge_points_text: '',
  difficulty: 'medium',
  exercise_type: 'choice',
  count: 5
})
const docxConfig = ref({
  course_name: courseStore.courseName,
  difficulty: 'medium',
  count: 6
})

// ===== 计算属性 =====
const selectedExercise = computed(() => {
  if (selectedIdx.value === null) return null
  const ex = filteredExercises.value[selectedIdx.value]
  return ex || null   // guard against out-of-bounds after search filter
})
const filteredExercises = computed(() => {
  if (!searchQuery.value.trim()) return exercises.value
  const q = searchQuery.value.toLowerCase()
  return exercises.value.filter(ex =>
    ex.question?.toLowerCase().includes(q) ||
    (ex.knowledge_point || ex.knowledge_points?.[0] || '').toLowerCase().includes(q)
  )
})
const answeredCount = computed(() => exercises.value.filter(e => e.is_correct !== undefined).length)
const correctCount  = computed(() => exercises.value.filter(e => e.is_correct === 1).length)
const allAnswered   = computed(() => exercises.value.length > 0 && answeredCount.value === exercises.value.length)

// Reset selectedIdx when the search filter changes to avoid out-of-bounds
watch(searchQuery, () => {
  selectedIdx.value = null
  userAnswer.value = ''
  showResult.value = false
  lastResult.value = null
})

// ===== 工具 =====
function typeLabel(type) {
  return { choice: '选择题', blank: '填空题', short_answer: '简答题', coding: '编程题' }[type] || '题目'
}
function diffLabel(d) {
  return { easy: '简单', medium: '中等', hard: '困难' }[d] || d
}

// ===== 文件上传 =====
function triggerDocxUpload() { docxInput.value?.click() }
function onDocxSelected(e) {
  const file = e.target.files?.[0]
  if (!file) return
  pendingDocxFile.value = file
  showDocxConfig.value  = true
  e.target.value = ''
}

// ===== DOCX 生成 =====
async function runDocxGenerate() {
  if (!pendingDocxFile.value || !currentUserId.value) {
    if (!currentUserId.value) {
      console.warn('当前未获取到登录用户，已跳过练习生成。')
    }
    return
  }
  showDocxConfig.value = false
  isGenerating.value   = true
  generatingText.value = 'AI 正在解析批注，生成靶向练习…'
  genSummary.value     = null
  exercises.value      = []
  selectedIdx.value    = null

  try {
    const fd = new FormData()
    fd.append('file',        pendingDocxFile.value)
    fd.append('student_id',  currentUserId.value)
    fd.append('course_name', docxConfig.value.course_name)
    fd.append('difficulty',  docxConfig.value.difficulty)
    fd.append('count',       String(docxConfig.value.count))
    fd.append('exercise_type', 'choice')

    const res  = await exerciseApi.generateFromDocx(fd)
    const data = res?.data || res
    if (data) {
      const qs = data.questions || data.exercises || []
      exercises.value = qs.map((q, i) => ({ ...q, exercise_id: q.exercise_id || `docx_${Date.now()}_${i}` }))
      genSummary.value  = data
      activeMode.value  = 'docx'
      if (exercises.value.length) selectedIdx.value = 0
    }
  } catch (err) {
    console.error('DOCX 练习生成失败', err)
  } finally {
    isGenerating.value = false
  }
}

// ===== 快速生成 =====
async function runQuickGen() {
  if (!currentUserId.value) {
    console.warn('当前未获取到登录用户，已跳过快速生成。')
    return
  }
  showQuickGenDialog.value = false
  isGenerating.value       = true
  generatingText.value     = 'AI 正在生成练习题…'
  genSummary.value         = null
  exercises.value          = []
  selectedIdx.value        = null

  try {
    const kps = quickGen.value.knowledge_points_text
      .split(/[,，\s]+/).map(s => s.trim()).filter(Boolean)
    const weakPoints = kps.length ? kps : ['综合知识点']

    // 后端 /generate 接口需要 weak_points 字段（不是 knowledge_points）
    const res = await exerciseApi.generate({
      student_id:    currentUserId.value,
      course_name:   quickGen.value.course_name,
      weak_points:   weakPoints,
      difficulty:    quickGen.value.difficulty,
      exercise_type: quickGen.value.exercise_type,
      count:         quickGen.value.count
    })
    const data = res?.data || res
    if (data) {
      const qs = Array.isArray(data) ? data : (data.exercises || data.questions || [data])
      exercises.value  = qs.map((q, i) => ({ ...q, exercise_id: q.exercise_id || `quick_${Date.now()}_${i}` }))
      genSummary.value = { homework_title: '快速练习', total: qs.length }
      activeMode.value = 'quick'
    }
  } catch (err) {
    console.error('快速生成失败', err)
  } finally {
    isGenerating.value = false
  }
}

// ===== 推荐加载 =====
// 流程：先拉推荐蓝图（拿到 weak_points）→ 再调 /generate 生成真实题目
// ── Step 1: 轻量加载蓝图（仅调用 /recommendations，不触发 AI 生成）──────────
async function loadRecommendations() {
  if (!currentUserId.value) {
    recBlueprint.value = null
    exercises.value    = []
    return
  }
  blueprintLoading.value = true
  exercises.value        = []
  selectedIdx.value      = null
  genSummary.value       = null

  try {
    const recRes  = await exerciseApi.recommendations(currentUserId.value)
    const recData = recRes?.data || recRes
    const blueprint = buildRecommendationBlueprint(recData)

    recBlueprint.value = blueprint.weakPoints.length
      ? blueprint
      : {
          ...blueprint,
          weakPoints: ['综合知识点'],
        }

    /* legacy fallback removed
      weak_points:  weakPoints.length ? weakPoints : ['综合知识点'],
      course_name:  recData?.course_name || '面向对象程序设计（Java）',
      recommendations: recData?.recommendations || [],
    */
  } catch (err) {
    console.info('加载推荐蓝图失败，使用默认值', err)
    recBlueprint.value = {
      courseName: courseStore.courseName,
      weakPoints: ['类与对象', '继承', '多态'],
      weakPointDetails: [],
      recommendations: [],
      personalization: normalizeExercisePersonalization(),
    }
    /*
    recBlueprint.value = { courseName: '面向对象程序设计（Java）', weakPoints: ['类与对象', '继承', '多态'], weakPointDetails: [], recommendations: [], personalization: normalizeExercisePersonalization() }
    legacy catch fallback removed
      course_name:  '面向对象程序设计（Java）',
      recommendations: [],
    
    */
  } finally {
    blueprintLoading.value = false
  }
}

// ── Step 2: 用户主动点击「开始生成」后调用，才真正请求 AI 生成题目 ──────────
async function generateFromBlueprint() {
  if (!currentUserId.value || !recBlueprint.value) return
  const bp = recBlueprint.value
  isGenerating.value   = true
  generatingText.value = `AI 正在为「${bp.weakPoints.slice(0, 2).join('、')}」等知识点生成练习题…`
  exercises.value      = []

  try {
    const genRes  = await exerciseApi.generate({
      student_id:    currentUserId.value,
      course_name:   bp.courseName,
      weak_points:   bp.weakPoints,
      difficulty:    'medium',
      exercise_type: 'choice',
      count:         Math.max(5, Math.min(bp.weakPoints.length * 2, 10))
    })
    const genData = genRes?.data || genRes
    if (genData) {
      const qs = Array.isArray(genData) ? genData : (genData.exercises || genData.questions || [])
      exercises.value       = qs.map((q, i) => ({ ...q, exercise_id: q.exercise_id || `rec_${Date.now()}_${i}` }))
      const persona   = normalizeExercisePersonalization(genData.personalization || bp.personalization)
      personalization.value = persona
      const diffMap   = { easy: '基础', medium: '中等', hard: '进阶' }
      genSummary.value = qs.length ? {
        homework_title:      '智能推荐练习',
        total:               qs.length,
        weak_points:         bp.weakPoints,
        adaptive_difficulty: persona.adaptiveDifficulty,
        difficulty_label:    diffMap[persona.adaptiveDifficulty || 'medium'] || '中等',
        mastered_count:      (persona.masteredKps || []).length,
        history_total:       persona.historyTotal || 0,
        accuracy_rate:       persona.accuracyRate,
      } : null
    }
  } catch (err) {
    console.error('AI 生成题目失败', err)
    // 兜底：生成默认题目
    try {
      const fallRes  = await exerciseApi.generate({
        student_id:    currentUserId.value,
        course_name:   bp.courseName,
        weak_points:   bp.weakPoints.slice(0, 3),
        difficulty:    'medium',
        exercise_type: 'choice',
        count:         5
      })
      const fallData = fallRes?.data || fallRes
      if (fallData) {
        const qs = Array.isArray(fallData) ? fallData : (fallData.exercises || fallData.questions || [])
        exercises.value  = qs.map((q, i) => ({ ...q, exercise_id: q.exercise_id || `rec_${Date.now()}_${i}` }))
        genSummary.value = { homework_title: '推荐练习', total: qs.length }
      }
    } catch (e2) {
      console.error('兜底生成也失败', e2)
    }
  } finally {
    isGenerating.value = false
  }
}

// ===== 按课程增量练习 =====
async function loadCourseProgress(courseName) {
  if (!currentUserId.value) return
  courseLoading.value = true
  courseProgress.value = null
  activeChapter.value = null
  exercises.value = []
  selectedIdx.value = null
  genSummary.value = null
  try {
    const res = await exerciseApi.courseProgress(currentUserId.value, courseName || selectedCourse.value)
    courseProgress.value = res?.data || res
  } catch (e) {
    console.warn('加载课程进度失败', e)
    courseProgress.value = null
  } finally {
    courseLoading.value = false
  }
}

async function generateChapterExercises(chapter) {
  if (!currentUserId.value || !chapter) return
  activeChapter.value = chapter
  isGenerating.value = true
  generatingText.value = `正在为「${chapter.title}」生成练习题…`
  exercises.value = []
  selectedIdx.value = null

  // Prefer unmastered KPs for incremental learning
  const unmasteredKps = chapter.kp_details
    ? chapter.kp_details.filter(kp => !kp.mastered).map(kp => kp.name)
    : chapter.kps || []
  const targetKps = unmasteredKps.length ? unmasteredKps : (chapter.kps || [])

  try {
    const res = await exerciseApi.generate({
      student_id:    currentUserId.value,
      course_name:   selectedCourse.value,
      weak_points:   targetKps.slice(0, 5),
      difficulty:    chapter.mastery_rate > 0.6 ? 'hard' : chapter.mastery_rate > 0.3 ? 'medium' : 'easy',
      exercise_type: 'choice',
      count:         Math.min(targetKps.length * 2, 8),
    })
    const data = res?.data || res
    if (data) {
      const qs = Array.isArray(data) ? data : (data.exercises || data.questions || [])
      exercises.value = qs.map((q, i) => ({ ...q, exercise_id: q.exercise_id || `ch_${Date.now()}_${i}` }))
      genSummary.value = {
        homework_title: `第${chapter.chapter}章 · ${chapter.title}`,
        total: qs.length,
        weak_points: targetKps,
        adaptive_difficulty: chapter.mastery_rate > 0.6 ? 'hard' : chapter.mastery_rate > 0.3 ? 'medium' : 'easy',
        difficulty_label: chapter.mastery_rate > 0.6 ? '进阶' : chapter.mastery_rate > 0.3 ? '中等' : '基础',
        mastered_count: unmasteredKps.length === 0 ? chapter.kps?.length || 0 : chapter.kp_details?.filter(k => k.mastered).length || 0,
        history_total: chapter.total_attempts || 0,
      }
      if (qs.length) selectedIdx.value = 0
    }
  } catch (err) {
    console.error('章节练习生成失败', err)
  } finally {
    isGenerating.value = false
  }
}

function handleRefresh() {
  if (activeMode.value === 'recommend') loadRecommendations()  // 重新加载蓝图，不自动生成
  else if (activeMode.value === 'history') loadHistory(1)
  else if (activeMode.value === 'bank') loadBankExercises()
  else if (activeMode.value === 'worksheet') loadWorksheet()
  else if (activeMode.value === 'course') loadCourseProgress(selectedCourse.value)
  // 其他模式刷新仅清空
}

// ===== 答题历史 =====
async function loadHistory(page = 1) {
  if (!currentUserId.value) return
  historyLoading.value = true
  historyPage.value = page
  try {
    const res = await exerciseApi.history(currentUserId.value, {
      page,
      page_size: 20,
      only_wrong: historyOnlyWrong.value,
    })
    const data = res?.data || res
    historyItems.value = data.items || []
    historyTotal.value = data.total || 0
  } catch (e) {
    console.warn('加载答题历史失败', e)
    historyItems.value = []
  } finally {
    historyLoading.value = false
  }
}

async function loadHistoryStats() {
  if (!currentUserId.value) return
  try {
    const res = await exerciseApi.historyStats(currentUserId.value)
    historyStats.value = res?.data || res
  } catch (e) {
    console.warn('加载历史统计失败', e)
  }
}

// ===== 题库练习（分层题库快速抽题，失败时 fallback 到普通生成）=====
async function loadBankExercises() {
  if (!currentUserId.value) return
  isGenerating.value = true
  generatingText.value = 'AI 正在从题库匹配练习题…'
  exercises.value = []
  selectedIdx.value = null
  try {
    const weakPoints = historyStats.value?.weak_knowledge_points?.slice(0, 3)?.filter(Boolean)
      || ['类与对象', '继承', '多态']
    let data = null
    try {
      const res = await exerciseApi.generateTiered({
        student_id: currentUserId.value,
        weak_points: weakPoints,
        difficulty: 'medium',
        count: 5,
        course_name: quickGen.value.course_name,
      })
      data = res?.data || res
    } catch (tieredErr) {
      console.warn('分层题库接口失败，回退到普通生成', tieredErr)
      // Fallback: use the standard generate endpoint
      const fallRes = await exerciseApi.generate({
        student_id: currentUserId.value,
        course_name: quickGen.value.course_name,
        weak_points: weakPoints,
        difficulty: 'medium',
        exercise_type: 'choice',
        count: 5,
      })
      const fallData = fallRes?.data || fallRes
      if (fallData) {
        const qs = Array.isArray(fallData) ? fallData : (fallData.exercises || fallData.questions || [])
        data = { exercises: qs, generated_by: 'llm_fallback' }
      }
    }
    if (data) {
      exercises.value = (data.exercises || []).map(e => ({
        ...e,
        question: e.question || e.question_text,
        type: e.type || e.exercise_type,
      }))
      genSummary.value = { source: data.source, generated_by: data.generated_by }
      if (exercises.value.length) selectedIdx.value = 0
    }
  } catch (e) {
    console.warn('题库练习加载失败', e)
    exercises.value = []
  } finally {
    isGenerating.value = false
  }
}

// ===== 补救练习（Worksheet）=====
async function loadWorksheet() {
  if (!currentUserId.value) return
  isGenerating.value = true
  generatingText.value = 'AI 正在生成补救练习包…'
  exercises.value = []
  selectedIdx.value = null
  try {
    const res = await exerciseApi.worksheet({
      student_id: currentUserId.value,
      count: 6,
      course_name: quickGen.value.course_name,
    })
    const data = res?.data || res
    let qs = (data.exercises || data.items || []).map(e => ({
      ...e,
      question: e.question || e.question_text,
      type: e.type || e.exercise_type,
    }))

    // Worksheet returns empty when no weak points detected — fallback to recommend mode generate
    if (!qs.length) {
      console.info('补救练习包为空（暂无薄弱点），回退到推荐生成')
      const weakPoints = historyStats.value?.weak_knowledge_points?.slice(0, 3)?.filter(Boolean)
        || ['类与对象', '继承', '多态']
      const fallRes = await exerciseApi.generate({
        student_id: currentUserId.value,
        course_name: quickGen.value.course_name,
        weak_points: weakPoints,
        difficulty: 'medium',
        exercise_type: 'choice',
        count: 6,
      })
      const fallData = fallRes?.data || fallRes
      if (fallData) {
        qs = (Array.isArray(fallData) ? fallData : (fallData.exercises || fallData.questions || []))
          .map(e => ({ ...e, question: e.question || e.question_text, type: e.type || e.exercise_type }))
      }
    }

    exercises.value = qs
    if (exercises.value.length) selectedIdx.value = 0
  } catch (e) {
    console.warn('补救练习加载失败', e)
    exercises.value = []
  } finally {
    isGenerating.value = false
  }
}

// ===== 题目选择 =====
function selectExercise(_, idx) {
  selectedIdx.value = idx
  userAnswer.value  = ''
  showResult.value  = false
  lastResult.value  = null
}

// ===== 提交答案 =====
async function submitAnswer() {
  if (!userAnswer.value.trim() || isSubmitting.value || !currentUserId.value) return
  isSubmitting.value = true
  try {
    const exId = selectedExercise.value?.exercise_id
    // 有真实后端 ID（ex_ 开头）就提交到后端，本地临时 ID 则本地判答
    if (exId && exId.startsWith('ex_')) {
      // 有后端 id，调接口
      const res  = await exerciseApi.submit(exId, { student_id: currentUserId.value, answer: userAnswer.value })
      lastResult.value = res?.data || res
    } else {
      // 本地判答
      const ans = selectedExercise.value?.answer || ''
      const correct = userAnswer.value.trim().toUpperCase() === ans.trim().toUpperCase()
      lastResult.value = { correct, correct_answer: ans, mastery_change: correct ? 0.05 : -0.02 }
    }
    showResult.value = true
    // 更新本地状态
    const globalIdx = exercises.value.findIndex(e =>
      e.exercise_id === selectedExercise.value?.exercise_id
    )
    if (globalIdx !== -1) {
      exercises.value[globalIdx] = { ...exercises.value[globalIdx], is_correct: lastResult.value.correct ? 1 : 0 }
    }
  } catch (err) {
    console.error('提交失败', err)
    // 本地判答兜底
    const ans = selectedExercise.value?.answer || ''
    const correct = userAnswer.value.trim().toUpperCase() === ans.trim().toUpperCase()
    lastResult.value = { correct, correct_answer: ans, mastery_change: correct ? 0.05 : -0.02 }
    showResult.value = true
  } finally {
    isSubmitting.value = false
  }
}

function nextExercise() {
  if (selectedIdx.value < filteredExercises.value.length - 1) {
    selectExercise(filteredExercises.value[selectedIdx.value + 1], selectedIdx.value + 1)
  }
}
function resetAnswer() {
  userAnswer.value = ''
  showResult.value = false
  lastResult.value = null
}

// ===== 键盘快捷键 A/B/C/D 选择选项，Enter 提交 =====
function handleKeydown(e) {
  if (selectedIdx.value === null) return
  const ex = selectedExercise.value
  if (!ex?.options?.length) return
  const key = e.key.toUpperCase()
  if (['A','B','C','D'].includes(key) && !showResult.value) {
    const matched = ex.options.find(o => o[0] === key)
    if (matched) userAnswer.value = key
    e.preventDefault()
  }
  if (e.key === 'Enter' && !showResult.value && userAnswer.value) {
    submitAnswer()
    e.preventDefault()
  }
  if (e.key === 'ArrowRight' && showResult.value) {
    nextExercise()
    e.preventDefault()
  }
}

onMounted(async () => {
  if (!authStore.user) {
    try {
      await authStore.fetchUserInfo()
    } catch {
      // keep silent; page will just stay empty without a real user context
    }
  }
  // 只预加载轻量蓝图和历史统计，不自动触发 AI 生成
  loadHistoryStats()
  loadRecommendations()   // ← 仅拿 /recommendations 蓝图，不生成题目
  window.addEventListener('keydown', handleKeydown)

  // 从知识图谱跳转过来时，自动填充知识点并弹出生成对话框
  const qkp = route.query.knowledge_point
  if (qkp) {
    quickGen.value.knowledge_points_text = String(qkp)
    if (route.query.mode === 'incremental') {
      quickGen.value.difficulty = 'medium'
      showQuickGenDialog.value = true
    }
  }
})

// 切换模式时自动加载对应内容
watch(activeMode, (newMode) => {
  exercises.value = []
  selectedIdx.value = null
  historySelectedItem.value = null
  genSummary.value = null
  if (newMode === 'recommend') loadRecommendations()   // 只加载蓝图，不生成
  else if (newMode === 'history') { loadHistory(1); loadHistoryStats() }
  else if (newMode === 'bank') loadBankExercises()
  else if (newMode === 'worksheet') loadWorksheet()
  else if (newMode === 'course') loadCourseProgress(selectedCourse.value)
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown)
})
</script>

<style scoped>
/* ===== 页面容器 ===== */
.exercise-page {
  display: flex;
  flex-direction: column;
  height: 100%;
}

/* ===== Workspace — 与 Evaluation.vue 完全一致的 Design Token ===== */
.app-workspace {
  --bg-window:      #f5f5f5;
  --bg-content:     #ffffff;
  --bg-panel:       rgba(255,255,255,0.75);
  --bg-panel-solid: #ffffff;
  --bg-sidebar:     rgba(248,249,250,0.92);
  --border:         rgba(0,0,0,0.06);
  --border-strong:  rgba(0,0,0,0.12);
  --text:           #333333;
  --text-secondary: #666666;
  --text-tertiary:  #999999;
  /* 品牌主色：teal 青绿（与全局 --brown-500 一致）*/
  --accent:         #0d9488;
  --accent-soft:    rgba(13,148,136,0.10);
  --accent-mid:     rgba(13,148,136,0.18);
  --green:          #67c23a;
  --orange:         #e6a23c;
  --red:            #f56c6c;
  --shadow-card:    0 2px 12px 0 rgba(0,0,0,0.05);
  --radius:         8px;
  --radius-sm:      4px;

  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 100%;
  min-width: 0;
  background: var(--bg-window);
  overflow: hidden;
}

/* ===== Toolbar ===== */
.toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  background: var(--bg-panel-solid);
  border-bottom: 1px solid var(--border);
  flex-shrink: 0;
  flex-wrap: wrap;
}
.toolbar-spacer { flex: 1; }

.segmented {
  display: flex;
  border: 1px solid var(--border-strong);
  border-radius: 7px;
  overflow: hidden;
  background: var(--bg-content);
}
.segmented button {
  padding: 5px 12px;
  font-size: 12px;
  font-weight: 500;
  background: transparent;
  border: none;
  border-right: 1px solid var(--border-strong);
  cursor: pointer;
  color: var(--text);
  transition: background .15s, color .15s;
  font-family: var(--font-ui, inherit);
}
.segmented button:last-child { border-right: none; }
.segmented button[aria-pressed="true"] {
  background: var(--accent-mid);
  color: var(--accent);
  font-weight: 600;
}

.search-field {
  display: flex;
  align-items: center;
  gap: 6px;
  background: var(--bg-content);
  border: 1px solid var(--border-strong);
  border-radius: 7px;
  padding: 5px 10px;
  max-width: 200px;
}
.search-field svg { width: 14px; height: 14px; opacity: .4; flex-shrink: 0; }
.search-field input {
  border: none; outline: none; background: transparent;
  font-size: 13px; width: 140px; color: var(--text);
  font-family: var(--font-ui, inherit);
}

.tb-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  font-size: 12px;
  font-weight: 500;
  border: 1px solid var(--border-strong);
  border-radius: 7px;
  background: var(--bg-content);
  color: var(--text);
  cursor: pointer;
  transition: all .15s;
  white-space: nowrap;
  font-family: var(--font-ui, inherit);
}
.tb-btn:hover { background: rgba(0,0,0,0.04); }
.tb-btn:disabled { opacity: .5; cursor: not-allowed; }
.tb-btn svg { width: 13px; height: 13px; flex-shrink: 0; }

.tb-btn--primary {
  background: var(--accent);
  color: #fff;
  border-color: var(--accent);
}
.tb-btn--primary:hover { background: #0f766e; border-color: #0f766e; }
.tb-btn--primary:disabled { background: var(--accent); opacity: .5; }

.tb-btn--upload {
  background: var(--bg-content);
  color: var(--accent);
  border-color: var(--accent);
}
.tb-btn--upload:hover { background: var(--accent-soft); }

/* ===== 三栏布局 ===== */
.split-root {
  display: flex;
  flex: 1;
  overflow: hidden;
  min-width: 0;
}

/* ===== LEFT: Sidebar ===== */
.sidebar {
  flex: 0 0 220px;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: var(--bg-sidebar);
  border-right: 1px solid var(--border);
  overflow-y: auto;
  padding: 0 0 16px;
}
.sidebar-header {
  padding: 12px 16px 8px;
  border-bottom: 1px solid var(--border);
  background: var(--bg-panel-solid);
  position: sticky; top: 0; z-index: 1;
}
.sidebar-title {
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: .06em;
  color: var(--text-tertiary);
}

/* 模式卡片 */
.mode-card {
  margin: 12px 12px 0;
  padding: 12px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--bg-content);
  display: flex;
  gap: 10px;
  align-items: flex-start;
}
.mode-card--docx  { border-color: rgba(13,148,136,0.25); background: rgba(13,148,136,0.04); }
.mode-card--quick { border-color: rgba(245,158,11,0.25); background: rgba(245,158,11,0.04); }
.mode-card--recommend { border-color: rgba(59,130,246,0.25); background: rgba(59,130,246,0.04); }

.mode-card-icon {
  flex-shrink: 0;
  width: 28px; height: 28px;
  border-radius: 7px;
  background: var(--accent-soft);
  display: flex; align-items: center; justify-content: center;
}
.mode-card--quick .mode-card-icon  { background: rgba(245,158,11,0.12); }
.mode-card--recommend .mode-card-icon { background: rgba(59,130,246,0.12); }
.mode-card-icon svg { width: 15px; height: 15px; stroke: var(--accent); }
.mode-card--quick .mode-card-icon svg  { stroke: #d97706; }
.mode-card--recommend .mode-card-icon svg { stroke: #2563eb; }

.mode-card-body {}
.mode-card-title { font-size: 12px; font-weight: 600; color: var(--text); margin-bottom: 3px; }
.mode-card-desc  { font-size: 11px; color: var(--text-secondary); line-height: 1.45; }

/* 统计 */
.sidebar-stats {
  display: flex;
  gap: 0;
  margin: 12px 12px 0;
  background: var(--bg-content);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
}
.stat-item {
  flex: 1;
  display: flex; flex-direction: column; align-items: center;
  padding: 10px 4px;
  border-right: 1px solid var(--border);
  gap: 2px;
}
.stat-item:last-child { border-right: none; }
.stat-val   { font-size: 18px; font-weight: 700; color: var(--accent); line-height: 1; }
.stat-label { font-size: 10px; color: var(--text-tertiary); }

/* 侧边栏分区 */
.sidebar-section {
  margin: 12px 12px 0;
}
.sidebar-section-label {
  font-size: 10px; font-weight: 700; text-transform: uppercase;
  letter-spacing: .06em; color: var(--text-tertiary); margin-bottom: 6px;
}
.tag-cloud { display: flex; flex-wrap: wrap; gap: 4px; }
.tag {
  display: inline-block;
  padding: 2px 8px;
  background: var(--accent-soft);
  color: var(--accent);
  border-radius: var(--r-full, 9999px);
  font-size: 11px; font-weight: 500;
}

.config-pills { display: flex; flex-wrap: wrap; gap: 4px; }
.config-pill {
  padding: 2px 8px;
  background: rgba(0,0,0,0.05);
  color: var(--text-secondary);
  border-radius: 4px;
  font-size: 11px;
}

/* ===== CENTER: Canvas ===== */
.canvas-pane {
  flex: 1 1 auto;
  min-width: 0;
  display: flex; flex-direction: column;
  border-right: 1px solid var(--border);
  overflow: hidden;
  background: var(--bg-window);
}
.canvas-toolbar {
  display: flex; align-items: center; justify-content: space-between;
  padding: 10px 16px;
  background: var(--bg-panel-solid);
  border-bottom: 1px solid var(--border);
  flex-shrink: 0;
}
.canvas-title { font-size: 13px; font-weight: 600; color: var(--text); }
.canvas-count {
  font-size: 11px; color: var(--text-secondary);
  background: rgba(0,0,0,0.05);
  padding: 2px 8px; border-radius: 10px;
}
.canvas-body {
  flex: 1; overflow-y: auto;
  padding: 12px;
  display: flex; flex-direction: column; gap: 8px;
  /* 点阵背景与 Evaluation 一致 */
  background-image: radial-gradient(rgba(0,0,0,0.06) 1px, transparent 1px);
  background-size: 20px 20px;
}

/* 空态 */
/* ── 推荐蓝图卡片 ─────────────────────────────────── */
.blueprint-card {
  flex: 1; display: flex; flex-direction: column;
  align-items: center; justify-content: center;
  gap: 20px; padding: 48px 32px; text-align: center;
  background: var(--bg-panel); border-radius: var(--radius);
  width: min(100%, 880px);
  min-height: clamp(320px, 56vh, 760px);
  margin: 0 auto;
}
.bp-loading {
  display: flex; align-items: center; gap: 10px;
  color: var(--text-muted); font-size: 14px;
}
.bp-loading .spin-svg { width: 20px; height: 20px; animation: spin 1s linear infinite; }
.bp-header {
  display: flex; align-items: center; gap: 14px; text-align: left;
}
.bp-header svg { width: 36px; height: 36px; color: var(--color-primary); flex-shrink: 0; }
.bp-title   { font-size: 16px; font-weight: 600; color: var(--text-primary); }
.bp-subtitle { font-size: 12px; color: var(--text-muted); margin-top: 2px; }
.bp-section-label {
  font-size: 12px; font-weight: 600; color: var(--text-muted);
  text-transform: uppercase; letter-spacing: .06em;
}
.bp-chips { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; max-width: 400px; }
.bp-chip {
  padding: 4px 12px; border-radius: 99px; font-size: 13px;
  background: color-mix(in srgb, var(--color-primary) 12%, transparent);
  color: var(--color-primary); border: 1px solid color-mix(in srgb, var(--color-primary) 25%, transparent);
}
.bp-detail-list {
  width: min(100%, 520px);
  display: grid;
  gap: 10px;
}
.bp-detail-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 14px;
  background: color-mix(in srgb, var(--color-primary) 6%, white);
  border: 1px solid color-mix(in srgb, var(--color-primary) 14%, transparent);
}
.bp-detail-main {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
}
.bp-detail-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}
.bp-detail-source {
  font-size: 12px;
  color: var(--text-muted);
}
.bp-detail-meta {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
  font-size: 12px;
  color: var(--text-secondary);
}
.bp-hint { font-size: 13px; color: var(--text-muted); }
.bp-persona {
  font-size: 13px;
  color: var(--text-secondary);
  max-width: 520px;
  line-height: 1.6;
}
.bp-start-btn {
  display: inline-flex; align-items: center; gap: 8px;
  padding: 12px 28px; border-radius: 10px; border: none; cursor: pointer;
  background: var(--color-primary); color: #fff;
  font-size: 15px; font-weight: 600;
  box-shadow: 0 4px 14px color-mix(in srgb, var(--color-primary) 35%, transparent);
  transition: opacity .15s, transform .15s;
}
.bp-start-btn:hover:not(:disabled) { opacity: .9; transform: translateY(-1px); }
.bp-start-btn:disabled { opacity: .55; cursor: not-allowed; }
.bp-start-btn svg { width: 18px; height: 18px; }

.empty-state {
  flex: 1; display: flex; flex-direction: column;
  align-items: center; justify-content: center;
  gap: 12px; padding: 48px 24px; text-align: center;
  background: var(--bg-panel);
  border-radius: var(--radius);
  border: 1px solid var(--border);
  margin: auto;
  max-width: min(100%, 720px);
  width: min(100%, 720px);
  min-height: clamp(280px, 52vh, 680px);
}
.empty-icon-wrap { opacity: .4; }
.empty-icon-wrap svg { width: 56px; height: 56px; }
.empty-title { font-size: 15px; font-weight: 600; color: var(--text); margin: 0; }
.empty-desc  { font-size: 13px; color: var(--text-secondary); line-height: 1.5; margin: 0; }

/* 生成中 */
.generating-state {
  display: flex; flex-direction: column;
  align-items: center; justify-content: center;
  gap: 14px; padding: 48px;
  background: var(--bg-panel);
  border-radius: var(--radius);
  border: 1px solid var(--border);
  margin: auto;
  width: min(100%, 720px);
  min-height: clamp(280px, 46vh, 520px);
}
.spin-wrap { width: 36px; height: 36px; }
.spin-svg  { width: 36px; height: 36px; stroke: var(--accent); animation: spin 1.1s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.gen-text { font-size: 13px; color: var(--text-secondary); }
.gen-progress-bar {
  width: 180px; height: 3px;
  background: rgba(0,0,0,0.08); border-radius: 2px; overflow: hidden;
}
.gen-progress-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--accent), #14b8a6);
  border-radius: 2px;
  animation: progress-fill 2s ease-in-out infinite;
}
@keyframes progress-fill {
  0%   { width:0%;   margin-left:0%;   }
  50%  { width:55%;  margin-left:22%;  }
  100% { width:0%;   margin-left:100%; }
}

/* 摘要 Banner */
.summary-banner {
  display: flex; align-items: center; flex-wrap: wrap; gap: 8px;
  padding: 10px 14px;
  background: rgba(13,148,136,0.06);
  border: 1px solid rgba(13,148,136,0.18);
  border-radius: var(--radius);
  font-size: 13px;
}
.summary-banner svg { width: 16px; height: 16px; stroke: var(--accent); flex-shrink: 0; }
.summary-title { font-weight: 600; color: var(--text); }
.gen-badge {
  padding: 2px 8px; border-radius: 4px;
  background: var(--accent-soft); color: var(--accent);
  font-size: 11px; font-weight: 600;
}
.summary-desc { font-size: 12px; color: var(--text-secondary); flex-basis: 100%; }

/* 题目列表 */
.exercise-list { display: flex; flex-direction: column; gap: 8px; }
.exercise-card {
  background: var(--bg-content);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 12px 14px;
  cursor: pointer;
  transition: border-color .15s, box-shadow .15s, transform .1s;
  display: flex; flex-direction: column; gap: 6px;
}
.exercise-card:hover {
  border-color: var(--accent);
  box-shadow: 0 2px 8px rgba(13,148,136,0.10);
  transform: translateY(-1px);
}
.exercise-card--active {
  border-color: var(--accent);
  background: rgba(13,148,136,0.04);
  box-shadow: 0 2px 12px rgba(13,148,136,0.12);
}
.exercise-card--correct { border-left: 3px solid var(--green); }
.exercise-card--wrong   { border-left: 3px solid var(--red); }

.ex-meta {
  display: flex; align-items: center; gap: 6px; flex-wrap: wrap;
}
.ex-num {
  font-size: 12px; font-weight: 700; color: var(--accent);
}
.ex-type {
  font-size: 11px; padding: 2px 7px;
  background: var(--accent-soft); color: var(--accent);
  border-radius: var(--radius-sm);
}
.ex-kp {
  font-size: 11px; color: var(--text-secondary);
  max-width: 140px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.status-dot {
  width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0;
  margin-left: auto;
}
.status-dot--ok  { background: var(--green); }
.status-dot--err { background: var(--red); }

.ex-q {
  font-size: 13px; color: var(--text); line-height: 1.5;
  display: -webkit-box; -webkit-line-clamp: 2;
  -webkit-box-orient: vertical; overflow: hidden;
}
.ex-diff { display: flex; align-items: center; gap: 6px; font-size: 11px; }
.diff-label { color: var(--text-tertiary); }
.diff-track { flex: 1; max-width: 60px; height: 3px; background: rgba(0,0,0,0.08); border-radius: 2px; overflow: hidden; }
.diff-fill  { height: 100%; background: var(--accent); border-radius: 2px; }
.diff-score { color: var(--text-tertiary); }

/* ===== RIGHT: Inspector ===== */
.inspector {
  flex: 0 0 300px;
  min-width: 280px;
  display: flex; flex-direction: column;
  background: var(--bg-sidebar);
  overflow-y: auto;
}
.inspector-empty {
  flex: 1; display: flex; flex-direction: column;
  align-items: center; justify-content: center;
  gap: 10px; color: var(--text-secondary); font-size: 13px;
  padding: 40px;
}
.inspector-body {
  flex: 1; display: flex; flex-direction: column;
  overflow-y: auto; padding: 16px; gap: 14px;
}

.inspector-header {
  display: flex; align-items: center; gap: 8px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border);
}
.inspector-label { font-size: 13px; font-weight: 700; color: var(--text); flex: 1; }
.inspector-nav { display: flex; gap: 4px; }
.nav-btn {
  width: 26px; height: 26px;
  background: var(--bg-content); border: 1px solid var(--border);
  border-radius: var(--radius-sm); cursor: pointer;
  font-size: 14px; color: var(--text-secondary);
  display: flex; align-items: center; justify-content: center;
  transition: all .15s;
}
.nav-btn:hover:not(:disabled) { background: var(--accent-soft); color: var(--accent); border-color: var(--accent); }
.nav-btn:disabled { opacity: .35; cursor: not-allowed; }

/* 题干 */
.question-block {
  background: var(--bg-content);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 14px;
}
.question-text { font-size: 14px; color: var(--text); line-height: 1.65; margin: 0; }

/* 选项 (base styles — detail overrides below in new section) */
.options-list { display: flex; flex-direction: column; gap: 7px; }

/* 文字作答 */
.text-answer-wrap textarea {
  width: 100%; box-sizing: border-box;
  background: var(--bg-content);
  border: 1.5px solid var(--border);
  border-radius: var(--radius);
  padding: 12px;
  font-size: 13px; line-height: 1.6;
  color: var(--text); resize: vertical; outline: none;
  font-family: var(--font-ui, inherit);
  transition: border-color .15s;
}
.text-answer-wrap textarea:focus { border-color: var(--accent); }
.text-answer-wrap textarea.is-code { font-family: var(--font-mono, monospace); font-size: 12px; }
.text-answer-wrap textarea:disabled { opacity: .6; cursor: not-allowed; }

/* 答题操作区 */
.answer-actions { display: flex; flex-direction: column; gap: 10px; }

.result-badge {
  display: flex; align-items: center; gap: 8px;
  padding: 10px 14px; border-radius: var(--radius);
  font-size: 13px; font-weight: 600;
}
.result-badge svg { width: 16px; height: 16px; flex-shrink: 0; }
.result-badge--ok  {
  background: rgba(103,194,58,0.10);
  color: #529b2e;
  border: 1px solid rgba(103,194,58,0.25);
}
.result-badge--err {
  background: rgba(245,108,108,0.10);
  color: #c45656;
  border: 1px solid rgba(245,108,108,0.25);
}

/* 解析 */
.group-box {
  background: var(--bg-content);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 14px;
}
/* delta colors (kept for compatibility) */
.delta-pos { color: var(--green); font-weight: 600; }
.delta-neg { color: var(--red);   font-weight: 600; }

/* 下一题操作 */
.action-grid {
  display: grid; grid-template-columns: 1fr 1fr; gap: 8px;
}
.action-btn {
  padding: 8px 12px;
  font-size: 12px; font-weight: 500;
  border: 1px solid var(--border-strong);
  border-radius: var(--radius);
  background: var(--bg-content);
  color: var(--text); cursor: pointer;
  transition: all .15s;
  font-family: var(--font-ui, inherit);
}
.action-btn:hover { background: rgba(0,0,0,0.04); }
.action-btn-primary {
  background: var(--accent); color: #fff; border-color: var(--accent);
}
.action-btn-primary:hover { background: #0f766e; }

/* 完成 Banner */
.completion-banner {
  display: flex; align-items: center; gap: 8px;
  padding: 12px 14px;
  background: rgba(13,148,136,0.08);
  border: 1px solid rgba(13,148,136,0.25);
  border-radius: var(--radius);
  font-size: 13px; font-weight: 600; color: var(--accent);
}
.completion-banner svg { width: 16px; height: 16px; flex-shrink: 0; }

/* 个性化标签 */
.gen-badge--diff {
  background: rgba(234,179,8,0.12);
  color: #854d0e;
  border: 1px solid rgba(234,179,8,0.3);
}
.kp-chip {
  display: inline-flex; align-items: center;
  padding: 2px 8px;
  background: rgba(13,148,136,0.08);
  border: 1px solid rgba(13,148,136,0.2);
  border-radius: 20px;
  font-size: 11px; color: #0f766e; font-weight: 500;
}

/* ===== Status Bar ===== */
.statusline {
  display: flex; align-items: center; gap: 8px;
  padding: 6px 16px;
  font-size: 11px; color: var(--text-tertiary);
  background: var(--bg-panel-solid);
  border-top: 1px solid var(--border);
  flex-shrink: 0;
}
.statusline-sep { opacity: .4; }
.statusline-right { margin-left: auto; }

/* ===== 弹窗（固定定位，不能依赖继承变量，全用明确色值）===== */
.modal-backdrop {
  position: fixed; inset: 0;
  background: rgba(0, 0, 0, 0.40);
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
  display: flex; align-items: center; justify-content: center;
  z-index: 9000;
}
.eval-modal {
  background: #ffffff;
  border-radius: 16px;
  box-shadow: 0 20px 60px rgba(0,0,0,0.20), 0 0 0 1px rgba(0,0,0,0.06);
  width: 460px; max-width: 95vw;
  display: flex; flex-direction: column;
  overflow: hidden;
  color: #1d1d1f;
}
.eval-modal-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 18px 22px 14px;
  border-bottom: 1px solid rgba(0,0,0,0.08);
  font-size: 15px; font-weight: 700; color: #1d1d1f;
  background: linear-gradient(180deg, #fafafa 0%, #f5f5f7 100%);
}
.close-btn {
  background: none; border: none; font-size: 20px; line-height: 1;
  cursor: pointer; color: #6e6e73; padding: 2px 6px;
  border-radius: 6px; transition: background .15s;
}
.close-btn:hover { background: rgba(0,0,0,0.08); color: #1d1d1f; }

.eval-modal-body {
  padding: 22px; display: flex; flex-direction: column; gap: 16px;
  background: #ffffff;
}
.form-row { display: flex; flex-direction: column; gap: 6px; }
.form-row label {
  font-size: 12px; font-weight: 600;
  color: #6e6e73; letter-spacing: 0.02em;
}
.form-row input, .form-row select {
  padding: 9px 12px;
  border: 1px solid rgba(0,0,0,0.15);
  border-radius: 8px;
  font-size: 14px;
  background: #f5f5f7;
  color: #1d1d1f; outline: none;
  font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Text', 'Segoe UI', sans-serif;
  transition: border-color .15s, background .15s;
  width: 100%; box-sizing: border-box;
}
.form-row input:focus, .form-row select:focus {
  border-color: #0d9488;
  background: #ffffff;
  box-shadow: 0 0 0 3px rgba(13,148,136,0.12);
}
.form-row select { appearance: none; -webkit-appearance: none;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%23999' stroke-width='2'%3E%3Cpolyline points='6 9 12 15 18 9'/%3E%3C/svg%3E");
  background-repeat: no-repeat; background-position: right 10px center; padding-right: 30px;
}

.file-info-row {
  display: flex; align-items: center; gap: 8px;
  background: rgba(13,148,136,0.06);
  border: 1px solid rgba(13,148,136,0.20);
  border-radius: 8px;
  padding: 10px 12px;
  font-size: 13px; color: #1d1d1f;
}
.file-info-row svg { width: 16px; height: 16px; stroke: #0d9488; flex-shrink: 0; }
.file-size { margin-left: auto; font-size: 11px; color: #6e6e73; }

.eval-modal-footer {
  display: flex; justify-content: flex-end; gap: 10px;
  padding: 14px 22px 18px;
  border-top: 1px solid rgba(0,0,0,0.08);
  background: #f5f5f7;
}
.btn {
  padding: 9px 18px;
  font-size: 13px; font-weight: 500;
  border: 1px solid rgba(0,0,0,0.15);
  border-radius: 8px;
  background: #ffffff;
  color: #1d1d1f; cursor: pointer;
  transition: all .15s;
  font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Text', 'Segoe UI', sans-serif;
}
.btn:hover { background: #f0f0f0; border-color: rgba(0,0,0,0.2); }
.btn.btn-primary {
  background: #0d9488; color: #fff;
  border-color: #0d9488;
  box-shadow: 0 2px 8px rgba(13,148,136,0.25);
}
.btn.btn-primary:hover { background: #0f766e; border-color: #0f766e; }
.btn:disabled { opacity: .5; cursor: not-allowed; box-shadow: none; }

/* ===== 弹窗过渡动画 ===== */
.modal-fade-enter-active, .modal-fade-leave-active {
  transition: opacity .2s, transform .2s;
}
.modal-fade-enter-from, .modal-fade-leave-to {
  opacity: 0;
}
.modal-fade-enter-from .eval-modal, .modal-fade-leave-to .eval-modal {
  transform: scale(0.96) translateY(8px);
}

/* ===== 响应式 ===== */
@media (max-width: 1100px) {
  .inspector { flex: 0 0 260px; }
}
@media (max-width: 900px) {
  .sidebar { flex: 0 0 180px; }
  .inspector { flex: 0 0 240px; }
}
@media (max-width: 1200px) {
  .split-root {
    flex-wrap: wrap;
    align-content: flex-start;
  }
  .sidebar {
    flex: 0 0 100%;
    max-height: none;
    flex-direction: row;
    flex-wrap: wrap;
    align-items: stretch;
    gap: 10px;
    padding: 12px;
    border-right: none;
    border-bottom: 1px solid var(--border);
    overflow-x: hidden;
  }
  .sidebar-header {
    width: 100%;
    padding: 0;
    border-bottom: none;
    background: transparent;
    position: static;
  }
  .mode-card,
  .sidebar-stats,
  .progress-ring-wrap,
  .adapt-card,
  .sidebar-section {
    margin: 0;
  }
  .mode-card {
    flex: 1 1 280px;
    min-width: 240px;
  }
  .sidebar-stats,
  .progress-ring-wrap,
  .adapt-card,
  .sidebar-section {
    flex: 1 1 180px;
  }
  .progress-ring-wrap,
  .adapt-card {
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--bg-content);
  }
  .canvas-pane {
    flex: 1 1 calc(100% - 300px);
    min-height: 360px;
  }
  .inspector {
    flex: 0 0 300px;
  }
}

@media (max-width: 960px) {
  .split-root {
    flex-direction: column;
    flex-wrap: nowrap;
  }
  .sidebar {
    flex: none;
    padding: 10px 12px;
  }
  .mode-card {
    min-width: 0;
  }
  .canvas-pane {
    min-height: 320px;
    border-right: none;
  }
  .inspector {
    flex: none;
    width: 100%;
    min-width: 0;
    border-top: 1px solid var(--border);
  }
}

@media (max-width: 720px) {
  .app-workspace {
    height: auto;
    min-height: 100%;
  }
  .toolbar {
    padding: 10px 12px;
    gap: 6px;
  }
  .toolbar-spacer {
    display: none;
  }
  .segmented {
    width: 100%;
    overflow-x: auto;
  }
  .search-field {
    max-width: none;
    width: 100%;
  }
  .split-root { flex-direction: column; }
  .sidebar { flex: none; max-height: none; flex-direction: row; flex-wrap: wrap; }
  .inspector { flex: none; }
  .blueprint-card,
  .empty-state,
  .generating-state {
    width: 100%;
    max-width: none;
    min-height: 260px;
    padding: 28px 18px;
  }
  .bp-detail-item {
    flex-direction: column;
    align-items: flex-start;
  }
  .bp-detail-meta {
    justify-content: flex-start;
  }
}

/* ===== 进度环 ===== */
.progress-ring-wrap {
  display: flex; flex-direction: column; align-items: center;
  padding: 16px 12px 8px; gap: 8px;
  border-bottom: 1px solid var(--border);
}
.progress-ring { width: 80px; height: 80px; }
.ring-center {
  position: absolute; /* parent needs relative */
  display: flex; align-items: baseline; gap: 1px;
  margin-top: -56px;   /* overlay on ring */
  pointer-events: none;
}
.progress-ring-wrap { position: relative; }
.ring-pct  { font-size: 18px; font-weight: 700; color: var(--text); }
.ring-unit { font-size: 10px; color: var(--text-secondary); }
.ring-legend {
  display: flex; align-items: center; gap: 4px;
  font-size: 11px; color: var(--text-secondary);
}
.legend-dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }

/* ===== 自适应难度卡片 ===== */
.adapt-card {
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
}
.adapt-label { font-size: 10px; font-weight: 600; color: var(--text-tertiary); letter-spacing:.04em; margin-bottom: 6px; }
.adapt-row   { display: flex; align-items: center; gap: 8px; }
.adapt-dots  { display: flex; gap: 4px; }
.adapt-dot   { width: 8px; height: 8px; border-radius: 50%; background: rgba(0,0,0,0.12); transition: background .3s; }
.adapt-dot.active { background: #0d9488; }
.adapt-text  { font-size: 12px; font-weight: 600; color: var(--text); }
.adapt-hint  { font-size: 10px; color: var(--text-tertiary); margin-top: 4px; }

/* ===== 题干知识点标签 ===== */
.q-kp-row { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 8px; }
.q-kp-tag {
  display: inline-flex; padding: 2px 7px;
  background: rgba(13,148,136,0.08); border: 1px solid rgba(13,148,136,0.18);
  border-radius: 20px; font-size: 10px; color: #0f766e; font-weight: 500;
}

/* ===== 选项精细化 ===== */
.option-item {
  position: relative;
  display: flex; align-items: center; gap: 10px;
  width: 100%; padding: 10px 12px 10px 10px;
  background: var(--bg-content);
  border: 1.5px solid var(--border-strong);
  border-radius: var(--radius); cursor: pointer;
  text-align: left; font-size: 13.5px; color: var(--text);
  transition: border-color .15s, background .15s, transform .1s;
  font-family: inherit;
}
.option-item:hover:not(.option-item--disabled) {
  border-color: var(--accent);
  background: var(--accent-soft);
  transform: translateX(2px);
}
.option-item--selected { border-color: var(--accent); background: var(--accent-soft); }
.option-item--correct  { border-color: #22c55e; background: rgba(34,197,94,0.08); }
.option-item--wrong    { border-color: #f56c6c; background: rgba(245,108,108,0.08); }
.option-item--dimmed   { opacity: .45; }
.option-item--disabled { cursor: default; }

.opt-bubble {
  display: inline-flex; align-items: center; justify-content: center;
  width: 24px; height: 24px; border-radius: 50%; flex-shrink: 0;
  font-size: 11px; font-weight: 700;
  background: rgba(0,0,0,0.06); color: var(--text-secondary);
  transition: background .15s, color .15s;
}
.opt-bubble--selected { background: var(--accent); color: #fff; }
.opt-bubble--correct  { background: #22c55e; color: #fff; }
.opt-bubble--wrong    { background: #f56c6c; color: #fff; }

.opt-text { flex: 1; line-height: 1.5; }

.opt-icon { width: 16px; height: 16px; flex-shrink: 0; margin-left: auto; }
.opt-icon--ok  { stroke: #22c55e; }
.opt-icon--err { stroke: #f56c6c; }

.kbd-hint {
  margin-top: 4px; font-size: 10px; color: var(--text-tertiary);
  text-align: right; letter-spacing: .02em;
}

/* ===== 结果 badge 内联掌握度 ===== */
.mastery-delta-inline {
  margin-left: auto; font-size: 12px; font-weight: 600;
  padding: 1px 7px; border-radius: 20px; background: rgba(0,0,0,0.07);
}

/* ===== 解析卡片 ===== */
.explanation-card {
  background: rgba(13,148,136,0.04);
  border: 1px solid rgba(13,148,136,0.15);
  border-left: 3px solid #0d9488;
  border-radius: var(--radius);
  padding: 12px 14px;
  margin: 4px 0;
}
.explanation-header {
  display: flex; align-items: center; gap: 5px;
  font-size: 11px; font-weight: 700; color: #0d9488;
  letter-spacing: .03em; margin-bottom: 7px;
}
.explanation-text {
  font-size: 13px; line-height: 1.7; color: var(--text); margin: 0;
  white-space: pre-wrap;
}

/* ===== 学习报告卡片 ===== */
.report-card {
  background: linear-gradient(135deg, rgba(13,148,136,0.06) 0%, rgba(34,197,94,0.04) 100%);
  border: 1px solid rgba(13,148,136,0.2);
  border-radius: 12px;
  padding: 16px;
  margin-top: 8px;
}
.report-header {
  display: flex; align-items: center; gap: 6px;
  font-size: 13px; font-weight: 700; color: #0f766e;
  margin-bottom: 14px;
}
.report-header svg { width: 16px; height: 16px; stroke: #0f766e; }
.report-stats {
  display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px;
  margin-bottom: 12px;
}
.report-stat {
  display: flex; flex-direction: column; align-items: center; gap: 2px;
  background: rgba(255,255,255,0.7); border-radius: 8px; padding: 8px 4px;
}
.rs-val   { font-size: 20px; font-weight: 700; color: var(--text); }
.rs-label { font-size: 10px; color: var(--text-tertiary); }
.report-grade {
  font-size: 13px; font-weight: 600;
  text-align: center; padding: 8px;
  border-radius: 8px; background: rgba(255,255,255,0.6);
  margin-bottom: 12px;
}
.report-refresh-btn {
  display: flex; align-items: center; justify-content: center; gap: 6px;
  width: 100%; padding: 9px; font-size: 13px; font-weight: 600;
  background: #0d9488; color: #fff;
  border: none; border-radius: 8px; cursor: pointer;
  transition: background .15s;
}
.report-refresh-btn:hover { background: #0f766e; }

/* ===== 答题历史样式 ===== */
.history-filter-label {
  display: flex; align-items: center; gap: 6px;
  font-size: 12px; color: #64748b; cursor: pointer; user-select: none;
}
.history-filter-label input { cursor: pointer; }

.history-stats-bar {
  display: flex; gap: 12px; padding: 14px 16px 10px;
  border-bottom: 1px solid #f1f5f9;
}
.hstat-item { display: flex; flex-direction: column; align-items: center; gap: 2px; flex: 1; }
.hstat-num { font-size: 22px; font-weight: 700; color: #1e293b; line-height: 1; }
.hstat-lbl { font-size: 11px; color: #94a3b8; }
.hstat-correct .hstat-num { color: #0d9488; }
.hstat-wrong .hstat-num   { color: #ef4444; }
.hstat-rate .hstat-num    { color: #6366f1; }

.history-list { display: flex; flex-direction: column; gap: 0; overflow-y: auto; flex: 1; }
.history-item {
  display: flex; align-items: flex-start; gap: 10px;
  padding: 12px 16px; cursor: pointer; border-bottom: 1px solid #f1f5f9;
  transition: background .12s;
}
.history-item:hover { background: #f8fafc; }
.history-item--active { background: #f0fdfa; }
.history-item--wrong  { border-left: 3px solid #fca5a5; }

.hitem-badge {
  width: 22px; height: 22px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 12px; font-weight: 700; flex-shrink: 0; margin-top: 2px;
}
.hitem-badge--ok  { background: #d1fae5; color: #065f46; }
.hitem-badge--err { background: #fee2e2; color: #991b1b; }

.hitem-body { display: flex; flex-direction: column; gap: 4px; min-width: 0; flex: 1; }
.hitem-q { font-size: 13px; color: #334155; line-height: 1.4;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hitem-meta { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.hitem-kp {
  font-size: 11px; background: #f0fdfa; color: #0d9488;
  padding: 1px 6px; border-radius: 9px;
}
.hitem-time { font-size: 11px; color: #94a3b8; margin-left: auto; }

.history-pager {
  display: flex; align-items: center; justify-content: center;
  gap: 12px; padding: 12px; border-top: 1px solid #f1f5f9;
}
.history-pager button {
  padding: 4px 12px; border: 1px solid #e2e8f0; border-radius: 6px;
  background: #fff; cursor: pointer; font-size: 13px;
}
.history-pager button:disabled { opacity: .4; cursor: not-allowed; }
.history-pager span { font-size: 13px; color: #64748b; }

/* 历史详情中的答案高亮 */
.ex-badge { padding: 2px 10px; border-radius: 10px; font-size: 12px; font-weight: 600; }
.ex-badge--ok  { background: #d1fae5; color: #065f46; }
.ex-badge--err { background: #fee2e2; color: #991b1b; }
.option--correct { background: #d1fae5 !important; border-color: #0d9488 !important; }
.option--wrong   { background: #fee2e2 !important; border-color: #ef4444 !important; }
.answer-correct  { color: #0d9488; font-weight: 600; }
.answer-wrong    { color: #ef4444; font-weight: 600; }

/* 加载状态 */
.loading-wrap {
  display: flex; align-items: center; justify-content: center;
  gap: 8px; padding: 40px; color: #94a3b8; font-size: 14px;
}
.loading-dot {
  width: 16px; height: 16px; border: 2px solid #0d9488;
  border-top-color: transparent; border-radius: 50%;
  animation: spin .8s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

/* ===== 按课程增量练习 ===== */
.course-selector-bar {
  display: flex; align-items: center; gap: 8px;
  padding: 12px 16px; border-bottom: 1px solid var(--border);
  background: var(--bg-panel); flex-shrink: 0;
}
.course-sel-label { font-size: 12px; color: var(--text-secondary); white-space: nowrap; }
.course-sel-btn {
  padding: 5px 14px; border-radius: 20px; border: 1px solid var(--border-strong);
  background: transparent; font-size: 12px; color: var(--text-secondary);
  cursor: pointer; transition: all .2s;
}
.course-sel-btn--active {
  background: var(--accent); color: #fff; border-color: var(--accent);
}
.course-sel-btn:hover:not(.course-sel-btn--active) { background: var(--bg-window); }

.course-overview { padding: 16px; overflow-y: auto; }
.course-overview-name { font-size: 15px; font-weight: 600; color: var(--text); margin-bottom: 10px; }
.course-overview-bar {
  display: flex; align-items: center; gap: 10px;
  margin-bottom: 18px;
}
.course-bar-track {
  flex: 1; height: 8px; background: var(--bg-window);
  border-radius: 4px; overflow: hidden; border: 1px solid var(--border);
}
.course-bar-fill { height: 100%; background: var(--accent); border-radius: 4px; transition: width .5s ease; }
.course-bar-pct { font-size: 13px; font-weight: 600; color: var(--accent); white-space: nowrap; }
.course-bar-detail { font-size: 11px; color: var(--text-tertiary); white-space: nowrap; }

.chapter-list { display: flex; flex-direction: column; gap: 10px; }
.chapter-card {
  display: flex; align-items: center; gap: 12px;
  padding: 14px 16px; border-radius: var(--radius);
  border: 1px solid var(--border); background: var(--bg-content);
  cursor: pointer; transition: all .2s; box-shadow: var(--shadow-card);
}
.chapter-card:hover { border-color: var(--accent); box-shadow: 0 4px 18px rgba(13,148,136,.12); transform: translateY(-1px); }
.chapter-card--active { border-color: var(--accent); background: var(--accent-soft); }
.chapter-card--mastered { border-color: #22c55e; }
.chapter-card--started { border-color: var(--accent-mid); }

.ch-left { flex: 1; min-width: 0; }
.ch-num { font-size: 10px; color: var(--text-tertiary); text-transform: uppercase; letter-spacing: .06em; margin-bottom: 2px; }
.ch-title { font-size: 14px; font-weight: 600; color: var(--text); margin-bottom: 8px; }
.ch-kps { display: flex; flex-wrap: wrap; gap: 4px; }
.ch-kp-tag {
  font-size: 10px; padding: 2px 7px; border-radius: 10px; border: 1px solid;
}
.ch-kp-tag--ok { background: rgba(34,197,94,.1); color: #16a34a; border-color: rgba(34,197,94,.3); }
.ch-kp-tag--todo { background: var(--bg-window); color: var(--text-tertiary); border-color: var(--border); }

.ch-right { display: flex; flex-direction: column; align-items: center; gap: 8px; flex-shrink: 0; }
.ch-progress-wrap { position: relative; width: 44px; height: 44px; }
.ch-ring { width: 44px; height: 44px; }
.ch-pct {
  position: absolute; top: 50%; left: 50%; transform: translate(-50%,-50%);
  font-size: 10px; font-weight: 700; color: var(--text);
}
.ch-start-btn {
  padding: 5px 12px; border-radius: 14px;
  background: var(--accent); color: #fff; border: none;
  font-size: 12px; cursor: pointer; transition: all .2s; white-space: nowrap;
}
.ch-start-btn:hover:not(:disabled) { opacity: .88; transform: scale(1.03); }
.ch-start-btn:disabled { opacity: .5; cursor: not-allowed; }
</style>
