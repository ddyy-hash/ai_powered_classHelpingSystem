<!-- ═══════════════════════════════════════════════════════════
     EduNavigator · Spring Narrative Homepage  v2
     Phase 0  — Spring Opening  (full-screen cinematic splash)
     Phase 1  — Scroll Narrative (3D fixed bg + chapter HUD)
     Phase 2  — Meteor Orbit    (feature cards fly past model)
     Phase 3  — Finale          (invitation + feature grid)
     ═══════════════════════════════════════════════════════════ -->
<template>
  <div ref="stageEl" class="stage" :class="{ 'stage--locked': phase === 0 }" tabindex="-1">

    <!-- ╔══════════════════════════════════════════════╗
         ║  PHASE 0 · SPRING OPENING                   ║
         ╚══════════════════════════════════════════════╝ -->
    <section
      class="opening"
      :class="{
        'opening--ready':   openingReady,
        'opening--exiting': openingExiting,
        'opening--gone':    phase > 0 && !openingExiting,
      }"
      aria-label="欢迎页"
    >
      <!-- Ambient spring particle canvas -->
      <canvas ref="openingCanvas" class="opening__canvas" aria-hidden="true"></canvas>

      <!-- Layered background glows -->
      <div class="opening__glow opening__glow--a" aria-hidden="true"></div>
      <div class="opening__glow opening__glow--b" aria-hidden="true"></div>
      <div class="opening__glow opening__glow--c" aria-hidden="true"></div>

      <!-- Spring blossom branch — left -->
      <svg class="opening__branch opening__branch--l" viewBox="0 0 200 440" fill="none" aria-hidden="true">
        <path d="M185 440 C165 380 125 310 100 225 C78 148 88 74 55 18"
              stroke="rgba(175,210,155,.20)" stroke-width="1.6" fill="none"/>
        <path d="M100 225 C78 205 46 200 24 184" stroke="rgba(175,210,155,.13)" stroke-width="1" fill="none"/>
        <path d="M128 290 C106 268 84 256 58 246" stroke="rgba(175,210,155,.10)" stroke-width="1" fill="none"/>
        <circle cx="24"  cy="184" r="3"   fill="rgba(240,210,200,.38)"/>
        <circle cx="38"  cy="176" r="2"   fill="rgba(240,210,200,.28)"/>
        <circle cx="54"  cy="186" r="2.5" fill="rgba(240,210,200,.32)"/>
        <circle cx="58"  cy="246" r="3"   fill="rgba(240,210,200,.30)"/>
        <circle cx="72"  cy="238" r="2"   fill="rgba(240,210,200,.24)"/>
        <circle cx="55"  cy="18"  r="3.5" fill="rgba(240,210,200,.44)"/>
        <circle cx="44"  cy="26"  r="2"   fill="rgba(240,210,200,.32)"/>
        <circle cx="66"  cy="12"  r="2"   fill="rgba(240,210,200,.28)"/>
      </svg>

      <!-- Spring blossom branch — right -->
      <svg class="opening__branch opening__branch--r" viewBox="0 0 200 440" fill="none" aria-hidden="true">
        <path d="M15 440 C35 380 75 310 100 225 C122 148 112 74 145 18"
              stroke="rgba(175,210,155,.20)" stroke-width="1.6" fill="none"/>
        <path d="M100 225 C122 205 154 200 176 184" stroke="rgba(175,210,155,.13)" stroke-width="1" fill="none"/>
        <path d="M72 290 C94 268 116 256 142 246" stroke="rgba(175,210,155,.10)" stroke-width="1" fill="none"/>
        <circle cx="176" cy="184" r="3"   fill="rgba(240,210,200,.38)"/>
        <circle cx="162" cy="176" r="2"   fill="rgba(240,210,200,.28)"/>
        <circle cx="168" cy="190" r="2.5" fill="rgba(240,210,200,.30)"/>
        <circle cx="142" cy="246" r="3"   fill="rgba(240,210,200,.30)"/>
        <circle cx="155" cy="238" r="2"   fill="rgba(240,210,200,.24)"/>
        <circle cx="145" cy="18"  r="3.5" fill="rgba(240,210,200,.44)"/>
        <circle cx="156" cy="26"  r="2"   fill="rgba(240,210,200,.32)"/>
        <circle cx="134" cy="12"  r="2"   fill="rgba(240,210,200,.28)"/>
      </svg>

      <!-- Top navigation -->
      <nav class="opening__nav" aria-label="顶部导航">
        <div class="opening__brand">
          <span class="opening__logo" aria-hidden="true">
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
              <circle cx="8" cy="8" r="6.5" stroke="rgba(255,255,255,.48)" stroke-width="1"/>
              <path d="M5.5 8.5 L8 5.5 L10.5 8.5" stroke="rgba(255,255,255,.85)" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>
              <line x1="8" y1="5.5" x2="8" y2="11" stroke="rgba(255,255,255,.85)" stroke-width="1.2" stroke-linecap="round"/>
            </svg>
          </span>
          <span class="opening__brand-name">EduNavigator</span>
          <span class="opening__brand-sub">可嵌入式 AI Agent 教学平台</span>
        </div>
        <div class="opening__nav-actions">
          <button class="nav-btn nav-btn--ghost" @click="openLogin">登录</button>
          <button class="nav-btn nav-btn--accent" @click="openRegister">注册</button>
        </div>
      </nav>

      <!-- Center copy block -->
      <div class="opening__center" role="main">

        <!-- Season kicker -->
        <div class="opening__kicker" :class="{ 'opening__kicker--in': openingReady }">
          <span class="opening__kicker-line"></span>
          <span class="opening__kicker-text">{{ springOpening.seasonKicker }}</span>
          <span class="opening__kicker-line opening__kicker-line--r"></span>
        </div>

        <!-- Main headline — 3 lines stagger in -->
        <h1 class="opening__headline">
          <span
            v-for="(line, i) in openingLines"
            :key="i"
            class="opening__hl-line"
            :class="{
              'opening__hl-line--in':     openingReady,
              'opening__hl-line--italic': line.italic,
              'opening__hl-line--mist':   line.mist,
            }"
            :style="{ '--li': i }"
          >{{ line.text }}</span>
        </h1>

        <!-- Platform tagline -->
        <p class="opening__tagline" :class="{ 'opening__tagline--in': openingReady }">
          {{ springOpening.tagline }}<br>
          <em>{{ springOpening.quietPromise }}</em>
        </p>

        <p class="opening__quiet-promise" :class="{ 'opening__quiet-promise--in': openingReady }">
          {{ springOpening.wheelHint }}
        </p>

        <div class="opening__promise-pills" :class="{ 'opening__promise-pills--in': openingReady }">
          <span
            v-for="pill in springOpening.promisePills"
            :key="pill"
            class="opening__promise-pill"
          >
            {{ pill }}
          </span>
        </div>

        <!-- Stats strip -->
        <div class="opening__stats" :class="{ 'opening__stats--in': openingReady }">
          <div class="opening__stat" v-for="s in stats" :key="s.label">
            <span class="opening__stat-num">{{ s.num }}</span>
            <span class="opening__stat-label">{{ s.label }}</span>
          </div>
        </div>
      </div>

      <!-- Scroll invitation button (animated ring) -->
      <button
        class="opening__invite"
        :class="{ 'opening__invite--in': openingReady }"
        @click="beginJourney"
        aria-label="开始探索"
      >
        <div class="opening__invite-ring">
          <svg class="opening__invite-svg" viewBox="0 0 56 56" fill="none">
            <circle class="invite-track" cx="28" cy="28" r="25"
              stroke="rgba(255,255,255,.10)" stroke-width="1"/>
            <circle class="invite-progress" cx="28" cy="28" r="25"
              stroke="rgba(160,225,180,.45)" stroke-width="1"
              stroke-dasharray="157" :stroke-dashoffset="inviteProgress"
              stroke-linecap="round" transform="rotate(-90 28 28)"/>
            <path d="M28 18 L28 38 M21 31 L28 38 L35 31"
              stroke="rgba(255,255,255,.72)" stroke-width="1.4"
              stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </div>
        <span class="opening__invite-label">{{ springOpening.wheelLabel }}</span>
        <span class="opening__invite-hint">{{ springOpening.wheelHint }}</span>
      </button>

      <!-- Corner accent lines -->
      <div class="opening__corner opening__corner--tl" aria-hidden="true"></div>
      <div class="opening__corner opening__corner--tr" aria-hidden="true"></div>
      <div class="opening__corner opening__corner--bl" aria-hidden="true"></div>
      <div class="opening__corner opening__corner--br" aria-hidden="true"></div>
    </section>

    <!-- ╔══════════════════════════════════════════════╗
         ║  PHASE 1 · SCROLL NARRATIVE                 ║
         ╚══════════════════════════════════════════════╝ -->
    <section
      class="narrative"
      :class="{ 'narrative--active': phase >= 1 }"
      ref="narrativeEl"
      aria-label="叙事章节"
    >
      <!-- Fixed 3D scene -->
      <div class="narrative__scene" aria-hidden="true" :style="sceneExitStyle">
        <div class="narrative__tunnel">
          <span
            v-for="frame in tunnelFrames"
            :key="frame.id"
            class="narrative__tunnel-frame"
            :style="{
              '--frame-scale': frame.scale,
              '--frame-opacity': frame.opacity,
              '--frame-rotate': `${frame.rotate}deg`,
              '--frame-lift': `${frame.lift}%`,
              '--frame-stroke': frame.strokeWidth,
            }"
          ></span>
        </div>
        <HeroClassroomScene
          :progress="scrollProgress"
          :scene-focus="activeChapter.sceneFocus"
          :paper-cards="paperOrbitCards"
          :scroll-velocity="scrollVelocity"
          :paused="!motionEnabled"
        />
        <div class="narrative__grain"></div>
        <div class="narrative__vignette"></div>
        <div class="narrative__fog"></div>
      </div>

      <!-- Sticky top navbar — persists across all phases, floats above finale -->
      <header
        class="narrative__nav"
        :class="{
          'narrative__nav--visible': phase >= 1,
          'narrative__nav--finale':  phase >= 3,
        }"
      >
        <button class="narrative__brand" @click="scrollToTop" aria-label="返回顶部">
          <span class="narrative__logo" aria-hidden="true">EN</span>
          <span class="narrative__brand-text">EduNavigator</span>
        </button>

        <!-- 进度条始终占据中央 flex 空间，进入 finale 后仅透明度淡出，不改变位置 -->
        <div class="narrative__timeline-slot" :class="{ 'narrative__timeline-slot--hidden': phase >= 3 }">
          <StoryTimelineBar
            :months="storyMonths"
            :progress="scrollProgress"
            :active-month="activeMonth"
            @select="seekToMonth"
          />
          <!-- 标语叠加在进度条正上方，进入 finale 后淡入 -->
          <Transition name="nav-fade">
            <p v-if="phase >= 3" class="narrative__nav-tagline">
              一套架构 · 所有课程 · 每位学生
            </p>
          </Transition>
        </div>

        <div class="narrative__nav-right">
          <!-- 章节编号 / 从头开始 — 两者互换 -->
          <Transition name="nav-fade" mode="out-in">
            <span v-if="phase < 3" key="badge" class="narrative__chapter-badge">
              {{ String(activeChapterIndex + 1).padStart(2, '0') }}
              <span class="narrative__chapter-total">/ {{ String(chapters.length).padStart(2, '0') }}</span>
            </span>
            <button v-else key="restart" class="nav-btn nav-btn--restart" @click="scrollToTop">
              <svg width="11" height="11" viewBox="0 0 11 11" fill="none">
                <path d="M5.5 1 A4.5 4.5 0 1 0 9.5 4.5" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>
                <path d="M9.5 1.5 L9.5 4.5 L6.5 4.5" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
              <span>从头开始</span>
            </button>
          </Transition>
          <button class="nav-btn nav-btn--ghost" @click="openLogin">登录</button>
          <button class="nav-btn nav-btn--accent" @click="openRegister">注册</button>
        </div>
      </header>

      <!-- Left HUD — hidden -->


      <!-- Right dot nav -->
      <nav class="narrative__dots" aria-label="章节导航">
        <button
          v-for="(ch, i) in chapters" :key="ch.id"
          class="chapter-dot"
          :class="{
            'chapter-dot--active':  i === activeChapterIndex,
            'chapter-dot--visited': i < activeChapterIndex,
          }"
          :aria-label="`跳转到 ${ch.eyebrow}`"
          :title="ch.eyebrow"
          @click="seekToChapter(i)"
        >
          <span class="chapter-dot__label">{{ ch.eyebrow }}</span>
        </button>
      </nav>

      <!-- Large watermark month -->
      <div class="narrative__watermark" aria-hidden="true">
        <span class="narrative__watermark-year">{{ activeChapter.year }}</span>
        <strong class="narrative__watermark-month">{{ activeChapter.monthDisplay }}</strong>
      </div>

      <!-- Bottom-right controls -->
      <div class="narrative__controls">
        <div class="narrative__scroll-hint" v-show="scrollProgress < 0.05">
          <span class="narrative__scroll-pip"></span>
          <span>继续滚动</span>
        </div>
        <button
          class="motion-toggle"
          @click="motionEnabled = !motionEnabled"
          :title="motionEnabled ? '暂停动画' : '播放动画'"
          :aria-pressed="String(motionEnabled)"
        >
          <svg v-if="motionEnabled" width="12" height="12" viewBox="0 0 12 12" fill="none">
            <rect x="2"  y="1.5" width="3" height="9" rx="1" fill="rgba(255,255,255,.65)"/>
            <rect x="7"  y="1.5" width="3" height="9" rx="1" fill="rgba(255,255,255,.65)"/>
          </svg>
          <svg v-else width="12" height="12" viewBox="0 0 12 12" fill="none">
            <path d="M2.5 1.5 L10.5 6 L2.5 10.5Z" fill="rgba(255,255,255,.65)"/>
          </svg>
        </button>
      </div>

      <!-- ═══ COMET FLY-THROUGH ═══
           Feature cards fly in like comets as user scrolls.
           Each card owns one scroll segment: fly-in → detail → fly-out.
      -->
      <div v-if="false" class="orbit-stage" aria-live="polite" aria-label="功能特性" v-show="phase >= 1">
        <template v-for="m in orbitItems" :key="m.id">
          <div
            v-if="m.visible"
            class="orbit-item"
            :data-orbit-slot="m.slotName"
            :data-depth-band="m.depthBand"
            :style="orbitItemStyle(m)"
          >
            <div class="orbit-card" :style="orbitCardStyle(m)">
              <span class="orbit-card__meta">{{ m.label }}</span>
              <div class="orbit-card__visual" :style="orbitVisualStyle(m)">
                <div class="orbit-card__visual-grid" aria-hidden="true"></div>
                <div class="orbit-card__visual-glow" aria-hidden="true"></div>
                <div class="orbit-card__visual-content">
                  <span class="orbit-card__visual-kicker">{{ m.tags[0] }}</span>
                  <strong class="orbit-card__visual-stat">{{ m.stat?.num || m.label }}</strong>
                </div>
              </div>
              <div class="orbit-card__hero">
                <span class="orbit-card__icon" aria-hidden="true">{{ m.icon }}</span>
                <span class="orbit-card__title">{{ m.title }}</span>
              </div>
              <p class="orbit-card__excerpt">{{ m.detail }}</p>
              <div class="orbit-card__footer">
                <div class="orbit-card__tags" v-if="m.tags?.length">
                  <span v-for="tag in m.tags.slice(0, 2)" :key="tag" class="orbit-card__tag">{{ tag }}</span>
                </div>
                <div class="orbit-card__stat" v-if="m.stat">
                  <span class="orbit-card__stat-num">{{ m.stat.num }}</span>
                  <span class="orbit-card__stat-text">{{ m.stat.text }}</span>
                </div>
              </div>
            </div>
          </div>
        </template>
      </div>

      <!-- 滚动轨道：四季段 + 尾部退场区共用同一容器 -->
      <div ref="trackEl" class="scroll-track" aria-hidden="true">
        <div
          v-for="ch in chapters" :key="ch.id"
          :id="`seg-${ch.id}`"
          class="scroll-track__seg"
        ></div>
        <!-- 退场区：紧接四季末尾，驱动 3D 消融 → finale，不显示额外进度 -->
        <div ref="exitZoneEl" class="scroll-track__exit-zone"></div>
      </div>
    </section>

    <!-- ╔══════════════════════════════════════════════╗
         ║  TRANSITION · 桃李满园过渡动画层             ║
         ║  fixed 叠在 3D 消融之上，finale 之下         ║
         ╚══════════════════════════════════════════════╝ -->
    <canvas
      ref="orchardCanvasEl"
      class="orchard-canvas"
      :style="orchardStyle"
      aria-hidden="true"
    ></canvas>

    <!-- ╔══════════════════════════════════════════════╗
         ║  PHASE 3 · FINALE                           ║
         ╚══════════════════════════════════════════════╝ -->
    <section
      class="finale"
      :class="{ 'finale--visible': phase >= 3 }"
      ref="finaleEl"
      aria-label="结尾与行动召唤"
    >
      <canvas ref="finaleCanvas" class="finale__canvas" aria-hidden="true"></canvas>
      <div class="finale__glow" aria-hidden="true"></div>

      <!-- 主内容区 -->
      <div class="finale__body">

        <!-- Hero 标语 -->
        <div class="finale__hero">
          <p class="finale__eyebrow">一套架构 · 所有课程 · 每位学生</p>
          <h2 class="finale__headline">
            智慧教育，<br><em>从这里真正落地</em>
          </h2>
          <p class="finale__sub">
            可嵌入式跨课程 AI Agent 平台，无缝对接超星、钉钉等主流教学系统<br>
            让 AI 安静地融入每一次教与学，<em>不打扰，不替代，只在需要时出现</em>
          </p>
        </div>

        <!-- 核心指标横条 -->
        <div class="finale__stats">
          <div class="finale__stat">
            <span class="finale__stat-num">36<sup>+</sup></span>
            <span class="finale__stat-label">原子教学能力</span>
          </div>
          <div class="finale__stat-divider"></div>
          <div class="finale__stat">
            <span class="finale__stat-num">7×24</span>
            <span class="finale__stat-label">静默式陪伴</span>
          </div>
          <div class="finale__stat-divider"></div>
          <div class="finale__stat">
            <span class="finale__stat-num">1行</span>
            <span class="finale__stat-label">嵌入式接入</span>
          </div>
          <div class="finale__stat-divider"></div>
          <div class="finale__stat">
            <span class="finale__stat-num">&lt;80ms</span>
            <span class="finale__stat-label">图谱检索响应</span>
          </div>
          <div class="finale__stat-divider"></div>
          <div class="finale__stat">
            <span class="finale__stat-num">128K</span>
            <span class="finale__stat-label">长上下文答疑</span>
          </div>
        </div>

        <!-- 全功能矩阵 -->
        <div class="finale__section-label">全功能矩阵</div>
        <div class="finale__feature-matrix">
          <article
            v-for="(f, i) in finalFeatures"
            :key="f.label"
            class="fmat-card"
            :style="{ '--fi': i }"
          >
            <div class="fmat-card__head">
              <span class="fmat-card__icon">{{ f.icon }}</span>
              <h3 class="fmat-card__title">{{ f.label }}</h3>
            </div>
            <p class="fmat-card__desc">{{ f.desc }}</p>
            <div class="fmat-card__tags">
              <span v-for="t in f.tech" :key="t" class="fmat-card__tag">{{ t }}</span>
            </div>
          </article>
        </div>

        <!-- 三步价值路径 -->
        <div class="finale__section-label">价值路径</div>
        <div class="finale__steps">
          <div
            v-for="(m, i) in finaleMilestones"
            :key="m.title"
            class="fstep"
          >
            <div class="fstep__index">0{{ i + 1 }}</div>
            <div class="fstep__body">
              <h3 class="fstep__title">{{ m.title }}</h3>
              <p class="fstep__body-text">{{ m.body }}</p>
            </div>
            <div v-if="i < finaleMilestones.length - 1" class="fstep__arrow">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M4 10h12M12 6l4 4-4 4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
            </div>
          </div>
        </div>

        <!-- 已接入生态 -->
        <div class="finale__section-label">已接入生态</div>
        <div class="finale__integrations-row">
          <span v-for="intg in integrations" :key="intg" class="finale__chip">{{ intg }}</span>
        </div>

        <!-- 结语引用 -->
        <blockquote class="finale__quote">
          <p>「{{ closingQuote.text }}」</p>
          <cite>{{ closingQuote.author }}</cite>
        </blockquote>

        <!-- CTA 组 -->
        <div class="finale__cta-group">
          <button class="finale__cta finale__cta--primary finale__cta--lg" @click="openRegister">
            <span>预约演示</span>
            <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
              <path d="M3 7h8M8 4l3 3-3 3" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </button>
          <button class="finale__cta finale__cta--ghost finale__cta--lg" @click="openLogin">登录平台</button>
          <button class="finale__cta finale__cta--text" @click="scrollToTop">
            <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
              <path d="M6 10 L6 2 M2 6 L6 2 L10 6" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
            <span>回到顶部</span>
          </button>
        </div>
      </div>

      <footer class="finale__footer">
        <span>EduNavigator</span>
        <span class="finale__footer-sep" aria-hidden="true">·</span>
        <span>可嵌入式跨课程 AI Agent 通用架构平台</span>
        <span class="finale__footer-sep" aria-hidden="true">·</span>
        <span>{{ currentYear }}</span>
      </footer>
    </section>

  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import HeroClassroomScene from '@/components/intro/HeroClassroomScene.vue'
import StoryTimelineBar   from '@/components/intro/StoryTimelineBar.vue'
import { useAuthModal }   from '@/composables/useAuthModal'
import {
  springClosingQuote,
  springFinaleFeatures,
  springFinaleMilestones,
  springIntegrations,
  springMeteors,
  springOpening,
  storyChapters,
  storyMonths,
  buildArchivePanelsLayout,
  buildPaperOrbitSceneLayout,
  buildTunnelFrames,
} from '@/utils/introStorytelling'

/* ─────────────────── AUTH ─────────────────── */
const { openLogin, openRegister } = useAuthModal()
const currentYear = new Date().getFullYear()

/* ─────────────────── PHASE MACHINE ─────────────────── */
const phase          = ref(0)   // 0=Opening 1=Narrative 3=Finale
const openingReady   = ref(false)
const openingExiting = ref(false)
const motionEnabled  = ref(true)

/* ─────────────────── OPENING DATA ─────────────────── */
const openingLines = springOpening.headlineLines.map((text, index) => ({
  text,
  italic: index === springOpening.headlineLines.length - 1,
  mist: index === springOpening.headlineLines.length - 1,
}))

const stats = springOpening.stats

/* Animated invite ring progress: 157→0 */
const inviteProgress = ref(157)
let inviteTimer = null
function startInviteRing() {
  let p = 157
  inviteTimer = setInterval(() => {
    p = Math.max(0, p - 2.5)
    inviteProgress.value = p
    if (p <= 0) clearInterval(inviteTimer)
  }, 40)
}

/* ─────────────────── CHAPTERS ─────────────────── */
const chapters = storyChapters

/* ─────────────────── SCROLL STATE ─────────────────── */
const scrollProgress       = ref(0)
const targetScrollProgress = ref(0)
const scrollVelocity       = ref(0)
const stageEl              = ref(null)
const narrativeEl          = ref(null)
const trackEl              = ref(null)
const exitZoneEl           = ref(null)   // scroll-track 内的退场子段
const finaleEl             = ref(null)   // 结语区域引用（用于 initFinaleCanvas）
const orchardCanvasEl      = ref(null)   // 桃李满园过渡 canvas
const viewportWidth        = ref(typeof window !== 'undefined' ? window.innerWidth  : 1440)
const viewportHeight       = ref(typeof window !== 'undefined' ? window.innerHeight : 900)
let scrollProgressFrame    = 0

const activeChapterIndex = computed(() => {
  const raw = scrollProgress.value * chapters.length
  return Math.min(chapters.length - 1, Math.max(0, Math.floor(raw)))
})
const activeChapter = computed(() => chapters[activeChapterIndex.value])

const activeMonth = computed(() => {
  const idx = Math.min(storyMonths.length - 1,
    Math.floor(scrollProgress.value * (storyMonths.length - 1)))
  return storyMonths[idx]
})


/* ─────────────────── METEORS ─────────────────── */
const meteors = springMeteors

/* ─────────────────── COMET SYSTEM ───────────────────
   Cards fly in like comets, one per scroll segment.
   scrollProgress drives the sequential fly-through.
*/
const orbitItems = computed(() =>
  buildArchivePanelsLayout({
    progress: scrollProgress.value,
    items: meteors,
    viewportWidth: viewportWidth.value,
  })
)

const paperOrbitCards = computed(() =>
  buildPaperOrbitSceneLayout({
    progress: scrollProgress.value,
    items: meteors,
    viewportWidth: viewportWidth.value,
    viewportHeight: viewportHeight.value,
  })
)

const tunnelFrames = computed(() => buildTunnelFrames(scrollProgress.value, 10))

function animateScrollProgress() {
  const delta = targetScrollProgress.value - scrollProgress.value
  if (Math.abs(delta) < 0.00015) {
    scrollVelocity.value *= 0.72
    scrollProgress.value = targetScrollProgress.value
    scrollProgressFrame = 0
    return
  }

  scrollVelocity.value = Math.max(-1, Math.min(1, delta * 22))
  scrollProgress.value += delta * 0.06
  scrollProgressFrame = requestAnimationFrame(animateScrollProgress)
}

function syncScrollProgress() {
  if (scrollProgressFrame) return
  scrollProgressFrame = requestAnimationFrame(animateScrollProgress)
}

function orbitItemStyle(m) {
  return {
    left: `${m.x.toFixed(3)}vw`,
    top: `${m.y.toFixed(3)}vh`,
    transform: `translate3d(-50%, -50%, ${m.depth.toFixed(2)}px) scale(${m.scale.toFixed(3)}) rotate(${m.rotation.toFixed(2)}deg)`,
    opacity: m.opacity.toFixed(3),
    zIndex: String(m.stackOrder ?? 180),
    '--comet-aura-opacity': m.auraOpacity.toFixed(3),
    '--comet-aura-scale': m.auraScale.toFixed(3),
    '--comet-aura-size': `${m.auraSize.toFixed(2)}px`,
  }
}

function orbitCardStyle(m) {
  return {
    opacity: m.cardOpacity.toFixed(3),
    transform: `translate3d(0, ${m.cardLift.toFixed(2)}px, ${m.cardDepth.toFixed(2)}px) rotateX(${m.cardPitch.toFixed(2)}deg) rotateY(${m.cardYaw.toFixed(2)}deg) scale(${m.cardScale.toFixed(3)})`,
    filter: `blur(${m.cardBlur.toFixed(2)}px)`,
  }
}

function orbitVisualStyle(m) {
  const paletteByChapter = {
    diagnosis: {
      accent: 'rgba(214, 232, 219, 0.94)',
      accentSoft: 'rgba(169, 208, 184, 0.34)',
      surface: 'rgba(69, 92, 70, 0.28)',
      line: 'rgba(222, 239, 226, 0.18)',
    },
    graph: {
      accent: 'rgba(215, 236, 231, 0.96)',
      accentSoft: 'rgba(144, 194, 186, 0.34)',
      surface: 'rgba(58, 84, 81, 0.30)',
      line: 'rgba(214, 234, 229, 0.16)',
    },
    intervention: {
      accent: 'rgba(232, 236, 214, 0.96)',
      accentSoft: 'rgba(192, 204, 151, 0.34)',
      surface: 'rgba(84, 90, 61, 0.28)',
      line: 'rgba(230, 235, 210, 0.16)',
    },
    platform: {
      accent: 'rgba(237, 236, 223, 0.96)',
      accentSoft: 'rgba(204, 202, 184, 0.28)',
      surface: 'rgba(82, 81, 70, 0.26)',
      line: 'rgba(238, 235, 225, 0.14)',
    },
    opening: {
      accent: 'rgba(224, 239, 223, 0.96)',
      accentSoft: 'rgba(170, 207, 171, 0.32)',
      surface: 'rgba(62, 87, 63, 0.28)',
      line: 'rgba(224, 239, 223, 0.14)',
    },
  }

  const palette = paletteByChapter[m.chapterId] || paletteByChapter.opening

  return {
    '--archive-accent': palette.accent,
    '--archive-accent-soft': palette.accentSoft,
    '--archive-surface': palette.surface,
    '--archive-line': palette.line,
  }
}


/* ─────────────────── SCENE EXIT DISSOLVE ─────────────────── */
// 3D 场景消融：仅在 finale section 开始进入视口后触发，不占用四季进度
// finaleEnterProgress: 0 = 隐式段未开始，1 = 隐式段滚完，驱动 3D 消融
const finaleEnterProgress = ref(0)

const sceneExitStyle = computed(() => {
  const t = finaleEnterProgress.value
  if (t <= 0) return {}
  const s       = t * t * (3 - 2 * t)          // smoothstep
  const opacity = +(1 - s).toFixed(4)
  const scale   = +(1 + s * 0.055).toFixed(4)
  const blur    = +(s * 10).toFixed(2)
  return {
    opacity,
    transform:  `scale(${scale})`,
    filter:     `blur(${blur}px)`,
    transition: 'none',
  }
})

/* ─────────────────── ORCHARD CANVAS · 桃李满园过渡 ─────────────────── */

const orchardStyle = computed(() => {
  const p = finaleEnterProgress.value
  if (p <= 0.01) return { opacity: 0, pointerEvents: 'none' }
  const fadeIn = Math.min(1, (p - 0.01) / 0.35)
  return { opacity: +fadeIn.toFixed(3), pointerEvents: 'none', transition: 'none' }
})

let orchardRAF      = 0
let orchardCtx      = null
let orchardTree     = null   // [{ x1,y1,x2,y2, t0,t1, depth, swayAmp, swayFreq }]

let orchardBlossoms = null   // [{ x,y, r, t0,t1, petalR }]
let orchardIP       = 0      // 内部平滑进度，lerp 趋近 finaleEnterProgress

// 构建枝干树：递归，每枝记录生长时间窗 [t0,t1]
function buildOrchardTree(W, H) {
  const tree = []

  function grow(x, y, angle, len, depth, parentT1) {
    if (depth > 6 || len < 5) return
    // 子枝从父枝完成 85% 时开始生长
    const t0  = parentT1 - 0.02
    const dur  = Math.max(0.06, 0.15 - depth * 0.015)
    const t1   = Math.min(1, t0 + dur)
    const ex   = x + Math.cos(angle) * len
    const ey   = y + Math.sin(angle) * len
    tree.push({
      x1: x, y1: y, x2: ex, y2: ey,
      t0, t1, depth,
      swayAmp:  (depth + 1) * 0.8,            // 越末梢摇动越大
      swayFreq: 0.6 + depth * 0.15 + Math.random() * 0.2,
    })
    const spread = 0.28 + depth * 0.025
    const ratio  = 0.58 + Math.random() * 0.10
    grow(ex, ey, angle - spread - Math.random() * 0.06, len * ratio,        depth + 1, t1)
    grow(ex, ey, angle + spread + Math.random() * 0.06, len * ratio,        depth + 1, t1)
    if (depth < 3)
      grow(ex, ey, angle + (Math.random() - 0.5) * 0.18, len * (ratio - 0.08), depth + 1, t1)
  }

  const roots = [
    { x: W * 0.10, y: H,       a: -Math.PI * 0.50 - 0.22, l: H * 0.40 },
    { x: W * 0.90, y: H,       a: -Math.PI * 0.50 + 0.22, l: H * 0.40 },
    { x: W * 0.38, y: H,       a: -Math.PI * 0.50 - 0.06, l: H * 0.54 },
    { x: W * 0.62, y: H,       a: -Math.PI * 0.50 + 0.06, l: H * 0.54 },
    { x: 0,        y: H * 0.65, a:  0.18,                  l: W * 0.20 },
    { x: W,        y: H * 0.65, a: -Math.PI + 0.18,        l: W * 0.20 },
  ]
  // 各根树从错开的时间开始，制造参差生长感
  const rootStarts = [0, 0.02, 0.04, 0.04, 0.06, 0.06]
  roots.forEach((r, i) => grow(r.x, r.y, r.a, r.l, 0, rootStarts[i] + 0.13))

  // 花朵挂在末梢枝上
  const maxD    = Math.max(...tree.map(b => b.depth))
  const blossoms = tree
    .filter(b => b.depth >= maxD - 1)
    .map(b => ({
      x: b.x2, y: b.y2,
      r: 3.5 + Math.random() * 3,
      t0: b.t1,                          // 花朵在枝到达时开放
      t1: Math.min(1, b.t1 + 0.10),
      petalR: 1.4 + Math.random() * 1.2,
    }))

  return { tree, blossoms }
}

function drawOrchardFrame(now) {
  const c   = orchardCanvasEl.value
  const ctx = orchardCtx
  if (!c || !ctx || !orchardTree) return

  // 内部进度平滑 lerp
  const target = finaleEnterProgress.value
  orchardIP   += (target - orchardIP) * 0.028   // 越慢越丝滑
  const p      = orchardIP
  const t      = now * 0.001                     // 秒，用于微风

  ctx.clearRect(0, 0, c.width, c.height)

  // 绘枝干
  for (const b of orchardTree) {
    if (p < b.t0) continue
    const localT = Math.min(1, (p - b.t0) / Math.max(0.001, b.t1 - b.t0))
    const eased  = localT * localT * (3 - 2 * localT)  // smoothstep

    // 末梢加微风偏移（fully grown 后才摇）
    const sway = eased * b.swayAmp * Math.sin(t * b.swayFreq + b.x1 * 0.008)

    const cx2 = b.x1 + (b.x2 - b.x1) * eased + sway
    const cy2 = b.y1 + (b.y2 - b.y1) * eased

    const thick = Math.max(0.3, 3.4 - b.depth * 0.42)
    const alpha = Math.max(0.05, 0.52 - b.depth * 0.055) * eased
    ctx.beginPath()
    ctx.moveTo(b.x1, b.y1)
    ctx.lineTo(cx2, cy2)
    ctx.strokeStyle = `rgba(178,138,95,${alpha.toFixed(3)})`
    ctx.lineWidth   = thick
    ctx.lineCap     = 'round'
    ctx.stroke()
  }

  // 绘花朵（scale 从 0 bloom 开放）
  for (const f of orchardBlossoms) {
    if (p < f.t0) continue
    const localT = Math.min(1, (p - f.t0) / Math.max(0.001, f.t1 - f.t0))
    const bloom  = localT * localT * (3 - 2 * localT)
    if (bloom <= 0) continue

    const sway = bloom * 1.8 * Math.sin(t * 0.9 + f.x * 0.01)
    const fx   = f.x + sway
    const fy   = f.y
    const r    = f.r * bloom

    // 花晕
    const grd = ctx.createRadialGradient(fx, fy, 0, fx, fy, r * 4)
    grd.addColorStop(0,   `rgba(250,215,220,${(0.50 * bloom).toFixed(3)})`)
    grd.addColorStop(0.4, `rgba(242,200,208,${(0.20 * bloom).toFixed(3)})`)
    grd.addColorStop(1,   'rgba(0,0,0,0)')
    ctx.beginPath()
    ctx.arc(fx, fy, r * 4, 0, Math.PI * 2)
    ctx.fillStyle = grd
    ctx.fill()

    // 花瓣 5 片
    const petalR = f.petalR * bloom
    for (let k = 0; k < 5; k++) {
      const pa = (k / 5) * Math.PI * 2 + t * 0.08
      const px = fx + Math.cos(pa) * petalR * 1.6
      const py = fy + Math.sin(pa) * petalR * 1.6
      ctx.beginPath()
      ctx.arc(px, py, petalR, 0, Math.PI * 2)
      ctx.fillStyle = `rgba(252,228,232,${(0.62 * bloom).toFixed(3)})`
      ctx.fill()
    }
    // 花蕊
    ctx.beginPath()
    ctx.arc(fx, fy, petalR * 0.55, 0, Math.PI * 2)
    ctx.fillStyle = `rgba(255,245,210,${(0.85 * bloom).toFixed(3)})`
    ctx.fill()
  }

  orchardRAF = requestAnimationFrame(drawOrchardFrame)
}

function initOrchardCanvas() {
  const c = orchardCanvasEl.value
  if (!c || orchardRAF) return
  c.width  = window.innerWidth
  c.height = window.innerHeight
  orchardCtx = c.getContext('2d')
  const built   = buildOrchardTree(c.width, c.height)
  orchardTree     = built.tree
  orchardBlossoms = built.blossoms
  orchardIP       = 0
  orchardRAF      = requestAnimationFrame(drawOrchardFrame)
}

function stopOrchardCanvas() {
  cancelAnimationFrame(orchardRAF)
  orchardRAF  = 0
  orchardTree = null
  orchardBlossoms = null
  orchardIP   = 0
}

watch(finaleEnterProgress, (val) => {
  if (val > 0.01 && !orchardRAF) initOrchardCanvas()
  if (val <= 0)                  stopOrchardCanvas()
})

/* ─────────────────── FINALE DATA ─────────────────── */
const finalFeatures = springFinaleFeatures
const finaleMilestones = springFinaleMilestones
const integrations = springIntegrations
const closingQuote = springClosingQuote

/* ─────────────────── OPENING CANVAS ─────────────────── */
const openingCanvas = ref(null)
let openingRAF = 0
let openingCtx = null

function initOpeningCanvas() {
  const c = openingCanvas.value
  if (!c) return
  openingCtx = c.getContext('2d')

  /* Particle pool: mix of petals and green dust */
  const particles = Array.from({ length: 130 }, () => ({
    x:     Math.random() * window.innerWidth,
    y:     Math.random() * window.innerHeight,
    r:     0.5 + Math.random() * 3.0,
    vx:    (Math.random() - 0.5) * 0.42,
    vy:    -(0.16 + Math.random() * 0.68),
    alpha: 0.05 + Math.random() * 0.55,
    phase: Math.random() * Math.PI * 2,
    pink:  Math.random() > 0.50,
    rot:   Math.random() * Math.PI * 2,
    rotV:  (Math.random() - 0.5) * 0.038,
  }))

  /* Soft bokeh blobs */
  const bokeh = Array.from({ length: 10 }, () => ({
    x:     Math.random() * window.innerWidth,
    y:     Math.random() * window.innerHeight,
    r:     55 + Math.random() * 130,
    alpha: 0.010 + Math.random() * 0.022,
    vx:    (Math.random() - 0.5) * 0.07,
    vy:    -(0.02 + Math.random() * 0.055),
    hue:   Math.random() > 0.5
      ? 'rgba(155,215,155,'
      : 'rgba(240,195,190,',
  }))

  function resize() {
    if (!c) return
    c.width  = window.innerWidth
    c.height = window.innerHeight
  }
  resize()
  window.addEventListener('resize', resize)

  const t0 = performance.now()

  function draw() {
    if (!openingCtx) return
    const ctx = openingCtx
    const t = (performance.now() - t0) * 0.001
    ctx.clearRect(0, 0, c.width, c.height)

    bokeh.forEach(b => {
      b.x += b.vx; b.y += b.vy
      if (b.y < -b.r * 2) { b.y = c.height + b.r; b.x = Math.random() * c.width }
      const g = ctx.createRadialGradient(b.x, b.y, 0, b.x, b.y, b.r)
      g.addColorStop(0, b.hue + b.alpha + ')')
      g.addColorStop(1, b.hue + '0)')
      ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2)
      ctx.fillStyle = g; ctx.fill()
    })

    particles.forEach(p => {
      p.x  += p.vx + Math.sin(t * 0.75 + p.phase) * 0.16
      p.y  += p.vy
      p.rot += p.rotV
      if (p.y < -14) { p.y = c.height + 10; p.x = Math.random() * c.width }
      ctx.save()
      ctx.translate(p.x, p.y)
      ctx.rotate(p.rot)
      if (p.pink && p.r > 1.2) {
        ctx.beginPath()
        ctx.ellipse(0, 0, p.r * 1.7, p.r * 0.85, 0, 0, Math.PI * 2)
        ctx.fillStyle = `rgba(240,198,192,${p.alpha})`
        ctx.fill()
      } else {
        ctx.beginPath(); ctx.arc(0, 0, p.r, 0, Math.PI * 2)
        ctx.fillStyle = p.pink
          ? `rgba(232,190,185,${p.alpha * 0.7})`
          : `rgba(148,208,148,${p.alpha})`
        ctx.fill()
      }
      ctx.restore()
    })

    openingRAF = requestAnimationFrame(draw)
  }
  draw()
}

/* ─────────────────── FINALE CANVAS ─────────────────── */
const finaleCanvas = ref(null)
let finaleRAF = 0

function initFinaleCanvas() {
  const c = finaleCanvas.value
  if (!c || finaleRAF) return
  const ctx = c.getContext('2d')
  c.width  = window.innerWidth
  c.height = window.innerHeight

  const petals = Array.from({ length: 90 }, () => ({
    x:     Math.random() * c.width,
    y:     Math.random() * c.height,
    r:     0.7 + Math.random() * 2.6,
    vx:    (Math.random() - 0.5) * 0.36,
    vy:    -(0.10 + Math.random() * 0.44),
    alpha: 0.04 + Math.random() * 0.22,
    phase: Math.random() * Math.PI * 2,
  }))

  const streams = Array.from({ length: 6 }, (_, si) => ({
    x:     (si / 5) * c.width,
    y:     c.height * Math.random(),
    len:   70 + Math.random() * 160,
    alpha: 0.025 + Math.random() * 0.055,
    speed: 0.08 + Math.random() * 0.18,
    phase: Math.random() * Math.PI * 2,
  }))

  const t0 = performance.now()

  function draw() {
    const t = (performance.now() - t0) * 0.001
    ctx.clearRect(0, 0, c.width, c.height)

    streams.forEach(s => {
      const x = s.x + Math.sin(t * s.speed + s.phase) * 38
      const y = (s.y - t * 9) % (c.height + s.len)
      const g = ctx.createLinearGradient(x, y, x, y - s.len)
      g.addColorStop(0,   `rgba(195,232,195,0)`)
      g.addColorStop(0.5, `rgba(195,232,195,${s.alpha})`)
      g.addColorStop(1,   `rgba(195,232,195,0)`)
      ctx.strokeStyle = g; ctx.lineWidth = 1
      ctx.beginPath()
      ctx.moveTo(x, y)
      ctx.lineTo(x + Math.sin(t + s.phase) * 14, y - s.len)
      ctx.stroke()
    })

    petals.forEach(p => {
      p.x += p.vx + Math.sin(t * 0.55 + p.phase) * 0.11
      p.y += p.vy
      if (p.y < -8) { p.y = c.height + 8; p.x = Math.random() * c.width }
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2)
      ctx.fillStyle = `rgba(210,235,208,${p.alpha})`
      ctx.fill()
    })

    finaleRAF = requestAnimationFrame(draw)
  }
  draw()
}

/* ─────────────────── SCROLL LOGIC ─────────────────── */
function updateScroll() {
  const track = trackEl.value
  if (!track || phase.value < 1) return

  const scrolled = Math.max(0, -track.getBoundingClientRect().top)

  // ── 四季段：轨道顶部 → exitZone 顶部 ──
  const exitZone   = exitZoneEl.value
  const seasonsH   = exitZone
    ? Math.max(1, exitZone.offsetTop - window.innerHeight)
    : Math.max(1, track.offsetHeight - window.innerHeight)
  targetScrollProgress.value = Math.max(0, Math.min(1, scrolled / seasonsH))
  syncScrollProgress()

  // ── 退场段：exitZone 内部，smoothstep 0→1 ──
  if (exitZone) {
    const exitScrolled = Math.max(0, scrolled - seasonsH)
    const exitH        = Math.max(1, exitZone.offsetHeight)
    const raw = Math.max(0, Math.min(1, exitScrolled / exitH))
    finaleEnterProgress.value = raw * raw * (3 - 2 * raw)
  }

  // 消融接近尾声（80%）时触发 finale 淡入
  if (finaleEnterProgress.value >= 0.80 && phase.value < 3) {
    phase.value = 3
    nextTick(() => initFinaleCanvas())
  }
}

/* ─────────────────── FINALE 平滑滚动器 ─────────────────── */
// 用 lerp + RAF 模拟惯性，比原生 scrollBy 丝滑
let finaleTargetScroll = 0   // 目标像素位置
let finaleScrollRAF    = 0   // RAF handle

function animateFinaleScroll() {
  const el = finaleEl.value
  if (!el) { finaleScrollRAF = 0; return }

  const delta = finaleTargetScroll - el.scrollTop
  if (Math.abs(delta) < 0.8) {
    el.scrollTop    = finaleTargetScroll
    finaleScrollRAF = 0
    return
  }
  el.scrollTop   += delta * 0.10        // lerp 系数：越小越丝滑
  finaleScrollRAF = requestAnimationFrame(animateFinaleScroll)
}

function scrollFinale(dy) {
  const el = finaleEl.value
  if (!el) return
  const maxScroll = el.scrollHeight - el.clientHeight
  finaleTargetScroll = Math.max(0, Math.min(maxScroll, finaleTargetScroll + dy))
  if (!finaleScrollRAF) {
    finaleScrollRAF = requestAnimationFrame(animateFinaleScroll)
  }
}

let wheelAcc = 0, wheelLast = 0
function onWheel(e) {
  // phase >= 1：统一由 stageEl 驱动
  if (phase.value > 0) {
    if (stageEl.value) {
      e.preventDefault()
      if (e.deltaY < 0 && stageEl.value.scrollTop <= 1) {
        returnToOpening()
        return
      }
      // phase 3 时 stageEl 已到底，将滚动量转给 finaleEl 内部（平滑惯性）
      // finale 为保护终态：上滑到顶只停住，不回退到 Opening
      if (phase.value === 3 && finaleEl.value) {
        scrollFinale(e.deltaY)
      } else {
        stageEl.value.scrollBy({ top: e.deltaY, behavior: 'auto' })
      }
    }
    return
  }
  // phase = 0：只有向下才累积触发入场
  e.preventDefault()
  const now = Date.now()
  if (now - wheelLast > 1000) wheelAcc = 0
  wheelLast = now
  if (e.deltaY > 0) {
    wheelAcc += e.deltaY
    if (wheelAcc > 30) beginJourney()
  }
}

let touchStartY = 0
function onTouchStart(e) { touchStartY = e.touches[0].clientY }
function onTouchEnd(e) {
  const dy = touchStartY - e.changedTouches[0].clientY
  if (phase.value > 0) {
    // finale 为保护终态：不响应上滑返回手势
    if (phase.value === 3) return
    // 叙事顶部向上滑（dy < -60）→ 返回 Opening
    if (dy < -60 && (stageEl.value?.scrollTop ?? 0) <= 1) {
      returnToOpening()
    }
    return
  }
  // phase = 0：向下滑入场
  if (dy > 60) beginJourney()
}

/* ─────────────────── NAV ACTIONS ─────────────────── */
function beginJourney() {
  if (phase.value > 0) return
  if (openingExiting.value) return
  openingExiting.value = true
  setTimeout(() => {
    phase.value = 1
    openingExiting.value = false
    nextTick(() => {
      narrativeEl.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    })
  }, 840)
}

/**
 * 从叙事任意位置"回退"到 Opening 开场
 * 自然手势（顶部上滑）和按钮「返回顶部」共用此入口
 */
function returnToOpening() {
  if (phase.value === 0) return
  // 先重置所有状态，让 Opening 重新可见（visibility:hidden → 移除 .opening--gone）
  phase.value = 0
  openingExiting.value = false
  scrollProgress.value = 0
  targetScrollProgress.value = 0
  finaleEnterProgress.value = 0
  if (finaleEl.value) finaleEl.value.scrollTop = 0
  // 重置 finale 平滑滚动器
  finaleTargetScroll = 0
  if (finaleScrollRAF) { cancelAnimationFrame(finaleScrollRAF); finaleScrollRAF = 0 }
  // stageEl 滚回顶部，finale 随文档流自然归位
  if (stageEl.value) {
    stageEl.value.scrollTo({ top: 0, behavior: 'smooth' })
  } else {
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }
}

function scrollToTop() { returnToOpening() }

function seekToChapter(i) {
  const el = document.getElementById(`seg-${chapters[i]?.id}`)
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
}
function seekToMonth(monthIdx) {
  const ratio = monthIdx / (storyMonths.length - 1)
  seekToChapter(Math.min(chapters.length - 1, Math.floor(ratio * chapters.length)))
}

function handleViewportResize() {
  viewportWidth.value = window.innerWidth
  viewportHeight.value = window.innerHeight
}

/* ─────────────────── LIFECYCLE ─────────────────── */
onMounted(() => {
  const scrollHost = stageEl.value ?? window

  motionEnabled.value = !window.matchMedia('(prefers-reduced-motion: reduce)').matches
  handleViewportResize()
  setTimeout(() => { openingReady.value = true; startInviteRing() }, 320)
  scrollHost.addEventListener('scroll',     updateScroll,         { passive: true })
  scrollHost.addEventListener('wheel',      onWheel,              { passive: false })
  window.addEventListener('wheel',          onWheel,              { passive: false })
  window.addEventListener('resize',         handleViewportResize, { passive: true })
  window.addEventListener('touchstart',     onTouchStart,         { passive: true })
  window.addEventListener('touchend',       onTouchEnd,           { passive: true })
  initOpeningCanvas()
})
onBeforeUnmount(() => {
  const scrollHost = stageEl.value ?? window

  scrollHost.removeEventListener('scroll',     updateScroll)
  scrollHost.removeEventListener('wheel',      onWheel)
  window.removeEventListener('wheel',          onWheel)
  window.removeEventListener('resize',         handleViewportResize)
  window.removeEventListener('touchstart',     onTouchStart)
  window.removeEventListener('touchend',       onTouchEnd)
  if (scrollProgressFrame) cancelAnimationFrame(scrollProgressFrame)
  cancelAnimationFrame(openingRAF)
  cancelAnimationFrame(finaleRAF)
  if (finaleScrollRAF) cancelAnimationFrame(finaleScrollRAF)
  stopOrchardCanvas()
  clearInterval(inviteTimer)
  openingCtx   = null
  orchardCtx   = null
})
</script>

<style scoped>
/* ── Local fonts via @fontsource (no network requests) ── */
@import '@fontsource/cormorant-garamond/300.css';
@import '@fontsource/cormorant-garamond/400.css';
@import '@fontsource/cormorant-garamond/500.css';
@import '@fontsource/cormorant-garamond/300-italic.css';
@import '@fontsource/cormorant-garamond/400-italic.css';
@import '@fontsource/cormorant-garamond/500-italic.css';
@import '@fontsource/inter/300.css';
@import '@fontsource/inter/400.css';
@import '@fontsource/inter/500.css';
@import '@fontsource/inter/600.css';
@import '@fontsource/noto-serif-sc/300.css';
@import '@fontsource/noto-serif-sc/400.css';
@import '@fontsource/noto-serif-sc/500.css';
@import '@fontsource/noto-serif-sc/700.css';

/* ══════════════════════════ TOKENS ══════════════════════════ */
.stage {
  --g-void:    #0d160d;
  --g-deep:    #152117;
  --g-dark:    #1d2d1f;
  --g-mid:     #324b2f;
  --g-sage:    #6f9070;
  --g-mist:    #c2ddbb;
  --g-frost:   #dcead6;
  --teal:      #8acaba;
  --teal-dim:  rgba(106,184,168,.18);
  --gold:      #d7c08c;
  --cream:     #f4f0e3;
  --white:     #ffffff;
  --f-serif:   'Cormorant Garamond', 'Noto Serif SC', Georgia, 'STSong', serif;
  --f-sans:    'Inter', 'PingFang SC', 'Noto Serif SC', system-ui, sans-serif;
  --ease-expo: linear;
  --ease-spring: linear;
  font-family: var(--f-sans);
  color: var(--white);
  background: var(--g-void);
  /* fixed 脱离父级 overflow 约束，自主占满视口 */
  position: fixed;
  inset: 0;
  overflow-y: auto;
  overflow-x: hidden;
  overscroll-behavior-y: contain;
}
.stage--locked {
  overflow-y: hidden !important;
}

/* ══════════════════════════ SHARED BUTTONS ══════════════════════════ */
.nav-btn {
  display: inline-flex; align-items: center; justify-content: center;
  padding: .45rem .9rem; border: none; background: transparent; cursor: pointer;
  font-family: var(--f-sans); font-size: .65rem; font-weight: 400;
  letter-spacing: .12em; white-space: nowrap; text-transform: uppercase;
  transition: all .4s cubic-bezier(.16,1,.3,1);
  position: relative;
}
.nav-btn--ghost {
  color: rgba(255,255,255,.65);
}
.nav-btn--ghost::after {
  content: ''; position: absolute; bottom: .2rem; left: 50%; transform: translateX(-50%);
  width: 0; height: 1px; background: rgba(255,255,255,.4);
  transition: width .4s cubic-bezier(.16,1,.3,1);
}
.nav-btn--ghost:hover {
  color: var(--white);
}
.nav-btn--ghost:hover::after {
  width: 40%;
}
.nav-btn--accent {
  color: var(--cream);
  border: 1px solid rgba(215,192,140,.35); /* delicate gold */
  border-radius: 2px;
}
.nav-btn--accent:hover {
  background: rgba(215,192,140,.08);
  border-color: rgba(215,192,140,.75);
  color: #fff;
}

/* ══════════════════════════ PHASE 0 · OPENING ══════════════════════════ */
.opening {
  position: relative; width: 100vw; height: 100vh;
  display: flex; flex-direction: column;
  align-items: center; justify-content: center;
  overflow: hidden; z-index: 100;
  background:
    radial-gradient(ellipse 120% 80% at 50% 108%, rgba(95,142,88,.30), transparent 52%),
    linear-gradient(172deg,
      #334d2f 0%, #243721 26%, #182418 52%, #111911 78%, #0d140c 100%
    );
  transition: opacity .88s var(--ease-expo), transform .88s var(--ease-expo);
}
.opening--exiting {
  opacity: 0; transform: translateY(-3vh) scale(0.983);
  pointer-events: none;
}
/* 保留 100vh 占位高度，使 stageEl 顶部始终有可回滚的空间
   display:none 会从文档流移除，滚不回去；改用 visibility 保留空间 */
.opening--gone {
  visibility: hidden;
  pointer-events: none;
  /* height:100vh 继承自 .opening，无需重复 */
}

/* Particle canvas */
.opening__canvas {
  position: absolute; inset: 0;
  width: 100%; height: 100%; pointer-events: none;
}

/* Glow layers */
.opening__glow {
  position: absolute; border-radius: 50%; pointer-events: none;
}
.opening__glow--a {
  width: 58vw; height: 58vw;
  background: radial-gradient(circle, rgba(115,180,105,.11) 0%, rgba(75,145,85,.04) 50%, transparent 70%);
  top: 50%; left: 50%; transform: translate(-50%,-55%);
  animation: glow-breathe 7s linear infinite;
}
.opening__glow--b {
  width: 32vw; height: 32vw;
  background: radial-gradient(circle, rgba(198,198,155,.07) 0%, transparent 70%);
  top: 18%; right: 14%;
  animation: glow-drift 12s linear infinite 2s;
}
.opening__glow--c {
  width: 24vw; height: 24vw;
  background: radial-gradient(circle, rgba(106,184,168,.08) 0%, transparent 70%);
  bottom: 16%; left: 11%;
  animation: glow-drift 15s linear infinite reverse 1s;
}
@keyframes glow-breathe {
  0%,100% { transform: translate(-50%,-55%) scale(1);    opacity: .65; }
  50%      { transform: translate(-50%,-55%) scale(1.15); opacity: 1;   }
}
@keyframes glow-drift {
  0%,100% { transform: scale(1) translate(0,0); }
  33%     { transform: scale(1.10) translate(2%,3%); }
  66%     { transform: scale(0.90) translate(-1%,-2%); }
}

/* Branch SVGs */
.opening__branch {
  position: absolute; bottom: 0;
  width: 210px; height: 440px; pointer-events: none; opacity: .9;
  animation: branch-sway 9s linear infinite;
}
.opening__branch--l { left: -22px; transform-origin: bottom left; }
.opening__branch--r { right: -22px; transform-origin: bottom right; transform: scaleX(-1); animation-direction: reverse; }
@keyframes branch-sway {
  0%,100% { transform: rotate(0deg); }
  38%     { transform: rotate(1.3deg); }
  68%     { transform: rotate(-0.9deg); }
}
.opening__branch--r { transform: scaleX(-1); }

/* Nav */
.opening__nav {
  position: absolute; top: 0; left: 0; right: 0;
  display: flex; align-items: center; justify-content: space-between;
  padding: 1.6rem 2.6rem;
  background: linear-gradient(180deg, rgba(8,14,6,.3) 0%, transparent 100%);
  opacity: 0; animation: fade-down .8s var(--ease-expo) .1s forwards;
}
@keyframes fade-down {
  from { opacity:0; transform:translateY(-10px); }
  to   { opacity:1; transform:translateY(0); }
}
.opening__brand { display: flex; align-items: center; gap: .8rem; }
.opening__logo {
  width: 1.8rem; height: 1.8rem; border-radius: 2px;
  border: 1px solid rgba(255,255,255,.25);
  background: transparent; transform: rotate(45deg);
  display: grid; place-items: center; flex-shrink: 0;
}
.opening__logo svg { transform: rotate(-45deg); opacity: 0.8; }
.opening__brand-name  { font-family: var(--f-serif); font-size: 1.15rem; font-style: italic; font-weight: 400; letter-spacing: .06em; color: var(--cream); }
.opening__brand-sub   { font-size: .52rem; letter-spacing: .16em; color: rgba(255,255,255,.32); text-transform: uppercase; border-left: 1px solid rgba(255,255,255,.15); padding-left: .8rem; }
.opening__nav-actions { display: flex; gap: .8rem; }

/* Center */
.opening__center {
  position: relative; z-index: 2; text-align: center;
  display: flex; flex-direction: column; align-items: center; gap: 1.6rem;
}

/* Kicker */
.opening__kicker {
  display: flex; align-items: center; gap: .9rem;
  font-size: .57rem; font-weight: 500; letter-spacing: .36em; text-transform: uppercase;
  color: rgba(255,255,255,.32);
  opacity: 0; transform: translateY(14px);
  transition: opacity .72s var(--ease-expo), transform .72s var(--ease-expo);
}
.opening__kicker--in { opacity: 1; transform: translateY(0); }
.opening__kicker-line {
  display: block; width: 1.7rem; height: 1px;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,.28));
}
.opening__kicker-line--r {
  background: linear-gradient(270deg, transparent, rgba(255,255,255,.28));
}

/* Main headline */
.opening__headline {
  font-family: var(--f-serif);
  font-size: clamp(3rem, 7.8vw, 7.2rem);
  font-weight: 300; line-height: 1.07; letter-spacing: -.028em;
  display: flex; flex-direction: column; align-items: center; gap: .06em;
}
.opening__hl-line {
  display: block;
  opacity: 0; transform: translateY(26px);
  transition: opacity .82s var(--ease-expo), transform .82s var(--ease-expo);
  transition-delay: calc(var(--li, 0) * 160ms + 200ms);
}
.opening__hl-line--in     { opacity: 1; transform: translateY(0); }
.opening__hl-line--italic { font-style: italic; }
.opening__hl-line--mist   { color: var(--g-mist); }

/* Tagline */
.opening__tagline {
  font-family: var(--f-serif); font-style: italic;
  font-size: clamp(.82rem, 1.4vw, 1.05rem);
  line-height: 1.95; color: rgba(255,255,255,.44); max-width: 38rem;
  opacity: 0; transition: opacity .95s var(--ease-expo) .72s;
}
.opening__tagline--in { opacity: 1; }
.opening__tagline em  { color: rgba(255,255,255,.62); font-style: normal; }

.opening__quiet-promise {
  max-width: 34rem;
  font-size: .7rem;
  letter-spacing: .18em;
  text-transform: uppercase;
  color: rgba(230,245,225,.34);
  opacity: 0;
  transform: translateY(10px);
  transition: opacity .84s var(--ease-expo) .86s, transform .84s var(--ease-expo) .86s;
}
.opening__quiet-promise--in {
  opacity: 1;
  transform: translateY(0);
}

.opening__promise-pills {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: .45rem;
  max-width: 40rem;
  opacity: 0;
  transform: translateY(12px);
  transition: opacity .84s var(--ease-expo) 1.02s, transform .84s var(--ease-expo) 1.02s;
}
.opening__promise-pills--in {
  opacity: 1;
  transform: translateY(0);
}
.opening__promise-pill {
  padding: .34rem .76rem;
  border-radius: 999px;
  border: 1px solid rgba(203,233,196,.16);
  background: rgba(255,255,255,.04);
  font-size: .56rem;
  letter-spacing: .14em;
  text-transform: uppercase;
  color: rgba(235,246,232,.62);
}

/* Stats */
.opening__stats {
  display: flex; gap: 2.6rem;
  opacity: 0; transform: translateY(12px);
  transition: opacity .82s var(--ease-expo) .92s, transform .82s var(--ease-expo) .92s;
}
.opening__stats--in { opacity: 1; transform: translateY(0); }
.opening__stat { display: flex; flex-direction: column; align-items: center; gap: .2rem; }
.opening__stat-num {
  font-family: var(--f-serif); font-size: 1.55rem; font-weight: 300;
  line-height: 1; color: var(--g-mist); letter-spacing: -.025em;
}
.opening__stat-label {
  font-size: .57rem; letter-spacing: .19em; text-transform: uppercase;
  color: rgba(255,255,255,.30);
}

/* Invite button */
.opening__invite {
  position: absolute; bottom: 2.2rem;
  display: flex; flex-direction: column; align-items: center; gap: .6rem;
  border: none; background: none; cursor: pointer; z-index: 2;
  opacity: 0; transform: translateY(10px);
  transition: opacity .92s var(--ease-expo) 1.45s, transform .92s var(--ease-expo) 1.45s;
}
.opening__invite--in { opacity: 1; transform: translateY(0); }
.opening__invite-ring { animation: bob 2.3s linear infinite; }
@keyframes bob {
  0%,100% { transform: translateY(0); }
  50%      { transform: translateY(9px); }
}
.opening__invite-svg { width: 56px; height: 56px; }
.invite-progress { transition: stroke-dashoffset .04s linear; }
.opening__invite-label {
  font-size: .57rem; letter-spacing: .23em; text-transform: uppercase;
  color: rgba(255,255,255,.28); transition: color .2s;
}
.opening__invite:hover .opening__invite-label { color: rgba(255,255,255,.62); }
.opening__invite-hint {
  font-size: .52rem;
  letter-spacing: .10em;
  color: rgba(228,241,222,.34);
  text-transform: none;
}

/* Corner accents */
.opening__corner {
  position: absolute; width: 1.9rem; height: 1.9rem;
  pointer-events: none; opacity: .16;
}
.opening__corner--tl { top: 1.2rem; left: 1.2rem;
  border-top: 1px solid var(--g-mist); border-left: 1px solid var(--g-mist); }
.opening__corner--tr { top: 1.2rem; right: 1.2rem;
  border-top: 1px solid var(--g-mist); border-right: 1px solid var(--g-mist); }
.opening__corner--bl { bottom: 1.2rem; left: 1.2rem;
  border-bottom: 1px solid var(--g-mist); border-left: 1px solid var(--g-mist); }
.opening__corner--br { bottom: 1.2rem; right: 1.2rem;
  border-bottom: 1px solid var(--g-mist); border-right: 1px solid var(--g-mist); }

/* ══════════════════════════ PHASE 1 · NARRATIVE ══════════════════════════ */
.narrative { position: relative; visibility: hidden; pointer-events: none; }
.narrative--active { visibility: visible; pointer-events: all; }

.narrative__scene {
  position: fixed; inset: 0; z-index: 0;
  background:
    radial-gradient(ellipse 85% 55% at 58% 60%, rgba(120,165,104,.12), transparent 62%),
    linear-gradient(165deg, #3c5838 0%, #2d432f 32%, #203120 60%, #152016 85%, #0e160e 100%);
  will-change: opacity, transform, filter;
  transform-origin: center center;
}
.narrative__tunnel {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  pointer-events: none;
  z-index: 1;
  perspective: 1200px;
}
.narrative__tunnel-frame {
  position: absolute;
  width: min(80vw, 58rem);
  aspect-ratio: 1 / 0.48;
  border-radius: 50%;
  border: calc(var(--frame-stroke, 1) * 1px) solid rgba(208, 233, 205, var(--frame-opacity, .12));
  box-shadow:
    0 0 0 1px rgba(255,255,255,.02),
    0 0 24px rgba(173,214,170,.06),
    inset 0 0 24px rgba(255,255,255,.02);
  transform:
    translateY(var(--frame-lift, 0))
    rotateX(76deg)
    rotateZ(var(--frame-rotate, 0deg))
    scale(var(--frame-scale, 1));
  opacity: var(--frame-opacity, .12);
}
.narrative__grain {
  position: absolute; inset: 0; z-index: 4; pointer-events: none; opacity: .065;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.88' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
  background-size: 140px 140px; mix-blend-mode: overlay;
}
.narrative__vignette {
  position: absolute; inset: 0; z-index: 3; pointer-events: none;
  background:
    linear-gradient(90deg,  rgba(10,16,8,.84) 0%, rgba(10,16,8,.28) 24%, transparent 52%),
    linear-gradient(270deg, rgba(8,14,6,.22)  0%, transparent 28%),
    linear-gradient(0deg,   rgba(7,12,5,.80)  0%, transparent 26%),
    linear-gradient(180deg, rgba(9,14,7,.45)  0%, transparent 15%);
}
.narrative__fog {
  position: absolute; bottom: 0; left: 0; right: 0;
  height: 22%; z-index: 5; pointer-events: none;
  background: linear-gradient(0deg, var(--g-void) 0%, transparent 100%);
}

/* Sticky nav */
.narrative__nav {
  position: fixed; top: 0; left: 0; right: 0; z-index: 130;
  display: flex; align-items: center; gap: 1.2rem; padding: 1.2rem 2.4rem;
  background: linear-gradient(180deg, rgba(7,11,5,.4) 0%, transparent 100%);
  pointer-events: all; opacity: 0; transform: translateY(-10px);
  transition: opacity .5s var(--ease-expo), transform .5s var(--ease-expo),
              background .8s var(--ease-expo), backdrop-filter .8s;
}
.narrative__nav--visible { opacity: 1; transform: translateY(0); }
/* Finale: solidify the bar so it stands out above the finale background */
.narrative__nav--finale {
  background: rgba(10,16,8,.65);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid rgba(255,255,255,.04);
}
.narrative__brand {
  display: flex; align-items: center; gap: .7rem; flex-shrink: 0;
  border: none; background: none;
  cursor: pointer; color: var(--white); opacity: .82; transition: opacity .4s; padding: 0;
}
.narrative__brand:hover { opacity: 1; }
.narrative__logo {
  width: 1.5rem; height: 1.5rem; border-radius: 2px;
  border: 1px solid rgba(255,255,255,.25); background: transparent; transform: rotate(45deg);
  display: grid; place-items: center; font-family: var(--f-serif); font-size: .55rem; font-weight: 400; font-style: italic; letter-spacing: .06em;
}
.narrative__logo-inner { transform: rotate(-45deg); }
.narrative__brand-text { font-family: var(--f-serif); font-size: 1.05rem; font-weight: 400; font-style: italic; letter-spacing: .06em; color: var(--cream); }
.narrative__nav :deep(.story-timeline) { flex: 1; min-width: 0; }
/* Finale tagline — replaces the timeline in center */
.narrative__nav-tagline {
  flex: 1; text-align: center;
  font-size: .56rem; letter-spacing: .24em; text-transform: uppercase;
  color: rgba(255,255,255,.28); pointer-events: none;
}
.narrative__nav-right { display: flex; align-items: center; gap: .6rem; flex-shrink: 0; }
.narrative__chapter-badge { font-size: .72rem; font-weight: 500; color: rgba(255,255,255,.38); letter-spacing: .06em; }
.narrative__chapter-total { color: rgba(255,255,255,.20); }
.narrative__nav :deep(.story-timeline) {
  transition: opacity .6s var(--ease-expo);
}
/* Timeline slot — always holds flex:1 center space, layout never shifts */
.narrative__timeline-slot {
  flex: 1; min-width: 0;
  position: relative;
  display: flex; align-items: center;
}
.narrative__timeline-slot--hidden {
  /* keep the space, just fade the timeline bar */
  opacity: 0; pointer-events: none;
  transition: opacity .6s var(--ease-expo);
}
/* Tagline overlays the slot, absolutely centered */
.narrative__nav-tagline {
  position: absolute; inset: 0;
  display: flex; align-items: center; justify-content: center;
  font-size: .54rem; letter-spacing: .24em; text-transform: uppercase;
  color: rgba(255,255,255,.28); pointer-events: none; white-space: nowrap;
}
/* nav-fade Vue transition */
.nav-fade-enter-active { transition: opacity .5s .15s var(--ease-expo); }
.nav-fade-leave-active { transition: opacity .25s var(--ease-expo); }
.nav-fade-enter-from, .nav-fade-leave-to { opacity: 0; }
/* Restart button — shows in finale */
.nav-btn--restart {
  display: inline-flex; align-items: center; gap: .35rem;
  font-size: .66rem; font-weight: 500; letter-spacing: .04em;
  color: rgba(255,255,255,.42); background: none; border: none; cursor: pointer;
  padding: .32rem .6rem; border-radius: 999px; transition: color .2s, background .2s;
}
.nav-btn--restart:hover { color: rgba(255,255,255,.78); background: rgba(255,255,255,.07); }

/* Left HUD */
.narrative__hud {
  position: fixed; left: 2.2rem; top: 50%; transform: translateY(-50%);
  z-index: 20; max-width: 23rem; pointer-events: none;
  opacity: 0; transition: opacity .62s .22s;
}
.narrative__hud--visible { opacity: 1; }

/* Chapter copy */
.chapter-copy { display: flex; flex-direction: column; gap: .9rem; }
.chapter-copy__num { display: flex; align-items: center; gap: .7rem; }
.chapter-copy__num-text {
  font-family: var(--f-serif); font-size: 1.1rem; font-weight: 300;
  color: rgba(255,255,255,.20); letter-spacing: .04em;
}
.chapter-copy__num-line {
  flex: 1; max-width: 3rem; height: 1px;
  background: linear-gradient(90deg, rgba(255,255,255,.18), transparent);
}
.chapter-copy__eyebrow {
  display: flex; align-items: center; gap: .55rem;
  font-size: .56rem; font-weight: 600; letter-spacing: .30em; text-transform: uppercase;
  color: rgba(255,255,255,.34);
}
.chapter-copy__eyebrow-dash { color: rgba(255,255,255,.16); font-size: .7rem; }
.chapter-copy__headline {
  font-family: var(--f-serif); font-size: clamp(1.5rem, 2.3vw, 2.5rem);
  font-weight: 400; line-height: 1.18; letter-spacing: -.016em;
  text-shadow: 0 2px 36px rgba(0,0,0,.62);
}
.chapter-copy__body {
  font-family: var(--f-serif); font-size: .8rem; line-height: 1.80;
  color: rgba(255,255,255,.50); font-style: italic; letter-spacing: .01em; max-width: 20rem;
}
.chapter-copy__callout {
  display: inline-flex; align-items: baseline; gap: .5rem;
  padding: .55rem .9rem; border: 1px solid rgba(106,184,168,.18);
  border-radius: .6rem; background: rgba(106,184,168,.04); align-self: flex-start;
}
.chapter-copy__callout-num {
  font-family: var(--f-serif); font-size: 1.3rem; font-weight: 300;
  color: var(--teal); letter-spacing: -.022em;
}
.chapter-copy__callout-text { font-size: .62rem; color: rgba(255,255,255,.42); letter-spacing: .08em; }
.chapter-copy__pills { display: flex; flex-wrap: wrap; gap: .34rem; }
.chapter-pill {
  font-size: .54rem; font-weight: 500; letter-spacing: .10em; text-transform: uppercase;
  padding: .24rem .64rem; border-radius: 999px;
  color: rgba(255,255,255,.44); background: rgba(255,255,255,.04);
  border: 1px solid rgba(255,255,255,.08);
}
.chapter-copy__progress {
  width: 8rem; height: 1px; background: rgba(255,255,255,.10);
  border-radius: 999px; overflow: hidden;
}
.chapter-copy__progress-fill {
  height: 100%; background: linear-gradient(90deg, var(--teal), rgba(106,184,168,.4));
  border-radius: 999px; transition: width .3s linear;
}

.chapter-card-cloud {
  position: relative;
  width: 100%;
  min-height: 11rem;
  margin-top: 1.35rem;
}
.chapter-card-cloud__item {
  position: absolute;
  width: 12rem;
  padding: .95rem 1rem;
  border-radius: 1rem;
  border: 1px solid rgba(206,232,199,.12);
  background: rgba(17,28,15,.7);
  backdrop-filter: blur(18px);
  box-shadow: 0 14px 42px rgba(0,0,0,.26);
  transition: opacity .24s linear, transform .24s linear, filter .24s linear;
}
.chapter-card-cloud__item--focus {
  background: rgba(22,36,18,.9);
  border-color: rgba(206,232,199,.24);
}
.chapter-card-cloud__meta {
  display: block;
  font-size: .52rem;
  letter-spacing: .22em;
  text-transform: uppercase;
  color: rgba(216,236,209,.42);
  margin-bottom: .45rem;
}
.chapter-card-cloud__title {
  display: block;
  font-family: var(--f-serif);
  font-size: .92rem;
  font-weight: 500;
  color: rgba(255,255,255,.92);
  margin-bottom: .28rem;
}
.chapter-card-cloud__body {
  display: block;
  font-size: .62rem;
  line-height: 1.65;
  color: rgba(241,247,239,.54);
}

/* Chapter slide transition */
.chapter-slide-enter-active { transition: all .55s var(--ease-expo); }
.chapter-slide-leave-active  { transition: all .30s linear; }
.chapter-slide-enter-from    { opacity: 0; transform: translateY(20px); }
.chapter-slide-leave-to      { opacity: 0; transform: translateY(-12px); }

/* Right dot nav */
.narrative__dots {
  position: fixed; right: 2rem; top: 50%; transform: translateY(-50%);
  z-index: 20; display: flex; flex-direction: column; gap: .72rem; pointer-events: all;
}
.chapter-dot {
  position: relative; width: .38rem; height: .38rem;
  border-radius: 50%; border: none; padding: 0; cursor: pointer;
  background: rgba(255,255,255,.14); transition: all .24s var(--ease-expo);
}
.chapter-dot--visited { background: rgba(106,184,168,.28); }
.chapter-dot--active  {
  background: var(--teal); width: .46rem; height: .46rem;
  box-shadow: 0 0 0 5px rgba(106,184,168,.12), 0 0 12px rgba(106,184,168,.24);
}
.chapter-dot__label {
  position: absolute; right: calc(100% + .8rem); top: 50%;
  transform: translateY(-50%); font-size: .56rem; letter-spacing: .12em;
  text-transform: uppercase; color: rgba(255,255,255,.24); white-space: nowrap;
  opacity: 0; transition: opacity .2s; pointer-events: none;
}
.chapter-dot:hover .chapter-dot__label,
.chapter-dot--active .chapter-dot__label { opacity: 1; color: rgba(255,255,255,.60); }

/* Watermark */
.narrative__watermark {
  position: fixed; bottom: .6rem; left: 50%; transform: translateX(-50%);
  display: flex; flex-direction: column; align-items: center;
  pointer-events: none; user-select: none; z-index: 6;
}
.narrative__watermark-year { font-size: .62rem; letter-spacing: .16em; color: rgba(255,255,255,.14); }
.narrative__watermark-month {
  font-family: var(--f-serif); font-size: clamp(4rem,10vw,10.5rem);
  font-weight: 300; font-style: italic; letter-spacing: -.06em;
  line-height: .74; color: rgba(255,255,255,.04);
}

/* Bottom controls */
.narrative__controls {
  position: fixed; right: 2rem; bottom: 2rem; z-index: 20;
  display: flex; align-items: center; gap: .8rem; pointer-events: all;
}
.narrative__scroll-hint {
  display: flex; align-items: center; gap: .45rem;
  font-size: .56rem; letter-spacing: .18em; text-transform: uppercase;
  color: rgba(255,255,255,.24);
}
.narrative__scroll-pip {
  display: block; width: 5px; height: 5px; border-radius: 50%;
  background: rgba(255,255,255,.26);
  animation: pip-pulse 2.2s linear infinite;
}
@keyframes pip-pulse {
  0%,100% { transform: scale(1); opacity:.5; }
  50%      { transform: scale(1.6); opacity:1; }
}
.motion-toggle {
  width: 2.1rem; height: 2.1rem; display: grid; place-items: center;
  border: none; border-radius: 50%; background: rgba(255,255,255,.04);
  box-shadow: inset 0 0 0 1px rgba(255,255,255,.09); cursor: pointer;
  transition: background .2s;
}
.motion-toggle:hover { background: rgba(255,255,255,.09); }

/* Scroll track */
.scroll-track          { position: relative; z-index: 0; pointer-events: none; }
.scroll-track__seg     { min-height: 250vh; }
.scroll-track__seg:first-child { min-height: 100vh; }
/* 退场区：紧接四季末段，150vh 纯滚动空间驱动 3D 消融 → finale */
.scroll-track__exit-zone { height: 150vh; pointer-events: none; }

/* 桃李满园过渡层：fixed，z-index 在 3D(0) 之上、finale(120) 之下 */
.orchard-canvas {
  position: fixed; inset: 0; z-index: 10;
  width: 100%; height: 100%;
  pointer-events: none;
  opacity: 0;
  mix-blend-mode: screen;
}

/* ══════════════════════════ COMET FLY-THROUGH ══════════════════════════ */
.orbit-stage {
  position: fixed; inset: 0; z-index: 15;
  pointer-events: none; overflow: visible;
  perspective: 720px;
  perspective-origin: 34% 45%;
}

/* Each comet item is absolutely placed via JS style */
.orbit-item {
  position: absolute;
  display: grid;
  place-items: center;
  pointer-events: none;
  transform-origin: center;
  transform-style: preserve-3d;
  will-change: left, top, transform, opacity, filter;
}
.orbit-item::before {
  content: '';
  position: absolute;
  left: 50%;
  top: 50%;
  width: var(--comet-aura-size, 220px);
  height: var(--comet-aura-size, 220px);
  transform: translate(-50%, -50%) scale(var(--comet-aura-scale, 1));
  background:
    radial-gradient(circle, rgba(230, 240, 231, 0.2) 0%, rgba(181, 205, 188, 0.1) 34%, transparent 72%);
  mix-blend-mode: soft-light;
  filter: blur(18px) saturate(0.7);
  opacity: var(--comet-aura-opacity, 0.18);
  pointer-events: none;
}
/* The card pill */
.orbit-card {
  grid-area: 1 / 1;
  position: relative;
  display: flex;
  flex-direction: column;
  gap: .72rem;
  width: clamp(9rem, 14vw, 12.5rem);
  min-height: 5.9rem;
  padding: .68rem .76rem .76rem;
  border-radius: .28rem;
  border: 1px solid rgba(208,228,214,.18);
  background:
    linear-gradient(180deg, rgba(34,48,35,.78) 0%, rgba(18,27,18,.84) 100%);
  backdrop-filter: blur(3px);
  box-shadow:
    0 10px 24px rgba(0,0,0,.16),
    inset 0 1px 0 rgba(255,255,255,.05);
  white-space: normal; cursor: default;
  backface-visibility: hidden;
  transform-style: preserve-3d;
  transition: opacity .24s ease, transform .48s cubic-bezier(.22,1,.36,1), filter .24s ease;
}
.orbit-card::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  width: 2px;
  height: 100%;
  background: linear-gradient(180deg, rgba(255,255,255,.16) 0%, rgba(255,255,255,.02) 100%);
  transform-origin: right center;
  transform: rotateY(90deg) translateZ(1px);
  opacity: .55;
  pointer-events: none;
}
.orbit-card__meta {
  font-size: .48rem;
  letter-spacing: .18em;
  text-transform: uppercase;
  color: rgba(216, 235, 221, .42);
}
.orbit-card__visual {
  position: relative;
  min-height: 3.5rem;
  border-radius: .2rem;
  overflow: hidden;
  background:
    linear-gradient(135deg, rgba(255,255,255,.06) 0%, transparent 38%),
    linear-gradient(180deg, var(--archive-surface) 0%, rgba(10,16,10,.14) 100%);
  border: 1px solid var(--archive-line);
}
.orbit-card__visual-grid,
.orbit-card__visual-glow {
  position: absolute;
  inset: 0;
  pointer-events: none;
}
.orbit-card__visual-grid {
  background:
    linear-gradient(to right, transparent 0%, transparent calc(25% - 1px), rgba(255,255,255,.06) calc(25% - 1px), rgba(255,255,255,.06) 25%, transparent 25%, transparent 50%, rgba(255,255,255,.05) 50%, rgba(255,255,255,.05) calc(50% + 1px), transparent calc(50% + 1px), transparent 75%, rgba(255,255,255,.04) 75%, rgba(255,255,255,.04) calc(75% + 1px), transparent calc(75% + 1px)),
    linear-gradient(to bottom, transparent 0%, transparent calc(33% - 1px), rgba(255,255,255,.05) calc(33% - 1px), rgba(255,255,255,.05) 33%, transparent 33%, transparent 66%, rgba(255,255,255,.04) 66%, rgba(255,255,255,.04) calc(66% + 1px), transparent calc(66% + 1px));
  opacity: .45;
}
.orbit-card__visual-glow {
  background:
    radial-gradient(circle at 72% 28%, var(--archive-accent-soft) 0%, transparent 28%),
    radial-gradient(circle at 18% 78%, rgba(255,255,255,.06) 0%, transparent 24%),
    linear-gradient(135deg, rgba(255,255,255,.08) 0%, transparent 34%);
  mix-blend-mode: soft-light;
  opacity: .28;
  filter: blur(12px) saturate(.76);
}
.orbit-card__visual-content {
  position: relative;
  z-index: 1;
  display: flex;
  height: 100%;
  min-height: inherit;
  flex-direction: column;
  justify-content: space-between;
  padding: .48rem .56rem;
}
.orbit-card__visual-kicker {
  font-size: .45rem;
  letter-spacing: .22em;
  text-transform: uppercase;
  color: rgba(244, 249, 245, .56);
}
.orbit-card__visual-stat {
  max-width: 6rem;
  font-family: var(--f-serif);
  font-size: 1rem;
  line-height: .95;
  font-weight: 500;
  color: var(--archive-accent);
  text-shadow: 0 6px 28px rgba(0,0,0,.18);
}
.orbit-card__hero {
  display: flex;
  align-items: flex-start;
  gap: .46rem;
}
.orbit-card__icon {
  font-size: .8rem; color: var(--teal); opacity: .82; flex-shrink: 0;
}
.orbit-card__title {
  font-family: var(--f-serif);
  font-size: .62rem;
  font-weight: 500;
  line-height: 1.18;
  color: rgba(255,255,255,.9);
}
.orbit-card__excerpt {
  font-size: .44rem;
  line-height: 1.42;
  color: rgba(237, 246, 240, .46);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.orbit-card__footer {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: .55rem;
  margin-top: auto;
}
.orbit-card__tags {
  display: flex;
  flex-wrap: wrap;
  gap: .22rem;
}
.orbit-card__tag {
  padding: .12rem .34rem;
  border-radius: 999px;
  border: 1px solid rgba(106,184,168,.14);
  background: rgba(106,184,168,.06);
  color: rgba(198,236,225,.62);
  font-size: .42rem;
  letter-spacing: .08em;
  text-transform: uppercase;
}
.orbit-card__stat {
  display: flex;
  align-items: baseline;
  gap: .32rem;
  white-space: nowrap;
}
.orbit-card__stat-num {
  font-family: var(--f-serif);
  font-size: .72rem;
  font-weight: 400;
  color: rgba(220,240,229,.82);
}
.orbit-card__stat-text {
  font-size: .38rem;
  color: rgba(224,238,229,.38);
  letter-spacing: .08em;
  text-transform: uppercase;
}

/* ─── Comet trail — 3-layer pure-CSS system ──────────────────────────────
   Layer structure (all inside .comet-trail container):
     element itself  → Layer 1: core sharp bright line
     ::before        → Layer 2: medium soft halo
     ::after         → Layer 3: outer diffuse glow + head dot
   No external PNG assets required.
─────────────────────────────────────────────────────────────────────────── */
.comet-trail {
  position: absolute;
  right: calc(100% + 2px);
  top: 50%;
  /* base size — actual visual is layered via pseudo-elements */
  width: var(--trail-length, 14rem);
  height: var(--trail-h, 3px);
  transform: translateY(-50%) rotate(var(--trail-tilt, 0deg)) scaleX(var(--trail-stretch, 1));
  transform-origin: center right;
  pointer-events: none;

  /* Layer 1: core line — sharp, fast, bright */
  background:
    linear-gradient(
      90deg,
      transparent 0%,
      rgba(127, 186, 152, 0.04) 12%,
      rgba(163, 216, 188, 0.16) 34%,
      rgba(214, 244, 229, 0.38) 72%,
      rgba(244, 251, 247, 0.62) 100%
    ),
    url('/effects/comet/three-lensflare0.png') center / 100% 100% no-repeat;
  border-radius: 999px;
  opacity: var(--trail-core-op, 0);
  filter: blur(var(--trail-blur, 1px)) saturate(1.1);
  mix-blend-mode: screen;
}

/* Layer 2: soft halo — wider, blurrier, lingers slightly longer */
.comet-trail::before {
  content: '';
  position: absolute;
  inset: 0;
  top: 50%;
  height: var(--trail-halo-h, 14px);
  transform: translateY(-50%);
  border-radius: 999px;
  background:
    linear-gradient(
      90deg,
      transparent 0%,
      rgba(120, 200, 165, 0.03) 10%,
      rgba(160, 225, 195, 0.10) 34%,
      rgba(190, 240, 215, 0.18) 68%,
      rgba(235, 252, 242, 0.30) 100%
    ),
    url('/effects/comet/three-lensflare0.png') center / 100% 100% no-repeat;
  opacity: var(--trail-halo-op, 0);
  filter: blur(var(--trail-halo-blur, 10px)) saturate(0.85);
  mix-blend-mode: screen;
}

/* Layer 3: head dot + outer diffuse ambient */
.comet-trail::after {
  content: '';
  position: absolute;
  right: calc(var(--head-size, 18px) * -0.5);
  top: 50%;
  width: var(--head-size, 18px);
  height: var(--head-size, 18px);
  transform: translate(50%, -50%);
  border-radius: 50%;
  /* pure radial — no PNG dependency */
  background:
    radial-gradient(
      circle,
      rgba(255, 255, 255, 0.96)  0%,
      rgba(210, 248, 228, 0.72) 22%,
      rgba(160, 225, 195, 0.34) 48%,
      rgba(100, 190, 155, 0.10) 72%,
      transparent 100%
    ),
    url('/effects/comet/three-disc.png') center / contain no-repeat;
  box-shadow:
    0 0 calc(var(--head-size, 18px) * 0.6)  calc(var(--head-size, 18px) * 0.15) rgba(180, 240, 210, 0.70),
    0 0 calc(var(--head-size, 18px) * 1.4)  calc(var(--head-size, 18px) * 0.30) rgba(130, 210, 175, 0.35),
    0 0 calc(var(--head-size, 18px) * 2.8)  calc(var(--head-size, 18px) * 0.50) rgba(80,  170, 135, 0.15);
  opacity: calc(var(--head-glow, 0.3) * (var(--trail-core-op, 0) * 0.8 + var(--trail-halo-op, 0) * 0.5 + 0.2));
  filter: blur(0.5px);
  mix-blend-mode: screen;
}

/* ── Left-entry mirror ─────────────────────────────────────────── */
.comet-trail--left {
  right: auto;
  left: calc(100% + 2px);
  transform-origin: center left;
  background:
    linear-gradient(
      270deg,
      transparent 0%,
      rgba(127, 186, 152, 0.04) 12%,
      rgba(163, 216, 188, 0.16) 34%,
      rgba(214, 244, 229, 0.38) 72%,
      rgba(244, 251, 247, 0.62) 100%
    ),
    url('/effects/comet/three-lensflare0.png') center / 100% 100% no-repeat;
}
.comet-trail--left::before {
  background:
    linear-gradient(
      270deg,
      transparent 0%,
      rgba(120, 200, 165, 0.03) 10%,
      rgba(160, 225, 195, 0.10) 34%,
      rgba(190, 240, 215, 0.18) 68%,
      rgba(235, 252, 242, 0.30) 100%
    ),
    url('/effects/comet/three-lensflare0.png') center / 100% 100% no-repeat;
}
.comet-trail--left::after {
  right: auto;
  left: calc(var(--head-size, 18px) * -0.5);
  transform: translate(-50%, -50%);
}

/* Detail panel — expands when card settles */
.comet-detail {
  grid-area: 1 / 1;
  position: relative;
  width: clamp(16rem, 22vw, 20rem);
  padding: 1rem 1.05rem 1.08rem;
  border-radius: .42rem;
  background:
    linear-gradient(180deg, rgba(27,39,27,.88) 0%, rgba(13,20,13,.9) 100%);
  border: 1px solid rgba(181,225,203,.12);
  backdrop-filter: blur(8px);
  box-shadow:
    0 10px 22px rgba(0,0,0,.18),
    inset 0 1px 0 rgba(255,255,255,.03);
  text-align: left;
  transition: opacity .24s ease, transform .54s cubic-bezier(.22,1,.36,1);
}
.comet-detail::before {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background:
    linear-gradient(112deg, rgba(255,255,255,.18) 0%, rgba(255,255,255,.02) 26%, transparent 46%),
    linear-gradient(180deg, rgba(228,245,233,.05) 0%, transparent 40%);
  opacity: .9;
  pointer-events: none;
}
.comet-detail__header {
  display: flex; align-items: flex-start; gap: .55rem; margin-bottom: .7rem;
}
.comet-detail__icon { font-size: 1.1rem; color: var(--teal); }
.comet-detail__heading { display: flex; flex-direction: column; gap: .18rem; }
.comet-detail__kicker {
  font-size: .52rem; letter-spacing: .18em; text-transform: uppercase;
  color: rgba(196,229,195,.42);
}
.comet-detail__title {
  font-family: var(--f-serif); font-size: 1.15rem; font-weight: 500;
  color: rgba(255,255,255,.92); line-height: 1.2;
}
.comet-detail__body {
  font-size: .78rem; line-height: 1.8; color: rgba(255,255,255,.56);
  margin-bottom: .8rem;
}
.comet-detail__evidence {
  display: flex; flex-direction: column; gap: .35rem;
  padding: .7rem .8rem; margin-bottom: .8rem;
  border-radius: .8rem;
  background: rgba(255,255,255,.03);
  border: 1px solid rgba(206,232,199,.08);
}
.comet-detail__evidence-item {
  font-size: .62rem; line-height: 1.6; color: rgba(242,248,240,.66);
}
.comet-detail__evidence-item::before {
  content: '·'; margin-right: .4rem; color: var(--teal); opacity: .5;
}
.comet-detail__tags { display: flex; flex-wrap: wrap; gap: .3rem; margin-bottom: .7rem; }
.comet-detail__tag {
  font-size: .54rem; letter-spacing: .10em; text-transform: uppercase;
  padding: .2rem .55rem; border-radius: 999px;
  color: rgba(106,184,168,.82); background: rgba(106,184,168,.08);
  border: 1px solid rgba(106,184,168,.16);
}
.comet-detail__stat {
  display: flex; align-items: baseline; gap: .45rem;
  padding-top: .65rem; border-top: 1px solid rgba(255,255,255,.06);
}
.comet-detail__stat-num {
  font-family: var(--f-serif); font-size: 1.2rem; font-weight: 300;
  color: var(--teal); letter-spacing: -.022em;
}
.comet-detail__stat-text {
  font-size: .62rem; color: rgba(255,255,255,.36); letter-spacing: .06em;
}

/* ══════════════════════════ PHASE 3 · FINALE ══════════════════════════ */

@keyframes finale-rise {
  from { opacity: 0; transform: translateY(28px); filter: blur(4px); }
  to   { opacity: 1; transform: translateY(0);    filter: blur(0);   }
}
@keyframes finale-card-in {
  from { opacity: 0; transform: translateY(24px) scale(.97); }
  to   { opacity: 1; transform: translateY(0)    scale(1);   }
}
@keyframes finale-shimmer {
  0%   { background-position: -200% center; }
  100% { background-position:  200% center; }
}

/* Orchard overlay canvas — peach/plum blossom growth, blended over 3D scene */
.orchard-canvas {
  position: fixed; inset: 0; z-index: 10;
  mix-blend-mode: screen;
  pointer-events: none;
  will-change: opacity;
}

/* Finale full-screen overlay */
.finale {
  position: sticky; top: 0;
  z-index: 120; height: 100vh;
  display: flex; flex-direction: column;
  overflow-y: auto; overflow-x: hidden;
  /* 禁用浏览器原生平滑，由 JS lerp 接管，避免双重缓动打架 */
  scroll-behavior: auto;
  -webkit-overflow-scrolling: touch;
  background:
    radial-gradient(ellipse 80% 60% at 50% 0%,   rgba(88,148,78,.12) 0%, transparent 70%),
    radial-gradient(ellipse 60% 50% at 80% 100%,  rgba(58,108,63,.08) 0%, transparent 65%),
    linear-gradient(170deg, #18231a 0%, #111a0f 40%, #0c1309 70%, #080f07 100%);
  opacity: 0; pointer-events: none;
  transition: opacity 2.4s cubic-bezier(.16,1,.3,1);
}
/* visible 时切换为 fixed，立刻铺满视口覆盖桃李过渡层和叙事背景
   内部滚动由 onWheel → finaleEl.scrollBy() 接管 */
.finale--visible {
  opacity: 1;
  pointer-events: all;
  position: fixed;
  inset: 0;
  height: 100vh;
}

.finale__canvas {
  position: absolute; inset: 0; width: 100%; height: 100%;
  pointer-events: none; z-index: 0;
}
.finale__glow {
  position: absolute; width: 65vw; height: 50vw;
  background: radial-gradient(ellipse, rgba(88,148,78,.10) 0%, rgba(58,108,63,.05) 50%, transparent 70%);
  top: 30%; left: 50%; transform: translate(-50%,-50%);
  pointer-events: none; z-index: 1; animation: glow-breathe 11s linear infinite;
}

/* Body wrapper — narrative__nav floats above as z-index:130, body starts below it */
.finale__body {
  position: relative; z-index: 2;
  width: 100%; max-width: 76rem; margin: 0 auto;
  padding: 0 3.2rem 6rem;
  display: flex; flex-direction: column;
}

/* Hero block — top padding clears the fixed nav bar height */
.finale__hero {
  padding-top: 7rem; padding-bottom: 3rem;
  opacity: 0;
}
.finale--visible .finale__hero {
  animation: finale-rise .9s cubic-bezier(.16,1,.3,1) .5s both;
}
.finale__eyebrow {
  font-size: .57rem; font-weight: 500; letter-spacing: .30em; text-transform: uppercase;
  color: rgba(106,184,168,.58); margin-bottom: 1.3rem;
}
.finale__headline {
  font-family: var(--f-serif); font-size: clamp(2.8rem,5.5vw,5.2rem);
  font-weight: 300; line-height: 1.08; letter-spacing: -.028em;
  color: rgba(255,255,255,.94); margin-bottom: 1.5rem;
}
.finale__headline em {
  font-style: italic;
  background: linear-gradient(120deg, var(--g-mist) 0%, rgba(106,184,168,.92) 60%, var(--cream) 100%);
  -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent;
}
.finale__sub {
  font-family: var(--f-serif); font-style: italic;
  font-size: clamp(.84rem,1.2vw,.98rem); line-height: 1.95;
  color: rgba(255,255,255,.36); max-width: 50rem;
}
.finale__sub em { font-style: normal; color: rgba(255,255,255,.64); }

/* Stats bar — flat flex (stat + divider alternating), no inner wrapper div needed */
.finale__stats {
  display: flex; align-items: stretch;
  width: 100%; margin-bottom: 1rem;
  border: 1px solid rgba(255,255,255,.07); border-radius: 1.3rem; overflow: hidden;
  background: rgba(255,255,255,.016);
  opacity: 0;
}
.finale--visible .finale__stats {
  animation: finale-rise .8s cubic-bezier(.16,1,.3,1) .75s both;
}
.finale__stat {
  flex: 1; padding: 1.4rem 1.5rem; display: flex; flex-direction: column; gap: .35rem;
  transition: background .25s; min-width: 0;
}
.finale__stat:hover { background: rgba(255,255,255,.025); }
.finale__stat-num {
  font-family: var(--f-serif); font-size: clamp(1.5rem,2.6vw,2.2rem);
  font-weight: 300; letter-spacing: -.02em;
  background: linear-gradient(135deg, var(--cream) 0%, var(--teal) 100%);
  -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent;
}
.finale__stat-num sup { font-size: .52em; }
.finale__stat-label {
  font-size: .56rem; letter-spacing: .14em; text-transform: uppercase;
  color: rgba(255,255,255,.26); line-height: 1.4;
}
.finale__stat-divider {
  width: 1px; flex-shrink: 0; align-self: stretch;
  background: rgba(255,255,255,.07); margin: .8rem 0;
}
.finale__stat-note {
  font-size: .54rem; color: rgba(255,255,255,.18); margin-top: .1rem;
}

/* Section label */
.finale__section-label {
  font-size: .55rem; letter-spacing: .28em; text-transform: uppercase;
  color: rgba(255,255,255,.22); margin-bottom: 1.1rem; margin-top: 2.8rem;
  opacity: 0;
}
.finale--visible .finale__section-label {
  animation: finale-rise .6s cubic-bezier(.16,1,.3,1) 1.0s both;
}

/* Feature matrix — 4 columns */
.finale__feature-matrix {
  display: grid; grid-template-columns: repeat(4, 1fr);
  border: 1px solid rgba(255,255,255,.07); border-radius: 1.4rem; overflow: hidden;
  width: 100%; margin-bottom: 0;
  opacity: 0;
}
.finale--visible .finale__feature-matrix {
  animation: finale-rise .85s cubic-bezier(.16,1,.3,1) 1.1s both;
}
.fmat-card {
  position: relative; display: flex; flex-direction: column; gap: .55rem;
  padding: 1.6rem 1.5rem;
  background: rgba(255,255,255,.018);
  text-align: left; transition: background .22s;
  animation: finale-card-in .65s cubic-bezier(.16,1,.3,1) both;
  animation-delay: calc(var(--fi, 0) * 60ms + 1.1s);
}
.fmat-card:hover { background: rgba(255,255,255,.036); }
.fmat-card + .fmat-card { border-left: 1px solid rgba(255,255,255,.06); }
.fmat-card__head {
  display: flex; align-items: center; gap: .7rem; margin-bottom: .2rem;
}
.fmat-card__icon {
  font-size: 1.15rem; line-height: 1; flex-shrink: 0;
  filter: drop-shadow(0 0 6px rgba(106,184,168,.30));
}
.fmat-card__title {
  font-size: .82rem; font-weight: 500; color: rgba(255,255,255,.86); letter-spacing: .01em;
}
.fmat-card__desc {
  font-size: .65rem; line-height: 1.72; color: rgba(255,255,255,.34);
}
.fmat-card__tags { display: flex; flex-wrap: wrap; gap: .28rem; margin-top: .3rem; }
.fmat-card__tag {
  font-size: .50rem; letter-spacing: .10em; text-transform: uppercase;
  padding: .16rem .5rem; border-radius: 999px;
  color: rgba(106,184,168,.62); background: rgba(106,184,168,.06);
  border: 1px solid rgba(106,184,168,.12);
}

/* Steps / milestones */
.finale__steps {
  display: flex;
  border: 1px solid rgba(255,255,255,.07); border-radius: 1.4rem; overflow: hidden;
  width: 100%; margin-bottom: 0;
  opacity: 0;
}
.finale--visible .finale__steps {
  animation: finale-rise .8s cubic-bezier(.16,1,.3,1) 1.55s both;
}
.fstep {
  flex: 1; padding: 1.9rem 1.8rem;
  background: rgba(255,255,255,.018);
  position: relative; display: flex; flex-direction: column; gap: .5rem;
  transition: background .22s;
}
.fstep:hover { background: rgba(255,255,255,.032); }
.fstep + .fstep { border-left: 1px solid rgba(255,255,255,.06); }
.fstep__index {
  font-family: var(--f-serif); font-size: 2.4rem; font-weight: 300; line-height: 1;
  letter-spacing: -.04em;
  background: linear-gradient(135deg, rgba(106,184,168,.50) 0%, rgba(106,184,168,.14) 100%);
  -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent;
  margin-bottom: .4rem;
}
.fstep__body { display: flex; flex-direction: column; gap: .4rem; }
.fstep__title {
  font-size: .84rem; font-weight: 500; color: rgba(255,255,255,.84); letter-spacing: .01em;
}
.fstep__body-text {
  font-size: .65rem; line-height: 1.76; color: rgba(255,255,255,.34);
}
.fstep__arrow {
  position: absolute; right: -.8rem; top: 50%; transform: translateY(-50%);
  width: 1.6rem; height: 1.6rem; z-index: 2;
  background: rgba(12,19,9,.9); border: 1px solid rgba(255,255,255,.08);
  border-radius: 50%; display: flex; align-items: center; justify-content: center;
  font-size: .55rem; color: rgba(255,255,255,.28);
}

/* Integration chips row */
.finale__integrations-row {
  display: flex; flex-wrap: wrap; gap: .45rem;
  margin-bottom: 0; width: 100%;
  opacity: 0;
}
.finale--visible .finale__integrations-row {
  animation: finale-rise .75s cubic-bezier(.16,1,.3,1) 1.85s both;
}
.finale__chip {
  font-size: .62rem; font-weight: 500; letter-spacing: .05em;
  padding: .32rem .88rem; border-radius: 999px;
  color: rgba(255,255,255,.44); background: rgba(255,255,255,.04);
  border: 1px solid rgba(255,255,255,.09); transition: all .22s;
  cursor: default;
}
.finale__chip:hover {
  color: rgba(255,255,255,.72); background: rgba(255,255,255,.08);
  border-color: rgba(255,255,255,.16);
}

/* Quote */
.finale__quote {
  padding: 1.6rem 2.2rem;
  border-left: 2px solid rgba(106,184,168,.28); text-align: left;
  background: rgba(106,184,168,.025); border-radius: 0 .8rem .8rem 0;
  margin-top: 2.8rem;
  opacity: 0;
}
.finale--visible .finale__quote {
  animation: finale-rise .75s cubic-bezier(.16,1,.3,1) 2.1s both;
}
.finale__quote p {
  font-family: var(--f-serif); font-size: clamp(.88rem,1.2vw,1.02rem);
  font-style: italic; line-height: 1.82; color: rgba(255,255,255,.46); margin-bottom: .55rem;
}
.finale__quote cite {
  font-size: .56rem; letter-spacing: .22em; text-transform: uppercase;
  color: rgba(255,255,255,.20); font-style: normal;
}

/* CTA group */
.finale__cta-group {
  display: flex; flex-wrap: wrap; align-items: center; gap: .8rem;
  margin-top: 3.2rem;
  opacity: 0;
}
.finale--visible .finale__cta-group {
  animation: finale-rise .8s cubic-bezier(.16,1,.3,1) 2.3s both;
}
.finale__cta {
  display: inline-flex; align-items: center; gap: .5rem;
  border: none; border-radius: 999px; cursor: pointer;
  font-family: var(--f-sans); font-size: .8rem; font-weight: 500;
  letter-spacing: .04em; transition: all .25s var(--ease-expo);
}
/* Primary variant — used in topbar (compact) and CTA group (with --lg) */
.finale__cta--primary {
  padding: .7rem 1.6rem; font-size: .78rem;
  color: #0c1309;
  background: linear-gradient(120deg, var(--cream) 0%, var(--teal) 100%);
  box-shadow: 0 4px 18px rgba(106,184,168,.22);
}
.finale__cta--primary:hover {
  transform: translateY(-1px);
  box-shadow: 0 8px 28px rgba(106,184,168,.36);
}
/* Large override — stacks on top of --primary or --ghost in the CTA group */
.finale__cta--lg {
  padding: 1rem 2.6rem; font-size: .88rem;
  color: #0c1309;
  background: linear-gradient(120deg, var(--cream) 0%, var(--teal) 100%);
  box-shadow: 0 8px 32px rgba(106,184,168,.28);
}
.finale__cta--lg:hover {
  transform: translateY(-2px);
  box-shadow: 0 14px 48px rgba(106,184,168,.40);
}
.finale__cta--ghost {
  padding: .68rem 1.4rem; color: rgba(255,255,255,.62);
  background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.11);
  font-size: .76rem;
}
.finale__cta--ghost:hover {
  background: rgba(255,255,255,.09); color: rgba(255,255,255,.90);
  border-color: rgba(255,255,255,.22);
}
/* --ghost --lg: larger variant used in CTA group */
.finale__cta--ghost.finale__cta--lg {
  padding: 1rem 2.2rem; font-size: .88rem; color: rgba(255,255,255,.68);
}
.finale__cta--text {
  padding: .6rem 1rem; color: rgba(255,255,255,.30);
  background: none; font-size: .72rem;
}
.finale__cta--text:hover { color: rgba(255,255,255,.60); }

/* Footer */
.finale__footer {
  width: 100%; text-align: center; padding: 1.8rem 2rem 2.4rem;
  font-size: .55rem; letter-spacing: .18em; color: rgba(255,255,255,.14);
  text-transform: uppercase; display: flex; align-items: center; justify-content: center;
  gap: 0; flex-wrap: wrap; border-top: 1px solid rgba(255,255,255,.05);
}
.finale__footer-sep { margin: 0 .7rem; color: rgba(255,255,255,.08); }

/* ══════════════════════════ RESPONSIVE ══════════════════════════ */
@media (max-width: 1100px) {
  .narrative__hud { left: 1.6rem; max-width: 19rem; }
  .chapter-copy__headline { font-size: clamp(1.35rem, 3.5vw, 2.1rem); }
  .orbit-stage { perspective: 660px; perspective-origin: 38% 45%; }
  .orbit-card { width: clamp(8.5rem, 13vw, 11rem); }
  .comet-detail { width: clamp(15rem, 21vw, 18rem); }
}
@media (max-width: 1200px) {
  .finale__feature-matrix { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 1100px) {
  .narrative__hud { left: 1.6rem; max-width: 19rem; }
  .chapter-copy__headline { font-size: clamp(1.35rem, 3.5vw, 2.1rem); }
  .orbit-stage { perspective: 660px; perspective-origin: 38% 45%; }
  .orbit-card { width: clamp(8.5rem, 13vw, 11rem); }
  .comet-detail { width: clamp(15rem, 21vw, 18rem); }
}
@media (max-width: 860px) {
  .finale__feature-matrix { grid-template-columns: repeat(2, 1fr); }
  .finale__steps { flex-direction: column; }
  .fstep__arrow { display: none; }
  .narrative__hud { left: 1.2rem; max-width: 17rem; }
  .opening__brand-sub { display: none; }
  .orbit-stage { perspective: 620px; perspective-origin: 46% 45%; }
  .orbit-card { width: min(34vw, 9.5rem); min-height: 5.6rem; }
  .comet-detail { width: min(58vw, 17rem); }
}
@media (max-width: 640px) {
  .opening__headline { font-size: clamp(2.4rem, 10vw, 4rem); }
  .opening__nav { padding: 1rem 1.2rem; }
  .opening__stats { gap: 1.6rem; }
  .narrative__nav { padding: .8rem 1rem; gap: .6rem; }
  .narrative__nav-right .narrative__chapter-badge { display: none; }
  .narrative__hud {
    left: 1rem; right: 1rem; top: auto; bottom: 7.5rem;
    transform: none; max-width: none;
  }
  .chapter-copy__headline { font-size: clamp(1.25rem, 5.5vw, 1.8rem); }
  .narrative__dots { display: none; }
  .narrative__watermark-month { font-size: clamp(3.5rem, 20vw, 6rem); }
  .chapter-card-cloud { display: none; }
  .orbit-stage { perspective: 560px; perspective-origin: 50% 45%; }
  .orbit-card { width: min(42vw, 9rem); }
  .comet-detail { width: min(70vw, 16rem); }
  .finale__feature-matrix { grid-template-columns: 1fr; }
  .finale__cta-group { flex-direction: column; align-items: stretch; }
  .finale__hero { padding: 3.5rem 1.6rem 2rem; }
  .finale__body { padding: 0 1.6rem 4rem; }
  .finale__stats { padding: 0 1.6rem; }
  .finale__topbar { padding: .9rem 1.4rem; }
  .finale__stats { flex-wrap: wrap; }
  .finale__stat { min-width: 40%; }
  .finale__stat-divider { display: none; }
}
@media (prefers-reduced-motion: reduce) {
  .opening__glow, .opening__branch, .opening__invite-ring,
  .narrative__scroll-pip, .meteor, .finale__glow { animation: none !important; }
  .chapter-slide-enter-active,
  .chapter-slide-leave-active,
  .detail-pop-enter-active,
  .detail-pop-leave-active { transition-duration: 0.01ms !important; }
}
</style>
