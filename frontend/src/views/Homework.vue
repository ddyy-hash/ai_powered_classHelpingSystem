<template>
  <div class="homework-page">
    <!-- macOS Window Card -->
    <div class="mac-window" role="application" aria-label="作业中心">

      <!-- Title Bar -->
      <header class="titlebar">
        <div class="titlebar-title">作业中心 — {{ isTeacher ? 'TEACHER MODE' : 'STUDENT MODE' }}</div>
        <span class="titlebar-hint">{{ isTeacher ? '批改队列管理' : '作业列表与批注回看' }}</span>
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

        <button type="button" class="tb-btn" title="上传作业" @click="showUpload = true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
            <polyline points="17,8 12,3 7,8"/>
            <line x1="12" y1="3" x2="12" y2="15"/>
          </svg>
          上传/提交作业
        </button>

        <!-- 教师专属：上传参考答案到 RAG 知识库 -->
        <button v-if="isTeacher" type="button" class="tb-btn tb-btn--ref" title="上传参考答案（供 AI 批改检索）" @click="showRefUpload = true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 013 3L7 19l-4 1 1-4L16.5 3.5z"/>
          </svg>
          参考答案
        </button>

        <button type="button" class="tb-btn tb-btn--gen" title="生成作业" @click="openGenDialog">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
          </svg>
          生成作业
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
            placeholder="搜索文件名、课程…"
            autocomplete="off"
          />
        </div>

        <button type="button" class="tb-btn" title="同步数据" @click="loadHomework">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M23 4v6h-6"/><path d="M20.49 15a9 9 0 11-2.12-9.36L23 10"/>
          </svg>
          同步
        </button>
      </div>

      <!-- Main Content: Two-column layout -->
      <div class="split-root">

        <!-- MIDDLE: Homework List -->
        <section class="canvas-pane" aria-label="作业列表">
          <div class="canvas-toolbar">
            <span class="canvas-title">作业列表</span>
            <span class="hint">{{ filteredHomework.length }} 项 · 点击查看详情</span>
          </div>

          <div class="canvas-body">
            <div class="canvas-grid" aria-hidden="true"></div>

            <!-- ═══ QUEUE view (default) ═══ -->
            <template v-if="activeView === 'queue'">
              <!-- AI 生成作业区域 -->
              <div v-if="filteredGeneratedHomework.length" class="homework-section">
                <div class="section-header">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M12 2L2 7l10 5 10-5-10-5z"/>
                    <path d="M2 17l10 5 10-5"/>
                    <path d="M2 12l10 5 10-5"/>
                  </svg>
                  <span>AI 生成作业</span>
                  <span class="section-count">{{ filteredGeneratedHomework.length }}</span>
                  <button
                    type="button"
                    class="section-export-btn"
                    title="一键导出所有AI生成作业"
                    @click.stop="exportAllGeneratedHomework()"
                  >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
                      <polyline points="7,10 12,15 17,10"/>
                      <line x1="12" y1="15" x2="12" y2="3"/>
                    </svg>
                    导出全部
                  </button>
                </div>
                <div class="homework-list">
                  <button
                    v-for="(item, index) in filteredGeneratedHomework"
                    :key="item.id"
                    type="button"
                    class="homework-card generated"
                    :class="{ active: selectedHomework?.id === item.id }"
                    :style="{ animationDelay: index * 50 + 'ms' }"
                    @click="selectHomework(item)"
                  >
                    <div class="homework-card-icon generated">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M12 2L2 7l10 5 10-5-10-5z"/>
                        <path d="M2 17l10 5 10-5"/>
                        <path d="M2 12l10 5 10-5"/>
                      </svg>
                    </div>
                    <div class="homework-card-content">
                      <div class="homework-card-title">{{ item.filename }}</div>
                      <div class="homework-card-meta">
                        <span class="meta-tag">{{ item.course }}</span>
                        <span class="meta-tag">{{ item.question_count }} 题</span>
                      </div>
                      <div class="homework-card-time">{{ item.uploadTime }}</div>
                    </div>
                    <div class="homework-card-status">
                      <span class="status-badge" :class="item.status">
                        {{ item.status === 'reviewed' ? '已处理' : '待处理' }}
                      </span>
                    </div>
                  </button>
                </div>
              </div>

              <!-- 学生上交作业区域 -->
              <div v-if="filteredSubmittedHomework.length" class="homework-section">
                <div class="section-header">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                    <polyline points="14,2 14,8 20,8"/>
                  </svg>
                  <span>学生上交作业</span>
                  <span class="section-count">{{ filteredSubmittedHomework.length }}</span>
                  <button
                    type="button"
                    class="section-export-btn"
                    title="一键导出学生作业列表为Excel表格"
                    @click.stop="exportSubmittedHomework()"
                  >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
                      <polyline points="7,10 12,15 17,10"/>
                      <line x1="12" y1="15" x2="12" y2="3"/>
                    </svg>
                    导出表格
                  </button>
                </div>
                <div class="homework-list">
                  <button
                    v-for="(item, index) in filteredSubmittedHomework"
                    :key="item.id"
                    type="button"
                    class="homework-card"
                    :class="{ active: selectedHomework?.id === item.id }"
                    :style="{ animationDelay: (filteredGeneratedHomework.length + index) * 50 + 'ms' }"
                    @click="selectHomework(item)"
                  >
                    <div class="homework-card-icon" :class="item.status">
                      <svg v-if="item.status === 'reviewed'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <polyline points="20,6 9,17 4,12"/>
                      </svg>
                      <svg v-else-if="item.status === 'pending'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <circle cx="12" cy="12" r="10"/><polyline points="12,6 12,12 16,14"/>
                      </svg>
                      <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                        <polyline points="14,2 14,8 20,8"/>
                      </svg>
                    </div>
                    <div class="homework-card-content">
                      <div class="homework-card-title">{{ item.filename }}</div>
                      <div class="homework-card-meta">
                        <span class="meta-tag">{{ item.course }}</span>
                        <span class="meta-tag">{{ item.uploader }}</span>
                      </div>
                      <div class="homework-card-time">{{ item.uploadTime }}</div>
                    </div>
                    <div class="homework-card-status">
                      <span class="status-badge" :class="item.status">
                        {{ item.status === 'reviewed' ? '已处理' : '待处理' }}
                      </span>
                      <span v-if="item.score !== null" class="score-badge">{{ item.score }}分</span>
                    </div>
                  </button>
                </div>
              </div>
            </template>

            <!-- ═══ GRID view ═══ -->
            <template v-else-if="activeView === 'grid'">
              <div class="grid-view">
                <div
                  v-for="item in filteredHomework"
                  :key="item.id"
                  class="grid-card"
                  :class="{ active: selectedHomework?.id === item.id, generated: item.isGenerated }"
                  @click="selectHomework(item)"
                >
                  <div class="grid-card__icon" :class="item.status">
                    <svg v-if="item.isGenerated" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                      <path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/>
                    </svg>
                    <svg v-else-if="item.status === 'reviewed'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                      <polyline points="20,6 9,17 4,12"/>
                    </svg>
                    <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                      <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                      <polyline points="14,2 14,8 20,8"/>
                    </svg>
                  </div>
                  <div class="grid-card__name">{{ item.filename }}</div>
                  <div class="grid-card__meta">
                    <span class="meta-tag">{{ item.course }}</span>
                  </div>
                  <div class="grid-card__footer">
                    <span class="status-badge" :class="item.status">
                      {{ item.status === 'reviewed' ? '已处理' : '待处理' }}
                    </span>
                    <span v-if="item.score !== null" class="score-badge">{{ item.score }}分</span>
                  </div>
                </div>
              </div>
            </template>

            <!-- ═══ TIMELINE view ═══ -->
            <template v-else-if="activeView === 'timeline'">
              <div class="timeline-view">
                <template v-for="(group, date) in timelineGroups" :key="date">
                  <div class="timeline-date-label">{{ date }}</div>
                  <div
                    v-for="item in group"
                    :key="item.id"
                    class="timeline-item"
                    :class="{ active: selectedHomework?.id === item.id }"
                    @click="selectHomework(item)"
                  >
                    <div class="timeline-dot" :class="item.status"></div>
                    <div class="timeline-content">
                      <div class="timeline-title">{{ item.filename }}</div>
                      <div class="timeline-sub">
                        <span class="meta-tag">{{ item.course }}</span>
                        <span class="meta-tag">{{ item.uploader }}</span>
                        <span class="status-badge" :class="item.status">
                          {{ item.status === 'reviewed' ? '已处理' : '待处理' }}
                        </span>
                      </div>
                    </div>
                    <div v-if="item.score !== null" class="timeline-score">{{ item.score }}分</div>
                  </div>
                </template>
                <div v-if="!filteredHomework.length" class="canvas-placeholder">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                    <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                    <polyline points="14,2 14,8 20,8"/>
                  </svg>
                  <h3>暂无作业</h3>
                  <p>时间线视图下无匹配作业</p>
                </div>
              </div>
            </template>

            <!-- Empty State -->
            <div v-if="!filteredHomework.length && activeView === 'queue'" class="canvas-placeholder">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                <polyline points="14,2 14,8 20,8"/>
              </svg>
              <h3>暂无作业</h3>
              <p>{{ activeFilter === 'all' ? '当前列表为空，点击上方按钮提交作业' : '该筛选条件下没有作业' }}</p>
            </div>
          </div>
        </section>

        <!-- RIGHT: Inspector - Detail & Preview -->
        <aside class="inspector" aria-label="作业详情">
          <div class="inspector-header">{{ isTeacher ? '批改详情' : '作业详情' }}</div>
          <div class="inspector-body">

            <div v-if="!selectedHomework" class="inspector-empty">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                <polyline points="14,2 14,8 20,8"/>
                <line x1="16" y1="13" x2="8" y2="13"/>
                <line x1="16" y1="17" x2="8" y2="17"/>
              </svg>
              <h4>选择一份作业</h4>
              <p>从左侧列表中选择作业后，这里会展示详细信息和批注。</p>
            </div>

            <div v-else class="homework-detail">
              <div class="group-box">
                <h5>基本信息</h5>
                <div class="row"><span>文件名</span><span>{{ selectedHomework.filename }}</span></div>
                <div class="row"><span>课程</span><span>{{ selectedHomework.course }}</span></div>
                <div class="row"><span>上传者</span><span>{{ selectedHomework.uploader }}</span></div>
                <div class="row"><span>时间</span><span>{{ selectedHomework.uploadTime }}</span></div>
                <div class="row">
                  <span>状态</span>
                  <span class="status-badge" :class="selectedHomework.status">
                    {{ selectedHomework.status === 'reviewed' ? '已处理' : '待处理' }}
                  </span>
                </div>
              </div>

              <!-- ── 批改进度条（始终在最顶层，不依赖 showStudentReviewWorkspace） ── -->
              <div v-if="grading" class="group-box grading-progress-global">
                <h5>Kimi 智能批改</h5>
                <div class="grading-progress">
                  <div class="progress-bar">
                    <div class="progress-fill" :style="{ width: gradingProgress + '%' }"></div>
                  </div>
                  <div class="progress-text">{{ gradingPhase || '正在批改中…' }}</div>
                </div>
              </div>

              <template v-if="showStudentReviewWorkspace">
                <div class="student-review-stack">
                  <StudentReviewSummary
                    :review="normalizedReviewResult"
                    :loading="reviewLoading"
                    :error="reviewLoadError"
                    :grading="grading"
                    :grading-progress="gradingProgress"
                    :grading-phase="gradingPhase"
                  />
                  <StudentReviewIssues
                    :issues="normalizedReviewResult?.issues || []"
                    :evidence-chain="normalizedReviewResult?.evidenceChain || []"
                    :loading="reviewLoading"
                    :error="reviewLoadError"
                  />
                  <StudentReviewArtifact
                    :review="normalizedReviewResult"
                    :loading="reviewLoading"
                    :error="reviewLoadError"
                  />
                </div>
              </template>

              <template v-else>
                <!-- Kimi 批改进度 / 结果 -->
                <div v-if="grading || gradingResult" class="group-box grading-result">
                  <h5>Kimi 智能批改</h5>

                  <!-- 进度条 -->
                  <div v-if="grading" class="grading-progress">
                    <div class="progress-bar">
                      <div class="progress-fill" :style="{ width: gradingProgress + '%' }"></div>
                    </div>
                    <div class="progress-text">{{ gradingPhase }}</div>
                  </div>

                  <!-- 批改结果 -->
                  <div v-if="gradingResult && !grading" class="grading-done">
                    <div class="score-row">
                      <span class="score-label">得分</span>
                      <span class="score-value" :class="{
                        excellent: gradingResult.score >= 90,
                        good: gradingResult.score >= 70 && gradingResult.score < 90,
                        medium: gradingResult.score >= 60 && gradingResult.score < 70,
                        poor: gradingResult.score < 60
                      }">
                        {{ gradingResult.score }}/{{ gradingResult.total_score }}
                      </span>
                    </div>
                    <div class="issue-count">
                      共发现 <strong>{{ gradingResult.issue_count }}</strong> 个问题
                    </div>
                    <div class="grading-summary">{{ gradingResult.summary }}</div>
                    <div v-if="gradedImagePreviewUrl" class="graded-image-wrap">
                      <div class="graded-image-label">批改图预览（红勾/红叉按各题手写区域定位；相机图已做方向校正）</div>
                      <img :src="gradedImagePreviewUrl" alt="批改后的作业图片" class="graded-image" />
                    </div>
                  </div>
                </div>

                <!-- Comments Rail -->
                <div class="group-box">
                  <h5>{{ isTeacher ? '批注轨' : 'AI 批注' }}</h5>
                  <div class="comments-list">
                    <div v-for="comment in selectedComments" :key="comment.title" class="comment-item">
                      <div class="comment-title">{{ comment.title }}</div>
                      <p class="comment-desc">{{ comment.description }}</p>
                    </div>
                    <div v-if="!selectedComments.length" class="no-comments">
                      暂无批注
                    </div>
                  </div>
                </div>
              </template>
            </div>
          </div>

          <div class="inspector-actions">
            <button type="button" class="btn" @click="selectedHomework?.isGenerated ? downloadGeneratedHomework(selectedHomework) : downloadHomework(selectedHomework)">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="margin-right:4px;vertical-align:-2px">
                <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
                <polyline points="7 10 12 15 17 10"/>
                <line x1="12" y1="15" x2="12" y2="3"/>
              </svg>
              {{ downloadButtonLabel }}
            </button>
            <!-- AI 生成作业的删除按钮 -->
            <button
              v-if="selectedHomework?.isGenerated"
              type="button"
              class="btn btn-danger"
              @click="deleteGeneratedHomework(selectedHomework)">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="margin-right:4px;vertical-align:-2px">
                <polyline points="3 6 5 6 21 6"/>
                <path d="M19 6v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6m3 0V4a2 2 0 012-2h4a2 2 0 012 2v2"/>
              </svg>
              删除
            </button>
            <!-- 智能批改按钮：教师和学生均可触发，仅对上传作业（非AI生成）有效 -->
            <button
              v-if="selectedHomework?.filename && !selectedHomework?.isGenerated"
              type="button"
              class="btn btn-primary"
              :disabled="grading"
              @click="startKimiGrade(selectedHomework)"
            >
              {{ grading ? '批改中…' : 'Kimi 智能批改' }}
            </button>
            <button v-if="isTeacher && selectedHomework?.status === 'pending' && !selectedHomework?.isGenerated" type="button" class="btn btn-primary" @click="markReviewed(selectedHomework)">标记已批改</button>
            <button v-if="isTeacher || (!isTeacher && selectedHomework?.uploader === authStore.user?.id && !selectedHomework?.isGenerated)" type="button" class="btn btn-danger" @click="removeHomework(selectedHomework)">删除</button>
          </div>
        </aside>
      </div>

      <!-- Status Bar -->
      <footer class="statusline">
        <span>作业中心</span>
        <span class="sep">|</span>
        <span>总计: {{ stats.total }}</span>
        <span class="sep">|</span>
        <span>待处理: {{ stats.pending }}</span>
        <span class="sep">|</span>
        <span>模式: {{ isTeacher ? '教师' : '学生' }}</span>
      </footer>

      </div>

      <!-- Bottom Floating Ellipse Dock -->
      <div class="dock-bar">
      <div class="dock-inner">
        <button
          v-for="chip in statusChips"
          :key="chip.value"
          type="button"
          class="dock-item"
          :class="{ active: activeFilter === chip.value }"
          @click="activeFilter = chip.value"
        >
          <span class="dock-dot" :style="{ background: chip.color }"></span>
          <span class="dock-label">{{ chip.label }}</span>
          <span class="dock-count">{{ chip.count }}</span>
        </button>
        <div class="dock-divider"></div>
        <div class="dock-stats">
          <span class="stat-item">
            <span class="stat-label">总计</span>
            <span class="stat-value">{{ stats.total }}</span>
          </span>
          <span class="stat-item">
            <span class="stat-label">待处理</span>
            <span class="stat-value warning">{{ stats.pending }}</span>
          </span>
        </div>
      </div>
    </div>

    <!-- Upload Dialog -->
    <Teleport to="body">
      <div v-if="showUpload" class="dialog-root">
        <div class="dialog-backdrop" aria-hidden="true" @click="showUpload = false"></div>
        <div class="auth-card" role="dialog" aria-modal="true" @click.stop>
          <div class="auth-modal-close" @click="showUpload = false">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M18 6L6 18M6 6l12 12"/>
            </svg>
          </div>

          <!-- Content -->
          <div class="auth-card-content auth-form-panel">
            <div class="auth-panel__header">
              <div class="auth-panel__eyebrow">Upload</div>
              <h2 class="auth-panel__title">{{ isTeacher ? '上传示例作业' : '提交作业' }}</h2>
              <p class="auth-panel__sub">{{ isTeacher ? '上传一份示例作业供学生参考' : '上传你的作业文档，AI 将自动批改' }}</p>
            </div>

            <div class="auth-form">
              <!-- File picker -->
              <div class="form-group">
                <label class="input-label">选择文件</label>
                <div class="input-wrap file-input-wrapper" @click="fileInputRef?.click()">
                  <svg class="input-icon" viewBox="0 0 20 20" fill="none">
                    <path d="M14 3H6a2 2 0 00-2 2v10a2 2 0 002 2h8a2 2 0 002-2V5a2 2 0 00-2-2z" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
                    <polyline points="14,3 14,8 19,8" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
                  </svg>
                  <span class="file-name">{{ selectedFile?.name || '点击选择文件（支持 doc/docx/pdf 与图片）' }}</span>
                  <input ref="fileInputRef" type="file" class="visually-hidden" accept=".doc,.docx,.pdf,image/*" @change="onFileChange" />
                </div>
              </div>

              <!-- Course -->
              <div class="form-group">
                <label class="input-label">课程名称</label>
                <div class="input-wrap">
                  <svg class="input-icon" viewBox="0 0 20 20" fill="none">
                    <path d="M2 6h16M2 10h10M2 14h6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
                  </svg>
                  <select class="input-field input-field--icon" v-model="uploadForm.course" style="appearance:auto">
                    <option value="">请选择课程</option>
                    <option v-for="opt in COURSE_OPTIONS" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
                  </select>
                </div>
              </div>

              <!-- Note -->
              <div class="form-group">
                <label class="input-label">备注（可选）</label>
                <div class="input-wrap">
                  <textarea class="input-field" v-model="uploadForm.note" placeholder="补充作业说明或要求…" rows="3"></textarea>
                </div>
              </div>

              <!-- Actions -->
              <div class="auth-switch">
                <button type="button" class="btn" @click="showUpload = false">取消</button>
                <button type="button" class="btn btn-primary auth-submit" :disabled="uploading || !selectedFile" @click="uploadHomework">
                  <svg v-if="uploading" class="spin" width="16" height="16" viewBox="0 0 24 24" fill="none">
                    <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2" stroke-dasharray="32" stroke-dashoffset="10"/>
                  </svg>
                  {{ uploading ? '上传中…' : '确认上传' }}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- 生成作业 Dialog -->
    <Teleport to="body">
      <div v-if="showGenDialog" class="dialog-root">
        <div class="dialog-backdrop" aria-hidden="true" @click="showGenDialog = false"></div>
        <div class="auth-card" role="dialog" aria-modal="true" @click.stop>
          <div class="auth-modal-close" @click="showGenDialog = false">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M18 6L6 18M6 6l12 12"/>
            </svg>
          </div>

          <div class="auth-card-content auth-form-panel">
            <div class="auth-panel__header">
              <div class="auth-panel__eyebrow">AI Generate</div>
              <h2 class="auth-panel__title">生成作业练习</h2>
              <p class="auth-panel__sub">结合知识库内容，大模型生成针对性的作业 PDF</p>
            </div>

            <div class="auth-form">
              <!-- 知识库信息 -->
              <div class="form-group">
                <label class="input-label">知识库 <span class="label-hint">（从知识库获取内容生成作业）</span></label>
                <div class="input-wrap">
                  <svg class="input-icon" viewBox="0 0 20 20" fill="none">
                    <path d="M2 6h16M2 10h10M2 14h6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
                  </svg>
                  <input class="input-field input-field--icon" type="text" readonly :value="genCourses.length ? `${genCourses.length} 个课程，共 ${genCourses.reduce((a, c) => a + (c.point_count || 0), 0)} 个知识点` : '正在加载知识库...'" style="padding-left:44px;cursor:default;background:#f5f5f5" />
                </div>
              </div>

              <!-- 作业标题 -->
              <div class="form-group">
                <label class="input-label">作业标题 <span class="label-hint">（可选，自动生成）</span></label>
                <div class="input-wrap">
                  <svg class="input-icon" viewBox="0 0 20 20" fill="none">
                    <path d="M9 2H6a2 2 0 00-2 2v12a2 2 0 002 2h8a2 2 0 002-2V9l-5-7z" stroke="currentColor" stroke-width="1.5"/>
                    <path d="M9 2v7h7" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
                  </svg>
                  <input class="input-field input-field--icon" v-model="genForm.title" type="text" placeholder="例如：Python 基础练习" />
                </div>
              </div>

              <!-- 题目数量 -->
              <div class="form-group">
                <label class="input-label">题目数量 <span class="label-hint">{{ genForm.question_count }} 道</span></label>
                <input class="input-range" type="range" min="3" max="30" v-model.number="genForm.question_count" />
                <div class="range-labels"><span>3</span><span>30</span></div>
              </div>

              <!-- 题型选择 -->
              <div class="form-group">
                <label class="input-label">题型</label>
                <div class="checkbox-group">
                  <label class="checkbox-item" v-for="t in questionTypeOptions" :key="t.value">
                    <input type="checkbox" :value="t.value" v-model="genForm.question_types" />
                    <span>{{ t.label }}</span>
                  </label>
                </div>
              </div>

              <!-- 难度 -->
              <div class="form-group">
                <label class="input-label">难度</label>
                <div class="radio-group">
                  <label class="radio-item" v-for="d in difficultyOptions" :key="d.value">
                    <input type="radio" :value="d.value" v-model="genForm.difficulty" />
                    <span>{{ d.label }}</span>
                  </label>
                </div>
              </div>

              <!-- 包含答案 -->
              <div class="form-group">
                <label class="checkbox-single">
                  <input type="checkbox" v-model="genForm.include_answers" />
                  <span>生成时包含参考答案（学生会看到答案区）</span>
                </label>
              </div>

              <!-- 生成进度 -->
              <div v-if="genStatus" class="gen-status" :class="genStatus">
                <svg v-if="genStatus === 'generating'" class="spin" width="16" height="16" viewBox="0 0 24 24" fill="none">
                  <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2" stroke-dasharray="32" stroke-dashoffset="10"/>
                </svg>
                <svg v-else-if="genStatus === 'success'" width="16" height="16" viewBox="0 0 24 24" fill="none">
                  <path d="M20 6L9 17l-5-5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
                </svg>
                <svg v-else width="16" height="16" viewBox="0 0 24 24" fill="none">
                  <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2"/>
                  <line x1="12" y1="8" x2="12" y2="12" stroke="currentColor" stroke-width="2"/>
                  <line x1="12" y1="16" x2="12.01" y2="16" stroke="currentColor" stroke-width="2"/>
                </svg>
                <span>{{ genStatusText }}</span>
              </div>

              <!-- 生成进度条 -->
              <div v-if="genStatus === 'generating'" class="gen-progress-bar">
                <div class="gen-progress-fill"></div>
              </div>

              <!-- 预览 -->
              <div v-if="genResult?.preview_questions?.length" class="gen-preview">
                <div class="gen-preview-title">题目预览（前3道）</div>
                <div class="gen-preview-list">
                  <div v-for="(q, i) in genResult.preview_questions" :key="i" class="gen-preview-item">
                    <span class="gen-q-num">{{ i + 1 }}.</span>
                    <span class="gen-q-text">{{ q.question?.slice(0, 60) }}{{ q.question?.length > 60 ? '…' : '' }}</span>
                    <span class="gen-q-type">{{ { choice: '选择', blank: '填空', short_answer: '简答', coding: '编程' }[q.type] || q.type }}</span>
                  </div>
                </div>
              </div>

              <!-- Actions -->
              <div class="auth-switch">
                <button type="button" class="btn" @click="showGenDialog = false" :disabled="genStatus === 'generating'">取消</button>
                <button type="button" class="btn btn-primary auth-submit"
                  :disabled="genStatus === 'generating'"
                  @click="handleGenerateHomework">
                  <svg v-if="genStatus === 'generating'" class="spin" width="16" height="16" viewBox="0 0 24 24" fill="none">
                    <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2" stroke-dasharray="32" stroke-dashoffset="10"/>
                  </svg>
                  {{ genStatus === 'generating' ? '生成中…' : genResult ? '重新生成' : '开始生成' }}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- 教师参考答案上传 Dialog -->
    <Teleport to="body">
      <div v-if="showRefUpload" class="dialog-root">
        <div class="dialog-backdrop" aria-hidden="true" @click="showRefUpload = false"></div>
        <div class="auth-card" role="dialog" aria-modal="true" @click.stop>
          <div class="auth-modal-close" @click="showRefUpload = false">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M18 6L6 18M6 6l12 12"/>
            </svg>
          </div>

          <div class="auth-card-content auth-form-panel">
            <div class="auth-panel__header">
              <div class="auth-panel__eyebrow">Reference RAG</div>
              <h2 class="auth-panel__title">上传参考答案</h2>
              <p class="auth-panel__sub">上传教师答案 DOCX/PDF，AI 批改时将自动检索作为参照依据</p>
            </div>

            <div class="auth-form">
              <!-- 课程 -->
              <div class="form-group">
                <label class="input-label">课程名称 <span class="label-hint">（用于检索时的命名空间）</span></label>
                <div class="input-wrap">
                  <svg class="input-icon" viewBox="0 0 20 20" fill="none">
                    <path d="M2 6h16M2 10h10M2 14h6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>
                  </svg>
                  <input class="input-field input-field--icon" v-model="refForm.course" type="text" placeholder="例如：Java OOP" />
                </div>
              </div>

              <!-- 文件 -->
              <div class="form-group">
                <label class="input-label">参考答案文件 <span class="label-hint">（.docx / .doc / .pdf）</span></label>
                <div class="input-wrap file-input-wrapper" @click="refFileInputRef?.click()">
                  <svg class="input-icon" viewBox="0 0 20 20" fill="none">
                    <path d="M14 3H6a2 2 0 00-2 2v10a2 2 0 002 2h8a2 2 0 002-2V5a2 2 0 00-2-2z" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
                    <polyline points="14,3 14,8 19,8" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
                  </svg>
                  <span class="file-name">{{ refSelectedFile?.name || '点击选择参考答案文件' }}</span>
                  <input ref="refFileInputRef" type="file" class="visually-hidden" accept=".doc,.docx,.pdf" @change="onRefFileChange" />
                </div>
              </div>

              <!-- 上传状态 -->
              <div v-if="refUploadStatus" class="gen-status" :class="refUploadStatus">
                <svg v-if="refUploadStatus === 'uploading'" class="spin" width="16" height="16" viewBox="0 0 24 24" fill="none">
                  <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2" stroke-dasharray="32" stroke-dashoffset="10"/>
                </svg>
                <svg v-else-if="refUploadStatus === 'success'" width="16" height="16" viewBox="0 0 24 24" fill="none">
                  <path d="M20 6L9 17l-5-5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
                </svg>
                <svg v-else width="16" height="16" viewBox="0 0 24 24" fill="none">
                  <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2"/>
                  <line x1="12" y1="8" x2="12" y2="12" stroke="currentColor" stroke-width="2"/>
                  <line x1="12" y1="16" x2="12.01" y2="16" stroke="currentColor" stroke-width="2"/>
                </svg>
                <span>{{ refUploadStatusText }}</span>
              </div>

              <!-- Actions -->
              <div class="auth-switch">
                <button type="button" class="btn" @click="showRefUpload = false" :disabled="refUploadStatus === 'uploading'">取消</button>
                <button
                  type="button"
                  class="btn btn-primary auth-submit"
                  :disabled="refUploadStatus === 'uploading' || !refSelectedFile || !refForm.course"
                  @click="uploadReference"
                >
                  <svg v-if="refUploadStatus === 'uploading'" class="spin" width="16" height="16" viewBox="0 0 24 24" fill="none">
                    <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2" stroke-dasharray="32" stroke-dashoffset="10"/>
                  </svg>
                  {{ refUploadStatus === 'uploading' ? '上传中…' : '确认上传' }}
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { homeworkApi, reviewApi, homeworkGenApi } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { summarizeHomework } from '@/utils/viewModels'
import { formatLocalTime } from '@/utils/viewModels'
import { normalizeHomeworkReviewResult } from '@/utils/homeworkReview'
import StudentReviewSummary from '@/components/homework/StudentReviewSummary.vue'
import StudentReviewIssues from '@/components/homework/StudentReviewIssues.vue'
import StudentReviewArtifact from '@/components/homework/StudentReviewArtifact.vue'

const authStore = useAuthStore()
const isTeacher = computed(() => authStore.user?.role === 'teacher' || authStore.user?.role === 'admin')

// View modes
const viewModes = [
  { label: '队列', value: 'queue' },
  { label: '网格', value: 'grid' },
  { label: '时间线', value: 'timeline' }
]
const activeView = ref('queue')
const searchQuery = ref('')

// Filter
const activeFilter = ref('all')

// Homework data
const homeworkItems = ref([])
const selectedHomework = ref(null)
const showUpload = ref(false)
const uploading = ref(false)
const selectedFile = ref(null)
const fileInputRef = ref(null)

// Kimi AI 批改状态
const grading = ref(false)
const gradingProgress = ref(0)
const gradingPhase = ref('')
const gradingResult = ref(null) // { review_id, score, issues, graded_file_url, ... }
const reviewLoading = ref(false)
const reviewLoadError = ref('')

const gradedImagePreviewUrl = computed(() => {
  const r = gradingResult.value
  if (r?.preview_url) return r.preview_url
  if (!r?.graded_file_url) return ''
  const name = (r.graded_filename || '').toLowerCase()
  if (/\.(png|jpe?g|webp|gif)$/i.test(name) || r.graded_image === true) {
    return r.graded_file_url
  }
  return ''
})

const normalizedReviewResult = computed(() => normalizeHomeworkReviewResult(gradingResult.value))

const showStudentReviewWorkspace = computed(() => {
  if (!selectedHomework.value || selectedHomework.value?.isGenerated) return false
  // 学生始终显示；教师在主动批改时（grading 中或已有批改结果）也显示
  if (!isTeacher.value) return true
  return grading.value || Boolean(gradingResult.value)
})

const downloadButtonLabel = computed(() => {
  if (selectedHomework.value?.isGenerated) {
    return '下载作业 PDF'
  }
  if (normalizedReviewResult.value?.hasArtifact) {
    return normalizedReviewResult.value.downloadLabel
  }
  if (selectedHomework.value?.status === 'reviewed' || selectedHomework.value?.hasReview) {
    return '下载批改结果'
  }
  return '下载'
})

const uploadForm = ref({
  course: '',
  note: ''
})

// 固定课程选项（与后端 RAG 匹配的标准名称）
const COURSE_OPTIONS = [
  { label: '面向对象程序设计（Java）', value: '面向对象程序设计（Java）' },
  { label: '计算机科学与技术专业导论', value: '计算机科学与技术专业导论' },
]

// ========== 生成作业 ==========
const showGenDialog = ref(false)
const genStatus = ref('') // '' | 'generating' | 'success' | 'error'
const genStatusText = ref('')
const genResult = ref(null)
const genCourses = ref([]) // 知识库课程列表

const genForm = ref({
  title: '',
  question_count: 10,
  question_types: ['choice', 'blank'],
  difficulty: 'medium',
  include_answers: true
})

const questionTypeOptions = [
  { label: '选择题', value: 'choice' },
  { label: '填空题', value: 'blank' },
  { label: '简答题', value: 'short_answer' },
  { label: '编程题', value: 'coding' }
]

const difficultyOptions = [
  { label: '基础', value: 'easy' },
  { label: '中等', value: 'medium' },
  { label: '拓展', value: 'hard' },
  { label: '综合', value: 'mixed' }
]

async function openGenDialog() {
  showGenDialog.value = true
  genResult.value = null
  genStatus.value = ''
  genStatusText.value = ''
  // 加载知识库课程列表
  if (!genCourses.value.length) {
    try {
      const res = await homeworkGenApi.courses()
      genCourses.value = res?.data?.courses ?? []
    } catch {
      genCourses.value = []
    }
  }
}

async function handleGenerateHomework() {
  genStatus.value = 'generating'
  genStatusText.value = '正在连接服务器...'
  let genTick = null
  try {
    const phases = [
      { progress: 10, text: '正在连接服务器...' },
      { progress: 30, text: '正在获取知识库内容...' },
      { progress: 60, text: 'AI 正在生成题目...' },
      { progress: 85, text: '正在生成 PDF 文件...' },
      { progress: 95, text: '正在保存作业...' }
    ]
    let phaseIdx = 0
    genTick = setInterval(() => {
      if (phaseIdx < phases.length) {
        genStatusText.value = phases[phaseIdx].text
        phaseIdx++
      }
    }, 3000)

    const res = await homeworkGenApi.generate({
      title: genForm.value.title || undefined,
      question_count: genForm.value.question_count,
      question_types: genForm.value.question_types,
      difficulty: genForm.value.difficulty,
      include_answers: genForm.value.include_answers,
      knowledge_point_ids: undefined,
      created_by: authStore.user?.username || authStore.user?.id
    })

    if (genTick) {
      clearInterval(genTick)
      genTick = null
    }

    if (res.code === 200) {
      genResult.value = res.data
      genStatus.value = 'success'
      genStatusText.value = `生成成功！共 ${res.data.question_count} 道题`

      const aiItem = {
        id: res.data.homework_id,
        homework_id: res.data.homework_id,
        filename: `${res.data.title}.pdf`,
        course: res.data.course,
        uploader: authStore.user?.username || 'AI',
        uploadTime: new Date().toLocaleString('zh-CN'),
        status: 'reviewed',
        hasReview: true,
        isGenerated: true,
        generatedFileUrl: res.data.file_url,
        generatedHomeworkId: res.data.homework_id,
        questionCount: res.data.question_count,
        difficulty: res.data.difficulty
      }
      const exists = homeworkItems.value.find(i => i.homework_id === aiItem.homework_id)
      if (!exists) {
        homeworkItems.value.unshift(aiItem)
      }
      selectHomework(aiItem)
    } else {
      genStatus.value = 'error'
      genStatusText.value = res.message || '生成失败'
      ElMessage.error(res.message || '生成失败')
    }
  } catch (e) {
    genStatus.value = 'error'
    const errorMsg = e?.response?.data?.detail || e?.message || '网络错误'
    genStatusText.value = errorMsg
    ElMessage.error(`生成失败: ${errorMsg}`)
  } finally {
    if (genTick) clearInterval(genTick)
  }
}

async function downloadGeneratedHomework(item) {
  const hwId = item?.generatedHomeworkId || item?.homework_id || item?.id
  if (!hwId) {
    ElMessage.error('作业 ID 不存在')
    return
  }

  try {
    ElMessage.info('正在下载...')

    const token = localStorage.getItem('token')

    // 直接请求下载接口，绕过 axios 拦截器获取原始响应
    const response = await fetch(`/api/v1/homework-gen/download/${hwId}`, {
      headers: {
        ...(token ? { 'Authorization': `Bearer ${token}` } : {})
      }
    })

    if (!response.ok) {
      const errorText = await response.text()
      if (errorText.includes('404')) {
        ElMessage.error('文件不存在')
      } else {
        ElMessage.error('下载失败：' + response.status)
      }
      return
    }

    const contentType = response.headers.get('content-type') || ''
    if (!contentType.includes('pdf')) {
      const text = await response.text()
      if (text.includes('Error') || text.includes('<')) {
        ElMessage.error('下载失败：服务器返回了错误页面')
        return
      }
    }

    const blob = await response.blob()
    const filename = item.filename || '作业.pdf'

    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = filename
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(a.href)
    ElMessage.success('下载成功')
  } catch (e) {
    console.error(e)
    ElMessage.error('下载失败')
  }
}

async function deleteGeneratedHomework(item) {
  if (!item?.generatedHomeworkId) {
    ElMessage.error('作业 ID 不存在')
    return
  }
  try {
    await homeworkGenApi.delete(item.generatedHomeworkId)
    ElMessage.success('删除成功')
    if (selectedHomework.value?.generatedHomeworkId === item.generatedHomeworkId) {
      selectedHomework.value = null
    }
    await loadHomework()
  } catch (e) {
    ElMessage.error('删除失败')
  }
}

// 一键导出所有 AI 生成作业（打包成 ZIP）
async function exportAllGeneratedHomework() {
  const items = filteredGeneratedHomework.value
  if (!items.length) {
    ElMessage.warning('没有可导出的 AI 生成作业')
    return
  }

  try {
    ElMessage.info(`正在下载 ${items.length} 个作业文件...`)
    console.log('exportAllGeneratedHomework items:', items)

    const token = localStorage.getItem('token')
    const files = []
    for (const item of items) {
      const hwId = item.generatedHomeworkId || item.homework_id || item.id
      if (!hwId) {
        console.warn('Missing homework id for export:', item)
        continue
      }
      try {
        const response = await fetch(`/api/v1/homework-gen/download/${hwId}`, {
          headers: {
            ...(token ? { 'Authorization': `Bearer ${token}` } : {})
          }
        })
        console.log('Download response for', item.filename, ':', response.status)
        if (response.ok) {
          const blob = await response.blob()
          const filename = item.filename || `${item.homework_id}.pdf`
          files.push({ blob, filename })
        } else {
          const errText = await response.text()
          console.error('Download failed:', response.status, errText)
        }
      } catch (e) {
        console.warn(`下载失败: ${item.filename}`, e)
      }
    }

    if (!files.length) {
      ElMessage.error('没有找到可下载的文件')
      return
    }

    // 简单的多文件下载：如果只有1个文件，直接下载；多个文件用提示方式
    if (files.length === 1) {
      const { blob, filename } = files[0]
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = filename
      a.style.display = 'none'
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)
      ElMessage.success('下载成功')
    } else {
      // 多个文件时，逐个下载（浏览器限制无法创建 ZIP）
      ElMessage.info(`将依次下载 ${files.length} 个文件...`)
      for (let i = 0; i < files.length; i++) {
        await new Promise(resolve => setTimeout(resolve, 500)) // 避免文件名冲突
        const { blob, filename } = files[i]
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = `[${i + 1}]_${filename}`
        a.style.display = 'none'
        document.body.appendChild(a)
        a.click()
        document.body.removeChild(a)
        URL.revokeObjectURL(url)
        await new Promise(resolve => setTimeout(resolve, 300))
      }
      ElMessage.success(`成功下载 ${files.length} 个文件`)
    }
  } catch (e) {
    console.error(e)
    ElMessage.error('导出失败：' + (e.message || '未知错误'))
  }
}

// 导出学生上交作业为 Excel 表格
async function exportSubmittedHomework() {
  const items = filteredSubmittedHomework.value
  console.log('exportSubmittedHomework items:', items)
  if (!items.length) {
    ElMessage.warning('没有可导出的学生作业')
    return
  }

  try {
    // 构建 CSV 数据（可以用 Excel 打开）
    const headers = ['序号', '文件名', '课程', '学生ID', '上传时间', '状态', '成绩']
    const rows = items.map((item, index) => [
      index + 1,
      item.filename || '',
      item.course || '',
      item.uploader || '',
      item.uploadTime || '',
      item.status === 'reviewed' ? '已批改' : '待批改',
      item.score !== null ? item.score : '-'
    ])

    // 转义 CSV 特殊字符
    const escapeCsv = (val) => {
      const str = String(val)
      if (str.includes(',') || str.includes('"') || str.includes('\n')) {
        return `"${str.replace(/"/g, '""')}"`
      }
      return str
    }

    const csvContent = [
      headers.map(escapeCsv).join(','),
      ...rows.map(row => row.map(escapeCsv).join(','))
    ].join('\n')

    // 添加 BOM 以支持 Excel 正确识别中文
    const bom = '\uFEFF'
    const blob = new Blob([bom + csvContent], { type: 'text/csv;charset=utf-8;' })
    const filename = `学生作业列表_${new Date().toISOString().slice(0, 10)}.csv`

    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.style.display = 'none'
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    ElMessage.success(`已导出 ${items.length} 条记录`)
  } catch (e) {
    console.error(e)
    ElMessage.error('导出失败：' + (e.message || '未知错误'))
  }
}

// Status chips
const statusChips = computed(() => [
  { label: '全部', value: 'all', color: '#007AFF', count: homeworkItems.value.length },
  { label: '待处理', value: 'pending', color: '#FF9500', count: homeworkItems.value.filter(i => i.status === 'pending').length },
  { label: '已完成', value: 'reviewed', color: '#34C759', count: homeworkItems.value.filter(i => i.status === 'reviewed').length }
])

// Stats — backed by API; client-side counts as fallback
const apiStats = ref({ total_files: 0, by_status: {} })

async function fetchStats() {
  try {
    const res = await homeworkApi.statistics()
    if (res?.data) apiStats.value = res.data
  } catch { /* keep client-side fallback */ }
}

const stats = computed(() => {
  const apiTotal = apiStats.value.total_files
  const apiPending = apiStats.value.by_status?.pending ?? 0
  const apiReviewed = apiStats.value.by_status?.reviewed ?? 0

  // Prefer API counts; fall back to local list when API hasn't loaded
  const total   = apiTotal   || homeworkItems.value.length
  const pending = apiPending || homeworkItems.value.filter(i => i.status === 'pending').length
  const reviewed= apiReviewed|| homeworkItems.value.filter(i => i.status === 'reviewed').length
  return { total, pending, reviewed }
})

// Filtered homework
const filteredHomework = computed(() => {
  return homeworkItems.value.filter(item => {
    const matchesFilter = activeFilter.value === 'all' || item.status === activeFilter.value
    const matchesSearch = !searchQuery.value ||
      item.filename?.includes(searchQuery.value) ||
      item.course?.includes(searchQuery.value)
    return matchesFilter && matchesSearch
  })
})

// AI 生成作业过滤
const filteredGeneratedHomework = computed(() => {
  return filteredHomework.value.filter(item => item.isGenerated)
})

// 学生上交作业过滤
const filteredSubmittedHomework = computed(() => {
  return filteredHomework.value.filter(item => !item.isGenerated)
})

// Selected comments
const selectedComments = computed(() => {
  if (!selectedHomework.value) return []

  if (normalizedReviewResult.value?.annotationObjects?.length) {
    return normalizedReviewResult.value.annotationObjects.map((item) => ({
      title: `[锚点批注] ${item.questionNumber != null ? `第 ${item.questionNumber} 题` : `第 ${item.page + 1} 页`}`,
      description: `${item.body}\n锚点框：${item.anchorBBox.join(', ')}${item.evidenceBBox.length ? `\n证据框：${item.evidenceBBox.join(', ')}` : ''}`
    }))
  }

  // 优先展示 Kimi 批改结果
  if (gradingResult.value?.issues?.length) {
    return gradingResult.value.issues.map((issue) => ({
      title: `[${issue.severity === 'error' ? '错误' : issue.severity === 'warning' ? '警告' : '提示'}] ${issue.location || '全局'}`,
      description: `${issue.reason || issue.description || '需要检查该处内容。'}\n→ ${issue.suggestion || '根据批改建议修改后再检查。'}`
    }))
  }

  if (isTeacher.value) {
    return [
      { title: '定位错误段落', description: '预留字符级、行级或段落级批注位置。' },
      { title: '给出改进建议', description: '结合静态分析与 LLM 解释生成上下文反馈。' }
    ]
  }

  return [
    { title: 'AI 批注摘要', description: '展示当前作业中识别出的关键问题与改进方向。' },
    { title: '推荐下一步', description: `当前识别到 ${selectedHomework.value.aiCommentCount || 2} 条可继续追问的建议。` }
  ]
})

// Actions
// noop — file input 点击事件由其父级 wrapper 自动触发

function onFileChange(event) {
  selectedFile.value = event.target.files?.[0] || null
}

async function selectHomework(item) {
  selectedHomework.value = item
  gradingResult.value = null
  reviewLoadError.value = ''
  reviewLoading.value = false
  // 切换作业时清除上一次批改的进度状态，避免进度条残留
  grading.value = false
  gradingProgress.value = 0
  gradingPhase.value = ''

  // 如果作业已被批改，加载批改记录获取 graded_file_url
  if (item?.status === 'reviewed' && item?.id) {
    try {
      reviewLoading.value = true
      const res = await reviewApi.list({ homework_id: item.id })
      // axios 拦截器已返回 res.data，后端可能包一层 data 也可能直接是 { items }
      // 兼容两种结构：{ data: { items } } 和 { items }
      const items = res?.data?.items ?? res?.items ?? []
      const review = Array.isArray(items) ? items[0] : null
      if (review) {
        gradingResult.value = review
      } else {
        reviewLoadError.value = '这份作业显示已批改，但暂时没有读取到详细结果。'
      }
    } catch {
      reviewLoadError.value = '批改结果加载失败，请稍后重试。'
    } finally {
      reviewLoading.value = false
    }
  }
}

async function uploadHomework() {
  if (!selectedFile.value) {
    ElMessage.warning('请先选择文件。')
    return
  }

  uploading.value = true
  try {
    const formData = new FormData()
    formData.append('file', selectedFile.value)
    formData.append('homework_id', crypto.randomUUID())
    formData.append('student_id', authStore.user?.id || 'current_user')
    if (uploadForm.value.course) formData.append('course', uploadForm.value.course)
    if (uploadForm.value.note) formData.append('note', uploadForm.value.note)
    await homeworkApi.upload(formData)
    ElMessage.success('作业上传成功。')
    showUpload.value = false
    selectedFile.value = null
    uploadForm.value = { course: '', note: '' }
    await loadHomework()
  } catch {
    ElMessage.error('上传失败。')
  } finally {
    uploading.value = false
  }
}

async function downloadHomework(item) {
  const reviewId = gradingResult.value?.review_id
  const gradedUrl = gradingResult.value?.graded_file_url
  const gradedFilename = gradingResult.value?.graded_filename || item?.graded_filename

  if (!reviewId && !gradedUrl) {
    ElMessage.warning('该作业尚未进行智能批改。')
    return
  }

  try {
    let filename = gradedFilename || '批改结果.docx'
    let blob = null

    if (reviewId) {
      // axios 拦截器已做 res => res.data，responseType:blob 时 resp 本身就是 Blob
      // 不能再访问 resp.data / resp.headers（均为 undefined），直接用 resp
      const resp = await reviewApi.download(reviewId)
      blob = resp instanceof Blob ? resp : new Blob([resp])
      // Content-Disposition 已被拦截器丢弃，filename 沿用已知的 gradedFilename
    } else if (gradedUrl) {
      // 直接从 URL 下载，携带 Authorization token（MinIO presigned URL 不需要，但 API 路由需要）
      const token = localStorage.getItem('token')
      const r = await fetch(gradedUrl, {
        mode: 'cors',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      })
      if (!r.ok) throw new Error(`HTTP ${r.status}`)
      blob = await r.blob()
    }

    if (!blob) {
      ElMessage.error('没有可下载的文件。')
      return
    }

    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.style.display = 'none'
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  } catch (e) {
    console.error(e)
    ElMessage.error('下载失败：' + (e.message || '未知错误'))
  }
}

// ── 后台批改轮询定时器（跨页面保持） ──
let _bgGradeTimer = null
let _bgGradeHomeworkId = null

async function startKimiGrade(item) {
  if (!item?.id) return

  grading.value = true
  gradingProgress.value = 5
  gradingPhase.value = '正在启动批改任务...'
  gradingResult.value = null
  reviewLoadError.value = ''

  let usedBackground = false
  try {
    // 优先尝试后台批改接口（切页面不中断）
    try {
      const bgRes = await reviewApi.gradeBackground(item.id)
      // 后端返回 { code: 200, data: { status: "running"|"already_running", ... } }
      if (bgRes?.code === 200 || bgRes?.data) {
        usedBackground = true
        gradingPhase.value = '已提交后台批改，正在等待结果...'
        gradingProgress.value = 15
        ElMessage.info('批改任务已在后台启动，切换页面不会中断批改')
        _pollBackgroundGrade(item)  // 不 await，由轮询自己管理 grading 状态
        return
      }
    } catch (bgErr) {
      // 后台接口不存在（404）或报错时，降级到 SSE 流式批改
      if (bgErr?.response?.status !== 404) {
        console.warn('后台批改接口异常，降级 SSE:', bgErr?.message)
      }
    }

    // 降级：SSE 流式批改（切页面会中断）
    await _gradeBySSE(item)
  } catch (err) {
    console.error('Kimi grading error:', err)
    gradingPhase.value = '批改失败'
    ElMessage.error(err?.message || 'Kimi 批改失败，请检查网络和 API 配置。')
  } finally {
    // 后台模式由 _pollBackgroundGrade 自行管理 grading，这里不重置
    if (!usedBackground) {
      grading.value = false
    }
  }
}

// 轮询后台批改状态直到完成
async function _pollBackgroundGrade(item) {
  // 清理上一个轮询
  if (_bgGradeTimer) clearInterval(_bgGradeTimer)
  _bgGradeHomeworkId = item.id

  const POLL_INTERVAL = 4000  // 每 4 秒轮询一次
  const FIRST_POLL_DELAY = 3000  // 首次轮询延迟 3s，等待任务写入
  const MAX_WAIT = 65 * 60 * 1000 // 最长等 65 分钟（与后端 1 小时超时对齐）
  const startTime = Date.now()

  // 模拟进度动画（15% → 85%，慢慢涨）
  let fakeProgress = 15
  let firstPoll = true

  _bgGradeTimer = setInterval(async () => {
    // 首次轮询额外等待，避免任务刚提交就查
    if (firstPoll) {
      firstPoll = false
      const sinceStart = Date.now() - startTime
      if (sinceStart < FIRST_POLL_DELAY) return  // 跳过，下次再查
    }
    // 如果用户已选了别的作业或组件已销毁，停止轮询
    if (_bgGradeHomeworkId !== item.id) {
      clearInterval(_bgGradeTimer)
      _bgGradeTimer = null
      return
    }

    // 超时保护
    if (Date.now() - startTime > MAX_WAIT) {
      clearInterval(_bgGradeTimer)
      _bgGradeTimer = null
      grading.value = false
      gradingPhase.value = '批改超时，请刷新页面查看结果'
      return
    }

    // 进度动画（最多涨到 85%）
    if (fakeProgress < 85) {
      fakeProgress = Math.min(85, fakeProgress + Math.random() * 3)
      gradingProgress.value = Math.round(fakeProgress)
    }

    try {
      // 先查后台任务状态
      const statusRes = await reviewApi.gradeBackgroundStatus(item.id)
      const taskStatus = statusRes?.data?.status || statusRes?.status

      if (taskStatus === 'completed') {
        // 批改完成：取批改结果
        clearInterval(_bgGradeTimer)
        _bgGradeTimer = null
        gradingProgress.value = 100
        gradingPhase.value = '批改完成！'

        // 从 list 接口拿最新结果
        await loadHomework()
        const refreshed = homeworkItems.value.find(h => h.id === item.id)
        if (refreshed && selectedHomework.value?.id === item.id) {
          selectedHomework.value = refreshed
        }
        grading.value = false
        ElMessage.success('Kimi 智能批改完成！')

      } else if (taskStatus === 'failed') {
        clearInterval(_bgGradeTimer)
        _bgGradeTimer = null
        grading.value = false
        const errMsg = statusRes?.data?.error || '批改任务失败'
        gradingPhase.value = '批改失败'
        ElMessage.error(errMsg)

      } else if (taskStatus === 'not_found') {
        // 任务不存在（服务器重启 / 内存清空）→ 自动重新提交
        clearInterval(_bgGradeTimer)
        _bgGradeTimer = null
        try {
          const bgRes2 = await reviewApi.gradeBackground(item.id)
          if (bgRes2?.code === 200 || bgRes2?.data) {
            gradingPhase.value = '任务重新提交，继续等待结果...'
            gradingProgress.value = 15
            _pollBackgroundGrade(item)  // 重启轮询
          } else {
            grading.value = false
            gradingPhase.value = '任务丢失，请重新点击批改按钮'
            ElMessage.warning('批改任务丢失，已自动重试但失败，请手动重试')
          }
        } catch (_retryErr) {
          grading.value = false
          gradingPhase.value = '任务丢失，请重新点击批改按钮'
          ElMessage.warning('批改任务丢失，请重新点击批改按钮')
        }

      } else {
        // running — 更新状态文字
        const elapsed = Math.round((Date.now() - startTime) / 1000)
        gradingPhase.value = `后台批改中... (${elapsed}s)`
      }
    } catch (pollErr) {
      // 轮询失败时静默忽略，继续等待（可能是网络抖动）
      console.warn('批改状态轮询失败:', pollErr?.message)
    }
  }, POLL_INTERVAL)
}

// SSE 流式批改（降级方案）
async function _gradeBySSE(item) {
  gradingPhase.value = '正在连接服务...'
  gradingProgress.value = 0

  const EVENT_PROGRESS = {
    document_preprocessed: { p: 10, text: '文档预处理完成' },
    layout_ready:          { p: 25, text: '版面分析完成，识别题目区域...' },
    question_regions_ready:{ p: 40, text: '题目定位完成，开始逐题批改...' },
    question_scored:       { p: null, text: null },
    annotation_overlay_updated: { p: null, text: null },
    completed:             { p: 100, text: '批改完成！' },
    error:                 { p: null, text: null },
  }

  let questionTotal = 0
  let questionDone  = 0

  const response = await reviewApi.gradeStream(item.id)

  if (!response.ok) {
    const errText = await response.text()
    throw new Error(`服务器返回 ${response.status}: ${errText}`)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop()

    let eventType = ''
    let dataLine  = ''

    for (const line of lines) {
      if (line.startsWith('event:')) {
        eventType = line.slice(6).trim()
      } else if (line.startsWith('data:')) {
        dataLine = line.slice(5).trim()
      } else if (line === '' && eventType && dataLine) {
        try {
          const data = JSON.parse(dataLine)
          const mapped = EVENT_PROGRESS[eventType]

          if (eventType === 'layout_ready') {
            questionTotal = data.question_count || 0
            gradingProgress.value = mapped.p
            gradingPhase.value = `${mapped.text}（共 ${questionTotal} 题）`

          } else if (eventType === 'question_regions_ready') {
            gradingProgress.value = mapped.p
            gradingPhase.value = mapped.text

          } else if (eventType === 'question_scored') {
            questionDone++
            const perQ = questionTotal > 0 ? 50 / questionTotal : 5
            gradingProgress.value = Math.min(90, 40 + Math.round(questionDone * perQ))
            gradingPhase.value = `正在批改第 ${questionDone}${questionTotal ? '/' + questionTotal : ''} 题...`

          } else if (eventType === 'annotation_overlay_updated') {
            if (data.overlay_preview_url) {
              gradingResult.value = { ...(gradingResult.value || {}), preview_url: data.overlay_preview_url }
            }

          } else if (eventType === 'completed') {
            gradingProgress.value = 100
            const completionText = `完成！得分 ${data.score ?? '--'}/${data.total_score ?? 100}，${data.issue_count ?? 0} 个问题`
            gradingPhase.value = completionText
            gradingResult.value = data
            ElMessage.success('Kimi 智能批改完成！')
            await loadHomework()
            const refreshed = homeworkItems.value.find(h => h.id === item.id)
            if (refreshed && selectedHomework.value?.id === item.id) {
              selectedHomework.value = refreshed
            }
            gradingPhase.value = completionText

          } else if (eventType === 'error') {
            throw new Error(data.detail || '批改过程中发生错误')

          } else if (mapped?.p) {
            gradingProgress.value = mapped.p
            gradingPhase.value = mapped.text
          }
        } catch (parseErr) {
          if (parseErr instanceof SyntaxError) {
            console.warn('SSE JSON 解析失败:', parseErr)
          } else {
            throw parseErr
          }
        }
        eventType = ''
        dataLine  = ''
      }
    }
  }
}

async function markReviewed(item) {
  try {
    await homeworkApi.updateStatus(item.id, 'reviewed')
    ElMessage.success('已标记为已批改。')
    await loadHomework()
  } catch {
    ElMessage.error('状态更新失败。')
  }
}

async function removeHomework(item) {
  // 非教师只能删除自己上传的作业
  if (!isTeacher.value && item.uploader !== authStore.user?.id) {
    ElMessage.warning('你只能删除自己上传的作业。')
    return
  }
  try {
    await homeworkApi.delete(item.id)
    ElMessage.success('作业已删除。')
    if (selectedHomework.value?.id === item.id) {
      selectedHomework.value = null
    }
    await loadHomework()
  } catch {
    ElMessage.error('删除失败。')
  }
}

async function loadHomework() {
  fetchStats() // fire-and-forget; updates stats independently
  try {
    const res = await homeworkApi.list({ page: 1, page_size: 50 })
    // 后端返回 {items, total, page, page_size}，response拦截器已去掉外层code/message
    homeworkItems.value = summarizeHomework(res?.data?.items ?? [])
  } catch {
    homeworkItems.value = []
  }

  // 同时加载 AI 生成的作业
  try {
    const genRes = await homeworkGenApi.list({ page: 1, page_size: 50 })
    const genItems = (genRes?.data?.items ?? []).map(item => ({
      id: item.homework_id,
      homework_id: item.homework_id,
      filename: `${item.title}.pdf`,
      course: item.course || item.course_id || '通用课程',
      uploader: item.created_by || 'AI',
      uploadTime: formatLocalTime(item.created_at),
      status: item.status === 'completed' ? 'reviewed' : 'pending',
      score: null,
      isGenerated: true,
      hasReview: true,
      generatedFileUrl: item.file_url,
      generatedHomeworkId: item.homework_id,
      questionCount: item.question_count,
      difficulty: item.difficulty
    }))
    // 合并到列表中（去重，生成作业排在上传作业后面）
    genItems.forEach(genItem => {
      const exists = homeworkItems.value.find(i => i.homework_id === genItem.homework_id)
      if (!exists) {
        homeworkItems.value.push(genItem)   // push → 排到后面，不覆盖上传作业的排序
      }
    })
  } catch {
    // 生成作业加载失败不影响主列表
  }

  if (homeworkItems.value.length > 0) {
    const currentId = selectedHomework.value?.id
    // 优先保留当前选中项；新打开时优先选中上传作业（非生成），没有再选生成作业
    const uploaded = homeworkItems.value.filter(i => !i.isGenerated)
    const target = homeworkItems.value.find(item => item.id === currentId)
      || uploaded[0]
      || homeworkItems.value[0]
    await selectHomework(target)
  }
}

// ── Teacher reference RAG upload ───────────────────────────────────────
const showRefUpload    = ref(false)
const refSelectedFile  = ref(null)
const refFileInputRef  = ref(null)
const refUploadStatus  = ref('') // '' | 'uploading' | 'success' | 'error'
const refUploadStatusText = ref('')
const refForm = ref({ course: '' })

function onRefFileChange(event) {
  refSelectedFile.value = event.target.files?.[0] || null
}

async function uploadReference() {
  if (!refSelectedFile.value || !refForm.value.course) return
  refUploadStatus.value = 'uploading'
  refUploadStatusText.value = '正在上传并索引参考答案…'
  try {
    const res = await reviewApi.uploadReference(refForm.value.course, refSelectedFile.value)
    if (res?.code === 200 || res?.data) {
      const count = res?.data?.record_count ?? 0
      refUploadStatus.value = 'success'
      refUploadStatusText.value = `上传成功，已索引 ${count} 条知识段落`
      ElMessage.success('参考答案已上传并索引到 RAG 知识库')
      refSelectedFile.value = null
      refForm.value.course = ''
    } else {
      throw new Error(res?.message || '上传失败')
    }
  } catch (e) {
    refUploadStatus.value = 'error'
    refUploadStatusText.value = e?.response?.data?.detail || e?.message || '上传失败'
    ElMessage.error(refUploadStatusText.value)
  }
}

// ── Timeline grouping ──────────────────────────────────────────────────
const timelineGroups = computed(() => {
  const groups = {}
  for (const item of filteredHomework.value) {
    // Parse date from uploadTime — fallback to raw string if not parseable
    let dateKey = '未知日期'
    if (item.uploadTime) {
      const d = new Date(item.uploadTime)
      if (!isNaN(d.getTime())) {
        dateKey = d.toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric' })
      } else {
        // already formatted like "2026/04/13 12:00"
        dateKey = String(item.uploadTime).slice(0, 10)
      }
    }
    if (!groups[dateKey]) groups[dateKey] = []
    groups[dateKey].push(item)
  }
  return groups
})

onMounted(loadHomework)
</script>

<style scoped>
/* Page wrapper */
.homework-page {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
  position: relative;
  overflow: hidden;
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
  position: relative;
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
  min-width: 0;
  background: var(--bg-content);
  padding-bottom: 56px;
}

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
  padding: 12px;
}

.canvas-grid {
  position: absolute;
  inset: 0;
  background-image: radial-gradient(circle at 1px 1px, rgba(0,0,0,0.06) 1px, transparent 0);
  background-size: 18px 18px;
  opacity: 0.7;
  pointer-events: none;
}

/* Homework Section Headers */
.homework-section {
  position: relative;
  z-index: 1;
}

.section-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 4px;
  margin-bottom: 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary);
}

.section-header svg {
  width: 16px;
  height: 16px;
  opacity: 0.7;
}

.section-export-btn {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-left: auto;
  padding: 4px 10px;
  background: var(--accent-color, #007AFF);
  color: white;
  border: none;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}

.section-export-btn:hover {
  opacity: 0.85;
  transform: translateY(-1px);
}

.section-export-btn:active {
  transform: translateY(0);
}

.section-export-btn svg {
  width: 14px;
  height: 14px;
}

.section-count {
  margin-left: 4px;
  padding: 2px 8px;
  background: rgba(0,0,0,0.06);
  border-radius: 10px;
  font-size: 11px;
  font-weight: 500;
}

/* Homework List */
.homework-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  position: relative;
  z-index: 1;
}

.homework-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px;
  background: rgba(255,255,255,0.92);
  border: 1px solid rgba(0,0,0,0.08);
  border-radius: 12px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.06);
  cursor: pointer;
  font-family: inherit;
  text-align: left;
  transition: border-color 0.15s, box-shadow 0.15s, transform 0.15s;
  animation: fadeIn 0.3s ease backwards;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

.homework-card:hover {
  border-color: rgba(0,122,255,0.3);
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
  transform: translateY(-1px);
}

.homework-card.active {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}

.homework-card-icon {
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 10px;
  flex-shrink: 0;
}

.homework-card-icon svg { width: 20px; height: 20px; }

.homework-card-icon.reviewed {
  background: rgba(52, 199, 89, 0.15);
  color: #34C759;
}

.homework-card-icon.pending {
  background: rgba(255, 149, 0, 0.15);
  color: #FF9500;
}

.homework-card-icon.default {
  background: rgba(0, 122, 255, 0.15);
  color: #007AFF;
}

.homework-card-icon.generated {
  background: rgba(88, 86, 214, 0.15);
  color: #5856D6;
}

.homework-card.generated {
  border-color: rgba(88, 86, 214, 0.15);
}

.homework-card-content {
  flex: 1;
  min-width: 0;
}

.homework-card-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-bottom: 4px;
}

.homework-card-meta {
  display: flex;
  gap: 6px;
  margin-bottom: 4px;
}

.meta-tag {
  font-size: 11px;
  color: var(--text-tertiary);
  background: rgba(0,0,0,0.05);
  padding: 2px 6px;
  border-radius: 4px;
}

.homework-card-time {
  font-size: 11px;
  color: var(--text-tertiary);
}

.homework-card-status {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
  flex-shrink: 0;
}

.status-badge {
  display: inline-flex;
  padding: 3px 8px;
  border-radius: 10px;
  font-size: 11px;
  font-weight: 500;
}

.status-badge.reviewed {
  background: rgba(52, 199, 89, 0.15);
  color: #34C759;
}

.status-badge.pending {
  background: rgba(255, 149, 0, 0.15);
  color: #FF9500;
}

.score-badge {
  font-size: 12px;
  font-weight: 600;
  color: var(--text);
}

/* Placeholder */
.canvas-placeholder {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: var(--text-tertiary);
  text-align: center;
  padding: 24px;
  pointer-events: none;
  position: relative;
  z-index: 1;
}

.canvas-placeholder svg { width: 40px; height: 40px; opacity: 0.35; }
.canvas-placeholder h3 { font-size: 14px; font-weight: 600; color: var(--text-secondary); }
.canvas-placeholder p { font-size: 12px; max-width: 320px; line-height: 1.5; }

/* Right: Inspector Panel */
.inspector {
  width: 340px;
  min-width: 280px;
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

.homework-detail,
.student-review-stack {
  display: flex;
  flex-direction: column;
  gap: 10px;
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
  margin-bottom: 8px;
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

.comments-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.comment-item {
  padding: 8px;
  background: rgba(0,0,0,0.02);
  border-radius: 6px;
}

.comment-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text);
  margin-bottom: 4px;
}

.comment-desc {
  font-size: 11px;
  color: var(--text-secondary);
  line-height: 1.4;
}

.no-comments {
  font-size: 12px;
  color: var(--text-tertiary);
  text-align: center;
  padding: 12px;
}

.inspector-actions {
  padding: 10px 12px;
  border-top: 1px solid var(--border);
  display: flex;
  gap: 6px;
  flex-shrink: 0;
  flex-wrap: wrap;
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

.btn-danger {
  border-color: rgba(255, 59, 48, 0.45);
  background: linear-gradient(180deg, #ff6b63 0%, #ff3b30 100%);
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

/* Bottom Floating Ellipse Dock */
.dock-bar {
  position: absolute;
  bottom: 20px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 100;
  padding: 6px;
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border-radius: 24px;
  box-shadow: 
    0 4px 24px rgba(0, 0, 0, 0.12),
    0 1px 2px rgba(0, 0, 0, 0.06),
    inset 0 1px 0 rgba(255, 255, 255, 0.8);
  border: 1px solid rgba(0, 0, 0, 0.08);
}

.dock-inner {
  display: flex;
  align-items: center;
  gap: 4px;
}

.dock-item {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 18px;
  border: none;
  background: transparent;
  cursor: pointer;
  font-family: inherit;
  font-size: 12px;
  font-weight: 500;
  color: var(--text-secondary);
  transition: all 0.2s ease;
  white-space: nowrap;
}

.dock-item:hover {
  background: rgba(0, 0, 0, 0.06);
  color: var(--text);
}

.dock-item.active {
  background: #007AFF;
  color: #ffffff;
  box-shadow: 0 2px 8px rgba(0, 122, 255, 0.35);
}

.dock-item.active .dock-count {
  background: rgba(255, 255, 255, 0.25);
  color: #ffffff;
}

.dock-item.active .dock-dot {
  background: #ffffff !important;
}

.dock-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

.dock-label {
  font-weight: 500;
}

.dock-count {
  min-width: 20px;
  height: 20px;
  padding: 0 6px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: rgba(0, 0, 0, 0.08);
  border-radius: 10px;
  font-size: 11px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.dock-divider {
  width: 1px;
  height: 24px;
  background: rgba(0, 0, 0, 0.1);
  margin: 0 6px;
}

.dock-stats {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 8px;
}

.stat-item {
  display: flex;
  align-items: center;
  gap: 6px;
}

.stat-label {
  font-size: 11px;
  color: var(--text-tertiary);
}

.stat-value {
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  font-variant-numeric: tabular-nums;
}

.stat-value.warning {
  color: #FF9500;
}

/* ════════════════════════════════════════════
   Upload Dialog — 完整复用 Login.vue 的 macOS 卡片风格
   ════════════════════════════════════════════ */

/* 根：Teleport to body，脱离侧栏玻璃层叠上下文 */
.dialog-root {
  position: fixed;
  inset: 0;
  z-index: 10000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  box-sizing: border-box;
}

.dialog-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.35);
  backdrop-filter: blur(4px);
  z-index: 0;
}

/* ── Clean Elegant Light Card Style ── */
.auth-card {
  position: relative;
  z-index: 1;
  width: min(480px, 100%);
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(40px) saturate(200%);
  -webkit-backdrop-filter: blur(40px) saturate(200%);
  border-radius: 24px;
  box-shadow:
    0 10px 40px -10px rgba(0, 0, 0, 0.08),
    0 0 0 1px rgba(0, 0, 0, 0.03);
  overflow: hidden;
  isolation: isolate;
  transition: transform 0.6s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.6s cubic-bezier(0.16, 1, 0.3, 1);
}

.auth-card:hover {
  transform: translateY(-2px);
  box-shadow:
    0 20px 60px -15px rgba(0, 0, 0, 0.12),
    0 0 0 1px rgba(0, 0, 0, 0.04);
}

.auth-modal-close {
  position: absolute;
  top: 16px;
  right: 16px;
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  color: #64748b;
  cursor: pointer;
  transition: all 0.3s ease;
  z-index: 10;
}

.auth-modal-close:hover {
  background: rgba(0,0,0,0.05);
  color: #334155;
  transform: rotate(90deg);
}

.auth-card-content {
  padding: 48px 44px;
}

.auth-form-panel {
  width: 100%;
}

.auth-panel__header { margin-bottom: 36px; text-align: center; }

.auth-panel__eyebrow {
  font-family: var(--font-display2); font-size: 11px; font-weight: 600; letter-spacing: 0.18em; text-transform: uppercase;
  color: #b4a27a; margin-bottom: 12px; display: inline-flex; align-items: center; gap: 8px;
}
.auth-panel__eyebrow::before, .auth-panel__eyebrow::after { content: ''; display: block; width: 12px; height: 1px; background: #e5e0d8; }

.auth-panel__title {
  font-family: var(--font-display); font-size: 32px; font-weight: 500; color: #1e293b; margin-bottom: 8px; letter-spacing: -0.02em;
}

.auth-panel__sub {
  font-size: 14px; color: #64748b; font-weight: 400; line-height: 1.6;
}

/* ── 表单 ── */
.auth-form { display: flex; flex-direction: column; gap: 24px; margin-top: 32px; }

.form-group { display: flex; flex-direction: column; gap: 8px; }

.input-label {
  font-size: 13px; font-weight: 500; color: #475569; letter-spacing: 0.01em;
}

.input-wrap { position: relative; display: flex; align-items: center; }

.input-icon {
  position: absolute; left: 16px; width: 18px; height: 18px; color: #94a3b8; pointer-events: none; transition: color 0.4s ease;
}

/* Subtle underline/floating style input */
.input-field {
  width: 100%; padding: 14px 16px 14px 44px;
  border: 1px solid transparent; border-bottom: 1px solid #e2e8f0; border-radius: 8px 8px 0 0;
  background: rgba(241, 245, 249, 0.6); font-size: 15px; color: #1e293b; font-weight: 400;
  transition: all 0.4s cubic-bezier(0.16, 1, 0.3, 1); outline: none; font-family: inherit; box-sizing: border-box;
}

.input-field::placeholder { color: #94a3b8; font-weight: 300; transition: opacity 0.3s; }
.input-field:focus::placeholder { opacity: 0; }
.input-field:focus {
  background: #ffffff; border-bottom-color: #0f766e; box-shadow: 0 4px 12px -4px rgba(15, 118, 110, 0.1);
}
.input-field:focus + .input-icon, .input-field:not(:placeholder-shown) + .input-icon { color: #0f766e; }
.input-field--icon { padding-left: 44px; }

textarea.input-field { resize: vertical; min-height: 80px; }

/* 文件选择：与其他 input-field 视觉完全一致 */
.file-input-wrapper {
  width: 100%; padding: 12px 16px 12px 44px;
  border: 1px solid transparent; border-bottom: 1px solid #e2e8f0; border-radius: 8px 8px 0 0; background: rgba(241, 245, 249, 0.6); cursor: pointer; transition: all 0.4s cubic-bezier(0.16, 1, 0.3, 1); box-sizing: border-box;
}

.file-input-wrapper:hover {
  background: #ffffff; border-bottom-color: #0f766e; box-shadow: 0 4px 12px -4px rgba(15, 118, 110, 0.1);
}

.visually-hidden {
  position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0;
}

.file-input-wrapper .input-icon {
  position: absolute; left: 16px; width: 18px; height: 18px; color: #94a3b8; pointer-events: none; transition: color 0.4s ease;
}
.file-input-wrapper:hover .input-icon { color: #0f766e; }

.file-name { font-size: 14px; color: #1e293b; font-weight: 400; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.file-name:empty::before { content: '点击选择文件（支持 doc/docx/pdf 与图片）'; color: #94a3b8; font-weight: 300; }

.auth-switch {
  display: flex; align-items: center; justify-content: flex-end; gap: 10px; margin-top: 4px;
}

.auth-submit { 
  min-width: 120px; justify-content: center; padding: 15px 20px; font-size: 15px; letter-spacing: 0.02em; font-weight: 500;
  background: #0f766e; color: #ffffff; border: none; border-radius: 12px; box-shadow: 0 4px 12px rgba(15, 118, 110, 0.2); transition: all 0.4s cubic-bezier(0.16, 1, 0.3, 1); margin-top: 8px;
}
.auth-submit:hover:not(:disabled) { transform: translateY(-1px); box-shadow: 0 6px 16px rgba(15, 118, 110, 0.3); background: #115e59; }
.auth-submit:disabled { opacity: 0.6; cursor: not-allowed; }

.spin { animation: spin-slow 0.8s linear infinite; }
@keyframes spin-slow { to { transform: rotate(360deg); } }

/* Dark Mode Overrides */
:global([data-theme="dark"]) .auth-card {
  background: rgba(20, 20, 22, 0.85);
  box-shadow: 0 16px 40px rgba(0, 0, 0, 0.4), 0 0 0 1px rgba(255, 255, 255, 0.05) inset;
}
:global([data-theme="dark"]) .auth-card:hover {
  box-shadow: 0 24px 48px rgba(0, 0, 0, 0.6), 0 0 0 1px rgba(255, 255, 255, 0.08) inset;
}
:global([data-theme="dark"]) .auth-modal-close:hover { background: rgba(255,255,255,0.1); color: #f1f5f9; }
:global([data-theme="dark"]) .auth-panel__eyebrow { color: #cbd5e1; }
:global([data-theme="dark"]) .auth-panel__title { color: #f8fafc; }
:global([data-theme="dark"]) .auth-panel__sub { color: #94a3b8; }
:global([data-theme="dark"]) .input-label { color: #cbd5e1; }
:global([data-theme="dark"]) .input-field {
  background: rgba(255,255,255,0.05); border-bottom-color: rgba(255,255,255,0.10); color: #f1f5f9;
}
:global([data-theme="dark"]) .input-field::placeholder { color: #64748b; }
:global([data-theme="dark"]) .input-field:focus { border-bottom-color: rgba(138,202,186,0.8); box-shadow: 0 4px 12px -4px rgba(138,202,186,0.15); background: rgba(255,255,255,0.08); }
:global([data-theme="dark"]) .input-icon { color: #475569; }
:global([data-theme="dark"]) .input-field:focus + .input-icon, :global([data-theme="dark"]) .input-field:not(:placeholder-shown) + .input-icon { color: #8acaba; }
:global([data-theme="dark"]) .file-input-wrapper {
  border-bottom-color: rgba(255,255,255,0.10); background: rgba(255,255,255,0.05);
}
:global([data-theme="dark"]) .file-input-wrapper:hover {
  border-bottom-color: rgba(138,202,186,0.8); background: rgba(255,255,255,0.08); box-shadow: 0 4px 12px -4px rgba(138,202,186,0.15);
}
:global([data-theme="dark"]) .file-input-wrapper .input-icon { color: #475569; }
:global([data-theme="dark"]) .file-input-wrapper:hover .input-icon { color: #8acaba; }
:global([data-theme="dark"]) .file-name { color: #f8fafc; }
:global([data-theme="dark"]) .file-name:empty::before { color: #64748b; }

/* Responsive */
@media (max-width: 1200px) {
  .inspector { width: 300px; }
}
@media (max-width: 1080px) {
  .split-root { flex-direction: column; padding-bottom: 48px; }
  .canvas-pane { min-height: 340px; }
  .inspector {
    width: 100%;
    min-width: 0;
    border-left: none;
    border-top: 1px solid var(--border);
    max-height: 46vh;
  }
  .canvas-placeholder p { max-width: 420px; }
}
@media (max-width: 900px) {
  .homework-page { padding: 8px; }
  .mac-window { width: 100%; }
  .toolbar { flex-wrap: wrap; gap: 4px; height: auto; min-height: 40px; padding: 6px 10px; }
  .search-field { min-width: 140px; max-width: none; width: 100%; }
}

@media (max-width: 720px) {
  .inspector {
    width: 100%;
    min-width: unset;
    border-left: none;
    border-top: 1px solid var(--border);
    max-height: 50vh;
  }
  .canvas-pane { min-height: 280px; }
  .dock-bar {
    bottom: 8px;
    left: 50%;
    transform: translateX(-50%);
  }
  .dock-item { padding: 6px 10px; }
  .dock-stats { display: none; }
}

/* Kimi 智能批改 */
.grading-result {
  background: #f0f9ff;
  border: 1px solid #bae6fd;
  border-radius: 8px;
  padding: 14px;
}
:global([data-theme="dark"]) .grading-result {
  background: #0c2444;
  border-color: #1e40af;
}
.grading-progress { margin-bottom: 8px; }
.progress-bar {
  height: 8px;
  background: #e5e7eb;
  border-radius: 4px;
  overflow: hidden;
  margin-bottom: 6px;
}
:global([data-theme="dark"]) .progress-bar { background: #374151; }
.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #3b82f6, #8b5cf6);
  border-radius: 4px;
  transition: width 0.4s ease;
}
.progress-text {
  font-size: 12px;
  color: #6b7280;
  text-align: center;
}
:global([data-theme="dark"]) .progress-text { color: #9ca3af; }
.grading-done { display: flex; flex-direction: column; gap: 8px; }
.score-row {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 14px;
}
.score-label { font-weight: 600; color: var(--text-secondary); }
.score-value { font-size: 22px; font-weight: 700; }
.score-value.excellent { color: #059669; }
.score-value.good { color: #2563eb; }
.score-value.medium { color: #d97706; }
.score-value.poor { color: #dc2626; }
.issue-count { font-size: 13px; color: #6b7280; }
:global([data-theme="dark"]) .issue-count { color: #9ca3af; }
.grading-summary { font-size: 13px; color: #374151; line-height: 1.5; }
:global([data-theme="dark"]) .grading-summary { color: #d1d5db; }

.graded-image-wrap {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px solid rgba(0, 0, 0, 0.06);
}
.graded-image-label {
  font-size: 11px;
  color: var(--text-tertiary);
  margin-bottom: 8px;
}
.graded-image {
  display: block;
  max-width: 100%;
  height: auto;
  border-radius: 8px;
  border: 1px solid var(--border);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
}
.btn-success {
  background: #059669 !important;
  color: #fff !important;
  border-color: #059669 !important;
}
.btn-success:hover { background: #047857 !important; }
.btn-sm { padding: 4px 12px; font-size: 12px; }
.mt-2 { margin-top: 8px; }

/* ════════════════════════════════════════════
   生成作业 Dialog 样式
   ════════════════════════════════════════════ */
.tb-btn--gen {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
  color: #fff !important;
  border-color: transparent !important;
}
.tb-btn--gen:hover {
  background: linear-gradient(135deg, #5a6fd6 0%, #6a4190 100%) !important;
  box-shadow: 0 4px 12px rgba(102, 126, 234, 0.35) !important;
}

.tb-btn--ref {
  background: rgba(52, 199, 89, 0.1) !important;
  color: #1a8a3a !important;
  border-color: rgba(52, 199, 89, 0.25) !important;
}
.tb-btn--ref:hover {
  background: rgba(52, 199, 89, 0.18) !important;
  box-shadow: 0 4px 10px rgba(52, 199, 89, 0.2) !important;
}

.label-hint {
  font-size: 11px;
  color: var(--text-tertiary);
  font-weight: 400;
}

.input-range {
  width: 100%;
  cursor: pointer;
  accent-color: #667eea;
}
.range-labels {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: var(--text-tertiary);
  margin-top: 4px;
}

.checkbox-group {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.checkbox-item {
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  font-size: 13px;
  color: var(--text);
  background: rgba(0,0,0,0.03);
  padding: 4px 10px;
  border-radius: 6px;
  border: 1px solid transparent;
  transition: all 0.15s;
}
.checkbox-item:has(input:checked) {
  background: rgba(102,126,234,0.1);
  border-color: #667eea;
  color: #667eea;
}
.checkbox-item input { display: none; }

.radio-group {
  display: flex;
  gap: 10px;
}
.radio-item {
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  font-size: 13px;
  color: var(--text);
  background: rgba(0,0,0,0.03);
  padding: 4px 12px;
  border-radius: 6px;
  border: 1px solid transparent;
  transition: all 0.15s;
}
.radio-item:has(input:checked) {
  background: rgba(102,126,234,0.1);
  border-color: #667eea;
  color: #667eea;
}
.radio-item input { display: none; }

.checkbox-single {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--text-secondary);
  cursor: pointer;
}
.checkbox-single input { accent-color: #667eea; width: 15px; height: 15px; }

.input-select {
  -webkit-appearance: none;
  appearance: none;
  cursor: pointer;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%23999' stroke-width='2'%3E%3Cpolyline points='6 9 12 15 18 9'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 10px center;
  padding-right: 30px !important;
}

.gen-status {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-radius: 8px;
  font-size: 13px;
  margin-bottom: 4px;
}
.gen-status.generating {
  background: rgba(59,130,246,0.08);
  color: #3b82f6;
  border: 1px solid rgba(59,130,246,0.2);
}
.gen-status.success {
  background: rgba(16,185,129,0.08);
  color: #059669;
  border: 1px solid rgba(16,185,129,0.2);
}
.gen-status.error {
  background: rgba(239,68,68,0.08);
  color: #dc2626;
  border: 1px solid rgba(239,68,68,0.2);
}

.gen-progress-bar {
  height: 4px;
  background: rgba(59,130,246,0.15);
  border-radius: 2px;
  overflow: hidden;
  margin-bottom: 8px;
}
.gen-progress-fill {
  height: 100%;
  width: 30%;
  background: linear-gradient(90deg, #3b82f6, #667eea);
  border-radius: 2px;
  animation: progress-animation 2s ease-in-out infinite;
}
@keyframes progress-animation {
  0% { width: 0%; margin-left: 0%; }
  50% { width: 60%; margin-left: 20%; }
  100% { width: 0%; margin-left: 100%; }
}

.gen-preview {
  background: rgba(0,0,0,0.02);
  border: 1px solid rgba(0,0,0,0.07);
  border-radius: 8px;
  padding: 12px;
  margin-bottom: 4px;
}
.gen-preview-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  margin-bottom: 8px;
}
.gen-preview-list { display: flex; flex-direction: column; gap: 6px; }
.gen-preview-item {
  display: flex;
  align-items: baseline;
  gap: 6px;
  font-size: 12px;
  color: var(--text);
}
.gen-q-num { font-weight: 600; color: #667eea; flex-shrink: 0; }
.gen-q-text { flex: 1; line-height: 1.4; }
.gen-q-type {
  flex-shrink: 0;
  font-size: 10px;
  background: rgba(102,126,234,0.1);
  color: #667eea;
  padding: 1px 6px;
  border-radius: 4px;
}

.btn-secondary {
  background: rgba(102,126,234,0.1) !important;
  color: #667eea !important;
  border-color: rgba(102,126,234,0.3) !important;
}
.btn-secondary:hover { background: rgba(102,126,234,0.2) !important; }

.spin {
  animation: spin 0.8s linear infinite;
  display: inline-block;
}
@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

/* ── Grid View ──────────────────────────────────────────────── */
.grid-view {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 12px;
  padding: 16px;
}

.grid-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 18px 14px 14px;
  background: var(--bg-panel);
  border: 1px solid var(--border);
  border-radius: 14px;
  cursor: pointer;
  transition: background 0.15s, box-shadow 0.15s, transform 0.12s;
  text-align: center;
  box-shadow: var(--shadow-panel);
}

.grid-card:hover {
  background: rgba(255,255,255,0.9);
  box-shadow: 0 4px 14px rgba(0,0,0,0.1);
  transform: translateY(-2px);
}

.grid-card.active {
  background: rgba(0,122,255,0.07);
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-soft);
}

.grid-card.generated {
  border-color: rgba(102,126,234,0.25);
  background: rgba(102,126,234,0.04);
}

.grid-card__icon {
  width: 44px;
  height: 44px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0,0,0,0.06);
  flex-shrink: 0;
}

.grid-card__icon svg {
  width: 22px;
  height: 22px;
  color: var(--text-secondary);
}

.grid-card__icon.reviewed { background: rgba(52,199,89,0.12); }
.grid-card__icon.reviewed svg { color: #34c759; }
.grid-card__icon.pending { background: rgba(255,149,0,0.12); }
.grid-card__icon.pending svg { color: #ff9500; }

.grid-card__name {
  font-size: 12px;
  font-weight: 600;
  color: var(--text);
  line-height: 1.4;
  word-break: break-all;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.grid-card__meta {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 4px;
}

.grid-card__footer {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 4px;
  margin-top: auto;
}

/* ── Timeline View ──────────────────────────────────────────── */
.timeline-view {
  padding: 12px 16px;
  display: flex;
  flex-direction: column;
}

.timeline-date-label {
  font-size: 11px;
  font-weight: 700;
  color: var(--text-tertiary);
  letter-spacing: 0.08em;
  text-transform: uppercase;
  padding: 14px 0 6px 24px;
  position: relative;
}

.timeline-date-label::before {
  content: '';
  position: absolute;
  left: 8px;
  top: 50%;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--accent);
  transform: translateY(-50%);
}

.timeline-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 10px 10px 10px 24px;
  margin-bottom: 2px;
  border-radius: 10px;
  cursor: pointer;
  position: relative;
  transition: background 0.12s;
}

.timeline-item:hover { background: rgba(0,0,0,0.04); }

.timeline-item.active {
  background: rgba(0,122,255,0.07);
  outline: 1px solid rgba(0,122,255,0.2);
}

.timeline-item::before {
  content: '';
  position: absolute;
  left: 11px;
  top: 0;
  bottom: 0;
  width: 1px;
  background: var(--border);
}

.timeline-dot {
  position: absolute;
  left: 7px;
  top: 16px;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  border: 2px solid #fff;
  box-shadow: 0 0 0 1px var(--border);
  background: var(--text-tertiary);
  flex-shrink: 0;
  z-index: 1;
}

.timeline-dot.reviewed { background: #34c759; box-shadow: 0 0 0 1px #34c759; }
.timeline-dot.pending  { background: #ff9500; box-shadow: 0 0 0 1px #ff9500; }

.timeline-content {
  flex: 1;
  min-width: 0;
}

.timeline-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.timeline-sub {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 4px;
}

.timeline-score {
  font-size: 13px;
  font-weight: 700;
  color: var(--accent);
  flex-shrink: 0;
  align-self: center;
}
</style>
