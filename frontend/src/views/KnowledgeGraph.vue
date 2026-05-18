<template>
  <div class="kg-page">
    <div class="mac-window" role="application" aria-label="知识图谱">

      <!-- ── Title Bar ── -->
      <header class="titlebar">
        <div class="titlebar-title">知识图谱 — K2-18 GRAPH WORKSPACE</div>
        <span class="titlebar-hint">{{ statusText }}</span>
      </header>

      <!-- ── Toolbar ── -->
      <div class="toolbar">
        <div class="segmented" role="tablist">
          <button v-for="item in viewModes" :key="item.value" type="button"
            :aria-pressed="activeView === item.value ? 'true' : 'false'"
            @click="switchView(item.value)">{{ item.label }}</button>
        </div>

        <select class="graph-select" v-model="graphType" @change="loadGraphData" title="图谱类型">
          <option value="merged">多书合并 (2.9K节点)</option>
          <option value="java">Java 图谱 (504节点)</option>
          <option value="cs">CS 图谱 (524节点)</option>
          <option value="transfer">知识迁移 (2.5K节点)</option>
        </select>

        <!-- LOD indicator — 类似地图层级 -->
        <div class="lod-badge" :class="currentLOD.key">
          <svg viewBox="0 0 16 16" fill="currentColor"><path d="M8 1a7 7 0 100 14A7 7 0 008 1zm0 1a6 6 0 110 12A6 6 0 018 2zm0 2a1 1 0 100 2 1 1 0 000-2zm-1 4h2v4H7V8z"/></svg>
          {{ currentLOD.label }}
        </div>

        <button type="button" class="tb-btn" title="重新布局" @click="onLayout">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="5" cy="12" r="2"/><circle cx="19" cy="5" r="2"/><circle cx="19" cy="19" r="2"/>
            <line x1="7" y1="12" x2="17" y2="6"/><line x1="7" y1="12" x2="17" y2="18"/>
          </svg>
          布局
        </button>

        <button type="button" class="tb-btn" title="缩放到全图" @click="fitGraph">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/>
          </svg>
          全图
        </button>

        <!-- 个性化模式 -->
        <button type="button" class="tb-btn" :class="{ 'tb-btn-active': personalMode, loading: isLoadingOverlay }"
          title="个性化叠加：按掌握度染色" @click="togglePersonalMode">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="8" r="4"/><path d="M6 20v-2a6 6 0 0112 0v2"/>
            <circle cx="18" cy="8" r="2" fill="currentColor" stroke="none"/>
          </svg>
          {{ personalMode ? '个性化 ON' : '个性化' }}
        </button>

        <!-- 导入面板 -->
        <button type="button" class="tb-btn" title="导入数据（答题/书籍）" @click="showImportPanel = true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/>
            <polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>
          </svg>
          导入
        </button>

        <div class="toolbar-spacer"></div>

        <!-- Search -->
        <div class="search-field" :class="{ active: searchResults.length > 0 }">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/>
          </svg>
          <input v-model="searchQuery" type="search" placeholder="搜索节点…"
            autocomplete="off" @input="onSearchInput" @keydown.escape="clearSearch" />
          <span v-if="searchResults.length" class="search-count">{{ searchResultIdx + 1 }}/{{ searchResults.length }}</span>
          <button v-if="searchResults.length > 1" class="search-nav" @click="cycleSearchResult">↓</button>
        </div>

        <button type="button" class="tb-btn" :class="{ loading: isLoading }" @click="onSync">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M23 4v6h-6"/><path d="M20.49 15a9 9 0 11-2.12-9.36L23 10"/>
          </svg>
          {{ isLoading ? '加载…' : '同步' }}
        </button>
      </div>

      <!-- ── Body ── -->
      <div class="split-root">

        <!-- LEFT Sidebar -->
        <aside class="sidebar">
          <div class="sidebar-header">层级过滤</div>
          <nav class="filter-list">
            <button v-for="chip in domainChips" :key="chip.value" type="button"
              class="filter-chip" :class="{ active: selectedDomain === chip.value }"
              @click="setDomain(chip.value)">
              <span class="chip-dot" :style="{ background: chip.color }"></span>
              {{ chip.label }}<span class="count">{{ chip.count }}</span>
            </button>
          </nav>

          <!-- Zoom minimap hint -->
          <div class="zoom-guide">
            <div class="sidebar-header" style="margin-top:6px">缩放层级</div>
            <div v-for="tier in LOD_TIERS" :key="tier.key"
              class="zoom-tier" :class="{ active: currentLOD.key === tier.key }">
              <span class="zoom-icon">{{ tier.icon }}</span>
              <div>
                <div class="zoom-name">{{ tier.label }}</div>
                <div class="zoom-desc">{{ tier.desc }}</div>
              </div>
            </div>
          </div>

          <!-- Edge type legend -->
          <div class="zoom-guide" style="padding-top:0">
            <div class="sidebar-header" style="margin-top:6px">边类型</div>
            <div v-for="(edgeColor_, edgeType_) in EDGE_COLORS" :key="edgeType_" class="edge-legend-row">
              <span class="edge-legend-line" :style="{ background: edgeColor_ }"></span>
              <span class="edge-legend-lbl">{{ edgeType_ }}</span>
            </div>
          </div>

          <!-- 个性化摘要（仅个性化模式下显示） -->
          <div v-if="personalMode && overlaySummary.overall_mastery != null" class="zoom-guide" style="padding-top:0">
            <div class="sidebar-header" style="margin-top:6px">掌握度摘要</div>
            <div class="mastery-bar-wrap">
              <div class="mastery-bar" :style="{ width: (overlaySummary.overall_mastery * 100).toFixed(0) + '%' }"></div>
              <span class="mastery-pct">{{ (overlaySummary.overall_mastery * 100).toFixed(0) }}%</span>
            </div>
            <div class="mastery-stats">
              <span class="ms-item strong">✓ {{ overlaySummary.strong_count || 0 }}</span>
              <span class="ms-item learning">⟳ {{ overlaySummary.learning_count || 0 }}</span>
              <span class="ms-item weak">✗ {{ overlaySummary.weak_count || 0 }}</span>
            </div>
            <!-- 图例 -->
            <div v-for="(mc, label) in { '已掌握':'strong','学习中':'learning','薄弱':'weak','未接触':'untouched' }" :key="label"
              class="edge-legend-row">
              <span class="edge-legend-line" :style="{ background: MASTERY_COLORS[mc] }"></span>
              <span class="edge-legend-lbl">{{ label }}</span>
            </div>
          </div>

          <div class="sidebar-footer">
            <div class="stat-row"><span>显示节点</span><strong>{{ visibleCount.nodes }}</strong></div>
            <div class="stat-row"><span>显示边</span><strong>{{ visibleCount.edges }}</strong></div>
            <div class="stat-row"><span>总节点</span><strong>{{ allNodes.length }}</strong></div>
            <div class="stat-row"><span>缩放</span><strong>{{ (currentZoom * 100).toFixed(0) }}%</strong></div>
          </div>
        </aside>

        <!-- MIDDLE Canvas -->
        <section class="canvas-pane">
          <!-- Error -->
          <div v-if="errorMsg" class="canvas-overlay error-state">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
              <circle cx="12" cy="12" r="10"/><path d="M12 8v4M12 16h.01"/>
            </svg>
            <h3>加载失败</h3>
            <p>{{ errorMsg }}</p>
            <button class="btn btn-primary" @click="onSync">重试</button>
          </div>

          <!-- Loading skeleton -->
          <div v-else-if="isLoading && allNodes.length === 0" class="canvas-overlay loading-state">
            <div class="spinner"></div>
            <p>正在加载知识图谱… <span v-if="loadProgress">{{ loadProgress }}</span></p>
          </div>

          <!-- Cytoscape -->
          <div ref="cyContainer" class="cy-container"
            :class="{ dim: activeView === 'list' }"></div>

          <!-- List view overlay -->
          <div v-if="activeView === 'list'" class="list-view">
            <div v-for="node in pagedListNodes" :key="node.id" class="list-item"
              :class="{ active: selectedNode?.id === node.id }"
              @click="selectNodeById(node.id)">
              <span class="list-dot" :style="{ background: nodeColor(node) }"></span>
              <div class="list-info">
                <span class="list-title">{{ node.text }}</span>
                <span class="list-meta">{{ node.type }}
                  <span v-if="node.cluster_id != null"> · 聚类 {{ node.cluster_id }}</span>
                </span>
              </div>
              <span v-if="node.pagerank" class="list-badge">
                PR {{ (node.pagerank * 100).toFixed(1) }}
              </span>
            </div>
            <div v-if="filteredListNodes.length > listPageSize" class="list-more"
              @click="listPage++">
              加载更多 ({{ filteredListNodes.length - pagedListNodes.length }} 条剩余)
            </div>
          </div>

          <!-- Tooltip -->
          <div v-if="tooltip.show" class="node-tooltip"
            :style="{ left: tooltip.x + 'px', top: tooltip.y + 'px' }">
            <div class="tooltip-title">{{ tooltip.text }}</div>
            <div class="tooltip-meta">{{ tooltip.type }}
              <span v-if="tooltip.pagerank"> · PR {{ (tooltip.pagerank * 100).toFixed(2) }}%</span>
            </div>
          </div>
        </section>

        <!-- RIGHT Inspector -->
        <aside class="inspector">
          <div class="inspector-header">检查器</div>
          <div class="inspector-body">
            <div v-if="!selectedNode" class="inspector-empty">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                <circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/>
              </svg>
              <h4>点击节点查看详情</h4>
              <p>支持多层缩放，放大后显示更细粒度的知识节点。</p>
              <!-- Graph summary stats when idle -->
              <div v-if="allNodes.length > 0" class="graph-summary">
                <div class="summary-item">
                  <span class="summary-val">{{ allNodes.length }}</span>
                  <span class="summary-lbl">节点</span>
                </div>
                <div class="summary-item">
                  <span class="summary-val">{{ allEdges.length }}</span>
                  <span class="summary-lbl">边</span>
                </div>
                <div class="summary-item">
                  <span class="summary-val">{{ uniqueNodeTypes.length }}</span>
                  <span class="summary-lbl">类型</span>
                </div>
              </div>
              <div v-if="allNodes.length > 0" class="type-legend">
                <div v-for="t in uniqueNodeTypes.slice(0, 6)" :key="t" class="legend-row">
                  <span class="legend-dot" :style="{ background: nodeTypeColor(t) }"></span>
                  <span>{{ t }}</span>
                </div>
              </div>
              <p v-if="allEdges.length === 0 && allNodes.length > 0" class="warn-text">
                该图谱暂无边数据
              </p>
              <!-- Path guidance -->
              <p class="path-hint" style="margin-top:8px;font-size:11px;color:#007aff;">
                路径查询：先点击起始节点，再点击底部「路径」按钮
              </p>
            </div>

            <template v-else>
              <div class="group-box">
                <h5>节点信息</h5>
                <div class="row"><span>名称</span>
                  <span class="val">{{ selectedNode.text }}</span></div>
                <div class="row"><span>类型</span>
                  <span class="badge" :style="{ background: nodeColor(selectedNode) + '22', color: nodeColor(selectedNode) }">
                    {{ selectedNode.type }}
                  </span></div>
                <div v-if="selectedNode.domain" class="row">
                  <span>域</span><span class="val">{{ selectedNode.domain }}</span></div>
                <div v-if="selectedNode.difficulty != null" class="row">
                  <span>难度</span>
                  <span class="stars">{{ '★'.repeat(selectedNode.difficulty || 1) }}{{ '☆'.repeat(Math.max(0, 5 - (selectedNode.difficulty || 1))) }}</span>
                </div>
              </div>

              <!-- 个性化掌握度卡片 -->
              <div v-if="personalMode && overlayMap[selectedNode.id]" class="group-box mastery-card">
                <h5>掌握度</h5>
                <div class="mastery-gauge">
                  <div class="mastery-ring"
                    :style="{ '--pct': overlayMap[selectedNode.id].mastery_level,
                              '--color': masteryColor(overlayMap[selectedNode.id].mastery_class) }">
                    <span>{{ (overlayMap[selectedNode.id].mastery_level * 100).toFixed(0) }}%</span>
                  </div>
                  <div class="mastery-info">
                    <div class="mastery-badge" :style="{ background: masteryColor(overlayMap[selectedNode.id].mastery_class) + '22',
                      color: masteryColor(overlayMap[selectedNode.id].mastery_class) }">
                      {{ { strong:'已掌握', learning:'学习中', weak:'薄弱', untouched:'未接触' }[overlayMap[selectedNode.id].mastery_class] }}
                    </div>
                    <div class="row" style="margin-top:6px" v-if="overlayMap[selectedNode.id].total_attempts > 0">
                      <span>练习答题</span>
                      <span class="val">{{ overlayMap[selectedNode.id].correct_count }}/{{ overlayMap[selectedNode.id].total_attempts }} 正确</span>
                    </div>
                    <div class="row" v-if="overlayMap[selectedNode.id].total_responses > overlayMap[selectedNode.id].total_attempts">
                      <span>作业评估</span>
                      <span class="val">{{ overlayMap[selectedNode.id].total_responses - overlayMap[selectedNode.id].total_attempts }} 次</span>
                    </div>
                    <div class="row" v-if="!overlayMap[selectedNode.id].total_attempts && overlayMap[selectedNode.id].total_responses > 0">
                      <span>学习信号</span>
                      <span class="val">{{ overlayMap[selectedNode.id].total_responses }} 次（来自作业批改）</span>
                    </div>
                    <div class="row" v-if="overlayMap[selectedNode.id].last_activity">
                      <span>最近活动</span>
                      <span class="val">{{ overlayMap[selectedNode.id].last_activity?.slice(0,10) }}</span>
                    </div>
                  </div>
                </div>
                <div class="mastery-irt-hint" v-if="overlayMap[selectedNode.id].data_sources">
                  数据来源：{{ overlayMap[selectedNode.id].data_sources.replace('+', ' + ') || '暂无' }}
                </div>
                <!-- 增量学习入口 -->
                <div class="quick-quiz">
                  <button class="qbtn qbtn-learn" style="width:100%" @click="goToIncrementalLearn(selectedNode)">针对性增量学习</button>
                </div>
              </div>

              <div v-if="selectedNode.definition" class="group-box">
                <h5>释义</h5>
                <p class="def-text">{{ selectedNode.definition }}</p>
              </div>

              <div v-if="selectedNode.pagerank != null" class="group-box metrics-grid">
                <h5>图谱指标</h5>
                <div class="metric-item">
                  <div class="metric-val">{{ (selectedNode.pagerank * 100).toFixed(2) }}%</div>
                  <div class="metric-lbl">PageRank</div>
                </div>
                <div class="metric-item">
                  <div class="metric-val">{{ selectedNode.educational_importance != null ? (selectedNode.educational_importance * 100).toFixed(2) + '%' : '—' }}</div>
                  <div class="metric-lbl">教育重要性</div>
                </div>
                <div class="metric-item">
                  <div class="metric-val">{{ selectedNode.cluster_id ?? '—' }}</div>
                  <div class="metric-lbl">聚类 ID</div>
                </div>
                <div class="metric-item">
                  <div class="metric-val">{{ selectedNode.prerequisite_depth ?? '—' }}</div>
                  <div class="metric-lbl">先修深度</div>
                </div>
                <div class="metric-item">
                  <div class="metric-val">{{ selectedNode.degree_in ?? '—' }}</div>
                  <div class="metric-lbl">入度</div>
                </div>
                <div class="metric-item">
                  <div class="metric-val">{{ selectedNode.degree_out ?? '—' }}</div>
                  <div class="metric-lbl">出度</div>
                </div>
              </div>

              <div v-if="nodeEdges.length" class="group-box">
                <h5>相关边 ({{ nodeEdges.length }})</h5>
                <div v-for="e in nodeEdges.slice(0, 8)" :key="e.id" class="edge-row">
                  <span class="edge-tag" :class="e.type.toLowerCase()">{{ e.type }}</span>
                  <span class="edge-target">
                    {{ e.source === selectedNode.id
                      ? '→ ' + (nodeById(e.target)?.text || e.target).slice(0, 28)
                      : (nodeById(e.source)?.text || e.source).slice(0, 28) + ' →' }}
                  </span>
                </div>
              </div>

              <div v-if="pathResults.length" class="group-box">
                <h5>学习路径</h5>
                <div v-for="(path, i) in pathResults" :key="i" class="path-card">
                  <div class="path-chain">
                    <span v-for="(pn, pi) in path.nodes" :key="pi" class="path-node-chip">
                      {{ pn.text.slice(0, 16) }}<span v-if="pi < path.nodes.length - 1" class="pa">›</span>
                    </span>
                  </div>
                  <div class="path-len">{{ path.length }} 步</div>
                </div>
              </div>

              <!-- ─── RAG 解释 ─────────────────────────────────── -->
              <div v-if="ragExplainText || ragExplainLoading" class="group-box">
                <h5>AI 解释</h5>
                <div v-if="ragExplainLoading" class="ex-loading">
                  <div class="ex-spinner"></div>
                  <span>正在生成解释…</span>
                </div>
                <p v-else class="rag-explain-text">{{ ragExplainText }}</p>
              </div>

              <!-- ─── 练习生成 ─────────────────────────────────── -->
              <div v-if="exerciseExpanded" class="group-box exercise-panel">
                <div class="ex-header">
                  <h5 style="margin:0">练习题</h5>
                  <div class="ex-controls">
                    <select v-model="exerciseDifficulty" class="ex-select" :disabled="exerciseLoading">
                      <option value="easy">简单</option>
                      <option value="medium">中等</option>
                      <option value="hard">困难</option>
                    </select>
                    <select v-model.number="exerciseCount" class="ex-select" :disabled="exerciseLoading">
                      <option :value="2">2题</option>
                      <option :value="3">3题</option>
                      <option :value="5">5题</option>
                    </select>
                    <button class="ex-regen-btn" :disabled="exerciseLoading" @click="generateExercise">
                      {{ exerciseLoading ? '…' : '重新生成' }}
                    </button>
                  </div>
                </div>

                <div v-if="exerciseLoading" class="ex-loading">
                  <div class="ex-spinner"></div>
                  <span>正在生成练习题…</span>
                </div>

                <div v-else-if="exerciseList.length === 0" class="ex-empty">
                  暂无题目
                </div>

                <div v-else class="ex-list">
                  <div v-for="(ex, idx) in exerciseList" :key="idx" class="ex-item"
                    :class="{ submitted: exerciseSubmitted[idx] }">
                    <div class="ex-q">
                      <span class="ex-num">{{ idx + 1 }}</span>
                      {{ ex.question || ex.content || ex.stem || '（题目内容缺失）' }}
                    </div>
                    <!-- 选择题 -->
                    <div v-if="ex.options || ex.choices" class="ex-options">
                      <button v-for="(opt, oi) in (ex.options || ex.choices)" :key="oi"
                        class="ex-opt-btn"
                        :class="{
                          selected: exerciseAnswers[idx] === (opt.key || opt.label || String.fromCharCode(65+oi)),
                          correct: exerciseSubmitted[idx] && (opt.key || opt.label || String.fromCharCode(65+oi)) === ex.correct_answer,
                          wrong: exerciseSubmitted[idx] && exerciseAnswers[idx] === (opt.key || opt.label || String.fromCharCode(65+oi)) && exerciseAnswers[idx] !== ex.correct_answer
                        }"
                        :disabled="exerciseSubmitted[idx]"
                        @click="submitExerciseAnswer(idx, opt.key || opt.label || String.fromCharCode(65+oi))">
                        <span class="opt-key">{{ opt.key || opt.label || String.fromCharCode(65+oi) }}</span>
                        {{ opt.value || opt.text || opt.content || opt }}
                      </button>
                    </div>
                    <!-- 判断/简答 -->
                    <div v-else-if="!exerciseSubmitted[idx]" class="ex-tf-row">
                      <button class="ex-tf-btn correct-btn" @click="submitExerciseAnswer(idx, 'true')">正确</button>
                      <button class="ex-tf-btn wrong-btn" @click="submitExerciseAnswer(idx, 'false')">错误</button>
                    </div>

                    <!-- 答案解析 -->
                    <div v-if="exerciseSubmitted[idx]" class="ex-analysis">
                      <span class="ex-result" :class="exerciseAnswers[idx] === ex.correct_answer ? 'right' : 'wrong-r'">
                        {{ exerciseAnswers[idx] === ex.correct_answer ? '回答正确' : `正确答案：${ex.correct_answer}` }}
                      </span>
                      <p v-if="ex.explanation || ex.analysis" class="ex-explanation">
                        {{ ex.explanation || ex.analysis }}
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            </template>
          </div>

          <div class="inspector-actions">
            <button class="btn" @click="onExport">导出</button>
            <button class="btn" @click="onFindPath" :disabled="!selectedNode">路径</button>
            <button class="btn btn-primary" @click="zoomToSelected" :disabled="!selectedNode">定位</button>
            <button class="btn btn-accent" :disabled="!selectedNode || exerciseLoading"
              @click="generateExercise" :class="{ loading: exerciseLoading }">
              {{ exerciseLoading ? '生成中…' : '生成练习' }}
            </button>
            <button class="btn btn-ghost" :disabled="!selectedNode || ragExplainLoading"
              @click="explainNodeWithRAG" :class="{ loading: ragExplainLoading }">
              AI 解释
            </button>
          </div>
        </aside>
      </div>

      <!-- ── Status Bar ── -->
      <footer class="statusline">
        <span class="lod-dot" :class="currentLOD.key"></span>
        <span>{{ currentLOD.label }}</span>
        <span class="sep">|</span>
        <span>{{ visibleCount.nodes }} / {{ allNodes.length }} 节点</span>
        <span class="sep">|</span>
        <span>{{ visibleCount.edges }} 边</span>
        <span class="sep">|</span>
        <span>缩放 {{ (currentZoom * 100).toFixed(0) }}%</span>
        <span v-if="isUpdatingLOD" class="sep">|</span>
        <span v-if="isUpdatingLOD" class="updating">⟳ 更新层级…</span>
      </footer>
    </div>

    <!-- ── 导入数据面板（模态） ── -->
    <div v-if="showImportPanel" class="import-backdrop" @click.self="showImportPanel = false">
      <div class="import-modal">
        <div class="import-header">
          <span>导入数据</span>
          <button class="import-close" @click="showImportPanel = false">✕</button>
        </div>

        <!-- Tab 切换 -->
        <div class="import-tabs">
          <button :class="{ active: importTab === 'quiz' }" @click="importTab = 'quiz'">📝 答题记录</button>
          <button :class="{ active: importTab === 'book' }" @click="importTab = 'book'">📚 新书导入</button>
          <button :class="{ active: importTab === 'portrait' }" @click="importTab = 'portrait'">👤 学习画像</button>
        </div>

        <!-- Tab 1：答题记录 -->
        <div v-if="importTab === 'quiz'" class="import-body">
          <!-- 自动同步区 -->
          <div style="padding:10px;border-radius:8px;background:var(--bg-2);margin-bottom:12px">
            <div style="font-size:11px;font-weight:700;color:var(--text-3);margin-bottom:6px">自动同步（推荐）</div>
            <p style="font-size:11px;color:var(--text-2);line-height:1.6;margin-bottom:8px">
              从练习中心、作业批改批量拉取当前用户答题历史，自动更新知识图谱掌握度。
            </p>
            <div v-if="quizSyncResult" style="margin-bottom:8px;font-size:12px;color:#34c759;font-weight:600">
              ✓ 已同步 {{ quizSyncResult.synced_count }} 条答题记录到图谱
            </div>
            <button class="btn btn-primary import-submit" :disabled="isSyncingQuizHistory" @click="syncQuizHistory">
              <span v-if="isSyncingQuizHistory">⏳ 同步中…</span>
              <span v-else>一键同步答题历史</span>
            </button>
          </div>

          <!-- 分隔 -->
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:12px">
            <div style="flex:1;height:1px;background:var(--border)"></div>
            <span style="font-size:10px;color:var(--text-3)">或手动录入单条</span>
            <div style="flex:1;height:1px;background:var(--border)"></div>
          </div>

          <div class="form-row">
            <label>学生 ID</label>
            <input v-model="personalStudentId" :placeholder="personalStudentId || '自动取登录用户'" />
          </div>
          <div class="form-row">
            <label>知识点 ID</label>
            <input v-model="quizForm.knowledge_point_id" placeholder="如 kp_001 或点击图谱节点后填入" />
          </div>
          <div class="form-row">
            <label>来源类型</label>
            <select v-model="quizForm.source_type">
              <option value="exercise">练习</option>
              <option value="homework">作业</option>
              <option value="exam">考试</option>
            </select>
          </div>
          <div class="form-row">
            <label>得分率</label>
            <input type="range" v-model.number="quizForm.score_ratio" min="0" max="1" step="0.1" style="flex:1" />
            <span style="width:36px;text-align:right">{{ (quizForm.score_ratio * 100).toFixed(0) }}%</span>
          </div>
          <div class="form-row">
            <label>是否正确</label>
            <label style="display:flex;align-items:center;gap:5px;cursor:pointer">
              <input type="checkbox" v-model="quizForm.is_correct" /> {{ quizForm.is_correct ? '正确' : '错误' }}
            </label>
          </div>
          <button class="btn btn-primary import-submit" :disabled="isSubmittingQuiz || !quizForm.knowledge_point_id" @click="submitQuiz">
            {{ isSubmittingQuiz ? '提交中…' : '提交单条记录' }}
          </button>
          <p style="font-size:11px;color:var(--text-3);margin-top:6px">
            提示：在图谱中点击节点后，可在检查器面板直接点击「答对/答错」快捷提交
          </p>
        </div>

        <!-- Tab 2：新书导入 -->
        <div v-if="importTab === 'book'" class="import-body">
          <div class="form-row">
            <label>书名 *</label>
            <input v-model="bookTitle" placeholder="例：Java核心技术 第11版" />
          </div>
          <div class="form-row">
            <label>作者</label>
            <input v-model="bookAuthor" placeholder="可选" />
          </div>
          <div class="form-row">
            <label>文件 *</label>
            <input type="file" accept=".pdf,.txt,.md" @change="onBookFileChange" style="flex:1;font-size:11px" />
          </div>
          <button class="btn btn-primary import-submit" :disabled="isUploadingBook || !bookTitle || !bookFile" @click="uploadBook">
            {{ isUploadingBook ? `处理中 ${bookProgress}%…` : '上传并导入' }}
          </button>

          <!-- 进度条 -->
          <div v-if="isUploadingBook || bookStatus === 'done'" class="book-progress-wrap">
            <div class="book-progress-bar" :class="bookStatus"
              :style="{ width: bookProgress + '%' }"></div>
          </div>
          <p v-if="bookStatus === 'done'" style="color:#34c759;font-size:11px;margin-top:4px">✓ 导入完成</p>
          <p v-if="bookStatus === 'failed'" style="color:#ff3b30;font-size:11px;margin-top:4px">✗ 导入失败，请重试</p>

          <!-- 已导入书目 -->
          <div v-if="bookList.length > 0" style="margin-top:12px">
            <div style="font-size:10px;font-weight:700;color:var(--text-3);margin-bottom:6px">已导入书目</div>
            <div v-for="b in bookList" :key="b.id" class="book-item">
              <div class="book-title">{{ b.title }}</div>
              <div class="book-meta">{{ b.author }} · {{ b.new_nodes }} 节点 · {{ b.status }}</div>
            </div>
          </div>
        </div>

        <!-- Tab 3：学习画像同步 -->
        <div v-if="importTab === 'portrait'" class="import-body">
          <!-- 当前用户信息 -->
          <div style="display:flex;align-items:center;gap:8px;padding:8px 10px;border-radius:6px;background:var(--bg-2);margin-bottom:10px;font-size:12px">
            <span style="color:var(--text-3)">当前用户：</span>
            <span style="color:var(--text-1);font-weight:600">{{ personalStudentId || '（未登录）' }}</span>
            <span v-if="isSyncingPortrait" style="color:#ff9500;margin-left:auto">⏳ 同步中…</span>
            <span v-else-if="portraitSyncResult" style="color:#34c759;margin-left:auto">✓ 已同步</span>
          </div>
          <p style="font-size:12px;color:var(--text-2);line-height:1.6;margin-bottom:10px">
            自动从「学习画像」服务拉取该学生的 IRT 掌握度、作业批改数据，
            同步到个性化图谱叠加层。打开此页面时自动触发，也可手动重新同步。
          </p>
          <div v-if="portraitSyncResult" style="margin-bottom:10px;padding:8px 10px;border-radius:6px;background:var(--bg-2);font-size:12px;color:var(--text-1)">
            <span style="color:#34c759;font-weight:600">✓ 同步完成</span>
            已同步 <strong>{{ portraitSyncResult.synced_count }}</strong> 条掌握度记录到图谱叠加层
          </div>
          <button class="btn btn-primary import-submit" :disabled="isSyncingPortrait" @click="syncPortrait">
            <span v-if="isSyncingPortrait">⏳ 同步中…</span>
            <span v-else>同步学习画像数据</span>
          </button>
          <!-- 时间线预览 -->
          <div v-if="timelineData.length > 0" style="margin-top:12px">
            <div style="font-size:10px;font-weight:700;color:var(--text-3);margin-bottom:6px">
              近30天学习轨迹（{{ timelineData.length }} 条）
            </div>
            <div v-for="ev in timelineData.slice(0, 6)" :key="ev.node_id" class="timeline-item">
              <span class="tl-dot" :style="{ background: masteryColor(ev.mastery_class) }"></span>
              <span class="tl-name">{{ ev.node_name }}</span>
              <span class="tl-pct">{{ (ev.mastery_level * 100).toFixed(0) }}%</span>
              <span class="tl-date">{{ ev.last_activity?.slice(0,10) }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { useRouter } from 'vue-router'
import { k2graphApi, knowledgeApi, graphitiApi, personalGraphApi, exerciseApi, ragApi } from '@/api'
import { exportJsonReport } from '@/utils/reportExport'
import { Network } from 'vis-network'
import { DataSet } from 'vis-data'
import { useAuthStore } from '@/stores/auth'
import { useCourseStore } from '@/stores/course'

// ─────────────────────────────────────────────────────────────────────────────
// LOD（Level of Detail）层级定义 — 地图分层渲染逻辑
// 地图感的核心：缩小时显示所有节点（小点），放大时逐渐显示细节
// ─────────────────────────────────────────────────────────────────────────────
const LOD_TIERS = [
  {
    key: 'overview',
    label: '总览',
    icon: '🌍',
    desc: '缩小到 30% 以下',
    zoomMax: 0.30,
    // 总览层：显示全部节点作为小点（像地图俯视），不显示边/标签
    filter: (_n, _all) => true,
    maxNodes: Infinity,
    showEdges: false,      // 边太密，不显示
    showLabels: false,
    overrideSize: 7,       // 统一小圆点
    nodeOpacity: 0.9,
  },
  {
    key: 'district',
    label: '区域',
    icon: '🗺️',
    desc: '30% – 65%',
    zoomMin: 0.30, zoomMax: 0.65,
    // 区域层：全部节点，按类型/PR定大小，显示结构性边
    filter: (_n, _all) => true,
    maxNodes: Infinity,
    showEdges: true,
    showLabels: false,     // 无文字标签
    overrideSize: null,
    nodeOpacity: 1,
  },
  {
    key: 'neighborhood',
    label: '领域',
    icon: '🏘️',
    desc: '65% – 140%',
    zoomMin: 0.65, zoomMax: 1.40,
    // 领域层：全部节点，重要节点显示标签
    filter: (_n, _all) => true,
    maxNodes: Infinity,
    showEdges: true,
    showLabels: true,      // 重要节点显示标签
    overrideSize: null,
    nodeOpacity: 1,
  },
  {
    key: 'street',
    label: '细节',
    icon: '🔬',
    desc: '140% 以上',
    zoomMin: 1.40,
    // 细节层：全部显示，全标签
    filter: (_n, _all) => true,
    maxNodes: Infinity,
    showEdges: true,
    showLabels: true,      // 所有标签
    overrideSize: null,
    nodeOpacity: 1,
  },
]

// ─────────────────────────────────────────────────────────────────────────────
// 工具函数
// ─────────────────────────────────────────────────────────────────────────────
function debounce(fn, ms) {
  let t = null
  return (...args) => {
    clearTimeout(t)
    t = setTimeout(() => fn(...args), ms)
  }
}

function rafDebounce(fn) {
  let id = null
  return (...args) => {
    if (id) cancelAnimationFrame(id)
    id = requestAnimationFrame(() => { id = null; fn(...args) })
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// 响应式状态
// ─────────────────────────────────────────────────────────────────────────────
const cyContainer = ref(null)
// vis-network 实例和数据集
let visNet = null
let visNodeDS = null   // vis DataSet for nodes
let visEdgeDS = null   // vis DataSet for edges

const viewModes = [
  { id: 'viewGraph', label: '图谱', value: 'graph' },
  { id: 'viewList',  label: '列表', value: 'list'  },
  { id: 'viewPath',  label: '路径', value: 'path'  },
]
const activeView    = ref('graph')
const courseStore = useCourseStore()
const COURSE_GRAPH_MAP = { 'java-oop': 'java', 'data-structures': 'cs', 'intro-cs': 'cs' }
const graphType     = ref(COURSE_GRAPH_MAP[courseStore.selectedId] || 'merged')
const searchQuery   = ref('')
const searchResults = ref([])
const searchResultIdx = ref(0)

const allNodes      = ref([])   // 所有节点（完整数据）
const allEdges      = ref([])   // 所有边
const nodeMap       = ref({})   // id → node 快速查找
const selectedNode  = ref(null)
const pathResults   = ref([])
const isLoading     = ref(false)
const loadProgress  = ref('')
const errorMsg      = ref('')
const graphStats    = ref({})
const selectedDomain = ref('all')
const statusText    = ref('可视化关系与路径')

const currentZoom   = ref(1)
const currentLOD    = ref(LOD_TIERS[2])
const visibleCount  = ref({ nodes: 0, edges: 0 })
const isUpdatingLOD = ref(false)

const tooltip = ref({ show: false, x: 0, y: 0, text: '', type: '', pagerank: null })

// ─────────────────────────────────────────────────────────────────────────────
// 个性化图谱状态
// ─────────────────────────────────────────────────────────────────────────────
const personalMode      = ref(false)           // 是否开启个性化叠加
const authStore = useAuthStore()
const router = useRouter()
// 跟随登录用户，面板内也可手动覆盖
const _authStudentId    = computed(() => authStore.user?.id || authStore.user?.student_id || '')
const _manualStudentId  = ref('')
// personalStudentId：优先用用户手动填的，否则取登录 ID
const personalStudentId = computed({
  get: () => _manualStudentId.value || _authStudentId.value,
  set: (v) => { _manualStudentId.value = v }
})
const overlayMap        = ref({})              // node_id → { mastery_level, mastery_class, ... }
const overlaySummary    = ref({})              // 汇总统计
const weakmapData       = ref({ nodes: [], edges: [], weak_node_ids: [] })
const timelineData      = ref([])
const isLoadingOverlay  = ref(false)

// 导入面板
const showImportPanel   = ref(false)
const importTab         = ref('quiz')          // 'quiz' | 'book' | 'portrait'

// 单条答题表单
const quizForm = ref({
  knowledge_point_id: '', is_correct: true, score_ratio: 1.0,
  time_spent_sec: 0, source_type: 'exercise'
})
const isSubmittingQuiz     = ref(false)

// 答题历史批量同步
const isSyncingQuizHistory = ref(false)
const quizSyncResult       = ref(null)

// 书籍上传
const bookFile    = ref(null)
const bookTitle   = ref('')
const bookAuthor  = ref('')
const bookTaskId  = ref('')
const bookProgress = ref(0)
const bookStatus  = ref('')   // ''|'processing'|'done'|'failed'
const bookList    = ref([])
const isUploadingBook = ref(false)

// 学习画像同步
const isSyncingPortrait  = ref(false)
const portraitSyncResult = ref(null)   // { synced_count }

// ─── 练习生成状态 ──────────────────────────────────────────────────────────────
const exerciseLoading    = ref(false)
const exerciseList       = ref([])   // 生成的题目列表
const exerciseDifficulty = ref('medium')  // easy | medium | hard
const exerciseCount      = ref(3)
const exerciseExpanded   = ref(false)     // Inspector 面板是否展开练习区
const exerciseAnswers    = ref({})        // idx → 用户选择
const exerciseSubmitted  = ref({})        // idx → true if submitted

// ─── RAG 节点解释状态 ────────────────────────────────────────────────────────
const ragExplainLoading  = ref(false)
const ragExplainText     = ref('')        // AI 解释文本

// ─── 掌握度颜色映射 ──────────────────────────────────────────────────────────
const MASTERY_COLORS = {
  strong:    '#34c759',   // 绿：已掌握 ≥ 0.8
  learning:  '#ff9500',   // 橙：学习中 0.6-0.8
  weak:      '#ff3b30',   // 红：薄弱   < 0.6
  untouched: '#8e8e93',   // 灰：未接触
}

function masteryColor(mc) {
  return MASTERY_COLORS[mc] || MASTERY_COLORS.untouched
}

// ─── 加载个性化叠加层 ─────────────────────────────────────────────────────────
async function loadPersonalOverlay() {
  if (!personalStudentId.value) return
  isLoadingOverlay.value = true
  try {
    const res = await personalGraphApi.overlay(personalStudentId.value, graphType.value)
    const data = res?.data || {}
    const map = {}
    for (const o of (data.overlays || [])) {
      map[o.node_id] = o
    }
    overlayMap.value = map
    overlaySummary.value = data.summary || {}

    // 加载薄弱点子图
    const wRes = await personalGraphApi.weakmap(personalStudentId.value)
    weakmapData.value = wRes?.data || { nodes: [], edges: [], weak_node_ids: [] }

    // 加载时间线
    const tRes = await personalGraphApi.timeline(personalStudentId.value, 30)
    timelineData.value = tRes?.data?.events || []

    // 应用颜色到 vis-network
    applyPersonalOverlay()
    ElMessage.success(`已加载 ${data.overlays?.length || 0} 个节点掌握度数据`)
  } catch (e) {
    ElMessage.warning('个性化数据加载失败：' + (e?.message || e))
  } finally {
    isLoadingOverlay.value = false
  }
}

// ─── 从学习画像同步掌握度 → 个性化图谱叠加层 ─────────────────────────────────
async function syncPortrait() {
  if (!personalStudentId.value) {
    ElMessage.warning('请先填写学生 ID')
    return
  }
  isSyncingPortrait.value = true
  portraitSyncResult.value = null
  try {
    const res = await personalGraphApi.syncFromPortrait(personalStudentId.value)
    const d = res?.data || {}
    portraitSyncResult.value = { synced_count: d.synced_count ?? 0 }
    ElMessage.success(`同步完成，共写入 ${d.synced_count ?? 0} 条掌握度到图谱叠加层`)
    // 同步后刷新 overlay 颜色
    await loadPersonalOverlay()
  } catch (e) {
    ElMessage.error('同步失败：' + (e?.response?.data?.detail || e?.message || e))
  } finally {
    isSyncingPortrait.value = false
  }
}

// ─── 将 overlay 颜色应用到 vis-network ───────────────────────────────────────
function applyPersonalOverlay() {
  if (!visNodeDS) return
  const updates = allNodes.value.map(nd => {
    const o = overlayMap.value[nd.id]
    if (!o) {
      return { id: nd.id, color: { background: MASTERY_COLORS.untouched, border: MASTERY_COLORS.untouched } }
    }
    const c = masteryColor(o.mastery_class)
    return { id: nd.id, color: { background: c, border: c, highlight: { background: c }, hover: { background: c } } }
  })
  visNodeDS.update(updates)
}

// ─── 恢复原始颜色 ─────────────────────────────────────────────────────────────
function restoreOriginalColors() {
  if (!visNodeDS) return
  const updates = allNodes.value.map(nd => ({
    id: nd.id,
    color: { background: nodeColor(nd), border: nodeColor(nd) }
  }))
  visNodeDS.update(updates)
}

// ─── 切换个性化模式 ───────────────────────────────────────────────────────────
async function togglePersonalMode() {
  personalMode.value = !personalMode.value
  if (personalMode.value) {
    await loadPersonalOverlay()
  } else {
    restoreOriginalColors()
    overlayMap.value = {}
  }
}

// ─── 批量同步答题历史 → 个性化图谱 ───────────────────────────────────────────
async function syncQuizHistory() {
  const sid = personalStudentId.value
  if (!sid) { ElMessage.warning('未检测到登录用户，请先登录'); return }
  isSyncingQuizHistory.value = true
  quizSyncResult.value = null
  try {
    const histRes = await exerciseApi.history(sid, { page: 1, page_size: 100 })
    const items = histRes?.data?.items || histRes?.data?.exercises || histRes?.data || []
    const records = items.map(r => ({
      knowledge_point_id: r.knowledge_point_id || r.knowledge_point || '',
      question_id:        String(r.id || r.exercise_id || ''),
      is_correct:         Boolean(r.is_correct),
      score_ratio:        typeof r.score_ratio === 'number' ? r.score_ratio
                          : (r.score != null && r.total_score ? r.score / r.total_score
                            : (r.is_correct ? 1.0 : 0.0)),
      time_spent_sec:     r.time_spent_sec || 0,
      source_type:        r.source_type || 'exercise',
    })).filter(r => r.knowledge_point_id)

    if (!records.length) {
      ElMessage.info('暂无答题历史数据，请先完成一些练习或作业')
      return
    }
    const res = await personalGraphApi.ingestBatch(sid, records)
    const d = res?.data || {}
    quizSyncResult.value = { synced_count: d.processed ?? records.length }
    ElMessage.success(`已将 ${quizSyncResult.value.synced_count} 条答题记录同步到知识图谱`)
    if (personalMode.value) await loadPersonalOverlay()
  } catch (e) {
    ElMessage.error('同步失败：' + (e?.response?.data?.detail || e?.message || e))
  } finally {
    isSyncingQuizHistory.value = false
  }
}

// ─── 提交单条答题 ─────────────────────────────────────────────────────────────
async function submitQuiz() {
  if (!quizForm.value.knowledge_point_id) {
    ElMessage.warning('请填写知识点ID')
    return
  }
  isSubmittingQuiz.value = true
  try {
    const res = await personalGraphApi.ingestQuiz({
      student_id:         personalStudentId.value,
      knowledge_point_id: quizForm.value.knowledge_point_id,
      question_id:        '',
      is_correct:         quizForm.value.is_correct,
      score_ratio:        quizForm.value.score_ratio,
      time_spent_sec:     quizForm.value.time_spent_sec,
      source_type:        quizForm.value.source_type,
    })
    const d = res?.data || {}
    ElMessage.success(`答题记录已接入，掌握度：${(d.new_mastery_level * 100).toFixed(1)}% (${d.mastery_class})`)
    quizForm.value.knowledge_point_id = ''
    // 刷新 overlay
    if (personalMode.value) await loadPersonalOverlay()
  } catch (e) {
    ElMessage.error('提交失败：' + (e?.message || e))
  } finally {
    isSubmittingQuiz.value = false
  }
}

// ─── 增量学习跳转 ──────────────────────────────────────────────────────────────
function goToIncrementalLearn(node) {
  if (!node) return
  router.push({
    name: 'Exercise',
    query: {
      knowledge_point: node.text,
      knowledge_point_id: node.id,
      mode: 'incremental',
      student_id: personalStudentId.value,
    },
  })
}

// ─── 生成练习 ─────────────────────────────────────────────────────────────────
async function generateExercise() {
  if (!selectedNode.value) return
  exerciseLoading.value = true
  exerciseList.value = []
  exerciseAnswers.value = {}
  exerciseSubmitted.value = {}
  exerciseExpanded.value = true
  ragExplainText.value = ''
  try {
    const res = await exerciseApi.generateTiered({
      knowledge_point: selectedNode.value.text,
      knowledge_point_id: selectedNode.value.id,
      student_id: personalStudentId.value || 'demo',
      difficulty: exerciseDifficulty.value,
      count: exerciseCount.value,
    })
    const data = res?.data || res || {}
    exerciseList.value = data.exercises || data.questions || []
    if (!exerciseList.value.length) {
      // fallback to simple generate
      const res2 = await exerciseApi.generateSimple({
        knowledge_point: selectedNode.value.text,
        difficulty: exerciseDifficulty.value,
        count: exerciseCount.value,
      })
      const d2 = res2?.data || res2 || {}
      exerciseList.value = d2.exercises || d2.questions || []
    }
    if (exerciseList.value.length) {
      ElMessage.success(`已生成 ${exerciseList.value.length} 道练习题`)
    } else {
      ElMessage.warning('未返回题目，请稍后重试')
    }
  } catch (e) {
    ElMessage.error('生成练习失败：' + (e?.response?.data?.detail || e?.message || e))
  } finally {
    exerciseLoading.value = false
  }
}

// ─── RAG 解释节点 ──────────────────────────────────────────────────────────────
async function explainNodeWithRAG() {
  if (!selectedNode.value) return
  ragExplainLoading.value = true
  ragExplainText.value = ''
  try {
    const res = await ragApi.ragChat({
      query: `请用简洁易懂的方式解释知识点「${selectedNode.value.text}」，包括：核心定义、重要性、与相关知识点的联系，以及学习这个知识点时常见的难点和误区。`,
      student_id: personalStudentId.value || 'demo',
      session_id: `kg_explain_${selectedNode.value.id}_${Date.now()}`,
      use_rewrite: false,
      use_rerank: false,
      top_k: 4,
    })
    ragExplainText.value = res?.data?.answer || '（暂无解释）'
  } catch (e) {
    ragExplainText.value = '暂时无法获取解释，请检查 RAG 服务是否正常。'
  } finally {
    ragExplainLoading.value = false
  }
}

// ─── 提交练习答案 ──────────────────────────────────────────────────────────────
async function submitExerciseAnswer(idx, choice) {
  if (exerciseSubmitted.value[idx]) return
  exerciseAnswers.value = { ...exerciseAnswers.value, [idx]: choice }
  exerciseSubmitted.value = { ...exerciseSubmitted.value, [idx]: true }
  const ex = exerciseList.value[idx]
  if (!ex) return
  // If exercise has an id, submit to backend
  if (ex.id) {
    try {
      await exerciseApi.submit(ex.id, {
        student_id: personalStudentId.value || 'demo',
        answer: choice,
        time_spent_sec: 30,
      })
    } catch {}
  }
  // Record to personal graph if in personal mode
  if (personalMode.value && ex.knowledge_point_id) {
    const correct = choice === ex.correct_answer
    try {
      await personalGraphApi.ingestQuiz({
        student_id: personalStudentId.value,
        knowledge_point_id: ex.knowledge_point_id || selectedNode.value?.id,
        question_id: ex.id || '',
        is_correct: correct,
        score_ratio: correct ? 1.0 : 0.0,
        time_spent_sec: 30,
        source_type: 'exercise',
      })
    } catch {}
  }
}

// ─── 清空练习区 ────────────────────────────────────────────────────────────────
function clearExercise() {
  exerciseList.value = []
  exerciseAnswers.value = {}
  exerciseSubmitted.value = {}
  exerciseExpanded.value = false
  ragExplainText.value = ''
}

// 切换节点时清空练习
watch(selectedNode, () => { clearExercise() })

// ─── 书籍上传 ─────────────────────────────────────────────────────────────────
function onBookFileChange(e) {
  bookFile.value = e.target.files[0] || null
}

async function uploadBook() {
  if (!bookFile.value || !bookTitle.value) {
    ElMessage.warning('请选择文件并填写书名')
    return
  }
  isUploadingBook.value = true
  bookStatus.value = 'processing'
  bookProgress.value = 0
  try {
    const res = await personalGraphApi.uploadBook(bookFile.value, bookTitle.value, bookAuthor.value)
    bookTaskId.value = res?.data?.task_id || ''
    ElMessage.success('上传成功，后台处理中…')
    pollBookStatus()
  } catch (e) {
    ElMessage.error('上传失败：' + (e?.message || e))
    bookStatus.value = 'failed'
    isUploadingBook.value = false
  }
}

async function pollBookStatus() {
  if (!bookTaskId.value) return
  const timer = setInterval(async () => {
    try {
      const res = await personalGraphApi.bookStatus(bookTaskId.value)
      const d = res?.data || {}
      bookProgress.value = Math.round((d.progress || 0) * 100)
      bookStatus.value = d.status || 'processing'
      if (d.status === 'done' || d.status === 'failed') {
        clearInterval(timer)
        isUploadingBook.value = false
        if (d.status === 'done') {
          ElMessage.success(`书籍导入完成！新增 ${d.new_nodes} 个节点`)
          await fetchBookList()
        } else {
          ElMessage.error('书籍导入失败：' + (d.error || ''))
        }
      }
    } catch { clearInterval(timer); isUploadingBook.value = false }
  }, 2000)
}

async function fetchBookList() {
  try {
    const res = await personalGraphApi.bookList()
    bookList.value = res?.data?.books || []
  } catch {}
}

// 打开导入面板时拉取书目；切换到 quiz tab 时自动批量同步答题历史；切换到 portrait tab 时自动同步
watch(showImportPanel, (v) => {
  if (!v) return
  if (importTab.value === 'book') fetchBookList()
  if (importTab.value === 'quiz') syncQuizHistory()
  if (importTab.value === 'portrait') syncPortrait()
})
watch(importTab, (v) => {
  if (v === 'book') fetchBookList()
  if (v === 'quiz') syncQuizHistory()
  if (v === 'portrait') syncPortrait()
})

// 列表视图分页
const listPage     = ref(1)
const listPageSize = 50

// ─────────────────────────────────────────────────────────────────────────────
// 颜色配置
// ─────────────────────────────────────────────────────────────────────────────
// ─────────────────────────────────────────────────────────────────────────────
// 颜色配置 — Neo4j Browser 风格
// 枢纽节点（Course/Chapter）橙色，叶节点粉紫色，深色背景
// ─────────────────────────────────────────────────────────────────────────────
const NEO_HUB_COLOR   = '#e8833a'   // 橙色：高连接度枢纽（Course/Chapter）
const NEO_LEAF_COLOR  = '#c990c0'   // 粉紫：叶节点（KnowledgePoint/Concept/Chunk）
const NEO_MID_COLOR   = '#8db8e8'   // 蓝色：中间层（Section/Topic）
const NEO_BG          = '#1c1e2e'   // 深色画布背景

const TYPE_COLORS = {
  Course:         NEO_HUB_COLOR,
  Chapter:        NEO_HUB_COLOR,
  Section:        NEO_MID_COLOR,
  Topic:          NEO_MID_COLOR,
  KnowledgePoint: NEO_LEAF_COLOR,
  Concept:        NEO_LEAF_COLOR,
  Chunk:          '#6cbfcc',
  Assessment:     '#f0a050',
  Prerequisite:   '#b07ad4',
  Unknown:        NEO_LEAF_COLOR,
}
const EDGE_COLORS = {
  PREREQUISITE: '#ff9500',
  MENTIONS:     '#aaaaaa',
  PARALLEL:     '#5856d6',
  CONTAINS:     '#888888',
  ELABORATES:   '#007aff',
  EXAMPLE_OF:   '#00c7be',
  TESTS:        '#ff3b30',
}
const DEFAULT_NODE_COLOR = NEO_LEAF_COLOR
const DEFAULT_EDGE_COLOR = 'rgba(255,255,255,0.25)'

function nodeColor(n) {
  return TYPE_COLORS[n?.type] || DEFAULT_NODE_COLOR
}
function nodeTypeColor(type) {
  return TYPE_COLORS[type] || DEFAULT_NODE_COLOR
}
function edgeColor(type) {
  return EDGE_COLORS[type?.toUpperCase?.()] || DEFAULT_EDGE_COLOR
}

// Unique node types present in the current graph (for legend)
const uniqueNodeTypes = computed(() => {
  const types = new Set(allNodes.value.map(n => n.type).filter(Boolean))
  return [...types]
})

// ─────────────────────────────────────────────────────────────────────────────
// Computed
// ─────────────────────────────────────────────────────────────────────────────
const domainChips = computed(() => {
  const map = {}
  allNodes.value.forEach(n => {
    const d = n.domain || n.source_book || n.book || n.type || '未知'
    map[d] = (map[d] || 0) + 1
  })
  return [
    { label: '全部', value: 'all', count: allNodes.value.length, color: '#8e8e93' },
    ...Object.entries(map).map(([d, cnt]) => ({
      label: d, value: d, count: cnt,
      color: TYPE_COLORS[d] || '#007aff'
    })).slice(0, 10),
  ]
})

const nodeEdges = computed(() => {
  if (!selectedNode.value) return []
  return allEdges.value
    .filter(e => e.source === selectedNode.value.id || e.target === selectedNode.value.id)
    .slice(0, 20)
})

// 列表视图 — 按 pagerank 排序
const filteredListNodes = computed(() => {
  let nodes = allNodes.value
  if (selectedDomain.value !== 'all') {
    nodes = nodes.filter(n => (n.domain || n.source_book || n.type || '未知') === selectedDomain.value)
  }
  if (searchQuery.value.trim()) {
    const q = searchQuery.value.toLowerCase()
    nodes = nodes.filter(n =>
      n.text.toLowerCase().includes(q) ||
      (n.definition && n.definition.toLowerCase().includes(q))
    )
  }
  return [...nodes].sort((a, b) => (b.pagerank || 0) - (a.pagerank || 0))
})

const pagedListNodes = computed(() =>
  filteredListNodes.value.slice(0, listPage.value * listPageSize)
)

// ─────────────────────────────────────────────────────────────────────────────
// LOD 核心逻辑
// ─────────────────────────────────────────────────────────────────────────────

/**
 * 根据当前缩放值确定 LOD 层级
 */
function calcLOD(zoom) {
  // Iterate tiers in order; pick the first one whose zoom window contains current zoom.
  // A tier matches when: zoom >= zoomMin  AND  (no zoomMax  OR  zoom < zoomMax)
  for (let i = 0; i < LOD_TIERS.length; i++) {
    const tier = LOD_TIERS[i]
    const aboveMin = zoom >= (tier.zoomMin || 0)
    const belowMax = tier.zoomMax == null || zoom < tier.zoomMax
    if (aboveMin && belowMax) return tier
  }
  return LOD_TIERS[LOD_TIERS.length - 1]  // fallback: most-detailed tier
}

/**
 * 根据节点属性计算基础大小（不考虑缩放覆盖）
 */
function nodeSize(n, zoom) {
  const baseSize = (() => {
    if (n.pagerank != null) return Math.max(14, Math.min(55, 14 + n.pagerank * 2000))
    if (n.size) return Math.min(n.size, 50)
    const sMap = { Course: 46, Chapter: 34, Section: 24, Chunk: 16, Concept: 14, KnowledgePoint: 14 }
    return sMap[n.type] || 14
  })()
  return baseSize
}

// 是否为"简单图谱"（无pagerank分级，直接全量显示）
const SIMPLE_GRAPH_TYPES = new Set(['java', 'cs', 'transfer', 'hierarchical', 'concept'])
const isSimpleGraph = computed(() => SIMPLE_GRAPH_TYPES.has(graphType.value))

/**
 * 获取当前视口下应显示的节点集合
 * 结合 LOD 过滤 + 视口裁剪 + Domain 过滤
 */
/**
 * applyLOD — Neo4j Browser 风格版
 * 节点标签始终显示（在圆内），LOD只控制：
 *   - overview: 节点缩小为小点，隐藏边
 *   - district: 节点正常大小，显示边（无边标签）
 *   - neighborhood+: 正常节点 + 边 + 边标签
 */
const applyLOD = debounce((zoom) => {
  if (!visNet || !visNodeDS || !visEdgeDS || isLoading.value) return
  isUpdatingLOD.value = true

  const tier = calcLOD(zoom)
  currentLOD.value = tier

  const domainFilter = selectedDomain.value !== 'all'
  const isOverview   = tier.key === 'overview'

  // ── 节点批量更新 ──
  const nodeUpdates = []
  allNodes.value.forEach(nd => {
    const hidden = domainFilter &&
      (nd.domain || nd.source_book || nd.group || nd.type || '未知') !== selectedDomain.value

    const isHub = ['Course', 'Chapter'].includes(nd.type) ||
                  (nd.pagerank != null && nd.pagerank > 0.005)

    // overview层缩小为7px小点以便俯览；其他层保持正常椭圆
    if (isOverview) {
      nodeUpdates.push({
        id: nd.id, hidden,
        shape: 'dot', size: 6,
        label: '',
        widthConstraint: false, heightConstraint: false,
      })
    } else {
      nodeUpdates.push({
        id: nd.id, hidden,
        shape: 'ellipse',
        label: nd.text.length > 13 ? nd.text.slice(0, 13) + '…' : nd.text,
        widthConstraint:  { minimum: isHub ? 80 : 65, maximum: isHub ? 100 : 85 },
        heightConstraint: { minimum: isHub ? 80 : 65 },
      })
    }
  })
  visNodeDS.update(nodeUpdates)

  // ── 边批量更新 ──
  const showLabel = tier.key === 'neighborhood' || tier.key === 'street'
  const edgeUpdates = allEdges.value.map(e => ({
    id:     e.id,
    hidden: !tier.showEdges,
    font:   { color: showLabel ? 'rgba(80,80,80,0.85)' : 'rgba(0,0,0,0)', size: 9 },
  }))
  visEdgeDS.update(edgeUpdates)

  visibleCount.value = {
    nodes: nodeUpdates.filter(n => !n.hidden).length,
    edges: tier.showEdges ? allEdges.value.length : 0,
  }
  isUpdatingLOD.value = false
}, 80)

// ─────────────────────────────────────────────────────────────────────────────
// vis-network 初始化 — Neo4j Browser 风格
// 深色背景 · 圆形节点（文字在内） · 边类型标签 · forceAtlas2Based 物理
// ─────────────────────────────────────────────────────────────────────────────
async function initVisNetwork() {
  if (!cyContainer.value || allNodes.value.length === 0) return
  if (visNet) { visNet.destroy(); visNet = null }

  const count = allNodes.value.length

  // 节点标签截断：在圆内显示最多 12 字符（换行最多 2 行）
  const truncLabel = (txt, max = 12) => {
    if (!txt) return ''
    const words = txt.split(/[\s_\-\/]/)
    let line1 = '', line2 = ''
    for (const w of words) {
      if (!line1 && line1.length + w.length <= max) { line1 += (line1 ? ' ' : '') + w; continue }
      if (!line2 && line2.length + w.length <= max) { line2 += (line2 ? ' ' : '') + w; continue }
      break
    }
    // Fallback: hard-cut if no spaces
    if (!line1) { line1 = txt.slice(0, max); line2 = txt.length > max ? txt.slice(max, max * 2) : '' }
    return line2 ? `${line1}\n${line2}` : line1
  }

  // ── 节点 DataSet（Neo4j Browser 视觉） ──
  visNodeDS = new DataSet(allNodes.value.map(nd => {
    const bg = nodeColor(nd)
    // 枢纽节点（Course/Chapter）: 较大；叶节点: 标准
    const isHub = ['Course', 'Chapter'].includes(nd.type) ||
                  (nd.pagerank != null && nd.pagerank > 0.005)
    return {
      id:    nd.id,
      label: truncLabel(nd.text, 13),
      title: nd.text,          // hover tooltip
      shape: 'ellipse',        // 圆形节点，标签在内
      color: {
        background:  bg,
        border:      'rgba(0,0,0,0)',
        highlight:   { background: '#4a90e2', border: '#2e70c4' },
        hover:       { background: bg, border: 'rgba(255,255,255,0.45)' },
      },
      font: {
        color: '#ffffff',       // 彩色节点上白字（与节点背景色对比）
        size:  isHub ? 13 : 11,
        face:  '-apple-system, BlinkMacSystemFont, sans-serif',
        multi: 'html',
      },
      // 固定最小尺寸，枢纽节点更大
      widthConstraint:  { minimum: isHub ? 80 : 65, maximum: isHub ? 100 : 85 },
      heightConstraint: { minimum: isHub ? 80 : 65 },
      borderWidth:          0,
      borderWidthSelected:  3,
      hidden: false,
    }
  }))

  // ── 边 DataSet（显示关系类型标签） ──
  visEdgeDS = new DataSet(allEdges.value.map(e => ({
    id:    e.id,
    from:  e.source,
    to:    e.target,
    label: e.type || '',      // 边标签 = 关系类型（MENTIONS / CONTAINS…）
    font:  {
      size:        9,
      color:       'rgba(80,80,80,0.85)',
      strokeWidth: 0,
      align:       'middle',
      background:  'none',
    },
    color: {
      color:      edgeColor(e.type),
      highlight:  '#007aff',
      hover:      '#555',
      opacity:    0.65,
    },
    arrows: { to: { enabled: true, scaleFactor: 0.45, type: 'arrow' } },
    smooth: { type: 'dynamic', roundness: 0.35 },
    width:  1.2,
    hidden: true,  // 初始隐藏，LOD后控制
  })))

  // ── vis-network 配置 ──
  const options = {
    physics: {
      enabled: true,
      solver:  'forceAtlas2Based',
      forceAtlas2Based: {
        // 强斥力 → 稀疏区空旷；低中心引力 → 枢纽节点自然成为聚类中心
        gravitationalConstant: count > 800 ? -55 : -80,
        centralGravity:        count > 800 ? 0.004 : 0.008,
        springLength:          count > 800 ?  90  : 120,
        springConstant:        0.045,
        damping:               0.42,
        avoidOverlap:          0.8,   // 防止节点重叠
      },
      stabilization: {
        enabled:        true,
        iterations:     count > 1500 ? 180 : count > 500 ? 280 : 500,
        updateInterval: 25,
        fit:            true,
      },
      maxVelocity: 60,
      minVelocity: 0.5,
      timestep:    0.38,
    },
    layout: {
      improvedLayout: count <= 200,
      randomSeed:     42,
    },
    interaction: {
      hover:                true,
      tooltipDelay:         150,
      zoomSpeed:            0.4,
      zoomView:             true,
      dragView:             true,
      dragNodes:            true,
      selectConnectedEdges: true,  // 选中节点时高亮邻边
      navigationButtons:    false,
      keyboard:             false,
      multiselect:          false,
    },
    nodes: { shape: 'ellipse' },
    edges: { width: 1.2, selectionWidth: 3 },
  }

  visNet = new Network(cyContainer.value, { nodes: visNodeDS, edges: visEdgeDS }, options)

  // ── 稳定化进度 ──
  visNet.on('stabilizationProgress', params => {
    loadProgress.value = `布局中 ${Math.round(params.iterations / params.total * 100)}%`
  })
  visNet.on('stabilizationIterationsDone', () => {
    loadProgress.value = ''
    visNet.setOptions({ physics: { enabled: false } })
    const scale = visNet.getScale()
    currentZoom.value = scale
    applyLOD(scale)
  })

  // ── 缩放 → LOD ──
  visNet.on('zoom', params => {
    currentZoom.value = params.scale
    applyLOD(params.scale)
  })

  // ── 点击 ──
  visNet.on('click', params => {
    if (params.nodes.length > 0) {
      selectNodeById(params.nodes[0])
    } else {
      selectedNode.value = null
      visNet.unselectAll()
    }
  })

  // ── 拖拽节点临时开启物理 ──
  visNet.on('dragStart', () => visNet.setOptions({ physics: { enabled: true } }))
  visNet.on('dragEnd',   () => setTimeout(() => visNet?.setOptions({ physics: { enabled: false } }), 1500))

  // ── Hover Tooltip ──
  visNet.on('hoverNode', params => {
    const nd = nodeMap.value[params.node]
    if (!nd) return
    const pos = visNet.canvasToDOM(visNet.getPosition(params.node))
    tooltip.value = { show: true, x: pos.x + 16, y: pos.y - 12,
      text: nd.text, type: nd.type, pagerank: nd.pagerank }
  })
  visNet.on('blurNode', () => { tooltip.value.show = false })

  currentLOD.value = LOD_TIERS[0]
}

const initCytoscape = initVisNetwork

/**
 * 重新布局：临时重新开启物理引擎，让 vis-network 重新稳定
 */
async function onLayout() {
  if (!visNet) return
  visNet.setOptions({ physics: { enabled: true } })
  setTimeout(() => visNet?.setOptions({ physics: { enabled: false } }), 3000)
}

function fitGraph() {
  if (!visNet) return
  visNet.fit({ animation: { duration: 400, easingFunction: 'easeInOutQuad' } })
}

function zoomToSelected() {
  if (!visNet || !selectedNode.value) return
  visNet.focus(selectedNode.value.id, {
    scale: Math.max(visNet.getScale(), 1.2),
    animation: { duration: 400, easingFunction: 'easeInOutQuad' },
  })
}

// ─────────────────────────────────────────────────────────────────────────────
// 数据加载
// ─────────────────────────────────────────────────────────────────────────────
async function loadGraphData() {
  isLoading.value = true
  errorMsg.value  = ''
  loadProgress.value = ''
  pathResults.value  = []
  selectedNode.value = null
  allNodes.value = []
  allEdges.value = []
  nodeMap.value  = {}
  statusText.value = '正在加载数据…'

  if (visNet) { visNet.destroy(); visNet = null; visNodeDS = null; visEdgeDS = null }

  try {
    loadProgress.value = '请求图谱数据 (Graphiti)…'

    // ── Java 图谱：优先 Graphiti，若 Neo4j 为空则 fallback 到 k2graph JSON
    if (graphType.value === 'java') {
      const [graphRes, statsRes] = await Promise.all([
        graphitiApi.fullGraph({ limit: 504 }),
        graphitiApi.status(),
      ])

      const gData = graphRes?.data || {}
      const graphitiNodes = gData.nodes || []

      if (graphitiNodes.length > 0) {
        // Graphiti 有数据：格式转换
        allNodes.value = graphitiNodes.map(n => ({
          id:         n.id,
          text:       n.label || n.id,
          type:       n.group || 'KnowledgePoint',
          definition: n.title || '',
          pagerank:   null,
          domain:     n.group || 'KnowledgePoint',
        }))
        allEdges.value = (gData.edges || []).map((e, i) => ({
          id:     e.id || `e_${i}`,
          source: e.from,
          target: e.to,
          type:   e.type || e.label || 'CONTAINS',
        }))
        const neo4jStats = statsRes?.data?.neo4j || {}
        graphStats.value = {
          total_nodes: neo4jStats.total_nodes || allNodes.value.length,
          total_edges: neo4jStats.total_edges || allEdges.value.length,
          node_types:  neo4jStats.node_types  || {},
          graphiti_ready: statsRes?.data?.graphiti?.ready ?? false,
        }
      } else {
        // Graphiti/Neo4j 无数据，fallback 到 k2graph JSON 文件
        const [k2Res, k2Stats] = await Promise.all([
          k2graphApi.graph({ graph_type: 'java', limit: 504 }),
          k2graphApi.stats('java'),
        ])
        const k2Data = k2Res?.data || {}
        allNodes.value = k2Data.nodes || []
        allEdges.value = k2Data.edges || []
        graphStats.value = k2Stats?.data || {}
      }
    } else {
      // 其他图谱类型走原有 k2graph API
      const limitMap = { merged: 1200, transfer: 1000, cs: 600 }
      const limit = limitMap[graphType.value] || 800
      const [graphRes, statsRes] = await Promise.all([
        k2graphApi.graph({ graph_type: graphType.value, limit }),
        k2graphApi.stats(graphType.value),
      ])
      const gData = graphRes?.data || {}
      allNodes.value = gData.nodes || []
      allEdges.value = gData.edges || []
      graphStats.value = statsRes?.data || {}
    }

    // 建立 id → node 快速查找表
    const map = {}
    allNodes.value.forEach(n => { map[n.id] = n })
    nodeMap.value = map

    const engineTag = graphType.value === 'java' ? ' · Graphiti Engine' : ''
    statusText.value = `共 ${allNodes.value.length} 节点 · ${allEdges.value.length} 边${engineTag}`
    loadProgress.value = '初始化图谱渲染…'
  } catch (err) {
    console.warn('[graphitiApi/k2graphApi] 主接口失败，回退到 knowledgeApi:', err)
    await loadFallbackData()
  }

  isLoading.value = false

  if (allNodes.value.length > 0 && activeView.value === 'graph') {
    await nextTick()
    await initCytoscape()
  }
}

async function loadFallbackData() {
  try {
    const pointsRes = await knowledgeApi.points.list({ page: 1, page_size: 200 })
    const items = pointsRes?.data?.items || []
    if (items.length > 0) {
      allNodes.value = items.map((p, i) => ({
        id: p.point_id || p.id || `kp_${i}`,
        text: p.name,
        definition: p.description || '',
        type: 'KnowledgePoint',
        domain: p.course_id || '知识库',
        difficulty: p.level,
        pagerank: null,
      }))
      allEdges.value = items.filter(p => p.parent_id).map((p, i) => ({
        id: `edge_${i}`, source: p.parent_id,
        target: p.point_id || p.id, type: 'CONTAINS',
      }))
      const map = {}
      allNodes.value.forEach(n => { map[n.id] = n })
      nodeMap.value = map
      statusText.value = `[回退] ${allNodes.value.length} 节点`
      errorMsg.value = ''
    } else {
      errorMsg.value = '知识图谱数据为空，请先运行 K2-18 pipeline 生成图谱文件。'
    }
  } catch (err2) {
    errorMsg.value = `加载失败: ${err2?.message || err2}`
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// 节点选择 & 搜索
// ─────────────────────────────────────────────────────────────────────────────
function selectNodeById(id) {
  const nd = nodeMap.value[id]
  if (!nd) return
  selectedNode.value = nd

  if (visNet) {
    // 确保节点可见（取消隐藏）
    visNodeDS?.update([{ id, hidden: false }])
    visNet.selectNodes([id])
    visNet.focus(id, {
      scale: Math.max(visNet.getScale(), 0.8),
      animation: { duration: 350, easingFunction: 'easeInOutQuad' },
    })
  }
}

function nodeById(id) {
  return nodeMap.value[id] || null
}

function onSearchInput() {
  const q = searchQuery.value.trim().toLowerCase()
  if (!q) { clearSearch(); return }

  // 本地节点过滤（即时响应）
  searchResults.value = allNodes.value.filter(n =>
    (n.label || n.text || '').toLowerCase().includes(q) ||
    (n.title || n.definition || '').toLowerCase().includes(q) ||
    (n.id || '').toLowerCase().includes(q)
  ).slice(0, 50)
  searchResultIdx.value = 0

  // 搜索命中节点：取消隐藏 + 高亮色
  if (visNodeDS) {
    const hitIds = new Set(searchResults.value.map(n => n.id))
    const updates = allNodes.value.map(n => ({
      id: n.id,
      hidden: false,
      color: hitIds.has(n.id)
        ? { background: '#ff9500', border: '#e68a00', highlight: { background: '#ff9500' } }
        : { background: nodeColor(n), border: nodeColor(n) },
    }))
    visNodeDS.update(updates)
  }

  if (searchResults.value.length > 0) {
    selectNodeById(searchResults.value[0].id)
  }

  // Graphiti 混合搜索增强（异步，不阻塞本地结果）
  if (graphType.value === 'java' && q.length >= 2) {
    graphitiApi.search(q, null, 10).then(res => {
      const remoteHits = (res?.data?.results || []).filter(r => r.source === 'graphiti')
      if (remoteHits.length > 0) {
        // 可在此将远程结果追加到 searchResults（语义episode命中）
      }
    }).catch(() => {})
  }
}

function cycleSearchResult() {
  if (searchResults.value.length === 0) return
  searchResultIdx.value = (searchResultIdx.value + 1) % searchResults.value.length
  selectNodeById(searchResults.value[searchResultIdx.value].id)
}

function clearSearch() {
  searchQuery.value = ''
  searchResults.value = []
  // 恢复原色
  if (visNodeDS) {
    const updates = allNodes.value.map(n => ({
      id: n.id,
      color: { background: nodeColor(n), border: nodeColor(n) },
    }))
    visNodeDS.update(updates)
  }
}

// ─────────────────────────────────────────────────────────────────────────────
// 工具操作
// ─────────────────────────────────────────────────────────────────────────────
function setDomain(val) {
  selectedDomain.value = val
  if (visNet) applyLOD(visNet.getScale())
}

async function switchView(v) {
  activeView.value = v
  listPage.value = 1
  if (v === 'graph') {
    await nextTick()
    if (!visNet && allNodes.value.length > 0) {
      await initVisNetwork()
    }
  }
  if (v === 'path' && selectedNode.value) loadPathForNode()
}

async function loadPathForNode() {
  if (!selectedNode.value) return
  const outEdge = allEdges.value.find(e => e.source === selectedNode.value.id)
  const targetId = outEdge?.target
  if (!targetId) { pathResults.value = []; return }
  try {
    const res = await k2graphApi.path(selectedNode.value.id, targetId, 6, graphType.value)
    pathResults.value = res?.data?.paths || []
  } catch {
    pathResults.value = []
  }
}

function onSync() { loadGraphData() }

function onExport() {
  exportJsonReport('k2graph-export.json', {
    nodes: allNodes.value,
    edges: allEdges.value,
    meta: graphStats.value,
  })
  ElMessage.success('图谱已导出为 JSON')
}

function onFindPath() {
  if (!selectedNode.value) { ElMessage.warning('请先选择起始节点'); return }
  activeView.value = 'path'
  loadPathForNode()
}

// ─────────────────────────────────────────────────────────────────────────────
// Watchers & Lifecycle
// ─────────────────────────────────────────────────────────────────────────────
watch(selectedNode, (nd) => {
  if (activeView.value === 'path' && nd) loadPathForNode()
})

onMounted(async () => { await loadGraphData() })

onUnmounted(() => {
  if (visNet) { visNet.destroy(); visNet = null; visNodeDS = null; visEdgeDS = null }
})
</script>

<style scoped>
/* ─────────────────────────────────────────────
   Layout
───────────────────────────────────────────── */
.kg-page { display: flex; flex-direction: column; flex: 1; height: 100%; min-height: 0; overflow: hidden; }

.mac-window {
  --bg-w: #ececec; --bg-c: #f5f5f7; --bg-p: #fff;
  --bg-sb: rgba(246,246,246,0.9);
  --border: rgba(0,0,0,0.08); --border-s: rgba(0,0,0,0.13);
  --text: #1d1d1f; --text-2: rgba(60,60,67,0.72); --text-3: rgba(60,60,67,0.45);
  --accent: #007aff; --accent-s: rgba(0,122,255,0.12);
  flex: 1; display: flex; flex-direction: column; min-height: 0;
  background: var(--bg-w); overflow: hidden;
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif;
  font-size: 13px; color: var(--text);
  box-shadow: 0 4px 24px rgba(0,0,0,0.08);
}

/* ─────────────────────────────────────────────
   Title Bar
───────────────────────────────────────────── */
.titlebar {
  height: 36px; flex-shrink: 0; display: flex; align-items: center;
  padding: 0 14px; background: linear-gradient(180deg,#fbfbfb,#ececec);
  border-bottom: 1px solid var(--border);
}
.titlebar-title { flex: 1; text-align: center; font-size: 12px; font-weight: 600; color: var(--text-2); }
.titlebar-hint  { font-size: 11px; color: var(--text-3); }

/* ─────────────────────────────────────────────
   Toolbar
───────────────────────────────────────────── */
.toolbar {
  height: 44px; flex-shrink: 0; display: flex; align-items: center; gap: 7px;
  padding: 0 10px; background: linear-gradient(180deg,#ebebed,#e4e4e7);
  border-bottom: 1px solid var(--border);
}
.segmented {
  display: inline-flex; background: rgba(0,0,0,0.06);
  border-radius: 6px; padding: 2px;
}
.segmented button {
  border: none; background: transparent; font-family: inherit;
  font-size: 11px; font-weight: 500; color: var(--text-2);
  padding: 3px 10px; border-radius: 5px; cursor: pointer;
  transition: background .12s, color .12s;
}
.segmented button[aria-pressed="true"] {
  background: var(--bg-p); color: var(--text);
  box-shadow: 0 1px 2px rgba(0,0,0,0.08);
}
.graph-select {
  font-family: inherit; font-size: 11px; padding: 4px 8px;
  border: 1px solid var(--border-s); border-radius: 6px;
  background: rgba(255,255,255,0.8); color: var(--text); outline: none; cursor: pointer;
}

/* LOD indicator badge */
.lod-badge {
  display: flex; align-items: center; gap: 4px;
  font-size: 10px; font-weight: 700; padding: 3px 8px;
  border-radius: 980px; border: 1px solid currentColor; opacity: 0.9;
  white-space: nowrap;
}
.lod-badge svg { width: 12px; height: 12px; }
.lod-badge.overview     { color: #ff3b30; border-color: #ff3b3066; background: #ff3b3011; }
.lod-badge.district     { color: #ff9500; border-color: #ff950066; background: #ff950011; }
.lod-badge.neighborhood { color: #007aff; border-color: #007aff66; background: #007aff11; }
.lod-badge.street       { color: #34c759; border-color: #34c75966; background: #34c75911; }

.toolbar-spacer { flex: 1; }

.tb-btn {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 4px 9px; font-size: 11px; font-weight: 500; color: var(--text-2);
  background: rgba(255,255,255,0.55); border: 1px solid var(--border);
  border-radius: 6px; cursor: pointer; font-family: inherit; white-space: nowrap;
  transition: background .12s;
}
.tb-btn:hover { background: #fff; }
.tb-btn.loading { opacity: .65; cursor: wait; }
.tb-btn svg { width: 13px; height: 13px; }

.search-field {
  display: flex; align-items: center; gap: 5px; min-width: 160px; max-width: 220px;
  padding: 4px 9px; background: rgba(255,255,255,0.85);
  border: 1px solid var(--border-s); border-radius: 6px;
  transition: border-color .15s;
}
.search-field:focus-within, .search-field.active { border-color: var(--accent); }
.search-field input {
  flex: 1; border: none; outline: none; background: transparent;
  font-family: inherit; font-size: 11px; color: var(--text); min-width: 0;
}
.search-field svg { width: 13px; height: 13px; color: var(--text-3); flex-shrink: 0; }
.search-count { font-size: 10px; color: var(--text-3); white-space: nowrap; }
.search-nav {
  border: none; background: none; cursor: pointer; font-size: 12px;
  color: var(--accent); padding: 0 2px;
}

/* ─────────────────────────────────────────────
   Split root
───────────────────────────────────────────── */
.split-root { flex: 1; display: flex; min-height: 0; background: var(--bg-c); }

/* ─────────────────────────────────────────────
   Sidebar
───────────────────────────────────────────── */
.sidebar {
  width: 200px; flex-shrink: 0; display: flex; flex-direction: column;
  background: var(--bg-sb); border-right: 1px solid var(--border);
  backdrop-filter: blur(12px); overflow-y: auto;
}
.sidebar-header {
  padding: 10px 12px 4px; font-size: 10px; font-weight: 700;
  letter-spacing: .06em; color: var(--text-3); text-transform: uppercase;
}
.filter-list { padding: 0 6px 6px; display: flex; flex-direction: column; gap: 1px; }
.filter-chip {
  display: flex; align-items: center; padding: 5px 8px; border-radius: 6px;
  font-size: 11px; color: var(--text-2); cursor: pointer; border: 1px solid transparent;
  background: transparent; font-family: inherit; text-align: left; transition: background .1s;
}
.filter-chip:hover { background: rgba(0,0,0,0.04); }
.filter-chip.active { background: var(--accent-s); color: var(--accent); font-weight: 600; }
.chip-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; margin-right: 6px; }
.filter-chip .count { margin-left: auto; font-size: 10px; color: var(--text-3); }
.filter-chip.active .count { color: var(--accent); opacity: .8; }

/* Zoom guide */
.zoom-guide { padding: 0 8px 8px; }
.zoom-tier {
  display: flex; align-items: center; gap: 8px; padding: 6px 6px;
  border-radius: 6px; margin-bottom: 2px; transition: background .12s;
}
.zoom-tier.active { background: var(--accent-s); }
.zoom-icon { font-size: 16px; flex-shrink: 0; }
.zoom-name { font-size: 11px; font-weight: 600; color: var(--text); }
.zoom-desc { font-size: 10px; color: var(--text-3); }

.sidebar-footer {
  margin-top: auto; padding: 8px 12px;
  border-top: 1px solid var(--border); font-size: 11px; color: var(--text-3);
}
.stat-row { display: flex; justify-content: space-between; padding: 3px 0; }
.stat-row strong { font-size: 12px; font-weight: 600; color: var(--text); }

/* ─────────────────────────────────────────────
   Canvas
───────────────────────────────────────────── */
.canvas-pane {
  flex: 1; display: flex; flex-direction: column; min-width: 0; position: relative;
}
.cy-container {
  flex: 1; min-height: 0; width: 100%;
  background: radial-gradient(circle at 1px 1px, rgba(0,0,0,0.04) 1px, transparent 0) 0 0 / 18px 18px #fafafa;
  transition: opacity .2s;
}
.cy-container.dim { opacity: .15; pointer-events: none; }

/* Overlays */
.canvas-overlay {
  position: absolute; inset: 0; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 12px; z-index: 10; background: #fafafa;
}
.error-state { color: #ff3b30; }
.error-state svg { width: 40px; height: 40px; opacity: .7; }
.error-state h3 { font-size: 14px; font-weight: 600; }
.error-state p { font-size: 12px; max-width: 360px; text-align: center; line-height: 1.5; }
.loading-state { color: var(--text-3); }
.loading-state p { font-size: 12px; }
.spinner {
  width: 32px; height: 32px; border: 3px solid rgba(0,122,255,.2);
  border-top-color: #007aff; border-radius: 50%;
  animation: spin .8s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

/* List view */
.list-view {
  position: absolute; inset: 0; background: var(--bg-c);
  overflow-y: auto; padding: 8px; z-index: 5;
}
.list-item {
  display: flex; align-items: center; gap: 10px; padding: 7px 9px;
  border-radius: 7px; cursor: pointer; transition: background .1s; margin-bottom: 1px;
}
.list-item:hover { background: rgba(0,0,0,0.04); }
.list-item.active { background: var(--accent-s); }
.list-dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
.list-info { flex: 1; min-width: 0; }
.list-title { display: block; font-size: 12px; font-weight: 500; color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.list-meta  { display: block; font-size: 10px; color: var(--text-3); margin-top: 1px; }
.list-badge { font-size: 10px; color: var(--accent); background: var(--accent-s); padding: 2px 6px; border-radius: 980px; white-space: nowrap; }
.list-more  { text-align: center; padding: 10px; font-size: 12px; color: var(--accent); cursor: pointer; }
.list-more:hover { text-decoration: underline; }

/* Tooltip */
.node-tooltip {
  position: absolute; z-index: 20; pointer-events: none;
  background: rgba(30,30,30,0.88); color: #fff; border-radius: 8px;
  padding: 7px 11px; backdrop-filter: blur(8px);
  box-shadow: 0 4px 16px rgba(0,0,0,0.25); max-width: 240px;
}
.tooltip-title { font-size: 12px; font-weight: 600; line-height: 1.4; }
.tooltip-meta  { font-size: 10px; color: rgba(255,255,255,0.65); margin-top: 2px; }

/* ─────────────────────────────────────────────
   Inspector
───────────────────────────────────────────── */
.inspector {
  width: 288px; flex-shrink: 0; display: flex; flex-direction: column;
  background: rgba(252,252,252,0.92); border-left: 1px solid var(--border);
  backdrop-filter: blur(12px);
}
.inspector-header {
  padding: 10px 13px 6px; font-size: 10px; font-weight: 700;
  letter-spacing: .06em; color: var(--text-3); text-transform: uppercase; flex-shrink: 0;
}
.inspector-body { flex: 1; overflow-y: auto; padding: 0 10px 10px; }
.inspector-empty {
  height: 100%; min-height: 200px; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 10px;
  text-align: center; color: var(--text-3); padding: 20px;
}
.inspector-empty svg { width: 36px; height: 36px; opacity: .35; }
.inspector-empty h4 { font-size: 13px; font-weight: 600; color: var(--text-2); }
.inspector-empty p  { font-size: 12px; line-height: 1.45; }

.group-box {
  background: var(--bg-p); border: 1px solid var(--border); border-radius: 8px;
  padding: 9px 11px; margin-bottom: 8px;
}
.group-box h5 {
  font-size: 10px; font-weight: 700; color: var(--text-3);
  margin-bottom: 7px; text-transform: uppercase; letter-spacing: .04em;
}
.group-box .row {
  display: flex; justify-content: space-between; align-items: flex-start;
  font-size: 11px; padding: 2px 0; color: var(--text-2); gap: 8px;
}
.group-box .val { color: var(--text); font-weight: 500; text-align: right; word-break: break-word; }
.badge { font-size: 10px; padding: 2px 7px; border-radius: 980px; font-weight: 600; }
.def-text { font-size: 11px; color: var(--text-2); line-height: 1.5; margin: 0; }
.stars { color: #ff9500; letter-spacing: 2px; }

/* Metrics grid */
.metrics-grid { }
.metrics-grid .group-box { padding: 8px 10px; }
.metric-item {
  display: inline-block; width: 30%; margin: 4px 1.5%;
  text-align: center; background: rgba(0,0,0,0.025);
  border-radius: 6px; padding: 6px 4px;
}
.metric-val { font-size: 13px; font-weight: 700; color: var(--text); }
.metric-lbl { font-size: 9px; color: var(--text-3); margin-top: 2px; }

/* Edges */
.edge-row { display: flex; align-items: center; gap: 6px; padding: 3px 0; }
.edge-tag {
  font-size: 9px; font-weight: 700; padding: 2px 5px; border-radius: 4px;
  white-space: nowrap; flex-shrink: 0;
}
.edge-tag.prerequisite { background: #ff950022; color: #ff9500; }
.edge-tag.mentions     { background: #34c75922; color: #34c759; }
.edge-tag.parallel     { background: #5856d622; color: #5856d6; }
.edge-tag.contains     { background: #8e8e9322; color: #8e8e93; }
.edge-tag.elaborates   { background: #007aff22; color: #007aff; }
.edge-tag.tests        { background: #ff3b3022; color: #ff3b30; }
.edge-target { font-size: 10px; color: var(--text-2); word-break: break-all; }

/* Path */
.path-card {
  background: rgba(0,122,255,0.04); border: 1px solid var(--accent-s);
  border-radius: 6px; padding: 7px 9px; margin-bottom: 6px;
}
.path-chain { display: flex; flex-wrap: wrap; align-items: center; gap: 2px; }
.path-node-chip { font-size: 10px; color: var(--text); font-weight: 500; }
.pa { color: var(--text-3); margin: 0 3px; }
.path-len { font-size: 10px; color: var(--text-3); margin-top: 4px; }

.inspector-actions {
  padding: 8px 10px; border-top: 1px solid var(--border);
  display: flex; gap: 6px; flex-shrink: 0; flex-wrap: wrap;
}
.btn {
  flex: 1; font-family: inherit; font-size: 12px; font-weight: 500;
  padding: 6px 8px; border-radius: 6px; border: 1px solid var(--border-s);
  background: linear-gradient(180deg,#fff,#f2f2f3); color: var(--text);
  cursor: pointer; transition: filter .12s;
}
.btn:hover { filter: brightness(1.02); }
.btn:disabled { opacity: .4; cursor: not-allowed; }
.btn-primary {
  border-color: rgba(0,122,255,.4);
  background: linear-gradient(180deg,#4da2ff,#007aff); color: #fff;
}

/* ─────────────────────────────────────────────
   Status Bar
───────────────────────────────────────────── */
.statusline {
  height: 24px; flex-shrink: 0; display: flex; align-items: center;
  padding: 0 12px; font-size: 11px; color: var(--text-3);
  background: linear-gradient(180deg,#e9e9eb,#e2e2e5);
  border-top: 1px solid var(--border); gap: 6px;
}
.sep { opacity: .4; }
.lod-dot {
  width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0;
}
.lod-dot.overview     { background: #ff3b30; }
.lod-dot.district     { background: #ff9500; }
.lod-dot.neighborhood { background: #007aff; }
.lod-dot.street       { background: #34c759; }
.updating { color: var(--accent); animation: pulse 1s infinite; }
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.4} }

/* ─────────────────────────────────────────────
   Edge legend in sidebar
───────────────────────────────────────────── */
.edge-legend-row {
  display: flex; align-items: center; gap: 8px;
  padding: 3px 8px; font-size: 10px; color: var(--text-2);
}
.edge-legend-line {
  width: 18px; height: 2px; border-radius: 1px; flex-shrink: 0;
}
.edge-legend-lbl { font-size: 10px; color: var(--text-2); }

/* Inspector empty-state graph summary */
.graph-summary {
  display: flex; gap: 16px; margin-top: 12px;
}
.summary-item { text-align: center; }
.summary-val { display: block; font-size: 18px; font-weight: 700; color: var(--text); }
.summary-lbl { display: block; font-size: 10px; color: var(--text-3); margin-top: 1px; }
.type-legend {
  margin-top: 10px; text-align: left; width: 100%; max-width: 160px;
}
.legend-row {
  display: flex; align-items: center; gap: 6px; padding: 2px 0; font-size: 11px; color: var(--text-2);
}
.legend-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.warn-text { color: #ff9500; font-size: 11px; font-weight: 600; margin-top: 8px; }
.path-hint { opacity: .8; }

/* ─────────────────────────────────────────────
   个性化图谱样式
───────────────────────────────────────────── */
/* 工具栏按钮激活态 */
.tb-btn-active {
  background: rgba(0,122,255,0.12) !important;
  color: var(--accent) !important;
  border-color: rgba(0,122,255,0.3) !important;
}

/* 掌握度进度条 */
.mastery-bar-wrap {
  position: relative; background: rgba(0,0,0,0.06);
  border-radius: 4px; height: 8px; margin: 6px 8px 4px;
}
.mastery-bar {
  height: 100%; border-radius: 4px;
  background: linear-gradient(90deg, #ff3b30, #ff9500, #34c759);
  transition: width .4s;
}
.mastery-pct { position: absolute; right: 0; top: -16px; font-size: 10px; color: var(--text-3); }

.mastery-stats { display: flex; gap: 10px; padding: 0 8px 6px; }
.ms-item { font-size: 10px; font-weight: 700; padding: 2px 6px; border-radius: 4px; }
.ms-item.strong   { background: #34c75922; color: #34c759; }
.ms-item.learning { background: #ff950022; color: #ff9500; }
.ms-item.weak     { background: #ff3b3022; color: #ff3b30; }

/* 掌握度卡片（Inspector） */
.mastery-card { }
.mastery-gauge { display: flex; align-items: flex-start; gap: 10px; margin-bottom: 8px; }
.mastery-ring {
  width: 52px; height: 52px; border-radius: 50%; flex-shrink: 0;
  background: conic-gradient(var(--color, #34c759) calc(var(--pct, 0) * 360deg), rgba(0,0,0,0.08) 0);
  display: flex; align-items: center; justify-content: center;
}
.mastery-ring span { font-size: 11px; font-weight: 700; color: var(--text); background: var(--bg-p); border-radius: 50%; padding: 6px 2px; }
.mastery-info { flex: 1; min-width: 0; }
.mastery-badge { font-size: 10px; font-weight: 700; padding: 2px 8px; border-radius: 980px; display: inline-block; margin-bottom: 4px; }
.mastery-irt-hint { font-size: 9px; color: var(--text-3); margin: 4px 0 0; line-height: 1.4; }

/* 快速答题按钮 */
.quick-quiz { margin-top: 8px; padding-top: 8px; border-top: 1px solid var(--border); }
.qbtn { flex: 1; padding: 5px 10px; border-radius: 6px; font-size: 11px; font-weight: 600; border: none; cursor: pointer; font-family: inherit; }
.qbtn-ok  { background: #34c75922; color: #34c759; }
.qbtn-err { background: #ff3b3022; color: #ff3b30; }
.qbtn-learn { background: #007aff22; color: #007aff; }
.qbtn:hover { filter: brightness(0.92); }

/* ─────────────────────────────────────────────
   导入面板（模态框）
───────────────────────────────────────────── */
.import-backdrop {
  position: fixed; inset: 0; background: rgba(0,0,0,0.35);
  display: flex; align-items: center; justify-content: center;
  z-index: 9999;
}
.import-modal {
  /* 强制亮色，不受全局暗色主题影响 */
  --bg-p: #ffffff;
  --bg-2: #f5f5f7;
  --border: rgba(0,0,0,0.10);
  --border-s: rgba(0,0,0,0.15);
  --text: #1d1d1f;
  --text-2: rgba(60,60,67,0.72);
  --text-3: rgba(60,60,67,0.45);
  --accent: #007aff;
  color-scheme: light;
  background: #ffffff; border-radius: 14px; width: 420px; max-width: 95vw;
  box-shadow: 0 20px 60px rgba(0,0,0,0.25); overflow: hidden;
  display: flex; flex-direction: column; max-height: 85vh;
  color: #1d1d1f;
}
.import-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 14px 16px 10px; border-bottom: 1px solid var(--border);
  font-weight: 600; font-size: 13px; color: var(--text);
}
.import-close {
  border: none; background: rgba(0,0,0,0.06); border-radius: 50%;
  width: 24px; height: 24px; cursor: pointer; font-size: 11px;
  display: flex; align-items: center; justify-content: center; color: var(--text-2);
}
.import-tabs {
  display: flex; border-bottom: 1px solid var(--border); padding: 0 8px; gap: 2px;
}
.import-tabs button {
  flex: 1; padding: 8px 4px; border: none; background: transparent;
  font-size: 11px; font-weight: 500; color: var(--text-2); cursor: pointer;
  border-bottom: 2px solid transparent; transition: color .12s, border-color .12s;
  font-family: inherit;
}
.import-tabs button.active { color: var(--accent); border-bottom-color: var(--accent); }

.import-body { padding: 14px 16px; overflow-y: auto; flex: 1; }

.form-row {
  display: flex; align-items: center; gap: 10px; margin-bottom: 10px;
}
.form-row label { font-size: 11px; color: var(--text-2); width: 70px; flex-shrink: 0; }
.form-row input, .form-row select {
  flex: 1; font-family: inherit; font-size: 11px; padding: 5px 8px;
  border: 1px solid var(--border-s); border-radius: 6px; outline: none;
  background: rgba(255,255,255,0.8); color: var(--text);
}
.form-row input:focus, .form-row select:focus { border-color: var(--accent); }

.import-submit { width: 100%; margin-top: 4px; padding: 8px; font-size: 12px; }

/* 书籍进度条 */
.book-progress-wrap {
  height: 4px; background: rgba(0,0,0,0.06); border-radius: 2px; margin-top: 8px; overflow: hidden;
}
.book-progress-bar {
  height: 100%; border-radius: 2px; transition: width .3s;
  background: var(--accent);
}
.book-progress-bar.done { background: #34c759; }
.book-progress-bar.failed { background: #ff3b30; }

.book-item {
  padding: 6px 8px; border-radius: 6px; background: rgba(0,0,0,0.03);
  margin-bottom: 4px;
}
.book-title { font-size: 12px; font-weight: 500; color: var(--text); }
.book-meta { font-size: 10px; color: var(--text-3); margin-top: 2px; }

/* 时间线 */
.timeline-item {
  display: flex; align-items: center; gap: 7px; padding: 4px 0;
  font-size: 11px; color: var(--text-2); border-bottom: 1px solid var(--border);
}
.tl-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.tl-name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tl-pct { font-weight: 600; color: var(--text); width: 32px; text-align: right; }
.tl-date { font-size: 10px; color: var(--text-3); width: 60px; text-align: right; }

/* ─────────────────────────────────────────────
   Responsive
───────────────────────────────────────────── */
@media (max-width: 900px) {
  .inspector { width: 250px; }
  .sidebar   { width: 170px; }
}
@media (max-width: 720px) {
  .split-root { flex-direction: column; }
  .sidebar, .inspector { width: 100%; border-right: none; border-left: none; border-bottom: 1px solid var(--border); }
  .canvas-pane { min-height: 300px; }
}

/* ─────────────────────────────────────────────
   Inspector Action Buttons (extended)
───────────────────────────────────────────── */
.btn-accent {
  background: #34c759; color: #fff; border-color: transparent;
}
.btn-accent:hover:not(:disabled) { background: #28a745; }
.btn-accent:disabled { opacity: 0.45; cursor: not-allowed; }
.btn-ghost {
  background: transparent; color: var(--text-2); border-color: var(--border);
}
.btn-ghost:hover:not(:disabled) { background: var(--bg-s); }
.btn-ghost:disabled { opacity: 0.4; cursor: not-allowed; }
.btn.loading { opacity: 0.7; cursor: wait; }

/* ─────────────────────────────────────────────
   RAG 解释文本
───────────────────────────────────────────── */
.rag-explain-text {
  font-size: 12px; line-height: 1.65; color: var(--text-2);
  margin: 0; white-space: pre-wrap; word-break: break-all;
}

/* ─────────────────────────────────────────────
   练习题面板
───────────────────────────────────────────── */
.exercise-panel { padding-bottom: 6px; }
.ex-header {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 8px; flex-wrap: wrap; gap: 4px;
}
.ex-controls {
  display: flex; gap: 4px; align-items: center; flex-wrap: wrap;
}
.ex-select {
  font-size: 11px; padding: 2px 5px; border-radius: 5px;
  border: 1px solid var(--border); background: var(--bg-s);
  color: var(--text); cursor: pointer;
}
.ex-regen-btn {
  font-size: 11px; padding: 2px 8px; border-radius: 5px;
  border: 1px solid var(--border); background: var(--bg-p);
  color: var(--text-2); cursor: pointer; white-space: nowrap;
}
.ex-regen-btn:hover:not(:disabled) { background: var(--bg-s); }
.ex-regen-btn:disabled { opacity: 0.45; cursor: wait; }

.ex-loading {
  display: flex; align-items: center; gap: 8px;
  font-size: 12px; color: var(--text-3); padding: 10px 0;
}
.ex-spinner {
  width: 14px; height: 14px; border-radius: 50%;
  border: 2px solid var(--border);
  border-top-color: #007aff;
  animation: spin 0.7s linear infinite;
  flex-shrink: 0;
}
@keyframes spin { to { transform: rotate(360deg); } }

.ex-empty {
  font-size: 12px; color: var(--text-3); text-align: center;
  padding: 14px 0;
}
.ex-list { display: flex; flex-direction: column; gap: 10px; }

.ex-item {
  border: 1px solid var(--border); border-radius: 8px;
  padding: 9px 10px; background: var(--bg-s);
  transition: border-color 0.15s;
}
.ex-item.submitted { border-color: rgba(0,0,0,0.06); }

.ex-q {
  font-size: 12px; line-height: 1.55; color: var(--text);
  margin-bottom: 7px; display: flex; gap: 6px;
}
.ex-num {
  flex-shrink: 0; width: 18px; height: 18px; border-radius: 50%;
  background: #007aff; color: #fff; font-size: 10px; font-weight: 700;
  display: flex; align-items: center; justify-content: center;
  margin-top: 1px;
}

.ex-options {
  display: flex; flex-direction: column; gap: 4px;
}
.ex-opt-btn {
  display: flex; align-items: flex-start; gap: 6px;
  padding: 5px 8px; border-radius: 6px;
  border: 1px solid var(--border); background: var(--bg-p);
  color: var(--text); font-size: 11px; text-align: left; cursor: pointer;
  transition: all 0.12s;
}
.ex-opt-btn:hover:not(:disabled) { border-color: #007aff; background: rgba(0,122,255,0.06); }
.ex-opt-btn.selected { border-color: #007aff; background: rgba(0,122,255,0.1); }
.ex-opt-btn.correct { border-color: #34c759; background: rgba(52,199,89,0.12); color: #28a745; }
.ex-opt-btn.wrong { border-color: #ff3b30; background: rgba(255,59,48,0.1); color: #ff3b30; }
.ex-opt-btn:disabled { cursor: default; }
.opt-key {
  flex-shrink: 0; font-weight: 700; width: 14px; color: var(--text-3);
}
.ex-opt-btn.correct .opt-key { color: #28a745; }
.ex-opt-btn.wrong .opt-key { color: #ff3b30; }

.ex-tf-row { display: flex; gap: 6px; }
.ex-tf-btn {
  flex: 1; padding: 5px 0; border-radius: 6px; font-size: 12px;
  border: 1px solid var(--border); cursor: pointer; font-weight: 500;
}
.correct-btn { background: rgba(52,199,89,0.1); color: #28a745; border-color: #34c759; }
.correct-btn:hover { background: rgba(52,199,89,0.2); }
.wrong-btn { background: rgba(255,59,48,0.1); color: #ff3b30; border-color: #ff3b30; }
.wrong-btn:hover { background: rgba(255,59,48,0.18); }

.ex-analysis { margin-top: 7px; padding-top: 7px; border-top: 1px dashed var(--border); }
.ex-result {
  display: inline-block; font-size: 11px; font-weight: 600;
  padding: 2px 8px; border-radius: 4px;
}
.ex-result.right { background: rgba(52,199,89,0.15); color: #28a745; }
.ex-result.wrong-r { background: rgba(255,59,48,0.12); color: #ff3b30; }
.ex-explanation {
  font-size: 11px; color: var(--text-2); margin: 5px 0 0;
  line-height: 1.6; white-space: pre-wrap;
}

</style>
