<template>
  <div class="portrait-page">
    <!-- macOS Window Card -->
    <div class="mac-window" role="application" aria-label="学习画像">

      <!-- Title Bar -->
      <header class="titlebar">
        <div class="titlebar-title">学习画像 — PORTRAIT WORKSPACE</div>
        <span class="titlebar-hint">多维度能力与风险评估</span>
      </header>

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

        <button type="button" class="tb-btn" title="刷新数据" @click="onRefresh">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M23 4v6h-6"/><path d="M20.49 15a9 9 0 11-2.12-9.36L23 10"/>
          </svg>
          刷新
        </button>

        <div class="toolbar-spacer"></div>

        <!-- Search -->
        <div class="search-field">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/>
          </svg>
          <input
            v-model="searchQuery"
            type="search"
            placeholder="搜索画像…"
            autocomplete="off"
          />
        </div>
      </div>

      <!-- Main Content: 全景画像 or 三栏视图 -->
      <!-- 全景视图 -->
      <div v-if="activeView === 'panoramic'" class="panoramic-root">
        <!-- 无真实数据：引导空态 -->
        <div
          v-if="!panoramicLoading && panoramicViewModel.hasRealData === false"
          class="portrait-no-data"
        >
          <div class="portrait-no-data-icon">
            <svg viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="1.5">
              <circle cx="32" cy="32" r="28" stroke-opacity=".2"/>
              <path d="M22 32c0-5.523 4.477-10 10-10s10 4.477 10 10" stroke-linecap="round"/>
              <path d="M26 44h12M32 42v4" stroke-linecap="round"/>
            </svg>
          </div>
          <h3 class="portrait-no-data-title">暂无学习画像数据</h3>
          <p class="portrait-no-data-desc">
            画像基于您的真实学习记录生成，目前还没有足够的数据。<br>
            以下任意一项操作后将自动生成画像：
          </p>
          <div class="portrait-no-data-actions">
            <button class="portrait-action-btn" @click="$router.push('/integrations')">
              <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8">
                <path d="M10 2a8 8 0 100 16A8 8 0 0010 2z" stroke-opacity=".3"/>
                <path d="M10 6v4l3 3" stroke-linecap="round"/>
              </svg>
              同步超星 / MOOC 平台
            </button>
            <button class="portrait-action-btn" @click="$router.push('/homework')">
              <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8">
                <path d="M4 17.5A1.5 1.5 0 015.5 16H16" stroke-linecap="round"/>
                <path d="M5.5 2H16v16H5.5A1.5 1.5 0 014 16.5v-13A1.5 1.5 0 015.5 2z"/>
              </svg>
              提交作业
            </button>
            <button class="portrait-action-btn" @click="$router.push('/exercise')">
              <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8">
                <polygon points="8,2 2,10 9,10 8,18 16,8 9,8"/>
              </svg>
              完成练习
            </button>
          </div>
          <p class="portrait-no-data-note">
            已有数据？点击右上角
            <button class="inline-link" @click="onRefresh">刷新</button>
            重新加载。
          </p>
        </div>

        <!-- 正常画像视图 -->
        <PanoramicPortraitView
          v-else
          :data="panoramicViewModel"
          :radar-data="panoramicRadarData"
          :loading="panoramicLoading"
          @compare-change="onPanoramicCompareChange"
          @update-goal="onUpdateWeeklyGoal"
          @generate-exercise="onGenerateExercise"
          @go-chat="onGoChat"
        />
      </div>

      <!-- 原三栏视图 -->
      <div v-else class="split-root">

        <!-- LEFT: Sidebar -->
        <aside class="sidebar" aria-label="画像维度">
          <div class="sidebar-header">画像维度</div>

          <nav class="filter-list">
            <button
              v-for="chip in filteredChips"
              :key="chip.value"
              type="button"
              class="filter-chip"
              :class="{ active: selectedDimension === chip.value }"
              @click="selectedDimension = chip.value"
            >
              <span class="chip-icon" :style="{ background: chip.color }"></span>
              {{ chip.label }}
              <span class="count">{{ chip.value === 'all' ? portrait.mastery + '%' : chip.count }}</span>
            </button>
          </nav>

          <div class="sidebar-footer">
            <div class="stat-row">
              <span>风险等级</span>
              <strong :class="riskClass">{{ portrait.risk }}</strong>
            </div>
            <div class="stat-row">
              <span>更新时间</span>
              <strong>{{ updateTime }}</strong>
            </div>
          </div>
        </aside>

        <!-- MIDDLE: Canvas pane -->
        <section class="canvas-pane" aria-label="画像画布">
          <div class="canvas-toolbar">
            <span class="canvas-title">{{ activeViewLabel }}</span>
            <span class="hint">点击卡片查看右侧详情</span>
          </div>

          <div class="canvas-body">
            <div class="canvas-grid" aria-hidden="true"></div>

            <!-- Metric Cards Grid -->
            <div class="metric-cards-grid">
              <div
                class="metric-card-item"
                :class="{ active: selectedDimension === 'mastery' }"
                @click="selectedDimension = selectedDimension === 'mastery' ? 'all' : 'mastery'"
              >
                <div class="metric-icon" style="--icon-color: #34C759;">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M22 11.08V12a10 10 0 11-5.93-9.14"/>
                    <polyline points="22,4 12,14.01 9,11.01"/>
                  </svg>
                </div>
                <div class="metric-content">
                  <div class="metric-value">{{ portrait.mastery }}%</div>
                  <div class="metric-label">知识掌握度</div>
                  <div class="metric-bar">
                    <div class="metric-bar-fill" :style="{ width: portrait.mastery + '%', background: '#34C759' }"></div>
                  </div>
                </div>
              </div>

              <div
                class="metric-card-item"
                :class="{ active: selectedDimension === 'focus' }"
                @click="selectedDimension = selectedDimension === 'focus' ? 'all' : 'focus'"
              >
                <div class="metric-icon" style="--icon-color: #007AFF;">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <polygon points="12,2 15.09,8.26 22,9.27 17,14.14 18.18,21.02 12,17.77 5.82,21.02 7,14.14 2,9.27 8.91,8.26"/>
                  </svg>
                </div>
                <div class="metric-content">
                  <div class="metric-value">{{ portrait.focus }}%</div>
                  <div class="metric-label">学习专注度</div>
                  <div class="metric-bar">
                    <div class="metric-bar-fill" :style="{ width: portrait.focus + '%', background: '#007AFF' }"></div>
                  </div>
                </div>
              </div>

              <div
                class="metric-card-item"
                :class="{ active: selectedDimension === 'completion' }"
                @click="selectedDimension = selectedDimension === 'completion' ? 'all' : 'completion'"
              >
                <div class="metric-icon" style="--icon-color: #FF9500;">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <polyline points="9,11 12,14 22,4"/>
                    <path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/>
                  </svg>
                </div>
                <div class="metric-content">
                  <div class="metric-value">{{ portrait.completion }}%</div>
                  <div class="metric-label">任务完成率</div>
                  <div class="metric-bar">
                    <div class="metric-bar-fill" :style="{ width: portrait.completion + '%', background: '#FF9500' }"></div>
                  </div>
                </div>
              </div>

              <div
                class="metric-card-item"
                :class="{ active: selectedDimension === 'risk' }"
                @click="selectedDimension = selectedDimension === 'risk' ? 'all' : 'risk'"
              >
                <div class="metric-icon" :style="{ '--icon-color': portrait.risk.includes('高') ? '#FF3B30' : '#FF9500' }">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/>
                    <line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
                  </svg>
                </div>
                <div class="metric-content">
                  <div class="metric-value">{{ portrait.risk }}</div>
                  <div class="metric-label">风险标签</div>
                  <div class="metric-bar">
                    <div class="metric-bar-fill" :style="{ width: portrait.risk.includes('高') ? '85%' : '45%', background: portrait.risk.includes('高') ? '#FF3B30' : '#FF9500' }"></div>
                  </div>
                </div>
              </div>

              <div
                class="metric-card-item"
                :class="{ active: selectedDimension === 'state' }"
                @click="selectedDimension = selectedDimension === 'state' ? 'all' : 'state'"
              >
                <div class="metric-icon" style="--icon-color: #8b5cf6;">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M12 3v18"/>
                    <path d="M7 7c0-2.2 2.24-4 5-4s5 1.8 5 4-2.24 4-5 4-5 1.8-5 4 2.24 4 5 4 5-1.8 5-4"/>
                  </svg>
                </div>
                <div class="metric-content">
                  <div class="metric-value">{{ portrait.masteryState }}</div>
                  <div class="metric-label">掌握状态机</div>
                  <div class="metric-bar">
                    <div class="metric-bar-fill" :style="{ width: `${Math.max(16, Math.round((portrait.evidenceSupport || 0) * 20))}%`, background: '#8b5cf6' }"></div>
                  </div>
                </div>
              </div>
            </div>

            <!-- Strengths & Weaknesses (概览 / 全部) -->
            <div v-show="activeView === 'overview' || activeView === 'ability'" class="profile-sections">
              <div class="profile-section">
                <div class="section-header">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M14 9V5a3 3 0 00-3-3l-4 9v11h11.28a2 2 0 002-1.7l1.38-9a2 2 0 00-2-2.3zM7 22H4a2 2 0 01-2-2v-7a2 2 0 012-2h3"/>
                  </svg>
                  优势项
                </div>
                <div class="chip-grid">
                  <span v-for="item in portrait.strengths" :key="item" class="chip chip-success">{{ item }}</span>
                </div>
              </div>

              <div class="profile-section">
                <div class="section-header">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>
                  </svg>
                  待提升项
                </div>
                <div class="chip-grid">
                  <span v-for="item in portrait.weaknesses" :key="item" class="chip chip-warning">{{ item }}</span>
                </div>
              </div>
            </div>

            <!-- 薄弱点 / 知识点预测 / 推荐练习：能力视图和概览均显示，风险视图隐藏 -->
            <div class="diagnosis-sections" v-show="activeView !== 'risk'">
              <div class="profile-section">
                <div class="section-header">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/>
                  </svg>
                  当前薄弱点
                </div>
                <div v-if="portrait.weakPoints.length" class="diagnosis-list">
                  <div v-for="item in portrait.weakPoints" :key="item.knowledge_point" class="diagnosis-item">
                    <strong>{{ item.knowledge_point }}</strong>
                    <p>来源：{{ item.latest_source || '近期批改结果' }}</p>
                    <p>问题次数：{{ item.issue_count || 1 }}</p>
                    <p>当前掌握度：{{ item.current_mastery_percent ?? Math.round((1 - (item.mastery_gap || 0)) * 100) }}%</p>
                    <p>7 天预测：{{ item.predicted_mastery_7d ?? '--' }}% · 趋势：{{ item.mastery_trend || 'stable' }} · 置信度：{{ Math.round((item.prediction_confidence || 0) * 100) }}%</p>
                    <p>掌握缺口：{{ Math.round((item.mastery_gap || 0) * 100) }}% · 证据源：{{ item.evidence_source_count || 0 }}</p>
                  </div>
                </div>
                <p v-else class="section-empty">当前没有新的薄弱点，继续保持学习节奏。</p>
              </div>

              <div class="profile-section">
                <div class="section-header">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M4 19h16"/><path d="M6 15V9"/><path d="M12 15V5"/><path d="M18 15v-3"/>
                  </svg>
                  知识点掌握预测
                </div>
                <div v-if="portrait.knowledgePointPredictions.length" class="diagnosis-list">
                  <div
                    v-for="item in portrait.knowledgePointPredictions.slice(0, 6)"
                    :key="item.knowledge_point_id || item.knowledge_point"
                    class="diagnosis-item"
                  >
                    <strong>{{ item.knowledge_point }}</strong>
                    <p>当前掌握度：{{ item.current_mastery_percent ?? '--' }}% · 7 天预测：{{ item.predicted_mastery_7d ?? '--' }}%</p>
                    <p>趋势：{{ item.mastery_trend || 'stable' }} · 置信度：{{ Math.round((item.prediction_confidence || 0) * 100) }}%</p>
                  </div>
                </div>
                <p v-else class="section-empty">当前还没有知识点级掌握预测。</p>
              </div>

              <div class="profile-section">
                <div class="section-header">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
                  </svg>
                  推荐练习
                </div>
                <div v-if="portrait.recommendedExercises.length" class="exercise-list">
                  <div v-for="item in portrait.recommendedExercises" :key="item.exercise_id" class="exercise-item">
                    <strong>{{ item.knowledge_point }}</strong>
                    <p>{{ item.reason }}</p>
                    <div class="exercise-meta">
                      <span>{{ item.exercise_type }}</span>
                      <span>{{ item.difficulty }}</span>
                    </div>
                    <p v-if="item.question_blueprint" class="exercise-blueprint">
                      蓝图：{{ item.question_blueprint.bloom_level }} · {{ item.question_blueprint.exercise_type }} · {{ item.question_blueprint.evidence_source }}
                    </p>
                  </div>
                </div>
                <p v-else class="section-empty">完成更多批改后，这里会出现更有针对性的练习推荐。</p>
              </div>
            </div>

            <!-- 知识点掌握总览：所有tab均显示 -->
            <div class="profile-section" v-show="activeView !== 'risk'">
              <div class="section-header">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <path d="M4 19h16"/><path d="M4 15h16"/><path d="M8 11h12"/><path d="M12 7h8"/>
                </svg>
                知识点掌握总览
              </div>
              <div v-if="knowledgePredictionRows.length" class="prediction-overview">
                <article
                  v-for="row in knowledgePredictionRows.slice(0, 10)"
                  :key="row.id"
                  class="prediction-overview__row"
                  :class="`prediction-overview__row--${row.tone}`"
                >
                  <div class="prediction-overview__main">
                    <strong>{{ row.knowledgePoint }}</strong>
                    <p>当前 {{ row.currentMastery }}% · 预测 {{ row.predictedMastery ?? '--' }}% · 趋势 {{ row.trend }}</p>
                  </div>
                  <div class="prediction-overview__spark">
                    <svg viewBox="0 0 92 26" preserveAspectRatio="none">
                      <polyline
                        :points="buildSparklinePoints(row.historySeries)"
                        fill="none"
                        stroke="currentColor"
                        stroke-width="2"
                        stroke-linejoin="round"
                        stroke-linecap="round"
                      />
                    </svg>
                  </div>
                  <div class="prediction-overview__meta">
                    <span>置信度 {{ row.confidence ?? '--' }}%</span>
                    <span>证据 {{ row.sourceCount }}</span>
                  </div>
                </article>
              </div>
              <p v-else class="section-empty">当前还没有可展示的知识点掌握总览。</p>
            </div>

            <!-- 风险 / 学情预测 / 平台联动：风险视图重点展示，其余视图也可见 -->
            <div class="diagnosis-sections" v-show="activeView !== 'ability'">
              <div class="profile-section">
                <div class="section-header">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M4 19h16"/><path d="M7 15l3-3 3 2 4-5"/>
                  </svg>
                  学情预测
                </div>
                <div v-if="portrait.prediction?.narrative" class="diagnosis-list">
                  <div class="diagnosis-item">
                    <strong>未来 7 天掌握度</strong>
                    <p>{{ portrait.prediction.predictedMastery7d ?? '--' }}%</p>
                  </div>
                  <div class="diagnosis-item">
                    <strong>未来 7 天完成率</strong>
                    <p>{{ portrait.prediction.predictedCompletion7d ?? '--' }}%</p>
                  </div>
                  <div class="diagnosis-item">
                    <strong>预测风险</strong>
                    <p>{{ portrait.prediction.predictedRiskLevel7d || '未评估' }} · 置信度 {{ Math.round((portrait.prediction.confidence || 0) * 100) }}%</p>
                  </div>
                  <div class="diagnosis-item">
                    <strong>预测解读</strong>
                    <p>{{ portrait.prediction.narrative }}</p>
                  </div>
                </div>
                <p v-else class="section-empty">当前还没有足够的真实数据生成学情预测。</p>
              </div>

              <div class="profile-section">
                <div class="section-header">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <rect x="3" y="4" width="7" height="7"/><rect x="14" y="4" width="7" height="7"/>
                    <rect x="14" y="15" width="7" height="7"/><path d="M10 8h4M17 11v4"/>
                  </svg>
                  平台联动
                </div>
                <div class="diagnosis-list">
                  <div class="diagnosis-item">
                    <strong>作业 / 评估 / 预警</strong>
                    <p>{{ portrait.analytics.reviewCount }} 条批改 · {{ portrait.analytics.evaluationCount }} 条评估 · {{ portrait.analytics.warningCount }} 条预警</p>
                  </div>
                  <div v-if="portrait.platformLinks.hasMoocSync" class="diagnosis-item">
                    <strong>MOOC 数据</strong>
                    <p>{{ portrait.platformLinks.moocCourseCount }} 门课程 · 平均进度 {{ portrait.platformLinks.moocAverageProgress }}% · 平均成绩 {{ portrait.platformLinks.moocAverageScore }} 分</p>
                    <p v-if="portrait.platformLinks.moocSyncedLoginId">同步账号：{{ portrait.platformLinks.moocSyncedLoginId }}</p>
                  </div>
                  <div class="diagnosis-item">
                    <strong>钉钉推送</strong>
                    <p>{{ portrait.platformLinks.teacherReportReady ? '已生成老师复核报告' : '尚未生成老师复核报告' }}</p>
                    <p v-if="portrait.platformLinks.teacherReportLastPushAt">最近推送：{{ portrait.platformLinks.teacherReportLastPushAt }}</p>
                  </div>
                </div>
              </div>
            </div>

            <!-- ══════════════════════════════════════════════
                 知识热力图 视图
            ══════════════════════════════════════════════ -->
            <div v-show="activeView === 'heatmap'" class="heatmap-view">
              <!-- 刷新按钮 -->
              <div class="heatmap-toolbar">
                <span class="heatmap-toolbar-title">班级知识掌握热力图（近 14 天）</span>
                <button type="button" class="hm-refresh-btn" @click="loadHeatmap">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M23 4v6h-6"/><path d="M20.49 15a9 9 0 11-2.12-9.36L23 10"/></svg>
                  刷新
                </button>
              </div>

              <!-- 加载中 -->
              <div v-if="heatmapLoading" class="hm-loading">
                <svg class="hm-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/></svg>
                <span>正在加载知识热力图数据…</span>
              </div>

              <template v-else>
                <!-- 薄弱点预警横幅 -->
                <div v-if="heatmapWeakPoints.length" class="hm-weak-banner">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
                  <div class="hm-weak-banner__body">
                    <span class="hm-weak-banner__title">⚠️ 重点关注：{{ heatmapWeakPoints.length }} 个薄弱知识点</span>
                    <div class="hm-weak-chips">
                      <span
                        v-for="pt in heatmapWeakPoints"
                        :key="pt.knowledge_point_id || pt.knowledge_point_name || pt"
                        class="hm-weak-chip"
                      >
                        {{ pt.knowledge_point_name || pt.knowledge_point_id || pt }}
                        <em v-if="pt.error_rate != null">{{ Math.round(pt.error_rate * 100) }}% 错误率</em>
                      </span>
                    </div>
                  </div>
                </div>

                <!-- 空态 -->
                <div v-if="!heatmapPoints.length" class="hm-empty">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
                  <span>暂无知识点数据，请扩大时间范围后刷新。</span>
                </div>

                <!-- 知识点热力网格 -->
                <div v-else class="hm-grid">
                  <div
                    v-for="pt in heatmapPoints"
                    :key="pt.knowledge_point_id"
                    class="hm-chip"
                    :class="heatmapChipClass(pt.mastery_level)"
                    :title="`尝试 ${pt.total_attempts} 次 · 错误 ${pt.error_count} 次`"
                  >
                    <span class="hm-chip__name">{{ pt.knowledge_point_id }}</span>
                    <span class="hm-chip__rate">{{ Math.round((pt.error_rate ?? 0) * 100) }}% 错误</span>
                    <span class="hm-chip__label">{{ heatmapMasteryLabel(pt.mastery_level) }}</span>
                  </div>
                </div>

                <!-- 图例 -->
                <div v-if="heatmapPoints.length" class="hm-legend">
                  <span class="hm-legend-item hm-chip-strong">扎实</span>
                  <span class="hm-legend-item hm-chip-medium">一般</span>
                  <span class="hm-legend-item hm-chip-weak">薄弱</span>
                </div>
              </template>
            </div>
          </div>
        </section>

        <!-- RIGHT: Inspector -->
        <aside class="inspector" aria-label="画像详情">
          <div class="inspector-header">画像详情</div>
          <div class="inspector-body">

            <div v-if="!selectedDimension || selectedDimension === 'all'" class="inspector-empty">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                <path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2"/>
                <circle cx="12" cy="7" r="4"/>
              </svg>
              <h4>选择一个维度</h4>
              <p>在左侧或上方选择一个维度后，此处显示详细信息、分析建议和推荐动作。</p>
            </div>

            <div v-else class="dimension-detail">
              <div class="group-box">
                <h5>维度信息</h5>
                <div class="row"><span>名称</span><span>{{ currentDimension.label }}</span></div>
                <div class="row"><span>当前值</span><span>{{ currentDimension.value }}</span></div>
                <div class="row"><span>状态</span><span :class="currentDimension.tone">{{ currentDimension.status }}</span></div>
              </div>

              <div class="group-box">
                <h5>分析建议</h5>
                <p class="analysis-text">{{ currentDimension.analysis }}</p>
              </div>

              <div class="group-box">
                <h5>推荐动作</h5>
                <div class="action-list">
                  <button type="button" class="action-btn" @click="onAction(action)" v-for="action in currentDimension.actions" :key="action">
                    {{ action }}
                  </button>
                </div>
              </div>

              <div class="group-box" v-if="portrait.nextActions.length">
                <h5>下一步建议</h5>
                <div class="next-actions">
                  <div v-for="item in portrait.nextActions" :key="item" class="next-action-item">{{ item }}</div>
                </div>
              </div>

              <div class="group-box" v-if="portrait.graphPath?.length || learningPath.length">
                <h5>学习路径</h5>
                <div class="next-actions">
                  <div v-for="item in (portrait.graphPath?.length ? portrait.graphPath : learningPath)" :key="item.step" class="next-action-item">
                    {{ item.step }}. {{ item.title }}：{{ item.description }}
                  </div>
                </div>
              </div>

              <div class="group-box" v-if="portrait.evidence.length">
                <h5>诊断证据</h5>
                <div class="evidence-list">
                  <div v-for="item in portrait.evidence" :key="item.label + item.source" class="evidence-item">
                    <strong>{{ item.label }}</strong>
                    <p>{{ item.source }}</p>
                  </div>
                </div>
              </div>

              <div class="group-box">
                <h5>历史趋势</h5>
                <div class="trend-chart">
                  <div class="trend-bars">
                    <div class="trend-bar" v-for="(val, i) in currentDimension.trend" :key="i" :style="{ height: val + '%' }"></div>
                  </div>
                  <div class="trend-labels">
                    <span>周1</span><span>周2</span><span>周3</span><span>周4</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div class="inspector-actions">
            <button type="button" class="btn" @click="onExport">导出报告</button>
            <button type="button" class="btn btn-primary" @click="onRefreshPortrait">更新画像</button>
          </div>
        </aside>
      </div><!-- end v-else split-root -->

      <!-- Status Bar -->
      <footer class="statusline">
        <span>学习画像</span>
        <span class="sep">|</span>
        <span>维度：{{ selectedDimensionLabel }}</span>
        <span class="sep">|</span>
        <span>风险：{{ portrait.risk }}</span>
      </footer>

    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { useRouter } from 'vue-router'
import { portraitApi, exerciseApi, evaluationApi, fusionEngineApi } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { useCourseStore } from '@/stores/course'
import { buildKnowledgePredictionRows } from '@/utils/knowledgePredictionViewModels.js'
import { summarizePortrait } from '@/utils/viewModels'
import { exportJsonReport } from '@/utils/reportExport'
import { buildPanoramicViewModel } from '@/utils/portraitViewModels'
import PanoramicPortraitView from '@/components/portrait/PanoramicPortraitView.vue'

const authStore = useAuthStore()
const courseStore = useCourseStore()
const router = useRouter()
const learningPath = ref([])
const masteryHistoryItems = ref([])

// View modes
const viewModes = [
  { label: '全景画像', value: 'panoramic' },
  { label: '概览', value: 'overview' },
  { label: '能力', value: 'ability' },
  { label: '风险', value: 'risk' },
  { label: '知识热力图', value: 'heatmap' },
]
const activeView = ref('panoramic')
const searchQuery = ref('')

// Portrait data
const portrait = ref(summarizePortrait())
const knowledgePredictionRows = computed(() =>
  buildKnowledgePredictionRows(portrait.value.knowledgePointPredictions, masteryHistoryItems.value),
)

function normalizeTrend(values = [], fallback = 0, steps = 4) {
  const normalized = (values || [])
    .map((item) => Number(item))
    .filter((item) => Number.isFinite(item))
    .map((item) => Math.max(0, Math.min(100, Math.round(item))))

  if (normalized.length) {
    return normalized.slice(-steps)
  }

  const safeFallback = Math.max(0, Math.min(100, Math.round(fallback || 0)))
  return Array.from({ length: steps }, () => safeFallback)
}

const scoreTrend = computed(() => normalizeTrend(portrait.value.analytics?.scoreTrend, portrait.value.mastery))

function buildSparklinePoints(arr = []) {
  if (!arr.length) return ''
  const width = 92
  const height = 26
  const min = Math.min(...arr)
  const max = Math.max(...arr)
  const range = max - min || 1

  return arr.map((value, index) => {
    const x = (index / Math.max(arr.length - 1, 1)) * width
    const y = height - ((value - min) / range) * (height - 4) - 2
    return `${x.toFixed(1)},${y.toFixed(1)}`
  }).join(' ')
}

// Dimension chips
const selectedDimension = ref('all')

const dimensionChips = computed(() => [
  { label: '全部', value: 'all', color: '#007AFF', count: portrait.value.mastery + '%' },
  { label: '掌握度', value: 'mastery', color: '#34C759', count: portrait.value.mastery + '%' },
  { label: '专注度', value: 'focus', color: '#007AFF', count: portrait.value.focus + '%' },
  { label: '完成率', value: 'completion', color: '#FF9500', count: portrait.value.completion + '%' },
  { label: '风险', value: 'risk', color: portrait.value.risk.includes('高') ? '#FF3B30' : '#FF9500', count: portrait.value.risk },
  { label: '状态机', value: 'state', color: '#8b5cf6', count: portrait.value.masteryState }
])

// 搜索过滤：按 label/count 过滤 chips
const filteredChips = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  if (!q) return dimensionChips.value
  return dimensionChips.value.filter(c =>
    c.label.toLowerCase().includes(q) || String(c.count).toLowerCase().includes(q)
  )
})

const currentDimension = computed(() => {
  const dim = selectedDimension.value
  const p = portrait.value
  
  const dimensionMap = {
    mastery: {
      label: '知识掌握度',
      value: p.mastery + '%',
      status: p.mastery >= 80 ? '优秀' : p.mastery >= 60 ? '良好' : '待提升',
      tone: p.mastery >= 80 ? 'tone-success' : p.mastery >= 60 ? 'tone-warning' : 'tone-danger',
      analysis: '当前知识掌握度处于' + (p.mastery >= 80 ? '优秀水平，建议保持当前学习节奏并拓展深度' : p.mastery >= 60 ? '良好水平，建议加强薄弱环节的练习' : '待提升阶段，需要重点关注基础概念理解'),
      actions: ['查看评估详情', '生成练习', '追问知识点'],
      trend: scoreTrend.value
    },
    focus: {
      label: '学习专注度',
      value: p.focus + '%',
      status: p.focus >= 70 ? '良好' : '待提升',
      tone: p.focus >= 70 ? 'tone-info' : 'tone-warning',
      analysis: '学习专注度' + (p.focus >= 70 ? '表现良好，建议保持规律的作息时间' : '有提升空间，建议减少干扰因素，设定专注时间段'),
      actions: ['专注模式', '调整计划', '查看历史'],
      trend: normalizeTrend([], p.focus)
    },
    completion: {
      label: '任务完成率',
      value: p.completion + '%',
      status: p.completion >= 75 ? '优秀' : p.completion >= 50 ? '一般' : '待提升',
      tone: p.completion >= 75 ? 'tone-success' : p.completion >= 50 ? 'tone-warning' : 'tone-danger',
      analysis: '任务完成率' + (p.completion >= 75 ? '处于较高水平，学习效率良好' : '有待提高，建议优化时间管理和任务分解能力'),
      actions: ['查看任务列表', '调整任务', '生成计划'],
      trend: normalizeTrend([], p.completion)
    },
    risk: {
      label: '风险标签',
      value: p.risk,
      status: p.risk.includes('高') ? '需关注' : '正常',
      tone: p.risk.includes('高') ? 'tone-danger' : 'tone-warning',
      analysis: '当前' + (p.risk.includes('高') ? '存在较高的学习风险，建议及时调整学习策略并寻求帮助' : '学习状态正常，建议继续保持'),
      actions: ['查看预警', '联系教师', '调整计划'],
      trend: normalizeTrend([], Math.round((p.prediction?.predictedRiskScore7d ?? p.riskScore ?? 0) * 100))
    },
    state: {
      label: '掌握状态机',
      value: p.masteryState,
      status: `${Math.round((p.forgettingFactor || 0) * 100)}% 遗忘衰减`,
      tone: p.masteryState === 'stable' ? 'tone-success' : p.masteryState === 'recovering' ? 'tone-warning' : 'tone-danger',
      analysis: `当前状态为 ${p.masteryState}，遗忘因子约 ${Math.round((p.forgettingFactor || 0) * 100)}%，证据支撑 ${p.evidenceSupport || 0}。`,
      actions: ['查看证据', '生成练习', '查看路径'],
      trend: normalizeTrend([], Math.max(18, Math.round((p.evidenceSupport || 0) * 20)))
    }
  }
  
  return dimensionMap[dim] || {
    label: '全部',
    value: p.mastery + '%',
    status: '综合',
    tone: 'tone-info',
    analysis: '学习画像综合了知识掌握度、学习专注度、任务完成率和风险评估等多个维度，全面反映学习状态。',
    actions: ['查看完整报告', '联系教师', '生成学习计划'],
    trend: scoreTrend.value
  }
})

const riskClass = computed(() => portrait.value.risk.includes('高') ? 'risk-high' : 'risk-low')
const updateTime = computed(() => new Date().toLocaleDateString('zh-CN'))

const activeViewLabel = computed(() => viewModes.find(v => v.value === activeView.value)?.label ?? '概览')
const selectedDimensionLabel = computed(() => dimensionChips.value.find(c => c.value === selectedDimension.value)?.label ?? '全部')

// Actions
function onRefresh() {
  loadPortrait()
}

function onRefreshPortrait() {
  loadPortrait()
}

function onExport() {
  exportJsonReport(`portrait-${authStore.user?.id || 'student'}.json`, portrait.value)
  ElMessage.success('画像报告已导出')
}

function onAction(action) {
  if (action === '查看完整报告') {
    onExport()
    return
  }

  if (action === '联系教师') {
    router.push('/chat')
    ElMessage.info('已为你打开智能问答，可继续向老师/系统追问')
    return
  }

  if (action === '生成学习计划') {
    loadPortrait()
    ElMessage.success('已刷新学习路径与下一步建议')
    return
  }

  ElMessage.info(`已执行动作：${action}`)
}

// ── 全景画像状态 ────────────────────────────────────────────────
const panoramicData = ref({})
const panoramicRadarData = ref(null)
const panoramicLoading = ref(false)

const panoramicViewModel = computed(() =>
  buildPanoramicViewModel(panoramicData.value) ?? {}
)

async function loadPanoramicPortrait() {
  const studentId = authStore.user?.id || 'current_user'
  panoramicLoading.value = true
  try {
    const [panoramicRes, radarRes] = await Promise.all([
      portraitApi.panoramic(studentId, courseStore.selectedId).catch(() => null),
      portraitApi.radarData(studentId, { courseId: courseStore.selectedId }).catch(() => null)
    ])
    panoramicData.value = panoramicRes?.data ?? {}
    panoramicRadarData.value = radarRes?.data ?? null
  } catch {
    panoramicData.value = {}
    panoramicRadarData.value = null
  } finally {
    panoramicLoading.value = false
  }
}

async function onPanoramicCompareChange(mode) {
  const studentId = authStore.user?.id || 'current_user'
  try {
    const res = await portraitApi.radarData(studentId, { compareWith: mode })
    panoramicRadarData.value = res?.data ?? null
  } catch {
    panoramicRadarData.value = null
  }
}

async function onUpdateWeeklyGoal(newTotal) {
  const studentId = authStore.user?.id || 'current_user'
  try {
    await portraitApi.updateWeeklyGoal(studentId, newTotal)
    // 刷新 panoramic 数据以反映新目标
    await loadPanoramicPortrait()
    ElMessage.success(`本周目标已更新为 ${newTotal} 题`)
  } catch {
    ElMessage.error('更新失败，请稍后重试')
  }
}

function onGenerateExercise(item) {
  router.push({ path: '/exercise', query: { topic: item.knowledge_point || item.name } })
}

function onGoChat(item) {
  router.push({ path: '/chat', query: { topic: item.knowledge_point || item.name } })
}

// 切换到全景视图时按需加载；切换标签页时同步 selectedDimension
watch(activeView, (val) => {
  if (val === 'panoramic' && !panoramicData.value?.overall) {
    loadPanoramicPortrait()
  }
  // 切换 ability/risk tab 时，自动激活对应维度让右侧 inspector 有内容
  if (val === 'ability') selectedDimension.value = 'mastery'
  else if (val === 'risk') selectedDimension.value = 'risk'
  else if (val === 'overview') selectedDimension.value = 'all'
}, { immediate: false })
// ──────────────────────────────────────────────────────────────

async function loadPortrait() {
  try {
    const studentId = authStore.user?.id || 'current_user'
    const cid = courseStore.selectedId
    const [recommendationsRes, detailRes, strengthsRes, weaknessesRes, progressRes, pathRes, masteryHistoryRes] = await Promise.all([
      exerciseApi.recommendations(studentId),
      portraitApi.get(studentId),
      portraitApi.strengths(studentId, cid),
      portraitApi.weaknesses(studentId, cid),
      portraitApi.progress(studentId),
      portraitApi.learningPath(studentId, cid),
      evaluationApi.masteryHistory(studentId, { limit: 200, course_id: cid }),
    ])

    portrait.value = summarizePortrait(detailRes?.data, {
      strengths: strengthsRes?.data,
      weaknesses: weaknessesRes?.data,
      progress: progressRes?.data,
      recommendations: recommendationsRes?.data,
      path: pathRes?.data
    })
    learningPath.value = pathRes?.data?.graph_steps || pathRes?.data?.steps || []
    masteryHistoryItems.value = masteryHistoryRes?.data?.items || []
  } catch {
    portrait.value = summarizePortrait()
    learningPath.value = []
    masteryHistoryItems.value = []
  }
}

onMounted(() => {
  loadPortrait()
  loadPanoramicPortrait()
})

// ── 知识热力图 ─────────────────────────────────────────────
const heatmapLoading = ref(false)
const heatmapData = ref(null)

const heatmapPoints = computed(() => heatmapData.value?.knowledge_points || [])
const heatmapWeakPoints = computed(() => heatmapData.value?.weak_points || [])

function heatmapChipClass(masteryLevel) {
  const m = String(masteryLevel || '').toLowerCase()
  if (m === 'strong' || m === '强' || m === 'high') return 'hm-chip-strong'
  if (m === 'weak' || m === '弱' || m === 'low') return 'hm-chip-weak'
  return 'hm-chip-medium'
}

function heatmapMasteryLabel(masteryLevel) {
  const m = String(masteryLevel || '').toLowerCase()
  if (m === 'strong' || m === '强' || m === 'high') return '扎实'
  if (m === 'weak' || m === '弱' || m === 'low') return '薄弱'
  return '一般'
}

async function loadHeatmap() {
  heatmapLoading.value = true
  try {
    const res = await fusionEngineApi.classKnowledgeHeatmap({ days: 14 })
    heatmapData.value = res?.data || res || null
  } catch (err) {
    console.error('知识热力图加载失败：', err)
    ElMessage.error('知识热力图加载失败，请稍后重试。')
    heatmapData.value = null
  } finally {
    heatmapLoading.value = false
  }
}

watch(activeView, (view) => {
  if (view === 'heatmap' && !heatmapData.value && !heatmapLoading.value) {
    loadHeatmap()
  }
})</script>

<style scoped>
/* 全景视图容器 */
.panoramic-root {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  background: var(--workspace-bg);
}

/* ── 无数据引导空态 ── */
.portrait-no-data {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 64px 32px 48px;
  max-width: 480px;
  margin: 0 auto;
  text-align: center;
}
.portrait-no-data-icon {
  width: 88px; height: 88px;
  border-radius: 50%;
  background: var(--glass-bg, rgba(99,102,241,0.06));
  border: 1px solid var(--glass-border, rgba(99,102,241,0.12));
  display: flex; align-items: center; justify-content: center;
  margin-bottom: 24px;
  color: var(--text-tertiary);
}
.portrait-no-data-icon svg { width: 44px; height: 44px; }
.portrait-no-data-title {
  font-size: 18px; font-weight: 700;
  color: var(--text-primary); margin: 0 0 12px;
}
.portrait-no-data-desc {
  font-size: 13px; line-height: 1.75;
  color: var(--text-secondary); margin: 0 0 28px;
}
.portrait-no-data-actions {
  display: flex; flex-direction: column; gap: 10px;
  width: 100%; margin-bottom: 20px;
}
.portrait-action-btn {
  display: flex; align-items: center; gap: 10px;
  padding: 12px 16px;
  background: var(--glass-bg, rgba(0,0,0,0.03));
  border: 1px solid var(--glass-border, rgba(0,0,0,0.08));
  border-radius: 10px;
  font-size: 13px; font-weight: 600;
  color: var(--text-primary);
  cursor: pointer; text-align: left;
  transition: border-color .15s, box-shadow .15s, background .15s;
}
.portrait-action-btn:hover {
  background: rgba(99,102,241,0.06);
  border-color: rgba(99,102,241,0.25);
  box-shadow: 0 2px 8px rgba(99,102,241,0.08);
  color: #6366f1;
}
.portrait-action-btn svg { width: 18px; height: 18px; flex-shrink: 0; }
.portrait-no-data-note {
  font-size: 12px; color: var(--text-tertiary);
  margin: 0;
}
.inline-link {
  background: none; border: none; cursor: pointer;
  color: #6366f1; font-size: 12px; font-weight: 600;
  padding: 0; text-decoration: underline; text-underline-offset: 2px;
}

/* Page wrapper */
.portrait-page {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
}

/* Design tokens */
.mac-window {
  --bg-window: #ececec;
  --bg-content: #f5f5f7;
  --bg-panel: rgba(255, 255, 255, 0.72);
  --bg-panel-solid: #ffffff;
  --bg-sidebar: rgba(246, 246, 246, 0.85);
  --border: rgba(0, 0, 0, 0.08);
  --border-strong: rgba(0, 0, 0, 0.12);
  --text: #1d1d1f;
  --text-secondary: rgba(60, 60, 67, 0.72);
  --text-tertiary: rgba(60, 60, 67, 0.48);
  --accent: #007aff;
  --accent-soft: rgba(0, 122, 255, 0.12);
  --shadow-window: 0 22px 70px rgba(0, 0, 0, 0.12);
  --shadow-panel: 0 1px 3px rgba(0, 0, 0, 0.06);
  --radius-window: 14px;
  --radius-panel: 10px;
  --radius-pill: 980px;
}

.mac-window {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--bg-window);
  box-shadow: 0 4px 24px rgba(0,0,0,0.08);
  overflow: hidden;
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", sans-serif;
  font-size: 13px;
  color: var(--text);
}

/* Title Bar */
.titlebar {
  height: 36px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  padding: 0 14px;
  background: linear-gradient(180deg, #fbfbfb 0%, #ececec 100%);
  border-bottom: 1px solid var(--border);
}

.titlebar-title {
  flex: 1;
  text-align: center;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  letter-spacing: 0.02em;
}

.titlebar-hint {
  font-size: 11px;
  color: var(--text-tertiary);
}

/* Toolbar */
.toolbar {
  height: 40px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 12px;
  background: linear-gradient(180deg, #ebebed 0%, #e4e4e7 100%);
  border-bottom: 1px solid var(--border);
}

.segmented {
  display: inline-flex;
  background: rgba(0,0,0,0.06);
  border-radius: 6px;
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
  padding: 4px 12px;
  border-radius: 5px;
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
}

.segmented button[aria-pressed="true"] {
  background: var(--bg-panel-solid);
  color: var(--text);
  box-shadow: 0 1px 2px rgba(0,0,0,0.08);
}

.segmented button:hover:not([aria-pressed="true"]) {
  background: rgba(0,0,0,0.04);
}

.toolbar-spacer { flex: 1; }

.search-field {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 200px;
  max-width: 280px;
  padding: 4px 10px;
  background: rgba(255,255,255,0.85);
  border: 1px solid var(--border-strong);
  border-radius: 6px;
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
  gap: 6px;
  padding: 4px 10px;
  font-size: 11px;
  font-weight: 500;
  color: var(--text-secondary);
  background: rgba(255,255,255,0.55);
  border: 1px solid var(--border);
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s;
  font-family: inherit;
}

.tb-btn:hover {
  background: #fff;
  border-color: var(--border-strong);
}

.tb-btn svg { width: 14px; height: 14px; }

/* Split Root */
.split-root {
  flex: 1;
  display: flex;
  min-height: 0;
  background: var(--bg-content);
}

/* Left Sidebar */
.sidebar {
  width: 220px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  background: var(--bg-sidebar);
  border-right: 1px solid var(--border);
  backdrop-filter: blur(14px);
}

.sidebar-header {
  padding: 12px 12px 6px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--text-tertiary);
  text-transform: uppercase;
}

.filter-list {
  padding: 0 8px 8px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  overflow-y: auto;
  max-height: 280px;
}

.filter-chip {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border-radius: 6px;
  font-size: 12px;
  color: var(--text-secondary);
  cursor: pointer;
  border: 1px solid transparent;
  transition: background 0.12s, color 0.12s;
  background: transparent;
  font-family: inherit;
  text-align: left;
}

.filter-chip:hover { background: rgba(0,0,0,0.04); color: var(--text); }

.filter-chip.active {
  background: var(--accent-soft);
  color: var(--accent);
  font-weight: 600;
}

.filter-chip .count {
  margin-left: auto;
  font-size: 10px;
  color: var(--text-tertiary);
  font-variant-numeric: tabular-nums;
}

.filter-chip.active .count { color: var(--accent); opacity: 0.85; }

.chip-icon {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.sidebar-footer {
  margin-top: auto;
  padding: 10px 12px;
  border-top: 1px solid var(--border);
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
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  font-variant-numeric: tabular-nums;
}

.risk-high { color: #FF3B30; }
.risk-low { color: #34C759; }

/* Middle: Canvas Pane */
.canvas-pane {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  background: linear-gradient(180deg, #fafafa 0%, #f3f3f5 100%);
}

.canvas-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--border);
  background: rgba(255,255,255,0.5);
  flex-shrink: 0;
}

.canvas-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
}

.hint {
  margin-left: auto;
  font-size: 11px;
  color: var(--text-tertiary);
}

.canvas-body {
  flex: 1;
  min-height: 0;
  position: relative;
  background: var(--bg-panel-solid);
  overflow-y: auto;
  padding: 16px;
}

.canvas-grid {
  position: absolute;
  inset: 0;
  background-image: radial-gradient(circle at 1px 1px, rgba(0,0,0,0.06) 1px, transparent 0);
  background-size: 18px 18px;
  opacity: 0.7;
  pointer-events: none;
}

/* Metric Cards Grid */
.metric-cards-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 14px;
  margin-bottom: 20px;
  position: relative;
  z-index: 1;
}

.metric-card-item {
  display: flex;
  gap: 14px;
  padding: 16px;
  background: rgba(255,255,255,0.92);
  border: 1px solid rgba(0,0,0,0.08);
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.06);
  cursor: pointer;
  transition: border-color 0.15s, box-shadow 0.15s;
}

.metric-card-item:hover {
  border-color: rgba(0,122,255,0.3);
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}

.metric-card-item.active {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}

.metric-icon {
  width: 44px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0,0,0,0.04);
  border-radius: 10px;
  color: var(--icon-color);
  flex-shrink: 0;
}

.metric-icon svg { width: 22px; height: 22px; }

.metric-content { flex: 1; min-width: 0; }

.metric-value {
  font-size: 24px;
  font-weight: 700;
  color: var(--text);
  line-height: 1.2;
}

.metric-label {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 2px;
}

.metric-bar {
  height: 4px;
  background: rgba(0,0,0,0.08);
  border-radius: 2px;
  margin-top: 8px;
  overflow: hidden;
}

.metric-bar-fill {
  height: 100%;
  border-radius: 2px;
  transition: width 0.3s ease;
}

/* Profile Sections */
.profile-sections {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
  position: relative;
  z-index: 1;
}

.diagnosis-sections {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
  position: relative;
  z-index: 1;
  margin-top: 14px;
}

.profile-section {
  background: rgba(255,255,255,0.92);
  border: 1px solid rgba(0,0,0,0.08);
  border-radius: 12px;
  padding: 14px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.06);
}

.section-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  margin-bottom: 12px;
}

.section-header svg { width: 16px; height: 16px; }

.chip-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.diagnosis-list,
.exercise-list,
.next-actions,
.evidence-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.diagnosis-item,
.exercise-item,
.next-action-item,
.evidence-item {
  padding: 10px;
  border-radius: 10px;
  background: rgba(0,0,0,0.03);
}

.diagnosis-item p,
.exercise-item p,
.evidence-item p,
.section-empty {
  margin-top: 4px;
  color: var(--text-secondary);
  line-height: 1.5;
  font-size: 12px;
}

.exercise-meta {
  display: flex;
  gap: 8px;
  margin-top: 6px;
  color: var(--text-tertiary);
  font-size: 11px;
  text-transform: uppercase;
}

.chip {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: 500;
}

.chip-success {
  background: rgba(52, 199, 89, 0.15);
  color: #34C759;
}

.chip-warning {
  background: rgba(255, 149, 0, 0.15);
  color: #FF9500;
}

/* Right: Inspector Panel */
.inspector {
  width: 300px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  background: rgba(252, 252, 252, 0.92);
  border-left: 1px solid var(--border);
  backdrop-filter: blur(12px);
}

.inspector-header {
  padding: 12px 14px 8px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--text-tertiary);
  text-transform: uppercase;
  flex-shrink: 0;
}

.inspector-body {
  flex: 1;
  overflow-y: auto;
  padding: 0 12px 12px;
}

.inspector-empty {
  height: 100%;
  min-height: 200px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  text-align: center;
  color: var(--text-tertiary);
  padding: 20px;
}

.inspector-empty svg { width: 36px; height: 36px; opacity: 0.4; }
.inspector-empty h4 { font-size: 13px; font-weight: 600; color: var(--text-secondary); }
.inspector-empty p { font-size: 12px; line-height: 1.45; }

.group-box {
  background: var(--bg-panel-solid);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px 12px;
  margin-bottom: 10px;
  box-shadow: 0 1px 0 rgba(255,255,255,0.8) inset;
}

.group-box h5 {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-tertiary);
  margin-bottom: 6px;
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

.tone-success { color: #34C759; }
.tone-warning { color: #FF9500; }
.tone-danger { color: #FF3B30; }
.tone-info { color: #007AFF; }

.analysis-text {
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.5;
}

.action-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.action-btn {
  width: 100%;
  padding: 6px 10px;
  font-size: 12px;
  font-family: inherit;
  color: var(--accent);
  background: var(--accent-soft);
  border: none;
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.12s;
  text-align: left;
}

.action-btn:hover {
  background: rgba(0, 122, 255, 0.2);
}

/* Trend Chart */
.trend-chart {
  padding: 4px 0;
}

.trend-bars {
  display: flex;
  align-items: flex-end;
  gap: 6px;
  height: 50px;
  padding-bottom: 4px;
  border-bottom: 1px solid var(--border);
}

.trend-bar {
  flex: 1;
  background: linear-gradient(180deg, var(--accent) 0%, rgba(0, 122, 255, 0.4) 100%);
  border-radius: 3px 3px 0 0;
  min-height: 8px;
  transition: height 0.3s ease;
}

.trend-labels {
  display: flex;
  justify-content: space-between;
  margin-top: 4px;
  font-size: 10px;
  color: var(--text-tertiary);
}

.inspector-actions {
  padding: 10px 12px;
  border-top: 1px solid var(--border);
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.btn {
  flex: 1;
  font-family: inherit;
  font-size: 12px;
  font-weight: 500;
  padding: 6px 10px;
  border-radius: 6px;
  border: 1px solid var(--border-strong);
  background: linear-gradient(180deg, #fff 0%, #f2f2f3 100%);
  color: var(--text);
  cursor: pointer;
  transition: filter 0.12s, box-shadow 0.12s;
}

.btn:hover { filter: brightness(1.02); }
.btn:active { filter: brightness(0.98); }

.btn-primary {
  border-color: rgba(0, 122, 255, 0.45);
  background: linear-gradient(180deg, #4da2ff 0%, #007aff 100%);
  color: #fff;
}

/* Status Bar */
.statusline {
  height: 24px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  padding: 0 12px;
  font-size: 11px;
  color: var(--text-tertiary);
  background: linear-gradient(180deg, #e9e9eb 0%, #e2e2e5 100%);
  border-top: 1px solid var(--border);
}

.statusline .sep { margin: 0 8px; opacity: 0.5; }

.prediction-overview {
  display: grid;
  gap: 12px;
}

.prediction-overview__row {
  display: grid;
  gap: 10px;
  padding: 14px 16px;
  border-radius: 16px;
  border: 1px solid rgba(0, 0, 0, 0.06);
  background: rgba(255, 255, 255, 0.72);
}

.prediction-overview__row--danger {
  border-color: rgba(255, 59, 48, 0.18);
}

.prediction-overview__row--warning {
  border-color: rgba(255, 149, 0, 0.18);
}

.prediction-overview__row--success {
  border-color: rgba(52, 199, 89, 0.18);
}

.prediction-overview__main p,
.prediction-overview__meta {
  color: var(--text-secondary);
  line-height: 1.6;
}

.prediction-overview__spark {
  height: 30px;
  color: var(--accent);
}

.prediction-overview__spark svg {
  width: 100%;
  height: 100%;
}

.prediction-overview__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 12px;
}

/* Responsive */
@media (max-width: 900px) {
  .portrait-page { padding: 12px; }
  .mac-window { width: 100%; }
  .inspector { width: 260px; }
  .sidebar { width: 190px; }
  .metric-cards-grid { grid-template-columns: 1fr; }
  .profile-sections { grid-template-columns: 1fr; }
  .diagnosis-sections { grid-template-columns: 1fr; }
}

@media (max-width: 720px) {
  .split-root { flex-direction: column; }
  .sidebar, .inspector {
    width: 100%;
    border-right: none;
    border-left: none;
    border-bottom: 1px solid var(--border);
  }
  .canvas-pane { min-height: 280px; }
}

/* ─── 知识热力图 ────────────────────────────────────────── */
.heatmap-view {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.heatmap-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.heatmap-toolbar-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--text);
}

.hm-refresh-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 12px;
  font-size: 11px;
  font-family: inherit;
  font-weight: 600;
  border-radius: 7px;
  border: 1px solid var(--border, rgba(0,0,0,0.08));
  background: rgba(255,255,255,0.6);
  color: var(--text-secondary);
  cursor: pointer;
  transition: background 0.12s;
}

.hm-refresh-btn:hover { background: #fff; }
.hm-refresh-btn svg { width: 12px; height: 12px; }

/* Loading */
.hm-loading {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 24px 0;
  color: var(--text-tertiary);
  font-size: 12px;
}

.hm-spin {
  width: 16px;
  height: 16px;
  animation: hm-rotate 0.8s linear infinite;
}

@keyframes hm-rotate { to { transform: rotate(360deg); } }

/* Weak banner */
.hm-weak-banner {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  padding: 12px 14px;
  background: rgba(255,149,0,0.08);
  border: 1px solid rgba(255,149,0,0.20);
  border-radius: var(--radius, 8px);
}

.hm-weak-banner svg {
  width: 18px;
  height: 18px;
  flex-shrink: 0;
  color: #FF9500;
  margin-top: 1px;
}

.hm-weak-banner__body {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}

.hm-weak-banner__title {
  font-size: 12px;
  font-weight: 700;
  color: #d97706;
}

.hm-weak-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.hm-weak-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 10px;
  border-radius: 20px;
  font-size: 11px;
  font-weight: 600;
  background: rgba(255,149,0,0.12);
  color: #d97706;
  border: 1px solid rgba(255,149,0,0.22);
}

.hm-weak-chip em {
  font-style: normal;
  font-size: 10px;
  opacity: 0.8;
}

/* Empty */
.hm-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 32px;
  color: var(--text-tertiary);
  font-size: 12px;
  background: rgba(0,0,0,0.02);
  border: 1px dashed var(--border, rgba(0,0,0,0.08));
  border-radius: var(--radius, 8px);
}

.hm-empty svg { width: 20px; height: 20px; opacity: 0.5; }

/* Grid */
.hm-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.hm-chip {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 8px 12px;
  border-radius: 10px;
  border: 1px solid transparent;
  min-width: 90px;
  cursor: default;
  transition: transform 0.12s, box-shadow 0.12s;
}

.hm-chip:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0,0,0,0.10);
}

.hm-chip__name {
  font-size: 12px;
  font-weight: 600;
  color: inherit;
  line-height: 1.3;
}

.hm-chip__rate {
  font-size: 10px;
  opacity: 0.75;
  font-variant-numeric: tabular-nums;
}

.hm-chip__label {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

/* Color variants */
.hm-chip-strong {
  background: rgba(52,199,89,0.12);
  border-color: rgba(52,199,89,0.22);
  color: #16a34a;
}

.hm-chip-medium {
  background: rgba(0,122,255,0.10);
  border-color: rgba(0,122,255,0.18);
  color: #1d4ed8;
}

.hm-chip-weak {
  background: rgba(244,63,94,0.10);
  border-color: rgba(244,63,94,0.20);
  color: #dc2626;
}

/* Legend */
.hm-legend {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 4px;
}

.hm-legend-item {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 20px;
  font-size: 11px;
  font-weight: 600;
  border: 1px solid transparent;
}
</style>
