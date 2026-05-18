<template>
  <div class="evaluation-page">
    <div class="app-workspace" role="application" aria-label="学习评估">

      <!-- Toolbar -->
      <div class="toolbar">
        <div class="segmented" role="tablist" aria-label="视图模式">
          <button
            v-for="item in viewModes"
            :key="item.value"
            type="button"
            :aria-pressed="activeView === item.value ? 'true' : 'false'"
            @click="activeView = item.value"
          >
            {{ item.label }}
          </button>
        </div>

        <button type="button" class="tb-btn tb-primary" title="开始评估" @click="onStartEvaluation">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polygon points="5,3 19,12 5,21"/>
          </svg>
          开始评估
        </button>

        <div class="toolbar-spacer"></div>

        <div class="search-field">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/>
          </svg>
          <input
            v-model="searchQuery"
            type="search"
            placeholder="搜索课程或知识点…"
            autocomplete="off"
          />
        </div>

        <button type="button" class="tb-btn" title="导出报告" @click="onExport">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
            <polyline points="7,10 12,15 17,10"/>
            <line x1="12" y1="15" x2="12" y2="3"/>
          </svg>
          导出
        </button>
      </div>

      <!-- Main Content -->
      <div class="split-root">

        <!-- LEFT: Sidebar -->
        <aside class="sidebar" aria-label="评估维度">
          <div class="sidebar-header">评估课程</div>

          <nav class="filter-list">
            <button
              v-for="chip in dimensionChips"
              :key="chip.value"
              type="button"
              class="filter-chip"
              :class="{ active: selectedDimension === chip.value }"
              @click="selectedDimension = chip.value"
            >
              <span class="chip-dot" :style="{ background: chip.color }"></span>
              <span class="chip-label">{{ chip.label }}</span>
              <span class="count">{{ chip.value === 'all' ? courseCards.length : chip.count }}</span>
            </button>
          </nav>

          <!-- Sidebar Stats -->
          <div class="sidebar-stats">
            <div class="sidebar-stat-card">
              <div class="stat-ring-wrap">
                <svg class="stat-ring" viewBox="0 0 44 44">
                  <circle class="ring-bg" cx="22" cy="22" r="18" fill="none" stroke-width="4"/>
                  <circle
                    class="ring-fill ring-green"
                    cx="22" cy="22" r="18" fill="none" stroke-width="4"
                    stroke-dasharray="113.1"
                    :stroke-dashoffset="113.1 * (1 - evaluation.mastery / 100)"
                  />
                </svg>
                <span class="ring-label">{{ evaluation.mastery }}%</span>
              </div>
              <div class="stat-card-info">
                <div class="stat-card-name">整体掌握</div>
                <div class="stat-card-sub">掌握度</div>
              </div>
            </div>

            <div class="sidebar-footer">
              <div class="stat-row">
                <span>整体评级</span>
                <strong class="grade-badge">{{ evaluation.grade }}</strong>
              </div>
              <div class="stat-row">
                <span>进步趋势</span>
                <strong :class="progressTrend > 0 ? 'trend-up' : 'trend-down'">
                  {{ progressTrend > 0 ? '+' : '' }}{{ progressTrend }}%
                </strong>
              </div>
            </div>
          </div>
        </aside>

        <!-- MIDDLE: Canvas -->
        <section class="canvas-pane" aria-label="评估画布">
          <div class="canvas-toolbar">
            <span class="canvas-title">{{ activeViewLabel }}</span>
            <div class="canvas-toolbar-right">
              <span v-if="loading" class="hint loading-hint">
                <svg class="spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/></svg>
                加载中…
              </span>
              <span v-else-if="loadError" class="hint error-hint">部分接口加载失败，页面仅显示已获取的真实数据</span>
              <span v-else class="hint">点击课程卡片查看详情</span>
            </div>
          </div>

          <div class="canvas-body">
            <div class="canvas-grid" aria-hidden="true"></div>

            <!-- Loading skeleton -->
            <template v-if="loading">
              <div class="skeleton-overview">
                <div class="skeleton-card"></div>
                <div class="skeleton-card"></div>
                <div class="skeleton-card skeleton-card-sm"></div>
                <div class="skeleton-card skeleton-card-sm"></div>
              </div>
              <div class="skeleton-grid">
                <div class="skeleton-course" v-for="n in 3" :key="n"></div>
              </div>
              <div class="skeleton-section"></div>
            </template>

            <!-- ── 无真实数据：引导用户配置平台 ───────────────────────── -->
            <div v-else-if="hasRealData === false" class="no-data-onboarding">
              <div class="no-data-icon">
                <svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="1.5">
                  <circle cx="32" cy="32" r="28" stroke-opacity=".2"/>
                  <path d="M20 32h24M32 20v24" stroke-linecap="round"/>
                  <circle cx="32" cy="32" r="10" stroke-opacity=".4"/>
                </svg>
              </div>
              <h3 class="no-data-title">暂无学习评估数据</h3>
              <p class="no-data-desc">
                当前账号还没有真实的学习记录。<br>
                完成以下任意一项操作后，评估数据将自动生成：
              </p>
              <div class="no-data-steps">
                <div class="no-data-step">
                  <span class="step-num">1</span>
                  <div class="step-body">
                    <div class="step-title">同步平台学习数据</div>
                    <div class="step-desc">在「平台接入」页面绑定超星学习通或中国大学MOOC账号，同步课程成绩与进度</div>
                    <button class="step-link" @click="$router.push('/integrations')">
                      前往平台接入
                      <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M3 8h10M9 4l4 4-4 4" stroke-linecap="round" stroke-linejoin="round"/>
                      </svg>
                    </button>
                  </div>
                </div>
                <div class="no-data-step">
                  <span class="step-num">2</span>
                  <div class="step-body">
                    <div class="step-title">提交作业等待批改</div>
                    <div class="step-desc">上传作业文件，AI批改后自动分析知识点掌握度并更新评估</div>
                    <button class="step-link" @click="$router.push('/homework')">
                      前往作业中心
                      <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M3 8h10M9 4l4 4-4 4" stroke-linecap="round" stroke-linejoin="round"/>
                      </svg>
                    </button>
                  </div>
                </div>
                <div class="no-data-step">
                  <span class="step-num">3</span>
                  <div class="step-body">
                    <div class="step-title">完成练习题</div>
                    <div class="step-desc">在「练习中心」做题并提交答案，系统实时更新知识点掌握情况</div>
                    <button class="step-link" @click="$router.push('/exercise')">
                      前往练习中心
                      <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M3 8h10M9 4l4 4-4 4" stroke-linecap="round" stroke-linejoin="round"/>
                      </svg>
                    </button>
                  </div>
                </div>
              </div>
            </div>

            <!-- Hero Metric Row -->
            <template v-else>
            <div class="metric-overview" v-show="activeView === 'overview' || activeView === 'trend'">
              <div class="overview-card">
                <div class="overview-icon" style="--icon-color: #34C759; --icon-bg: rgba(52,199,89,0.12);">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M22 11.08V12a10 10 0 11-5.93-9.14"/>
                    <polyline points="22,4 12,14.01 9,11.01"/>
                  </svg>
                </div>
                <div class="overview-main">
                  <div class="overview-value">{{ evaluation.mastery }}%</div>
                  <div class="overview-label">整体掌握度</div>
                  <div class="overview-bar">
                    <div class="overview-bar-fill" :style="{ width: evaluation.mastery + '%', background: 'linear-gradient(90deg, #34C759, #30d158)' }"></div>
                  </div>
                </div>
                <div class="overview-sparkline">
                  <svg viewBox="0 0 80 32" preserveAspectRatio="none">
                    <polyline :points="sparklinePoints(masteryHistory)" fill="none" stroke="#34C759" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
                    <polyline :points="sparklineArea(masteryHistory)" fill="rgba(52,199,89,0.12)" stroke="none"/>
                  </svg>
                </div>
              </div>

              <div class="overview-card">
                <div class="overview-icon" style="--icon-color: #007AFF; --icon-bg: rgba(0,122,255,0.12);">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <polyline points="23,6 13.5,15.5 8.5,10.5 1,18"/>
                    <polyline points="17,6 23,6 23,12"/>
                  </svg>
                </div>
                <div class="overview-main">
                  <div class="overview-value">{{ evaluation.progress }}%</div>
                  <div class="overview-label">阶段进步</div>
                  <div class="overview-bar">
                    <div class="overview-bar-fill" :style="{ width: evaluation.progress + '%', background: 'linear-gradient(90deg, #007AFF, #409CFF)' }"></div>
                  </div>
                </div>
                <div class="overview-sparkline">
                  <svg viewBox="0 0 80 32" preserveAspectRatio="none">
                    <polyline :points="sparklinePoints(progressHistory)" fill="none" stroke="#007AFF" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
                    <polyline :points="sparklineArea(progressHistory)" fill="rgba(0,122,255,0.10)" stroke="none"/>
                  </svg>
                </div>
              </div>

              <!-- Extra stat cards -->
              <div class="overview-card overview-card-sm">
                <div class="stat-pill stat-pill-green">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="18,15 12,9 6,15"/></svg>
                </div>
                <div class="overview-main">
                  <div class="overview-value-sm">{{ courseCards.length }}</div>
                  <div class="overview-label">课程数</div>
                </div>
              </div>

              <div class="overview-card overview-card-sm">
                <div class="stat-pill stat-pill-orange">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
                </div>
                <div class="overview-main">
                  <div class="overview-value-sm">{{ weakPoints.length }}</div>
                  <div class="overview-label">薄弱点</div>
                </div>
              </div>
            </div>

            <!-- Course Cards -->
            <div v-show="activeView === 'overview' || activeView === 'course'" v-if="filteredCourses.length" class="section-header-row">
              <h3 class="section-title">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
                课程知识点
              </h3>
              <span class="section-count">{{ filteredCourses.length }} 个</span>
            </div>

            <div v-if="filteredCourses.length" class="course-grid" v-show="activeView === 'overview' || activeView === 'course'">
              <button
                v-for="(course, index) in filteredCourses"
                :key="course.name"
                type="button"
                class="course-card"
                :class="{ active: selectedCourse?.name === course.name }"
                :style="{ animationDelay: index * 60 + 'ms' }"
                @click="selectedCourse = course"
              >
                <div class="course-card-top">
                  <div class="course-icon-wrap" :class="course.tone">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <path d="M4 19.5A2.5 2.5 0 016.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 014 19.5v-15A2.5 2.5 0 016.5 2z"/>
                    </svg>
                  </div>
                  <div class="course-card-title-area">
                    <span class="course-name">{{ course.name }}</span>
                    <span class="course-grade" :class="course.tone">{{ course.grade }}</span>
                  </div>
                </div>
                <p class="course-summary">{{ course.summary }}</p>
                <p class="course-summary dygkt-prediction" v-if="course.predictedMastery7d !== null">
                  <span class="pred-label">DyGKT</span>
                  7天预测 <strong>{{ course.predictedMastery7d }}%</strong>
                  <span :class="course.masteryTrend === 'up' ? 'trend-up' : course.masteryTrend === 'down' ? 'trend-down' : 'trend-stable'">
                    {{ course.masteryTrend === 'up' ? '↗' : course.masteryTrend === 'down' ? '↘' : '→' }}
                    {{ course.delta7d != null ? (course.delta7d > 0 ? '+' : '') + Number(course.delta7d).toFixed(1) : '' }}
                  </span>
                </p>
                <!-- DyGKT 7天轨迹迷你折线图 -->
                <div v-if="course.trajectory7d?.length === 7" class="course-trajectory">
                  <svg viewBox="0 0 70 18" preserveAspectRatio="none" class="trajectory-svg">
                    <polyline
                      :points="trajectoryPoints7d(course.trajectory7d)"
                      fill="none"
                      :stroke="course.masteryTrend === 'up' ? '#22c55e' : course.masteryTrend === 'down' ? '#ef4444' : '#6366f1'"
                      stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"
                    />
                  </svg>
                </div>
                <div class="course-progress-row">
                  <div class="progress-bar">
                    <div class="progress-fill" :style="{ width: course.progress + '%', background: course.tone === 'tone-success' ? '#34C759' : course.tone === 'tone-warning' ? '#FF9500' : '#007AFF' }"></div>
                  </div>
                  <span class="progress-pct">{{ course.progress }}%</span>
                </div>
              </button>
            </div>

            <div
              v-else-if="!loading && (activeView === 'overview' || activeView === 'course')"
              class="empty-state"
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                <path d="M4 19.5A2.5 2.5 0 016.5 17H20"/>
                <path d="M6.5 2H20v20H6.5A2.5 2.5 0 014 19.5v-15A2.5 2.5 0 016.5 2z"/>
              </svg>
              <span>当前搜索或筛选条件下没有匹配的评估卡片</span>
            </div>

            <!-- Insights -->
            <div class="section-header-row" style="margin-top: 8px;" v-show="activeView === 'overview' || activeView === 'trend'">
              <h3 class="section-title">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>
                趋势与洞察
              </h3>
            </div>

            <div class="insights-section" v-show="activeView === 'overview' || activeView === 'trend'">
              <div class="insights-list">
                <div class="insight-item">
                  <div class="insight-icon up">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <polyline points="18,15 12,9 6,15"/>
                    </svg>
                  </div>
                  <div class="insight-content">
                    <h4>本周提升点</h4>
                    <p v-if="progressTrend > 0">知识点掌握度较上次提升 {{ progressTrend }}%，当前整体掌握度 {{ evaluation.mastery }}%，继续保持！</p>
                    <p v-else-if="progressTrend < 0">知识点掌握度较上次下降 {{ Math.abs(progressTrend) }}%，当前 {{ evaluation.mastery }}%，建议强化错因相关练习。</p>
                    <p v-else>当前整体掌握度 {{ evaluation.mastery }}%，继续完成练习与作业以积累更多学习记录。</p>
                  </div>
                </div>
                <div class="insight-item">
                  <div class="insight-icon info">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2"/>
                      <circle cx="12" cy="7" r="4"/>
                    </svg>
                  </div>
                  <div class="insight-content">
                    <h4>画像联动</h4>
                    <p>评估结果将同步回学习画像中的能力雷达、薄弱点和风险标签。</p>
                  </div>
                </div>
              </div>
            </div>

            <div class="section-header-row" style="margin-top: 16px;" v-show="activeView === 'overview' || activeView === 'trend'">
              <h3 class="section-title">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 19.5A2.5 2.5 0 016.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 014 19.5v-15A2.5 2.5 0 016.5 2z"/></svg>
                中国大学 MOOC 学习概览
              </h3>
            </div>

            <div class="insights-section" v-show="activeView === 'overview' || activeView === 'trend'">
              <div class="insights-list">
                <div class="insight-item">
                  <div class="insight-icon info">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <path d="M4 19.5A2.5 2.5 0 016.5 17H20"/>
                      <path d="M6.5 2H20v20H6.5A2.5 2.5 0 014 19.5v-15A2.5 2.5 0 016.5 2z"/>
                    </svg>
                  </div>
                  <div class="insight-content">
                    <h4>已接入 {{ moocSummary.courseCount }} 门中国大学 MOOC 课程</h4>
                    <p>平均学习进度 {{ moocSummary.averageProgress }}% · 平均成绩 {{ moocSummary.averageScore }} 分</p>
                    <p v-if="moocSummary.updatedAt">最近同步：{{ moocSummary.updatedAt }}</p>
                  </div>
                </div>
                <div
                  v-if="moocSummary.syncedLoginId || moocSummary.syncedOpenUid"
                  class="insight-item"
                >
                  <div class="insight-icon info">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <circle cx="12" cy="8" r="3"/>
                      <path d="M5 20a7 7 0 0 1 14 0"/>
                    </svg>
                  </div>
                  <div class="insight-content">
                    <h4>MOOC 同步账号</h4>
                    <p>loginId：{{ moocSummary.syncedLoginId || '尚未记录' }}</p>
                    <p>openUid：{{ moocSummary.syncedOpenUid || '尚未解析' }}</p>
                    <p v-if="moocSummary.teacherStats?.studentCountPosition !== undefined">
                      教师侧班级位置：{{ moocSummary.teacherStats.studentCountPosition }}
                    </p>
                  </div>
                </div>
                <div
                  v-for="course in moocSummary.courses"
                  :key="course.id"
                  class="insight-item"
                >
                  <div class="insight-icon neutral">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <circle cx="12" cy="12" r="9"/>
                      <path d="M8 12h8M12 8v8"/>
                    </svg>
                  </div>
                  <div class="insight-content">
                    <h4>{{ course.title }}</h4>
                    <p>学习进度 {{ course.progress }}% · 成绩 {{ course.score }} 分</p>
                    <div class="meta-row">
                      <a
                        v-if="course.launchUrl"
                        :href="course.launchUrl"
                        target="_blank"
                        rel="noreferrer"
                        class="link-inline"
                      >
                        打开课程 →
                      </a>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <!-- Weak Points -->
            <div class="section-header-row" style="margin-top: 16px;" v-show="activeView === 'overview' || activeView === 'trend'">
              <h3 class="section-title">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/></svg>
                当前薄弱点与补救方向
              </h3>
            </div>

            <div class="insights-section" v-show="activeView === 'overview' || activeView === 'trend'">
              <div v-if="activeWeakPoints.length" class="weak-list">
                <div v-for="(item, idx) in activeWeakPoints" :key="item.knowledge_point || item.name" class="weak-item">
                  <span class="weak-index">{{ idx + 1 }}</span>
                  <div class="weak-body">
                    <div class="weak-name">{{ item.knowledge_point || item.name }}</div>
                    <div class="weak-meta">优先级 {{ item.priority || item.issue_count || 1 }} · {{ item.latest_source || '来自近期批改与画像诊断' }}</div>
                  </div>
                  <div class="weak-bar-wrap">
                    <div class="weak-bar">
                      <div class="weak-bar-fill" :style="{ width: Math.min(100, (item.issue_count || item.priority || 1) * 20) + '%' }"></div>
                    </div>
                  </div>
                </div>
              </div>
              <div v-else class="empty-state">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
                <span>当前没有新的薄弱点</span>
              </div>
            </div>

            <!-- ══════════════════════════════════════════════
                 跨课程分析 视图
            ══════════════════════════════════════════════ -->
            <template v-if="activeView === 'cross'">
              <div v-if="crossLoading" class="cross-loading">
                <svg class="spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/></svg>
                <span>正在加载跨课程分析数据…</span>
              </div>

              <template v-else>
                <div v-if="crossError && !crossData" class="empty-state" style="margin-bottom: 16px;">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>
                  <span>跨课程数据加载失败，请稍后重试</span>
                </div>

                <!-- 科目表现条形图 -->
                <div v-if="subjectPerformance.length" class="section-header-row">
                  <h3 class="section-title">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
                    各科目平均得分率
                  </h3>
                  <span class="section-count">{{ subjectPerformance.length }} 门科目</span>
                </div>

                <div v-if="subjectPerformance.length" class="insights-section cross-bar-section">
                  <div class="cross-bar-list">
                    <div v-for="subj in subjectPerformance" :key="subj.subject" class="cross-bar-item">
                      <span class="cross-bar-label">{{ subj.subject }}</span>
                      <div class="cross-bar-track">
                        <div
                          class="cross-bar-fill"
                          :class="subj.avg_score_pct >= 75 ? 'fill-green' : subj.avg_score_pct >= 50 ? 'fill-blue' : 'fill-orange'"
                          :style="{ width: Math.min(100, (subj.avg_score_pct / maxSubjectScore) * 100) + '%' }"
                        ></div>
                      </div>
                      <span class="cross-bar-pct">{{ Math.round(subj.avg_score_pct ?? 0) }}%</span>
                      <span class="cross-bar-events">{{ subj.event_count ?? '' }} 次</span>
                    </div>
                  </div>
                </div>

                <!-- 优势 / 薄弱科目 chips -->
                <div v-if="weakSubjects.length || strongSubjects.length" class="section-header-row" style="margin-top: 16px;">
                  <h3 class="section-title">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="12,2 15.09,8.26 22,9.27 17,14.14 18.18,21.02 12,17.77 5.82,21.02 7,14.14 2,9.27 8.91,8.26"/></svg>
                    科目优劣势
                  </h3>
                </div>

                <div v-if="weakSubjects.length || strongSubjects.length" class="insights-section">
                  <div class="cross-subject-chips">
                    <div v-if="strongSubjects.length" class="cross-chip-group">
                      <span class="cross-chip-group-label">优势科目</span>
                      <div class="cross-chip-row">
                        <span v-for="s in strongSubjects" :key="s" class="cross-chip cross-chip-strong">✅ {{ s }}</span>
                      </div>
                    </div>
                    <div v-if="weakSubjects.length" class="cross-chip-group">
                      <span class="cross-chip-group-label">薄弱科目</span>
                      <div class="cross-chip-row">
                        <span v-for="s in weakSubjects" :key="s" class="cross-chip cross-chip-weak">⚠️ {{ s }}</span>
                      </div>
                    </div>
                  </div>
                  <div v-if="crossNote" class="cross-note">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>
                    <p>{{ crossNote }}</p>
                  </div>
                </div>

                <!-- 迁移学习机会 -->
                <div class="section-header-row" style="margin-top: 16px;">
                  <h3 class="section-title">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="17,1 21,5 17,9"/><path d="M3 11V9a4 4 0 014-4h14"/><polyline points="7,23 3,19 7,15"/><path d="M21 13v2a4 4 0 01-4 4H3"/></svg>
                    知识迁移机会
                  </h3>
                  <span v-if="crossTransfer.length" class="section-count">{{ crossTransfer.length }} 条</span>
                </div>

                <div v-if="crossTransfer.length" class="insights-section">
                  <div class="cross-transfer-list">
                    <div v-for="(opp, idx) in crossTransfer" :key="idx" class="cross-transfer-item">
                      <div class="ct-icon">
                        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="17,1 21,5 17,9"/><path d="M3 11V9a4 4 0 014-4h14"/></svg>
                      </div>
                      <div class="ct-body">
                        <p class="ct-text">
                          在 <strong>{{ opp.weak_subject }}</strong> 中
                          <strong>{{ opp.transfer_kp_name }}</strong> 掌握薄弱，
                          可结合 <strong>{{ opp.transfer_to_subject }}</strong> 进行迁移学习
                        </p>
                        <div class="ct-meta">
                          <span class="ct-relation">{{ opp.relation_type }}</span>
                          <span v-if="opp.strength" class="ct-strength">关联强度 {{ Math.round((opp.strength ?? 0) * 100) }}%</span>
                        </div>
                        <p v-if="opp.suggestion" class="ct-suggestion">{{ opp.suggestion }}</p>
                      </div>
                    </div>
                  </div>
                </div>

                <div v-else class="empty-state" style="margin-top: 8px;">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
                  <span>暂无知识迁移机会数据</span>
                </div>
              </template>
            </template><!-- end cross view -->

            </template><!-- end v-else (data loaded) -->
          </div>
        </section>

        <!-- RIGHT: Inspector -->
        <aside class="inspector" aria-label="评估详情">
          <div class="inspector-header">详细评估</div>
          <div class="inspector-body">

            <div v-if="!selectedCourse" class="inspector-empty">
              <div class="empty-icon-wrap">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                  <path d="M4 19.5A2.5 2.5 0 016.5 17H20"/>
                  <path d="M6.5 2H20v20H6.5A2.5 2.5 0 014 19.5v-15A2.5 2.5 0 016.5 2z"/>
                </svg>
              </div>
              <h4>选择一个课程</h4>
              <p>在中间选择一个课程后，此处显示详细的评估分析、历史记录和建议。</p>
            </div>

            <div v-else class="course-detail">
              <!-- Course Header -->
              <div class="detail-hero">
                <div class="detail-hero-icon" :class="selectedCourse.tone">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M4 19.5A2.5 2.5 0 016.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 014 19.5v-15A2.5 2.5 0 016.5 2z"/>
                  </svg>
                </div>
                <div>
                  <div class="detail-hero-name">{{ selectedCourse.name }}</div>
                  <div class="detail-hero-meta">
                    <span class="course-grade" :class="selectedCourse.tone">{{ selectedCourse.grade }}</span>
                    <span class="detail-progress-badge">{{ selectedCourse.progress }}% 掌握</span>
                  </div>
                </div>
              </div>

              <!-- Progress Ring -->
              <div class="detail-ring-row">
                <svg class="detail-ring" viewBox="0 0 80 80">
                  <circle class="ring-bg" cx="40" cy="40" r="32" fill="none" stroke-width="7"/>
                  <circle
                    class="ring-fill"
                    :class="selectedCourse.tone === 'tone-success' ? 'ring-green' : selectedCourse.tone === 'tone-warning' ? 'ring-orange' : 'ring-blue'"
                    cx="40" cy="40" r="32" fill="none" stroke-width="7"
                    stroke-dasharray="201.1"
                    :stroke-dashoffset="201.1 * (1 - selectedCourse.progress / 100)"
                  />
                </svg>
                <div class="detail-ring-label">
                  <div class="detail-ring-pct">{{ selectedCourse.progress }}%</div>
                  <div class="detail-ring-sub">掌握进度</div>
                </div>
                <!-- Mini sparkline — 历史趋势 -->
                <div class="detail-ring-sparkline">
                  <svg viewBox="0 0 70 28" preserveAspectRatio="none">
                    <polyline :points="sparklinePoints(courseDetailMasteryHistory)" fill="none"
                      :stroke="selectedCourse.tone === 'tone-success' ? '#34C759' : selectedCourse.tone === 'tone-warning' ? '#FF9500' : '#007AFF'"
                      stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
                    <polyline :points="sparklineArea(courseDetailMasteryHistory)" fill="rgba(0,122,255,0.08)" stroke="none"/>
                  </svg>
                  <span class="sparkline-label">近期趋势</span>
                </div>
                <!-- DyGKT 7天预测折线图 -->
                <div v-if="selectedCourse.trajectory7d?.length === 7" class="detail-ring-sparkline dygkt-forecast">
                  <svg viewBox="0 0 70 28" preserveAspectRatio="none">
                    <polyline
                      :points="trajectoryPoints7d(selectedCourse.trajectory7d)"
                      fill="none"
                      :stroke="selectedCourse.masteryTrend === 'up' ? '#22c55e' : '#ef4444'"
                      stroke-width="2" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="4,2"
                    />
                  </svg>
                  <span class="sparkline-label">DyGKT预测</span>
                </div>
              </div>

              <div class="group-box">
                <h5>评估摘要</h5>
                <p class="analysis-text">{{ selectedCourse.summary }}</p>
              </div>

              <!-- Knowledge Point Tags -->
              <div class="group-box" v-if="selectedCourse.topics?.length">
                <h5>课程知识点</h5>
                <div class="topic-tags">
                  <span
                    v-for="topic in selectedCourse.topics"
                    :key="topic"
                    class="topic-tag"
                    :class="selectedCourse.weakTopics?.includes(topic) ? 'topic-tag-weak' : 'topic-tag-ok'"
                  >{{ topic }}</span>
                </div>
              </div>

              <div class="group-box">
                <h5>课程信息</h5>
                <div class="field-block" style="margin-bottom: 12px;">
                  <label>掌握历史来源</label>
                  <select v-model="masteryHistorySourceType">
                    <option
                      v-for="option in masterySourceOptions"
                      :key="option.value"
                      :value="option.value"
                    >
                      {{ option.label }}
                    </option>
                  </select>
                </div>
                <div class="row"><span>综合评级</span><span :class="selectedCourse.tone">{{ selectedCourse.grade }}</span></div>
                <div class="row"><span>当前掌握度</span><span>{{ selectedCourse.currentMasteryPercent ?? selectedCourse.progress }}%</span></div>
                <div class="row" v-if="selectedCourse.predictedMastery7d !== null"><span>7 天预测</span><span>{{ selectedCourse.predictedMastery7d }}%</span></div>
                <div class="row" v-if="selectedCourse.predictionConfidence !== null"><span>预测置信度</span><span>{{ Math.round((selectedCourse.predictionConfidence || 0) * 100) }}%</span></div>
                <div class="row"><span>趋势</span>
                  <span :class="selectedCourse.masteryTrend === 'up' ? 'trend-up-text' : selectedCourse.masteryTrend === 'down' ? 'trend-down-text' : ''">
                    {{ selectedCourse.masteryTrend === 'up' ? '↗ 上升' : selectedCourse.masteryTrend === 'down' ? '↘ 下降' : '→ 稳定' }}
                  </span>
                </div>
                <div class="row" v-if="selectedCourse.delta7d != null">
                  <span>7天增量</span>
                  <span :class="selectedCourse.delta7d >= 0 ? 'trend-up-text' : 'trend-down-text'">
                    {{ selectedCourse.delta7d > 0 ? '+' : '' }}{{ Number(selectedCourse.delta7d).toFixed(1) }}%
                  </span>
                </div>
                <div class="row" v-if="selectedCourse.algorithm"><span>预测算法</span><span class="algo-badge">{{ selectedCourse.algorithm }}</span></div>
                <div class="row" v-if="selectedCourse.weakTopics?.length"><span>薄弱知识点</span><span style="color:#FF9500">{{ selectedCourse.weakTopics.length }} 个</span></div>
              </div>

              <div class="group-box">
                <h5>快捷操作</h5>
                <div class="action-grid">
                  <button type="button" class="action-btn action-btn-primary" @click="onAction('生成练习')">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5,3 19,12 5,21"/></svg>
                    生成练习
                  </button>
                  <button type="button" class="action-btn" @click="onAction('回看错题')">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14,2 14,8 20,8"/></svg>
                    回看错题
                  </button>
                  <button type="button" class="action-btn" @click="onAction('生成补救作业包')">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><polyline points="7,10 12,15 17,10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
                    补救作业包
                  </button>
                  <button type="button" class="action-btn" @click="onAction('追问知识点')">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 015.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
                    追问知识点
                  </button>
                </div>
              </div>

              <div class="group-box" v-if="activeRecommendations.length">
                <h5>推荐练习</h5>
                <div class="history-list">
                  <div v-for="item in activeRecommendations.slice(0, 5)" :key="item.exercise_id" class="history-item">
                    <div class="ex-difficulty-badge">{{ item.difficulty }}</div>
                    <div class="history-title">{{ item.knowledge_point }}</div>
                    <div class="history-score">{{ item.exercise_type }}</div>
                  </div>
                </div>
              </div>

              <div class="group-box" v-if="activeLearningPath.length">
                <h5>学习路径</h5>
                <div class="path-list">
                  <div v-for="item in activeLearningPath.slice(0, 4)" :key="`${item.step}-${item.title}`" class="path-item">
                    <div class="path-step">{{ item.step }}</div>
                    <div class="path-body">
                      <div class="path-title">{{ item.title }}</div>
                      <div class="path-reason" v-if="item.path_reasoning?.length">{{ item.path_reasoning.join(' · ') }}</div>
                    </div>
                  </div>
                </div>
              </div>

              <div class="group-box" v-if="activeCourseHistory.length">
                <h5>评估历史</h5>
                <div class="history-list">
                  <div v-for="item in activeCourseHistory.slice(0, 5)" :key="item.id" class="history-item">
                    <div class="history-date">{{ item.date }}</div>
                    <div class="history-title">{{ item.title }}</div>
                    <div class="history-score">{{ item.score }}</div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div class="inspector-actions">
            <button type="button" class="btn" @click="onExport">导出报告</button>
            <button type="button" class="btn btn-primary" @click="onStartEvaluation">开始评估</button>
          </div>
        </aside>
      </div>

      <!-- Status Bar -->
      <footer class="statusline">
        <span class="status-dot"></span>
        <span>学习评估</span>
        <span class="sep">|</span>
        <span>课程数: {{ courseCards.length }}</span>
        <span class="sep">|</span>
        <span>整体评级: <strong>{{ evaluation.grade }}</strong></span>
        <span class="sep">|</span>
        <span>进步: {{ evaluation.progress }}%</span>
        <span class="statusline-right">掌握度 {{ evaluation.mastery }}%</span>
      </footer>
    </div>

    <!-- ─── Evaluation Progress Modal ─── -->
    <transition name="modal-fade">
      <div v-if="showEvalModal" class="modal-backdrop" @click.self="!evalRunning && (showEvalModal = false)">
        <div class="eval-modal">
          <div class="eval-modal-header">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <polygon points="5,3 19,12 5,21"/>
            </svg>
            {{ evalRunning ? '正在评估中…' : '评估完成！' }}
          </div>
          <div class="eval-modal-body">
            <div v-for="(step, idx) in evalSteps" :key="step" class="eval-step" :class="{
              'step-done': idx < evalStep,
              'step-active': idx === evalStep && evalRunning,
              'step-pending': idx > evalStep
            }">
              <div class="eval-step-icon">
                <svg v-if="idx < evalStep" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20,6 9,17 4,12"/></svg>
                <svg v-else-if="idx === evalStep && evalRunning" class="spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/></svg>
                <span v-else>{{ idx + 1 }}</span>
              </div>
              <span class="eval-step-label">{{ step }}</span>
            </div>
            <!-- Result summary -->
            <div v-if="!evalRunning" class="eval-result">
              <div class="eval-result-row">
                <span>整体掌握度</span>
                <strong style="color:#34C759">{{ evaluation.mastery }}%</strong>
              </div>
              <div class="eval-result-row">
                <span>本次进步</span>
                <strong :style="{ color: progressTrend > 0 ? '#34C759' : progressTrend < 0 ? '#FF3B30' : '#8E8E93' }">
                  {{ progressTrend > 0 ? '+' : '' }}{{ progressTrend !== 0 ? progressTrend + '%' : '首次评估' }}
                </strong>
              </div>
              <div class="eval-result-row">
                <span>综合评级</span>
                <strong>{{ evaluation.grade }}</strong>
              </div>
            </div>
          </div>
          <div class="eval-modal-footer">
            <button v-if="!evalRunning" type="button" class="btn btn-primary" @click="showEvalModal = false">确认</button>
            <button v-else type="button" class="btn" disabled>评估中…</button>
          </div>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { evaluationApi, exerciseApi, portraitApi, platformGatewayApi, warningApi, fusionEngineApi } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { buildEvaluationCourseCards, buildHistoryTrendSeries, groupMasteryHistoryByPoint } from '@/utils/evaluationWorkspace.js'
import { summarizeEvaluation } from '@/utils/viewModels'
import { buildMoocEvaluationSummary } from '@/utils/moocViewModels.js'
import { buildExerciseGenerationPayload } from '@/utils/teachingActions'
import { exportJsonReport } from '@/utils/reportExport'

const viewModes = [
  { label: '概览', value: 'overview' },
  { label: '课程', value: 'course' },
  { label: '趋势', value: 'trend' },
  { label: '跨课程分析', value: 'cross' },
]
const activeView = ref('overview')
const searchQuery = ref('')
const authStore = useAuthStore()
const isTeacher = computed(() => authStore.user?.role === 'teacher' || authStore.user?.role === 'admin')

const selectedDimension = ref('all')
const selectedCourse = ref(null)
const masteryHistorySourceType = ref('all')
const weakPoints = ref([])
const recommendedExercises = ref([])
const teacherWarnings = ref([])
const learningPath = ref([])

// Evaluation modal state
const showEvalModal = ref(false)
const evalRunning = ref(false)
const evalStep = ref(0)
const evalSteps = ['采集学习记录…', '分析知识点掌握…', '生成薄弱点报告…', '更新评估分数…', '完成！']
const masterySourceOptions = [
  { label: '全部来源', value: 'all' },
  { label: '作业批改', value: 'homework_review' },
  { label: '评估结果', value: 'evaluation_assess' },
]

// loading / error state
const loading = ref(true)
const loadError = ref(false)

// 是否有真实学习数据（后端 has_real_data 字段；null 表示尚未知晓）
const hasRealData = computed(() => {
  if (loading.value) return null
  if (evaluation.value.hasRealData === false) return false
  if (evaluation.value.hasRealData === true) return true
  if (courseCards.value.length > 0) return true
  if ((evaluation.value.totalKnowledgePoints ?? 0) > 0) return true
  return null
})

function createEmptyEvaluation() {
  return {
    mastery: 0,
    progress: 0,
    grade: '--',
    change: '0',
    history: [],
  }
}

const evaluation = ref(createEmptyEvaluation())

const courseCards = ref([])
const moocSummary = ref(buildMoocEvaluationSummary())

function parseHistoryScore(value) {
  const text = String(value ?? '').replace('%', '').replace('分', '').trim()
  const parsed = Number(text)
  return Number.isFinite(parsed) ? Math.max(0, Math.min(100, Math.round(parsed))) : null
}

function buildTrendSeries(historyItems = [], fallback = 0, maxPoints = 6) {
  return buildHistoryTrendSeries(historyItems, fallback, maxPoints)
}

const masteryHistory = computed(() => buildTrendSeries(evaluation.value.history, evaluation.value.mastery))
const progressHistory = computed(() => buildTrendSeries(evaluation.value.history, evaluation.value.progress))

function sparklinePoints(arr) {
  if (!arr || arr.length < 2) return ''
  const w = 80, h = 32, pad = 3
  const min = Math.min(...arr), max = Math.max(...arr)
  const range = max - min || 1
  return arr.map((v, i) => {
    const x = pad + (i / (arr.length - 1)) * (w - pad * 2)
    const y = h - pad - ((v - min) / range) * (h - pad * 2)
    return `${x.toFixed(1)},${y.toFixed(1)}`
  }).join(' ')
}

function sparklineArea(arr) {
  if (!arr || arr.length < 2) return ''
  const w = 80, h = 32, pad = 3
  const min = Math.min(...arr), max = Math.max(...arr)
  const range = max - min || 1
  const pts = arr.map((v, i) => {
    const x = pad + (i / (arr.length - 1)) * (w - pad * 2)
    const y = h - pad - ((v - min) / range) * (h - pad * 2)
    return `${x.toFixed(1)},${y.toFixed(1)}`
  })
  const firstX = (pad).toFixed(1)
  const lastX = (w - pad).toFixed(1)
  return `${firstX},${h} ${pts.join(' ')} ${lastX},${h}`
}

// DyGKT 7天预测轨迹折线图 (viewBox 0 0 70 18)
function trajectoryPoints7d(series) {
  if (!Array.isArray(series) || series.length === 0) return ''
  const w = 70, h = 18, pad = 1
  const min = Math.min(...series), max = Math.max(...series)
  const range = max - min || 1
  return series.map((v, i) => {
    const x = pad + (i / (series.length - 1 || 1)) * (w - pad * 2)
    const y = h - pad - ((v - min) / range) * (h - pad * 2)
    return `${x.toFixed(1)},${y.toFixed(1)}`
  }).join(' ')
}

function resetEvaluationWorkspace() {
  evaluation.value = createEmptyEvaluation()
  courseCards.value = []
  weakPoints.value = []
  recommendedExercises.value = []
  teacherWarnings.value = []
  learningPath.value = []
  moocSummary.value = buildMoocEvaluationSummary()
  selectedCourse.value = null
}

const dimensionChips = computed(() => [
  { label: '全部课程', value: 'all', color: '#007AFF', count: courseCards.value.length },
  ...courseCards.value.map(course => ({
    label: course.name,
    value: course.name,
    color: course.tone === 'tone-success' ? '#34C759' : course.tone === 'tone-warning' ? '#FF9500' : '#007AFF',
    count: course.progress + '%'
  }))
])

const filteredCourses = computed(() => {
  if (!searchQuery.value && selectedDimension.value === 'all') return courseCards.value
  return courseCards.value.filter(course => {
    const matchesSearch = !searchQuery.value ||
      course.name.toLowerCase().includes(searchQuery.value.toLowerCase()) ||
      course.summary.toLowerCase().includes(searchQuery.value.toLowerCase())
    const matchesDimension = selectedDimension.value === 'all' || course.name === selectedDimension.value
    return matchesSearch && matchesDimension
  })
})

const progressTrend = computed(() => {
  const raw = String(evaluation.value.change || '0').replace('%', '')
  const numeric = Number(raw)
  return Number.isFinite(numeric) ? numeric : 0
})

const activeViewLabel = computed(() => viewModes.find(v => v.value === activeView.value)?.label ?? '概览')

const courseDetailMasteryHistory = computed(() =>
  selectedCourse.value?.masteryHistory?.length
    ? selectedCourse.value.masteryHistory
    : buildTrendSeries(selectedCourse.value?.history, selectedCourse.value?.progress ?? 0)
)
const courseDetailProgressHistory = computed(() =>
  selectedCourse.value?.progressHistory?.length
    ? selectedCourse.value.progressHistory
    : buildTrendSeries(selectedCourse.value?.history, selectedCourse.value?.progress ?? 0)
)

// Weak points and recommendations scoped to selected course
const activeWeakPoints = computed(() =>
  selectedCourse.value?.weakPoints?.length ? selectedCourse.value.weakPoints : weakPoints.value
)
const activeRecommendations = computed(() =>
  selectedCourse.value?.recommendations?.length ? selectedCourse.value.recommendations : recommendedExercises.value
)
const activeLearningPath = computed(() =>
  selectedCourse.value?.path?.length ? selectedCourse.value.path : learningPath.value
)
const activeCourseHistory = computed(() =>
  selectedCourse.value?.history?.length ? selectedCourse.value.history : evaluation.value.history
)

async function loadEvaluationWorkspace() {
  const studentId = authStore.user?.id || 'default'
  const requests = [
    evaluationApi.summary(studentId),
    evaluationApi.history(studentId),
    portraitApi.get(studentId),
    portraitApi.weaknesses(studentId),
    exerciseApi.recommendations(studentId),
    portraitApi.learningPath(studentId),
    evaluationApi.masteryHistory(studentId, {
      limit: 200,
      ...(masteryHistorySourceType.value !== 'all' ? { source_type: masteryHistorySourceType.value } : {}),
    }),
    platformGatewayApi.moocSummary(),
  ]

  if (isTeacher.value) {
    requests.push(warningApi.list({ page: 1, page_size: 20 }))
  }

  const results = await Promise.allSettled(requests)
  const [summaryRes, historyRes, portraitRes, weaknessesRes, recommendationsRes, pathRes, masteryHistoryRes, moocRes, warningRes] = results
  loadError.value = results.some((result) => result.status === 'rejected')

  const nextEvaluation = summarizeEvaluation(
    summaryRes.status === 'fulfilled' ? summaryRes.value?.data : {},
    historyRes.status === 'fulfilled' ? historyRes.value?.data : {},
  )
  const nextWeakPoints = weaknessesRes.status === 'fulfilled'
    ? (weaknessesRes.value?.data?.weaknesses || [])
    : []
  const nextRecommendations = recommendationsRes.status === 'fulfilled'
    ? (recommendationsRes.value?.data?.recommendations || [])
    : []
  const nextLearningPath = pathRes.status === 'fulfilled'
    ? (pathRes.value?.data?.graph_steps || pathRes.value?.data?.steps || [])
    : []
  const nextPredictions = portraitRes.status === 'fulfilled'
    ? (portraitRes.value?.data?.knowledge_point_predictions || [])
    : []
  const masteryHistoryMap = masteryHistoryRes.status === 'fulfilled'
    ? groupMasteryHistoryByPoint(masteryHistoryRes.value?.data?.items || [])
    : {}

  evaluation.value = nextEvaluation
  weakPoints.value = nextWeakPoints
  recommendedExercises.value = nextRecommendations
  learningPath.value = nextLearningPath
  courseCards.value = buildEvaluationCourseCards({
    evaluation: nextEvaluation,
    weakPoints: nextWeakPoints,
    recommendations: nextRecommendations,
    learningPath: nextLearningPath,
    knowledgePointPredictions: nextPredictions,
    masteryHistory: masteryHistoryMap,
  })
  selectedCourse.value = courseCards.value[0] || null
  teacherWarnings.value = warningRes?.status === 'fulfilled'
    ? (warningRes.value?.data?.items || [])
    : []
  moocSummary.value = moocRes.status === 'fulfilled'
    ? buildMoocEvaluationSummary(moocRes.value?.data || {})
    : buildMoocEvaluationSummary()
}

function onStartEvaluation() {
  showEvalModal.value = true
  evalRunning.value = true
  evalStep.value = 0

  const tick = () => {
    if (evalStep.value < evalSteps.length - 1) {
      evalStep.value++
      setTimeout(tick, 700)
    } else {
      loadEvaluationWorkspace()
        .then(() => {
          ElMessage.success('已刷新最新评估结果')
        })
        .catch(() => {
          ElMessage.error('评估结果刷新失败')
        })
        .finally(() => {
          evalRunning.value = false
        })
    }
  }
  setTimeout(tick, 700)
}

function onExport() {
  exportJsonReport(`evaluation-${authStore.user?.id || 'student'}.json`, {
    evaluation: evaluation.value,
    weakPoints: weakPoints.value,
    recommendedExercises: recommendedExercises.value,
    teacherWarnings: teacherWarnings.value,
  })
  ElMessage.success('评估报告已导出')
}

function onAction(action) {
  const studentId = authStore.user?.id || 'default'
  const selectedCourseName = selectedCourse.value?.name && selectedCourse.value.name !== '综合评估'
    ? selectedCourse.value.name
    : ''
  if (action === '生成练习') {
    const payload = buildExerciseGenerationPayload(studentId, activeWeakPoints.value, 3, selectedCourseName)
    if (!payload.weak_points.length) {
      ElMessage.warning('当前没有可用于生成练习的薄弱点')
      return
    }
    exerciseApi.generate(payload).then(res => {
      const count = res?.data?.exercises?.length || payload.count
      ElMessage.success(`已生成 ${count} 道补救练习`)
    }).catch(() => ElMessage.error('生成练习失败'))
    return
  }
  if (action === '生成补救作业包') {
    exerciseApi.worksheet({
      student_id: studentId,
      count: 4,
      ...(selectedCourseName ? { course_name: selectedCourseName } : {}),
    }).then(res => {
      ElMessage.success(`已生成补救作业包，共 ${res?.data?.exercise_count || 0} 道题`)
    }).catch(() => ElMessage.error('补救作业包生成失败'))
    return
  }
  if (action === '回看错题') {
    ElMessage.info('请前往作业中心查看最近批改结果')
    return
  }
  ElMessage.info(`已记录动作：${action}`)
}

onMounted(async () => {
  loading.value = true
  try {
    await loadEvaluationWorkspace()
  } catch (e) {
    console.error('评估数据加载失败：', e)
    loadError.value = true
    resetEvaluationWorkspace()
  } finally {
    loading.value = false
  }
})

watch(masteryHistorySourceType, async () => {
  if (loading.value) return
  loading.value = true
  try {
    await loadEvaluationWorkspace()
  } catch (error) {
    console.error('掌握历史切换失败：', error)
  } finally {
    loading.value = false
  }
})

// ── 跨课程分析 ────────────────────────────────────────────────
const crossLoading = ref(false)
const crossData = ref(null)
const crossTransfer = ref([])
const crossError = ref(false)

const subjectPerformance = computed(() => crossData.value?.subject_performance || [])
const weakSubjects = computed(() => crossData.value?.weak_subjects || [])
const strongSubjects = computed(() => crossData.value?.strong_subjects || [])
const crossNote = computed(() => crossData.value?.cross_curriculum_note || '')

const maxSubjectScore = computed(() => {
  const scores = subjectPerformance.value.map(s => s.avg_score_pct || 0)
  return scores.length ? Math.max(...scores, 1) : 100
})

async function loadCrossCurriculum() {
  const studentId = authStore.user?.id || 'default'
  crossLoading.value = true
  crossError.value = false
  try {
    const [crossRes, transferRes] = await Promise.allSettled([
      fusionEngineApi.studentCrossCurriculum(studentId, 30),
      fusionEngineApi.transferOpportunities(studentId, 10),
    ])
    crossData.value = crossRes.status === 'fulfilled'
      ? (crossRes.value?.data || crossRes.value || null)
      : null
    crossTransfer.value = transferRes.status === 'fulfilled'
      ? (transferRes.value?.data?.transfer_opportunities || transferRes.value?.transfer_opportunities || [])
      : []
    if (crossRes.status === 'rejected' && transferRes.status === 'rejected') {
      crossError.value = true
    }
  } catch (err) {
    console.error('跨课程分析加载失败：', err)
    crossError.value = true
  } finally {
    crossLoading.value = false
  }
}

watch(activeView, (view) => {
  if (view === 'cross' && !crossData.value && !crossLoading.value) {
    loadCrossCurriculum()
  }
})
</script>

<style scoped>
/* ─── Page wrapper ─── */
.evaluation-page {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
  height: 100%;
  width: 100%;
}

/* ─── Loading / Error hint ─── */
.loading-hint {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--text-tertiary);
}

.error-hint { color: #e6a23c; }

.spin {
  width: 13px;
  height: 13px;
  animation: rotate 1s linear infinite;
}

@keyframes rotate {
  from { transform: rotate(0deg); }
  to   { transform: rotate(360deg); }
}

/* ─── Skeleton screens ─── */
@keyframes shimmer {
  0%   { background-position: -400px 0; }
  100% { background-position: 400px 0; }
}

.skeleton-card,
.skeleton-course,
.skeleton-section {
  background: linear-gradient(90deg, #ebebeb 25%, #f5f5f5 50%, #ebebeb 75%);
  background-size: 800px 100%;
  animation: shimmer 1.4s ease-in-out infinite;
  border-radius: 8px;
}

.skeleton-overview {
  display: grid;
  grid-template-columns: 1fr 1fr auto auto;
  gap: 12px;
  margin-bottom: 20px;
}

.skeleton-card { height: 90px; }
.skeleton-card-sm { width: 90px; height: 90px; }

.skeleton-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-bottom: 20px;
}

.skeleton-course { height: 110px; }

.skeleton-section { height: 120px; }

/* ─── Design tokens ─── */
.app-workspace {
  --bg-window: #f5f5f5;
  --bg-content: #ffffff;
  --bg-panel: rgba(255,255,255,0.75);
  --bg-panel-solid: #ffffff;
  --bg-sidebar: rgba(248,249,250,0.92);
  --border: rgba(0,0,0,0.06);
  --border-strong: rgba(0,0,0,0.12);
  --text: #333333;
  --text-secondary: #666666;
  --text-tertiary: #999999;
  --accent: #409eff;
  --accent-soft: rgba(64,158,255,0.10);
  --green: #67c23a;
  --orange: #e6a23c;
  --red: #f56c6c;
  --shadow-card: 0 2px 12px 0 rgba(0,0,0,0.05);
  --radius: 8px;
  --radius-sm: 4px;
}

.app-workspace {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: 100%;
  background: var(--bg-window);
  overflow: hidden;
  font-family: var(--font-ui);
  font-size: 14px;
  color: var(--text);
}

/* ─── Toolbar ─── */
.toolbar {
  height: 42px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 12px;
  background: linear-gradient(180deg, #ebebed 0%, #e2e2e6 100%);
  border-bottom: 1px solid var(--border);
}

.segmented {
  display: inline-flex;
  background: rgba(0,0,0,0.07);
  border-radius: 7px;
  padding: 2px;
  box-shadow: inset 0 1px 2px rgba(0,0,0,0.06);
}

.segmented button {
  border: none;
  background: transparent;
  font-family: inherit;
  font-size: 11px;
  font-weight: 500;
  color: var(--text-secondary);
  padding: 4px 13px;
  border-radius: 5px;
  cursor: pointer;
  transition: background 0.13s, color 0.13s;
}

.segmented button[aria-pressed="true"] {
  background: var(--bg-panel-solid);
  color: var(--text);
  box-shadow: 0 1px 3px rgba(0,0,0,0.10);
}

.segmented button:hover:not([aria-pressed="true"]) {
  background: rgba(0,0,0,0.04);
}

.toolbar-spacer { flex: 1; }

.search-field {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 180px;
  max-width: 260px;
  padding: 5px 10px;
  background: rgba(255,255,255,0.88);
  border: 1px solid var(--border-strong);
  border-radius: 7px;
  box-shadow: inset 0 1px 1px rgba(0,0,0,0.04);
}

.search-field:focus-within {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}

.search-field input {
  flex: 1;
  border: none;
  outline: none;
  background: transparent;
  font-family: inherit;
  font-size: 12px;
  color: var(--text);
}

.search-field input::placeholder { color: var(--text-tertiary); }
.search-field svg { width: 14px; height: 14px; color: var(--text-tertiary); flex-shrink: 0; }

.tb-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 11px;
  font-size: 11px;
  font-weight: 500;
  color: var(--text-secondary);
  background: rgba(255,255,255,0.6);
  border: 1px solid var(--border);
  border-radius: 7px;
  cursor: pointer;
  transition: background 0.13s, border-color 0.13s;
  font-family: inherit;
}

.tb-btn:hover {
  background: #fff;
  border-color: var(--border-strong);
}

.tb-btn.tb-primary {
  background: linear-gradient(180deg, #4da2ff 0%, #007aff 100%);
  color: #fff;
  border-color: rgba(0,122,255,0.4);
}

.tb-btn.tb-primary:hover {
  background: linear-gradient(180deg, #5babff 0%, #1a8cff 100%);
}

.tb-btn svg { width: 13px; height: 13px; }

/* ─── Split Root ─── */
.split-root {
  flex: 1;
  display: flex;
  min-height: 0;
  background: var(--bg-content);
}

/* ─── Sidebar ─── */
.sidebar {
  width: 210px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: hidden;
  background: var(--bg-sidebar);
  border-right: 1px solid var(--border);
  backdrop-filter: blur(16px);
}

.sidebar-header {
  padding: 14px 12px 6px;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--text-tertiary);
  text-transform: uppercase;
}

.filter-list {
  padding: 0 8px 8px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  overflow-y: auto;
  flex: 1;
}

.filter-chip {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 10px;
  border-radius: 7px;
  font-size: 12px;
  color: var(--text-secondary);
  cursor: pointer;
  border: 1px solid transparent;
  transition: background 0.12s, color 0.12s;
  background: transparent;
  font-family: inherit;
  text-align: left;
}

.filter-chip:hover { background: rgba(0,0,0,0.05); color: var(--text); }

.filter-chip.active {
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 600;
  border-color: rgba(0,122,255,0.15);
}

.chip-label { flex: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.filter-chip .count {
  font-size: 10px;
  color: var(--text-tertiary);
  font-variant-numeric: tabular-nums;
  flex-shrink: 0;
}

.filter-chip.active .count { color: var(--accent); opacity: 0.85; }

.chip-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
}

/* Sidebar stats section */
.sidebar-stats {
  border-top: 1px solid var(--border);
  padding: 12px;
}

.sidebar-stat-card {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.stat-ring-wrap {
  position: relative;
  width: 44px;
  height: 44px;
  flex-shrink: 0;
}

.stat-ring { width: 44px; height: 44px; transform: rotate(-90deg); }

.ring-bg { stroke: rgba(0,0,0,0.08); }
.ring-fill { transition: stroke-dashoffset 0.5s ease; stroke-linecap: round; }
.ring-green { stroke: #34C759; }
.ring-blue  { stroke: #007AFF; }
.ring-orange { stroke: #FF9500; }

.ring-label {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 10px;
  font-weight: 700;
  color: var(--text);
}

.stat-card-info { }
.stat-card-name { font-size: 12px; font-weight: 600; color: var(--text); }
.stat-card-sub  { font-size: 10px; color: var(--text-tertiary); margin-top: 1px; }

.sidebar-footer {
  font-size: 11px;
  color: var(--text-tertiary);
}

.stat-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  padding: 4px 0;
}

.stat-row strong {
  font-size: 14px;
  font-weight: 700;
  color: var(--text);
  font-variant-numeric: tabular-nums;
}

.grade-badge  { color: #34C759 !important; }
.trend-up     { color: #34C759 !important; }
.trend-down   { color: #FF3B30 !important; }

/* ─── Canvas Pane ─── */
.canvas-pane {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  background: var(--bg-content);
}

.canvas-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  border-bottom: 1px solid var(--border);
  background: rgba(255,255,255,0.55);
  flex-shrink: 0;
  backdrop-filter: blur(8px);
}

.canvas-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
}

.canvas-toolbar-right {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 10px;
}

.hint {
  font-size: 11px;
  color: var(--text-tertiary);
}

.canvas-body {
  flex: 1;
  min-height: 0;
  position: relative;
  overflow-y: auto;
  padding: 16px;
}

.canvas-grid {
  position: absolute;
  inset: 0;
  background-image: radial-gradient(circle at 1px 1px, rgba(0,0,0,0.05) 1px, transparent 0);
  background-size: 20px 20px;
  opacity: 0.6;
  pointer-events: none;
}

/* ─── Metric Overview ─── */
.metric-overview {
  display: grid;
  grid-template-columns: 1fr 1fr auto auto;
  gap: 12px;
  margin-bottom: 20px;
  position: relative;
  z-index: 1;
}

.overview-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  background: var(--bg-panel-solid);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  box-shadow: var(--shadow-card);
}

.overview-icon {
  width: 44px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--icon-bg);
  border-radius: 10px;
  color: var(--icon-color);
  flex-shrink: 0;
}

.overview-icon svg { width: 22px; height: 22px; }

.overview-main { flex: 1; min-width: 0; }

.overview-value {
  font-size: 26px;
  font-weight: 700;
  color: var(--text);
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
}

.overview-label {
  font-size: 11px;
  color: var(--text-secondary);
  margin-top: 2px;
}

.overview-bar {
  width: 100%;
  height: 4px;
  background: rgba(0,0,0,0.06);
  border-radius: 2px;
  overflow: hidden;
  margin-top: 8px;
}

.overview-bar-fill {
  height: 100%;
  border-radius: 2px;
  transition: width 0.5s ease;
}

.overview-sparkline {
  width: 80px;
  height: 32px;
  flex-shrink: 0;
  opacity: 0.85;
}

.overview-sparkline svg {
  width: 80px;
  height: 32px;
}

/* Small stat cards */
.overview-card-sm {
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
  padding: 12px 14px;
  min-width: 80px;
}

.stat-pill {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.stat-pill svg { width: 16px; height: 16px; }

.stat-pill-green { background: rgba(52,199,89,0.12); color: #34C759; }
.stat-pill-orange { background: rgba(255,149,0,0.12); color: #FF9500; }

.overview-value-sm {
  font-size: 20px;
  font-weight: 700;
  color: var(--text);
  font-variant-numeric: tabular-nums;
  line-height: 1;
}

/* ─── Section headers ─── */
.section-header-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
  position: relative;
  z-index: 1;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-family: var(--font-ui);
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  margin: 0;
}

.section-title svg { width: 15px; height: 15px; color: var(--accent); }

.section-count {
  margin-left: auto;
  font-size: 11px;
  color: var(--text-tertiary);
  background: rgba(0,0,0,0.05);
  padding: 2px 8px;
  border-radius: 20px;
}

/* ─── Course Grid ─── */
.course-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 12px;
  margin-bottom: 20px;
  position: relative;
  z-index: 1;
}

.course-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px;
  background: var(--bg-panel-solid);
  border: 1.5px solid var(--border);
  border-radius: var(--radius);
  box-shadow: var(--shadow-card);
  cursor: pointer;
  font-family: inherit;
  text-align: left;
  transition: border-color 0.15s, box-shadow 0.15s, transform 0.15s;
  animation: fadeSlideIn 0.3s ease backwards;
}

@keyframes fadeSlideIn {
  from { opacity: 0; transform: translateY(10px); }
  to   { opacity: 1; transform: translateY(0); }
}

.course-card:hover {
  border-color: rgba(0,122,255,0.28);
  box-shadow: 0 4px 16px rgba(0,0,0,0.10);
  transform: translateY(-2px);
}

.course-card.active {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}

.course-card-top {
  display: flex;
  align-items: center;
  gap: 10px;
}

.course-icon-wrap {
  width: 36px;
  height: 36px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.course-icon-wrap svg { width: 18px; height: 18px; }

.course-icon-wrap.tone-success { background: rgba(52,199,89,0.12);  color: #34C759; }
.course-icon-wrap.tone-warning { background: rgba(255,149,0,0.12);  color: #FF9500; }
.course-icon-wrap.tone-info    { background: rgba(0,122,255,0.12);   color: #007AFF; }

.course-card-title-area {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.course-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.course-grade {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 6px;
  flex-shrink: 0;
}

.tone-success { color: #34C759; background: rgba(52,199,89,0.13); }
.tone-warning { color: #FF9500; background: rgba(255,149,0,0.13); }
.tone-info    { color: #007AFF; background: rgba(0,122,255,0.13); }

.course-summary {
  font-size: 11px;
  color: var(--text-secondary);
  line-height: 1.5;
  margin: 0;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.course-progress-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.progress-bar {
  flex: 1;
  height: 4px;
  background: rgba(0,0,0,0.07);
  border-radius: 2px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  border-radius: 2px;
  transition: width 0.4s ease;
}

.progress-pct {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-secondary);
  font-variant-numeric: tabular-nums;
  flex-shrink: 0;
  width: 32px;
  text-align: right;
}

/* ─── Insights Section ─── */
.insights-section {
  background: var(--bg-panel-solid);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 14px 16px;
  position: relative;
  z-index: 1;
  box-shadow: var(--shadow-card);
}

.insights-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.insight-item {
  display: flex;
  gap: 12px;
  align-items: flex-start;
}

.insight-icon {
  width: 34px;
  height: 34px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 9px;
  flex-shrink: 0;
}

.insight-icon svg { width: 17px; height: 17px; }
.insight-icon.up   { background: rgba(52,199,89,0.12); color: #34C759; }
.insight-icon.info { background: rgba(0,122,255,0.12); color: #007AFF; }

.insight-content h4 {
  font-size: 12px;
  font-weight: 600;
  color: var(--text);
  margin: 0 0 3px;
}

.insight-content p {
  font-size: 11px;
  color: var(--text-secondary);
  line-height: 1.5;
  margin: 0;
}

/* Weak list */
.weak-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.weak-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  background: rgba(0,0,0,0.02);
  border: 1px solid var(--border);
}

.weak-index {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: rgba(255,149,0,0.12);
  color: #FF9500;
  font-size: 10px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.weak-body { flex: 1; min-width: 0; }

.weak-name {
  font-size: 12px;
  font-weight: 600;
  color: var(--text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.weak-meta {
  font-size: 10px;
  color: var(--text-tertiary);
  margin-top: 2px;
}

.weak-bar-wrap { width: 60px; flex-shrink: 0; }

.weak-bar {
  height: 4px;
  background: rgba(0,0,0,0.06);
  border-radius: 2px;
  overflow: hidden;
}

.weak-bar-fill {
  height: 100%;
  background: #FF9500;
  border-radius: 2px;
  transition: width 0.4s ease;
}

/* Empty state */
.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 16px;
  color: var(--text-tertiary);
  font-size: 12px;
}

.empty-state svg { width: 20px; height: 20px; opacity: 0.5; }

/* ─── No-data onboarding panel ─── */
.no-data-onboarding {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 48px 32px 40px;
  max-width: 560px;
  margin: 0 auto;
  text-align: center;
}
.no-data-icon {
  width: 80px; height: 80px;
  border-radius: 50%;
  background: var(--glass-bg, rgba(99,102,241,0.06));
  border: 1px solid var(--glass-border, rgba(99,102,241,0.12));
  display: flex; align-items: center; justify-content: center;
  margin-bottom: 20px;
  color: var(--text-tertiary);
}
.no-data-icon svg { width: 40px; height: 40px; }
.no-data-title {
  font-size: 17px; font-weight: 700;
  color: var(--text-primary); margin: 0 0 10px;
}
.no-data-desc {
  font-size: 13px; line-height: 1.7;
  color: var(--text-secondary); margin: 0 0 28px;
}
.no-data-steps {
  display: flex; flex-direction: column; gap: 12px;
  width: 100%; text-align: left;
}
.no-data-step {
  display: flex; align-items: flex-start; gap: 14px;
  padding: 14px 16px;
  background: var(--glass-bg, rgba(0,0,0,0.03));
  border: 1px solid var(--glass-border, rgba(0,0,0,0.07));
  border-radius: 10px;
  transition: border-color .15s, box-shadow .15s;
}
.no-data-step:hover {
  border-color: rgba(99,102,241,0.25);
  box-shadow: 0 2px 8px rgba(99,102,241,0.08);
}
.step-num {
  flex-shrink: 0;
  width: 26px; height: 26px;
  border-radius: 50%;
  background: rgba(99,102,241,0.1);
  color: #6366f1;
  font-size: 12px; font-weight: 700;
  display: flex; align-items: center; justify-content: center;
  margin-top: 1px;
}
.step-body { flex: 1; min-width: 0; }
.step-title {
  font-size: 13px; font-weight: 600;
  color: var(--text-primary); margin-bottom: 4px;
}
.step-desc {
  font-size: 12px; color: var(--text-tertiary);
  line-height: 1.6; margin-bottom: 8px;
}
.step-link {
  display: inline-flex; align-items: center; gap: 5px;
  font-size: 12px; font-weight: 600;
  color: #6366f1; background: none; border: none;
  cursor: pointer; padding: 0;
  transition: opacity .15s;
}
.step-link:hover { opacity: .75; }
.step-link svg { width: 13px; height: 13px; }

/* ─── Inspector ─── */
.inspector {
  width: 296px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: rgba(250,250,252,0.94);
  border-left: 1px solid var(--border);
  backdrop-filter: blur(14px);
  overflow: hidden;
}

.inspector-header {
  padding: 13px 14px 8px;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--text-tertiary);
  text-transform: uppercase;
  flex-shrink: 0;
  border-bottom: 1px solid var(--border);
}

.inspector-body {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
}

.inspector-empty {
  min-height: 220px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  text-align: center;
  color: var(--text-tertiary);
  padding: 24px;
}

.empty-icon-wrap {
  width: 52px;
  height: 52px;
  border-radius: 14px;
  background: rgba(0,0,0,0.04);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 4px;
}

.empty-icon-wrap svg { width: 28px; height: 28px; opacity: 0.4; }
.inspector-empty h4 { font-size: 13px; font-weight: 600; color: var(--text-secondary); margin: 0; }
.inspector-empty p  { font-size: 12px; line-height: 1.5; margin: 0; }

/* Detail Hero */
.detail-hero {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
  padding: 12px;
  background: rgba(0,0,0,0.02);
  border: 1px solid var(--border);
  border-radius: var(--radius);
}

.detail-hero-icon {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.detail-hero-icon svg { width: 20px; height: 20px; }

.detail-hero-icon.tone-success { background: rgba(52,199,89,0.12);  color: #34C759; }
.detail-hero-icon.tone-warning { background: rgba(255,149,0,0.12);  color: #FF9500; }
.detail-hero-icon.tone-info    { background: rgba(0,122,255,0.12);   color: #007AFF; }

.detail-hero-name {
  font-size: 13px;
  font-weight: 700;
  color: var(--text);
}

.detail-hero-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 4px;
}

.detail-progress-badge {
  font-size: 10px;
  color: var(--text-tertiary);
  background: rgba(0,0,0,0.05);
  padding: 2px 7px;
  border-radius: 6px;
}

/* Detail progress ring */
.detail-ring-row {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 14px;
  padding: 12px 0;
  margin-bottom: 12px;
}

.detail-ring {
  width: 80px;
  height: 80px;
  transform: rotate(-90deg);
  flex-shrink: 0;
}

.detail-ring-label { text-align: center; }
.detail-ring-pct { font-size: 22px; font-weight: 700; color: var(--text); font-variant-numeric: tabular-nums; }
.detail-ring-sub { font-size: 11px; color: var(--text-tertiary); margin-top: 2px; }

/* Group boxes */
.group-box {
  background: var(--bg-panel-solid);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  padding: 10px 12px;
  margin-bottom: 10px;
}

.group-box h5 {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--text-tertiary);
  text-transform: uppercase;
  margin: 0 0 8px;
}

.group-box .row {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  padding: 3px 0;
  color: var(--text-secondary);
}

.group-box .row span:last-child {
  color: var(--text);
  font-weight: 500;
}

.analysis-text {
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.55;
  margin: 0;
}

/* Action grid */
.action-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
}

.action-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  font-size: 11px;
  font-family: inherit;
  color: var(--accent);
  background: var(--accent-soft);
  border: 1px solid rgba(0,122,255,0.12);
  border-radius: 7px;
  cursor: pointer;
  transition: background 0.12s;
  text-align: left;
}

.action-btn:hover { background: rgba(0,122,255,0.16); }
.action-btn svg { width: 14px; height: 14px; flex-shrink: 0; }

.action-btn-primary {
  grid-column: 1 / -1;
  justify-content: center;
  background: linear-gradient(180deg, #4da2ff 0%, #007aff 100%);
  color: #fff;
  border-color: rgba(0,122,255,0.4);
  font-weight: 600;
}

.action-btn-primary:hover { background: linear-gradient(180deg, #5babff 0%, #1a8cff 100%); }

/* History list */
.history-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.history-item {
  display: grid;
  grid-template-columns: auto 1fr auto;
  gap: 8px;
  align-items: center;
  padding: 5px 0;
  border-bottom: 1px solid var(--border);
}

.history-item:last-child { border-bottom: none; }

.history-date {
  font-size: 10px;
  color: var(--text-tertiary);
  font-variant-numeric: tabular-nums;
}

.history-title {
  font-size: 11px;
  color: var(--text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.history-score {
  font-size: 11px;
  font-weight: 600;
  color: var(--text);
}

.ex-difficulty-badge {
  font-size: 10px;
  color: var(--accent);
  background: var(--accent-soft);
  padding: 1px 6px;
  border-radius: 4px;
  flex-shrink: 0;
}

/* Path list */
.path-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.path-item {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}

.path-step {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 10px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 1px;
}

.path-title  { font-size: 12px; font-weight: 500; color: var(--text); }
.path-reason { font-size: 11px; color: var(--text-tertiary); margin-top: 2px; line-height: 1.4; }

.no-history {
  font-size: 12px;
  color: var(--text-tertiary);
  text-align: center;
  padding: 10px;
}

/* Inspector actions */
.inspector-actions {
  padding: 10px 12px;
  border-top: 1px solid var(--border);
  display: flex;
  gap: 8px;
  flex-shrink: 0;
  background: rgba(255,255,255,0.5);
}

.btn {
  flex: 1;
  font-family: inherit;
  font-size: 12px;
  font-weight: 500;
  padding: 7px 10px;
  border-radius: 7px;
  border: 1px solid var(--border-strong);
  background: linear-gradient(180deg, #fff 0%, #f0f0f2 100%);
  color: var(--text);
  cursor: pointer;
  transition: filter 0.12s;
}

.btn:hover  { filter: brightness(1.02); }
.btn:active { filter: brightness(0.97); }

.btn-primary {
  border-color: rgba(0,122,255,0.4);
  background: linear-gradient(180deg, #4da2ff 0%, #007aff 100%);
  color: #fff;
}

/* ─── Status Bar ─── */
.statusline {
  height: 24px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 0;
  padding: 0 12px;
  font-size: 11px;
  color: var(--text-tertiary);
  background: linear-gradient(180deg, #e4e4e8 0%, #dcdce0 100%);
  border-top: 1px solid var(--border);
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #34C759;
  margin-right: 8px;
  box-shadow: 0 0 4px rgba(52,199,89,0.5);
}

.statusline .sep { margin: 0 8px; opacity: 0.4; }

.statusline-right {
  margin-left: auto;
  font-variant-numeric: tabular-nums;
}

/* ─── Responsive ─── */

/* 大屏 → 压缩 inspector */
@media (max-width: 1280px) {
  .inspector { width: 260px; }
}

/* 笔记本屏幕 */
@media (max-width: 1100px) {
  .metric-overview { grid-template-columns: 1fr 1fr; }
  .overview-card-sm { display: none; }
  .inspector { width: 240px; }
  .sidebar   { width: 188px; }
}

/* 平板横屏 */
@media (max-width: 900px) {
  .inspector { width: 0; min-width: 0; overflow: hidden; border-left: none; padding: 0; }
  .sidebar   { width: 160px; }
  .metric-overview { grid-template-columns: 1fr; }
  .overview-sparkline { display: none; }
  .course-grid { grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); }
  .inspector-actions { display: none; }
}

/* 平板竖屏 / 大手机 */
@media (max-width: 720px) {
  .app-workspace { height: auto; min-height: 100dvh; }
  .toolbar { -webkit-app-region: no-drag; padding: 0 12px; height: 44px; gap: 8px; }
  .toolbar-title { display: none; }
  .toolbar-spacer { display: none; }
  .search-field { display: none; }
  .split-root { flex-direction: column; height: auto; overflow: visible; }
  .sidebar {
    width: 100%; height: auto;
    border-right: none;
    border-bottom: 1px solid var(--border);
    display: flex; flex-direction: row; flex-wrap: wrap;
    gap: 6px; padding: 8px 12px;
    overflow-x: auto;
  }
  .sidebar-header { display: none; }
  .sidebar .filter-list { display: flex; flex-direction: row; gap: 4px; padding: 0; }
  .sidebar .sidebar-stats { display: none; }
  .canvas-pane { min-height: 50vh; overflow: auto; }
  .canvas-toolbar { position: sticky; top: 0; z-index: 10; }
  .inspector { display: none; }
  .statusline { font-size: 10px; gap: 8px; padding: 0 10px; }
  .metric-overview { grid-template-columns: 1fr; gap: 8px; }
  .course-grid { grid-template-columns: 1fr; }
}

/* 小手机 */
@media (max-width: 480px) {
  .toolbar { padding: 0 8px; }
  .overview-card { padding: 12px; }
  .canvas-grid { padding: 8px 8px 40px; gap: 8px; }
  .course-card { padding: 12px; }
  .insights-section { padding: 10px 12px; }
  .section-title { font-size: 11px; }
}

/* ─── Topic Tags ─── */
.topic-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 2px;
}

.topic-tag {
  font-size: 10px;
  font-weight: 500;
  padding: 3px 8px;
  border-radius: 20px;
  border: 1px solid transparent;
}

.topic-tag-ok {
  background: rgba(52,199,89,0.10);
  color: #34C759;
  border-color: rgba(52,199,89,0.2);
}

.topic-tag-weak {
  background: rgba(255,149,0,0.10);
  color: #FF9500;
  border-color: rgba(255,149,0,0.2);
}

/* ─── Detail ring sparkline ─── */
.detail-ring-sparkline {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
}

.detail-ring-sparkline svg {
  width: 70px;
  height: 28px;
  border-radius: 4px;
  overflow: visible;
}

.sparkline-label {
  font-size: 9px;
  color: var(--text-tertiary);
}

/* DyGKT 7天预测折线图（虚线风格） */
.dygkt-forecast { opacity: 0.85; }

/* 课程卡片预测行 */
.dygkt-prediction {
  display: flex; align-items: center; gap: 5px;
  font-size: 11px; color: #6366f1;
  margin-top: 2px;
}
.pred-label {
  font-size: 9px; font-weight: 700; letter-spacing: 0.3px;
  padding: 1px 5px; background: rgba(99,102,241,0.12);
  color: #6366f1; border-radius: 4px;
}
.course-trajectory {
  margin-top: 4px;
}
.trajectory-svg {
  width: 70px; height: 18px; overflow: visible;
}

/* 趋势颜色 */
.trend-up   { color: #16a34a; font-weight: 600; }
.trend-down { color: #dc2626; font-weight: 600; }
.trend-stable { color: var(--text-tertiary); }
.trend-up-text   { color: #16a34a; }
.trend-down-text { color: #dc2626; }

/* 算法徽章 */
.algo-badge {
  font-size: 10px; padding: 1px 6px;
  background: rgba(99,102,241,0.1); color: #6366f1;
  border-radius: 4px; font-weight: 600; letter-spacing: 0.3px;
}

/* ─── Evaluation Modal ─── */
.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.35);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
}

.eval-modal {
  width: 340px;
  background: #fff;
  border-radius: 14px;
  box-shadow: 0 20px 60px rgba(0,0,0,0.20), 0 4px 16px rgba(0,0,0,0.08);
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.eval-modal-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 16px 18px;
  font-size: 14px;
  font-weight: 700;
  color: var(--text);
  background: linear-gradient(180deg, #f5f5f7 0%, #ebebed 100%);
  border-bottom: 1px solid var(--border);
}

.eval-modal-header svg {
  width: 16px;
  height: 16px;
  color: var(--accent);
}

.eval-modal-body {
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.eval-step {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 8px;
  transition: background 0.2s;
}

.eval-step.step-done   { background: rgba(52,199,89,0.07); }
.eval-step.step-active { background: rgba(0,122,255,0.07); }
.eval-step.step-pending{ opacity: 0.4; }

.eval-step-icon {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 10px;
  font-weight: 700;
  flex-shrink: 0;
}

.step-done .eval-step-icon   { background: rgba(52,199,89,0.15); color: #34C759; }
.step-active .eval-step-icon { background: rgba(0,122,255,0.12); color: #007AFF; }
.step-pending .eval-step-icon{ background: rgba(0,0,0,0.06); color: var(--text-tertiary); }

.eval-step-icon svg { width: 13px; height: 13px; }

.eval-step-label {
  font-size: 12px;
  color: var(--text-secondary);
}

.step-done .eval-step-label   { color: #34C759; font-weight: 500; }
.step-active .eval-step-label { color: var(--text); font-weight: 600; }

.eval-result {
  margin-top: 6px;
  padding: 12px;
  background: rgba(0,0,0,0.02);
  border: 1px solid var(--border);
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.eval-result-row {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: var(--text-secondary);
}

.eval-result-row strong {
  font-size: 14px;
  font-weight: 700;
}

.eval-modal-footer {
  padding: 12px 18px;
  border-top: 1px solid var(--border);
  display: flex;
  justify-content: flex-end;
  background: rgba(255,255,255,0.5);
}

/* Modal transition */
.modal-fade-enter-active,
.modal-fade-leave-active {
  transition: opacity 0.2s ease;
}

.modal-fade-enter-from,
.modal-fade-leave-to {
  opacity: 0;
}

.modal-fade-enter-active .eval-modal,
.modal-fade-leave-active .eval-modal {
  transition: transform 0.2s ease, opacity 0.2s ease;
}

.modal-fade-enter-from .eval-modal,
.modal-fade-leave-to .eval-modal {
  transform: scale(0.92) translateY(10px);
  opacity: 0;
}

/* ─── 跨课程分析 ─── */
.cross-loading {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 24px 0;
  color: var(--text-tertiary);
  font-size: 12px;
}

.cross-bar-section { margin-bottom: 0; }

.cross-bar-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.cross-bar-item {
  display: grid;
  grid-template-columns: 100px 1fr 44px 44px;
  gap: 8px;
  align-items: center;
}

.cross-bar-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cross-bar-track {
  height: 8px;
  background: rgba(0,0,0,0.06);
  border-radius: 4px;
  overflow: hidden;
}

.cross-bar-fill {
  height: 100%;
  border-radius: 4px;
  transition: width 0.4s ease;
}

.fill-green  { background: linear-gradient(90deg, #34C759, #22a745); }
.fill-blue   { background: linear-gradient(90deg, #007AFF, #409cff); }
.fill-orange { background: linear-gradient(90deg, #FF9500, #e68900); }

.cross-bar-pct {
  font-size: 11px;
  font-weight: 700;
  color: var(--text);
  font-variant-numeric: tabular-nums;
  text-align: right;
}

.cross-bar-events {
  font-size: 10px;
  color: var(--text-tertiary);
  text-align: right;
}

/* Subject chips */
.cross-subject-chips {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.cross-chip-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.cross-chip-group-label {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--text-tertiary);
}

.cross-chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.cross-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 12px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 600;
  border: 1px solid transparent;
}

.cross-chip-strong {
  background: rgba(52,199,89,0.10);
  color: #16a34a;
  border-color: rgba(52,199,89,0.20);
}

.cross-chip-weak {
  background: rgba(255,149,0,0.10);
  color: #d97706;
  border-color: rgba(255,149,0,0.20);
}

/* Cross note */
.cross-note {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  margin-top: 12px;
  padding: 10px 12px;
  background: rgba(0,122,255,0.05);
  border: 1px solid rgba(0,122,255,0.10);
  border-radius: var(--radius-sm, 6px);
}

.cross-note svg {
  width: 14px;
  height: 14px;
  flex-shrink: 0;
  color: var(--accent, #007AFF);
  margin-top: 1px;
}

.cross-note p {
  margin: 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--text-secondary);
}

/* Transfer opportunities */
.cross-transfer-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.cross-transfer-item {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  padding: 10px 12px;
  border-radius: var(--radius-sm, 6px);
  border: 1px solid var(--border, rgba(0,0,0,0.06));
  background: rgba(0,0,0,0.01);
  transition: background 0.12s;
}

.cross-transfer-item:hover { background: rgba(0,122,255,0.03); }

.ct-icon {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: rgba(0,122,255,0.10);
  color: #007AFF;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.ct-icon svg { width: 15px; height: 15px; }

.ct-body { flex: 1; min-width: 0; }

.ct-text {
  margin: 0 0 6px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--text-secondary);
}

.ct-text strong { color: var(--text); }

.ct-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}

.ct-relation {
  font-size: 10px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 20px;
  background: rgba(0,122,255,0.10);
  color: #007AFF;
}

.ct-strength {
  font-size: 10px;
  color: var(--text-tertiary);
}

.ct-suggestion {
  margin: 0;
  font-size: 11px;
  line-height: 1.5;
  color: var(--text-tertiary);
  font-style: italic;
}

/* Neutral insight icon */
.insight-icon.neutral {
  background: rgba(0,0,0,0.06);
  color: var(--text-tertiary);
}
</style>
