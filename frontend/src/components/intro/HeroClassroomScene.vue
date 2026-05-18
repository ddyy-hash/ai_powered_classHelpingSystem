<template>
  <div ref="shellEl" class="scene" :style="sceneSeasonStyle">
    <canvas ref="canvasEl" class="scene__canvas"></canvas>
    <div class="scene__vignette" aria-hidden="true"></div>
    <div class="scene__mist scene__mist--l" aria-hidden="true"></div>
    <div class="scene__mist scene__mist--r" aria-hidden="true"></div>
    <div class="scene__aurora" aria-hidden="true"></div>
    
    <!-- DOM Overlay for Active Feature — Cinematic HUD -->
    <div class="hud-overlay-container">

      <!-- ═══ 桃李花枝 · 全屏装饰层 ═══
           纯边框点缀，完美展示植物的生长，开花结果，消亡，的整个过程和季节配色对应 -->
      <svg
        class="scene-vine"
        :style="vineVars"
        viewBox="0 0 1000 600"
        preserveAspectRatio="none"
        fill="none"
        aria-hidden="true"
      >
        <!-- 沿左侧、顶部、右侧、底部边缘绘制主干和叶片、花果 -->

        <!-- 左上角向右蜿蜒 -->
        <path class="v-stem v-stem--trunk" pathLength="1"
          d="M -10,-10 C 60,30 160,-15 280,25 C 380,55 480,-10 520,10" />
        <path class="v-stem v-stem--grow" pathLength="1"
          d="M -10,-10 C 40,40 120,-10 200,35 C 280,75 350,5 420,20" />
        
        <!-- 右上角向左蜿蜒 -->
        <path class="v-stem v-stem--trunk" pathLength="1"
          d="M 1010,-10 C 940,30 840,-15 720,25 C 620,55 520,-10 480,10" />
        <path class="v-stem v-stem--grow" pathLength="1"
          d="M 1010,-10 C 960,40 880,-10 800,35 C 720,75 650,5 580,20" />

        <!-- 左下角向右蜿蜒 -->
        <path class="v-stem v-stem--trunk" pathLength="1"
          d="M -10,610 C 60,570 160,615 280,575 C 380,545 480,610 520,590" />
        <path class="v-stem v-stem--grow" pathLength="1"
          d="M -10,610 C 40,560 120,610 200,565 C 280,525 350,595 420,580" />

        <!-- 右下角向左蜿蜒 -->
        <path class="v-stem v-stem--trunk" pathLength="1"
          d="M 1010,610 C 940,570 840,615 720,575 C 620,545 520,610 480,590" />
        <path class="v-stem v-stem--grow" pathLength="1"
          d="M 1010,610 C 960,560 880,610 800,565 C 720,525 650,595 580,580" />

        <!-- 左侧向下蜿蜒 -->
        <path class="v-stem v-stem--b1" pathLength="1" style="--bd:0.2"
          d="M -10,-10 C 35,60 -15,160 25,280 C 55,380 -10,480 10,520" />
        <path class="v-stem v-stem--b2" pathLength="1" style="--bd:0.4"
          d="M -10,610 C 35,540 -15,440 25,320 C 55,220 -10,120 10,80" />

        <!-- 右侧向下蜿蜒 -->
        <path class="v-stem v-stem--b1" pathLength="1" style="--bd:0.2"
          d="M 1010,-10 C 965,60 1015,160 975,280 C 945,380 1010,480 990,520" />
        <path class="v-stem v-stem--b2" pathLength="1" style="--bd:0.4"
          d="M 1010,610 C 965,540 1015,440 975,320 C 945,220 1010,120 990,80" />

        <!-- 卷须 (增加有机感) -->
        <path class="v-tendril" pathLength="1" style="--td:0.4" d="M 280,25 C 300,10 310,40 320,20" />
        <path class="v-tendril" pathLength="1" style="--td:0.5" d="M 720,25 C 700,10 690,40 680,20" />
        <path class="v-tendril" pathLength="1" style="--td:0.3" d="M 280,575 C 300,590 310,560 320,580" />
        <path class="v-tendril" pathLength="1" style="--td:0.6" d="M 720,575 C 700,590 690,560 680,580" />
        <path class="v-tendril" pathLength="1" style="--td:0.5" d="M 25,280 C 10,300 40,310 20,320" />
        <path class="v-tendril" pathLength="1" style="--td:0.6" d="M 975,280 C 990,300 960,310 980,320" />

        <!-- 叶片 (贴合蜿蜒曲线) -->
        <g transform="rotate(25, 120, 10)"><ellipse class="v-leaf" cx="120" cy="10" rx="12" ry="5" style="--li:0"/></g>
        <g transform="rotate(-15, 250, 20)"><ellipse class="v-leaf" cx="250" cy="20" rx="14" ry="6" style="--li:1"/></g>
        <g transform="rotate(-25, 880, 10)"><ellipse class="v-leaf" cx="880" cy="10" rx="13" ry="5.5" style="--li:2"/></g>
        <g transform="rotate(10, 750, 20)"><ellipse class="v-leaf" cx="750" cy="20" rx="12" ry="5" style="--li:3"/></g>

        <g transform="rotate(-25, 120, 590)"><ellipse class="v-leaf" cx="120" cy="590" rx="13" ry="5.5" style="--li:4"/></g>
        <g transform="rotate(15, 250, 580)"><ellipse class="v-leaf" cx="250" cy="580" rx="12" ry="5" style="--li:0"/></g>
        <g transform="rotate(25, 880, 590)"><ellipse class="v-leaf" cx="880" cy="590" rx="14" ry="6" style="--li:1"/></g>
        <g transform="rotate(-10, 750, 580)"><ellipse class="v-leaf" cx="750" cy="580" rx="12" ry="5" style="--li:2"/></g>

        <g transform="rotate(65, 15, 150)"><ellipse class="v-leaf" cx="15" cy="150" rx="12" ry="5" style="--li:3"/></g>
        <g transform="rotate(-65, 20, 350)"><ellipse class="v-leaf" cx="20" cy="350" rx="13" ry="5.5" style="--li:4"/></g>
        <g transform="rotate(-65, 985, 150)"><ellipse class="v-leaf" cx="985" cy="150" rx="12" ry="5" style="--li:0"/></g>
        <g transform="rotate(65, 980, 350)"><ellipse class="v-leaf" cx="980" cy="350" rx="14" ry="6" style="--li:1"/></g>

        <!-- 花朵 (春季桃花) 贴合曲线节点 -->
        <g class="v-blossom v-blossom--scene" style="--bi:0" transform="translate(180, 20) scale(0.8)">
          <circle class="v-blossom-halo" r="20"/>
          <g class="v-blossom-petals" transform="rotate(15)">
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(72)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(144)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(216)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(288)"/>
          </g>
          <circle class="v-blossom-core" r="3"/>
        </g>
        <g class="v-blossom v-blossom--scene" style="--bi:1" transform="translate(820, 20) scale(0.85)">
          <circle class="v-blossom-halo" r="20"/>
          <g class="v-blossom-petals" transform="rotate(-20)">
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(72)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(144)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(216)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(288)"/>
          </g>
          <circle class="v-blossom-core" r="3"/>
        </g>
        <g class="v-blossom v-blossom--scene" style="--bi:2" transform="translate(180, 580) scale(0.7)">
          <circle class="v-blossom-halo" r="20"/>
          <g class="v-blossom-petals" transform="rotate(45)">
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(72)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(144)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(216)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(288)"/>
          </g>
          <circle class="v-blossom-core" r="3"/>
        </g>
        <g class="v-blossom v-blossom--scene" style="--bi:3" transform="translate(820, 580) scale(0.9)">
          <circle class="v-blossom-halo" r="20"/>
          <g class="v-blossom-petals" transform="rotate(-30)">
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(72)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(144)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(216)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(288)"/>
          </g>
          <circle class="v-blossom-core" r="3"/>
        </g>

        <g class="v-blossom v-blossom--scene" style="--bi:4" transform="translate(20, 220) scale(0.75)">
          <circle class="v-blossom-halo" r="20"/>
          <g class="v-blossom-petals" transform="rotate(80)">
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(72)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(144)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(216)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(288)"/>
          </g>
          <circle class="v-blossom-core" r="3"/>
        </g>
        <g class="v-blossom v-blossom--scene" style="--bi:5" transform="translate(980, 220) scale(0.75)">
          <circle class="v-blossom-halo" r="20"/>
          <g class="v-blossom-petals" transform="rotate(-60)">
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(72)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(144)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(216)"/>
            <ellipse class="v-blossom-petal" cx="0" cy="-7.5" rx="4" ry="7.5" transform="rotate(288)"/>
          </g>
          <circle class="v-blossom-core" r="3"/>
        </g>

        <!-- 夏季繁花 -->
        <g class="v-flower" transform="translate(280,25)">
          <circle class="v-flower-halo" r="20"/><circle class="v-flower-petal" r="8"/><circle class="v-flower-core" r="2.5"/>
        </g>
        <g class="v-flower" transform="translate(720,25)">
          <circle class="v-flower-halo" r="18"/><circle class="v-flower-petal" r="7"/><circle class="v-flower-core" r="2"/>
        </g>
        <g class="v-flower" transform="translate(280,575)">
          <circle class="v-flower-halo" r="22"/><circle class="v-flower-petal" r="9"/><circle class="v-flower-core" r="3"/>
        </g>
        <g class="v-flower" transform="translate(720,575)">
          <circle class="v-flower-halo" r="20"/><circle class="v-flower-petal" r="8"/><circle class="v-flower-core" r="2.5"/>
        </g>

        <!-- 秋季果实 -->
        <circle class="v-fruit" cx="280" cy="25" r="6"/>
        <circle class="v-fruit" cx="720" cy="25" r="6"/>
        <circle class="v-fruit" cx="280" cy="575" r="5.5"/>
        <circle class="v-fruit" cx="720" cy="575" r="6.5"/>
        <circle class="v-fruit" cx="25" cy="280" r="5"/>
        <circle class="v-fruit" cx="975" cy="280" r="5"/>
      </svg>


      <Transition name="hud-switch" mode="out-in">
        <div
          v-if="activeOverlayCard"
          :key="activeOverlayCard.id"
          class="hud-overlay"
          :style="activeOverlayStyle"
        >
          <!-- 左侧竖线：绘制动画 -->
          <div class="hud-rail" aria-hidden="true">
            <div class="hud-rail-line"></div>
            <div class="hud-rail-dot"></div>
          </div>

          <!-- 扫描光束 -->
          <div class="hud-scan" aria-hidden="true"></div>

          <!-- ═══ 四季藤蔓 ═══
               纯 HUD 边框点缀，展现生命周期 -->
          <svg
            class="hud-vine"
            :style="vineVars"
            viewBox="0 0 460 380"
            fill="none"
            aria-hidden="true"
          >
            <!-- 左边缘 -->
            <path class="v-stem v-stem--main" pathLength="1" d="M0,380 L0,0" />
            <!-- 上边缘 -->
            <path class="v-stem v-stem--top" pathLength="1" d="M0,0 L460,0" />
            <!-- 下边缘 -->
            <path class="v-stem v-stem--right" pathLength="1" d="M0,380 L460,380" />

            <!-- 卷须 (分布在边缘) -->
            <path class="v-tendril" style="--td:0" d="M0,190 C10,185 15,195 20,190" pathLength="1" />
            <path class="v-tendril" style="--td:1" d="M230,0 C235,10 245,5 240,15" pathLength="1" />
            <path class="v-tendril" style="--td:2" d="M230,380 C235,370 245,375 240,365" pathLength="1" />

            <!-- 叶片 -->
            <g transform="rotate(25, 0, 95)"><ellipse class="v-leaf" cx="0" cy="95" rx="10" ry="4.5" style="--li:0" /></g>
            <g transform="rotate(-25, 0, 285)"><ellipse class="v-leaf" cx="0" cy="285" rx="11" ry="5" style="--li:1" /></g>
            <g transform="rotate(15, 115, 0)"><ellipse class="v-leaf" cx="115" cy="0" rx="11" ry="5" style="--li:2" /></g>
            <g transform="rotate(-15, 345, 0)"><ellipse class="v-leaf" cx="345" cy="0" rx="10" ry="4.5" style="--li:3" /></g>
            <g transform="rotate(-15, 115, 380)"><ellipse class="v-leaf" cx="115" cy="380" rx="10" ry="4.5" style="--li:4" /></g>
            <g transform="rotate(15, 345, 380)"><ellipse class="v-leaf" cx="345" cy="380" rx="11" ry="5" style="--li:5" /></g>

            <!-- 花朵 (简化版) -->
            <g class="v-flower" style="--fi:0" transform="translate(0, 190)">
              <circle class="v-flower-halo" r="12" />
              <circle class="v-flower-petal" r="5.5" />
              <circle class="v-flower-core" r="2" />
            </g>
            <g class="v-flower" style="--fi:1" transform="translate(230, 0)">
              <circle class="v-flower-halo" r="14" />
              <circle class="v-flower-petal" r="6" />
              <circle class="v-flower-core" r="2.2" />
            </g>
            <g class="v-flower" style="--fi:2" transform="translate(230, 380)">
              <circle class="v-flower-halo" r="11" />
              <circle class="v-flower-petal" r="5" />
              <circle class="v-flower-core" r="1.8" />
            </g>

            <!-- 果实 -->
            <circle class="v-fruit" cx="0" cy="95" r="5.5" style="--fri:0" />
            <circle class="v-fruit" cx="345" cy="0" r="6" style="--fri:1" />
            <circle class="v-fruit" cx="115" cy="380" r="5" style="--fri:2" />
          </svg>

          <!-- 内容区 -->
          <div class="hud-body">

            <!-- ① 序号 + 标签 -->
            <div class="hud-meta" style="--seq:0">
              <span class="hud-seq">✦</span>
              <div class="hud-tags">
                <span
                  class="hud-tag"
                  v-for="(tag, ti) in (activeOverlayCard.tags || []).slice(0, 2)"
                  :key="tag"
                  :style="{ '--ti': ti }"
                >{{ tag }}</span>
              </div>
            </div>

            <!-- ② 主标题 —— 电影感放大入场 -->
            <h2 class="hud-title" style="--seq:1">{{ activeOverlayCard.title }}</h2>

            <!-- ③ 装饰分隔线 —— 线从中心展开 -->
            <div class="hud-divider" style="--seq:2" aria-hidden="true">
              <span class="hud-divider-wing"></span>
              <span class="hud-divider-gem">◈</span>
              <span class="hud-divider-wing hud-divider-wing--r"></span>
            </div>

            <!-- ④ 描述文字 —— 逐行浮现 -->
            <p class="hud-detail" style="--seq:3">{{ activeOverlayCard.detail }}</p>

            <!-- ⑤ 核心数据 —— 数字爆破入场 -->
            <div class="hud-stat" style="--seq:4">
              <span class="hud-stat-num">{{ activeOverlayCard.stat.num }}</span>
              <div class="hud-stat-right">
                <span class="hud-stat-label">{{ activeOverlayCard.stat.text }}</span>
                <span class="hud-stat-icon">{{ activeOverlayCard.icon }}</span>
              </div>
              <!-- 数字底部光晕 -->
              <div class="hud-stat-glow" aria-hidden="true"></div>
            </div>

          </div><!-- /hud-body -->
        </div>
      </Transition>
    </div>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as THREE from 'three'
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js'
import {
  resolveIntroSceneTarget,
  resolveStatueProgressRotation,
} from '@/utils/introSceneMath.js'
import { resolvePaperOrbitOverlayCard } from '@/utils/introStorytelling.js'

const props = defineProps({
  progress:   { type: Number,  default: 0 },
  sceneFocus: { type: String,  default: 'arrival' },
  paperCards: { type: Array,   default: () => [] },
  scrollVelocity: { type: Number, default: 0 },
  paused:     { type: Boolean, default: false },
})

const shellEl  = ref(null)
const canvasEl = ref(null)

let renderer, scene, camera
let frameId = 0
let resizeObserver
let reducedMotion = false
let clock = { t: 0, lastFrame: 0 }

const nodes = {
  model: null, wrap: null,
  orbitRings: [],
  paperOrbit: null,
  paperCards: new Map(),
  petals: null,
  dust: null,
  bloomRings: [],
  coreGlow: null,
}

import { computed } from 'vue'

/* ════════ VINE — 四季生命系统 ════════
   progress 0→1 对应 春→夏→秋→冬
   用真实 RGB 插值实现精准四季色变 */

// 多点 RGB 线性插值
function seasonLerp(p, stops) {
  for (let i = 0; i < stops.length - 1; i++) {
    if (p <= stops[i + 1][0]) {
      const t = Math.max(0, Math.min(1, (p - stops[i][0]) / (stops[i + 1][0] - stops[i][0])))
      const s = t * t * (3 - 2 * t) // smoothstep
      return [
        Math.round(stops[i][1] + (stops[i + 1][1] - stops[i][1]) * s),
        Math.round(stops[i][2] + (stops[i + 1][2] - stops[i][2]) * s),
        Math.round(stops[i][3] + (stops[i + 1][3] - stops[i][3]) * s),
      ]
    }
  }
  const last = stops[stops.length - 1]
  return [last[1], last[2], last[3]]
}

const vineLife = computed(() => {
  const p = props.progress
  const ss = (lo, hi, v) => {
    const t = Math.max(0, Math.min(1, (v - lo) / (hi - lo)))
    return t * t * (3 - 2 * t)
  }
  // 8 阶生命周期：主干→延伸→分枝→细枝→卷须→叶→花→果→枯→霜
  return {
    trunk:    ss(0.00, 0.06, p),                            // 最粗主干率先探出
    grow:     ss(0.04, 0.14, p),                            // 主干继续延伸
    branch:   ss(0.08, 0.20, p),                            // 二级分枝分出
    spray:    ss(0.13, 0.24, p),                            // 三级细枝蔓延
    tendril:  ss(0.18, 0.28, p),                            // 卷须轻探，末端微卷
    leaf:     ss(0.22, 0.35, p) * (1 - ss(0.68, 0.82, p)), // 叶片展开→秋落
    blossom:  ss(0.28, 0.42, p) * (1 - ss(0.46, 0.56, p)), // 春花开→谢
    bloom:    ss(0.44, 0.56, p) * (1 - ss(0.64, 0.75, p)), // 夏繁花
    fruit:    ss(0.60, 0.72, p) * (1 - ss(0.84, 0.94, p)), // 秋果
    bare:     ss(0.78, 0.92, p),                            // 冬枯
    fade:     ss(0.93, 1.00, p),                            // 霜消
  }
})

const vineVars = computed(() => {
  const v = vineLife.value
  const p = props.progress

  // 叶色：春嫩 → 夏浓 → 秋金 → 冬枯 → 霜白
  const lc = seasonLerp(p, [
    [0.00, 170, 220, 142],   // 春·嫩绿
    [0.18, 118, 188, 92],    // 春末·翠绿
    [0.38, 78,  162, 65],    // 夏末·浓绿
    [0.48, 185, 178, 52],    // 初秋·金黄
    [0.58, 218, 148, 38],    // 深秋·琥珀
    [0.65, 195, 108, 44],    // 晚秋·赤褐
    [0.76, 155, 128, 105],   // 冬·灰褐
    [0.90, 162, 150, 138],   // 深冬·灰
    [1.00, 175, 168, 160],   // 霜·灰白枯
  ])

  const sc = seasonLerp(p, [
    [0.00, 195, 170, 138],  // 春·暖木色（screen 下更亮）
    [0.18, 178, 152, 115],
    [0.38, 155, 132, 100],
    [0.54, 185, 148, 85],
    [0.65, 162, 138, 108],
    [0.84, 168, 160, 148],
    [1.00, 182, 176, 168],
  ])

  const fc = seasonLerp(p, [
    [0.00, 252, 192, 205],   // 春·樱花粉
    [0.18, 255, 250, 235],   // 夏·奶白
    [0.38, 240, 222, 195],   // 夏末·米白
    [0.50, 245, 230, 210],   // 秋·暖白（隐约）
  ])

  const frc = seasonLerp(p, [
    [0.35, 148, 198, 112],   // 未熟·青绿
    [0.48, 232, 168, 42],    // 熟果·金橙
    [0.60, 205, 115, 38],    // 深秋果·赤橙
    [0.76, 168, 148, 122],   // 冬·褪色枯果
    [0.90, 155, 150, 142],   // 霜·近灰
  ])

  return {
    '--v-trunk':    v.trunk,
    '--v-grow':     v.grow,
    '--v-branch':   v.branch,
    '--v-spray':    v.spray,
    '--v-tendril':  v.tendril,
    '--v-leaf':     v.leaf,
    '--v-blossom':  v.blossom,
    '--v-bloom':    v.bloom,
    '--v-fruit':    v.fruit,
    '--v-bare':     v.bare,
    '--v-fade':     v.fade,
    '--v-leaf-rgb':   `${lc[0]},${lc[1]},${lc[2]}`,
    '--v-stem-rgb':   `${sc[0]},${sc[1]},${sc[2]}`,
    '--v-flower-rgb': `${fc[0]},${fc[1]},${fc[2]}`,
    '--v-fruit-rgb':  `${frc[0]},${frc[1]},${frc[2]}`,
  }
})

/* ════════ SCENE SEASON BACKGROUND ════════
   春 0–0.18 / 夏 0.18–0.38 / 秋 0.38–0.65 / 冬 0.65–0.84 / 霜 0.84–1.0 */
const sceneSeasonStyle = computed(() => {
  const p = props.progress

  const g1 = seasonLerp(p, [
    [0.00, 72,  98,  68],    // 春·苍绿
    [0.18, 58,  92,  50],    // 春末·翠绿
    [0.38, 46,  84,  38],    // 夏末·浓绿
    [0.50, 90,  82,  46],    // 初秋·暖金
    [0.65, 52,  58,  70],    // 冬·钢蓝
    [0.76, 56,  60,  68],    // 深冬·灰蓝
    [0.84, 64,  67,  72],    // 霜前·蓝灰
    [1.00, 86,  88,  92],    // 霜·灰白
  ])
  const g2 = seasonLerp(p, [
    [0.00, 52,  74,  54],
    [0.18, 40,  64,  36],
    [0.38, 32,  56,  28],
    [0.50, 70,  62,  36],
    [0.65, 36,  42,  58],
    [0.84, 52,  54,  60],
    [1.00, 68,  70,  74],
  ])
  const g3 = seasonLerp(p, [
    [0.00, 36,  54,  37],
    [0.18, 26,  46,  22],
    [0.38, 20,  40,  16],
    [0.50, 52,  44,  26],
    [0.65, 26,  30,  44],
    [0.84, 40,  42,  48],
    [1.00, 56,  58,  62],
  ])
  const g4 = seasonLerp(p, [
    [0.00, 22,  34,  23],
    [0.18, 16,  28,  14],
    [0.38, 12,  24,  10],
    [0.50, 34,  28,  16],
    [0.65, 18,  20,  32],
    [0.84, 28,  30,  36],
    [1.00, 44,  46,  50],
  ])
  const g5 = seasonLerp(p, [
    [0.00, 15,  22,  15],
    [0.18, 11,  18,   9],
    [0.38,  8,  16,   7],
    [0.50, 24,  20,  12],
    [0.65, 12,  14,  22],
    [0.84, 22,  24,  28],
    [1.00, 38,  40,  44],    // 霜底
  ])

  const glow = seasonLerp(p, [
    [0.00, 122, 175, 108],   // 春·绿光
    [0.18, 100, 172, 82],    // 春末·嫩绿光
    [0.38, 92,  165, 72],    // 夏末·浓绿光
    [0.50, 188, 168, 78],    // 秋·金光
    [0.65, 86,  108, 162],   // 冬·蓝光
    [0.84, 118, 124, 138],   // 霜前·灰蓝光
    [1.00, 168, 170, 178],   // 霜·白光
  ])

  const vig = seasonLerp(p, [
    [0.00, 13,  20,  9],
    [0.18, 12,  19,  8],
    [0.38, 10,  17,  7],
    [0.50, 20,  17,  9],
    [0.65, 11,  13,  21],
    [0.84, 16,  17,  22],
    [1.00, 26,  28,  32],
  ])

  const mist = seasonLerp(p, [
    [0.00, 102, 162, 90],
    [0.18, 88,  154, 70],
    [0.38, 80,  148, 62],
    [0.50, 158, 142, 70],
    [0.65, 76,  104, 152],
    [0.84, 116, 122, 136],
    [1.00, 160, 164, 172],
  ])

  return {
    '--bg-g1':   `${g1[0]},${g1[1]},${g1[2]}`,
    '--bg-g2':   `${g2[0]},${g2[1]},${g2[2]}`,
    '--bg-g3':   `${g3[0]},${g3[1]},${g3[2]}`,
    '--bg-g4':   `${g4[0]},${g4[1]},${g4[2]}`,
    '--bg-g5':   `${g5[0]},${g5[1]},${g5[2]}`,
    '--bg-glow': `${glow[0]},${glow[1]},${glow[2]}`,
    '--bg-vig':  `${vig[0]},${vig[1]},${vig[2]}`,
    '--bg-mist': `${mist[0]},${mist[1]},${mist[2]}`,
  }
})

const activeMeteor = computed(() => {
  const visible = props.paperCards.filter(c => c.visible)
  if (!visible.length) return null
  // 找离屏幕中心/最亮的那个
  return visible.reduce((prev, current) => {
    return (prev.isFocus ? 1 : prev.detailReadiness) > (current.isFocus ? 1 : current.detailReadiness) ? prev : current
  })
})

const textureCache = new Set()

const activeOverlayCard = computed(() => resolvePaperOrbitOverlayCard(props.paperCards))

const activeOverlayStyle = computed(() => {
  const item = activeOverlayCard.value
  if (!item) return {}
  const r = item.detailReadiness
  return {
    opacity: r,
    // 用 calc() 保留 -50% 定位，追加动画偏移
    transform: `translateY(calc(-50% + ${(1 - r) * 22}px)) scale(${0.96 + r * 0.04})`,
    filter: `blur(${(1 - r) * 5}px)`,
    pointerEvents: r > 0.75 ? 'auto' : 'none',
  }
})

function buildPaperOrbit() {
  const group = new THREE.Group()
  scene.add(group)
  nodes.paperOrbit = group
}

// 制作类似月亮的复合光斑（核心月球纹理 + 大范围暗柔和光晕）
const textureLoader = new THREE.TextureLoader()
const moonTexture = textureLoader.load('https://raw.githubusercontent.com/mrdoob/three.js/master/examples/textures/planets/moon_1024.jpg')
textureCache.add(moonTexture)

const coreGeometry = new THREE.SphereGeometry(0.16, 32, 32)
const haloGeometry = new THREE.PlaneGeometry(2.0, 2.0)

const coreMaterial = new THREE.MeshStandardMaterial({
  map: moonTexture,
  color: 0xffffff,
  emissive: 0x2a3b30, // 非常淡的墨绿色发光，保留月球阴影细节
  roughness: 0.8,
  transparent: true,
  opacity: 0.95,
})

// 创建一个暗雅的渐变圆形发光贴图
function createHaloTexture() {
  const canvas = document.createElement('canvas')
  canvas.width = 128
  canvas.height = 128
  const ctx = canvas.getContext('2d')
  const gradient = ctx.createRadialGradient(64, 64, 0, 64, 64, 64)
  gradient.addColorStop(0, 'rgba(199, 221, 208, 0.4)')   // 光晕大幅调暗
  gradient.addColorStop(0.2, 'rgba(141, 175, 154, 0.25)') 
  gradient.addColorStop(0.6, 'rgba(100, 150, 120, 0.05)')
  gradient.addColorStop(1, 'rgba(0, 0, 0, 0)')
  ctx.fillStyle = gradient
  ctx.fillRect(0, 0, 128, 128)
  const tex = new THREE.CanvasTexture(canvas)
  textureCache.add(tex)
  return tex
}

const haloMaterial = new THREE.MeshBasicMaterial({
  map: createHaloTexture(),
  transparent: true,
  opacity: 0.5,
  depthWrite: false,
  blending: THREE.AdditiveBlending, // 叠加发光模式
  side: THREE.DoubleSide
})

function syncPaperCards() {
  if (!scene || !nodes.paperOrbit) return

  const incomingIds = new Set(props.paperCards.map((item) => item.id))

  for (const item of props.paperCards) {
    if (nodes.paperCards.has(item.id)) continue

    // 复合 Orb：中心实体球 + 外围始终朝向相机的光晕
    const group = new THREE.Group()
    
    const core = new THREE.Mesh(coreGeometry, coreMaterial.clone())
    const halo = new THREE.Mesh(haloGeometry, haloMaterial.clone())
    
    group.add(core)
    group.add(halo)
    
    group.visible = false
    // 保存内部子元素的引用以便更新
    group.userData.core = core
    group.userData.halo = halo

    nodes.paperOrbit.add(group)
    nodes.paperCards.set(item.id, group)
  }

  for (const [id, group] of nodes.paperCards.entries()) {
    if (incomingIds.has(id)) continue
    nodes.paperOrbit.remove(group)
    group.userData.core.geometry.dispose()
    group.userData.core.material.dispose()
    group.userData.halo.geometry.dispose()
    group.userData.halo.material.dispose()
    nodes.paperCards.delete(id)
  }
}

/* Keep the camera pose as a mutable lerp target so scroll can gently
   transition from a near eye-level framing into a mild low-angle reveal. */
const pose = resolveIntroSceneTarget({ sceneFocus: 'arrival', progress: 0 })

/* ════════ MATERIALS ════════ */
function matPorcelain() {
  return new THREE.MeshPhysicalMaterial({
    color: 0xecf1e8,
    roughness: 0.18,
    metalness: 0.02,
    clearcoat: 0.96,
    clearcoatRoughness: 0.08,
    reflectivity: 0.46,
    transparent: true,
    opacity: 0.88,
    transmission: 0.08,
    thickness: 0.6,
  })
}

/* ════════ ORBIT RINGS — subtle decorative halos only ════════ */
function buildOrbitRings() {
  const cfgs = [
    { r: 3.1, tube: 0.006, color: 0xb5d0b8, emissive: 0x88a98d, ei: 0.02,
      rotX: Math.PI / 2, rotZ: 0, op: 0.08, spd: 0.00016, y: 2.4 },
    { r: 4.8, tube: 0.004, color: 0xcfd8be, emissive: 0xa6b18f, ei: 0.01,
      rotX: Math.PI / 2, rotZ: 0, op: 0.04, spd: -0.00012, arc: 0.8, y: 1.8 },
  ]
  cfgs.forEach((c, i) => {
    const arc = c.arc ?? 1.0
    const geo = arc < 1
      ? new THREE.TorusGeometry(c.r, c.tube, 12, 160, Math.PI * 2 * arc)
      : new THREE.TorusGeometry(c.r, c.tube, 14, 200)
    const mat = new THREE.MeshPhysicalMaterial({
      color: c.color, emissive: c.emissive, emissiveIntensity: c.ei,
      roughness: 0.3, metalness: 0.15, clearcoat: 0.8,
      transparent: true, opacity: c.op,
    })
    const ring = new THREE.Mesh(geo, mat)
    ring.rotation.x = c.rotX
    ring.rotation.z = c.rotZ
    ring.userData.spd = c.spd
    ring.userData.idx = i
    ring.userData.baseY = c.y
    ring.position.set(0, c.y, 0)
    scene.add(ring)
    nodes.orbitRings.push(ring)
  })
}

/* ════════ BLOOM RINGS ════════ */
function buildBloomRings() {
  for (let i = 0; i < 4; i++) {
    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(0.5, 0.006, 10, 100),
      new THREE.MeshBasicMaterial({ color: 0x9ee8d8, transparent: true, opacity: 0 })
    )
    ring.rotation.x = -Math.PI / 2
    ring.position.set(0, 0.05, 0)
    ring.userData.phase = i / 5
    ring.userData.maxR  = 5 + i * 0.6
    scene.add(ring)
    nodes.bloomRings.push(ring)
  }
}

/* ════════ FALLING PETALS ════════ */
function buildPetals() {
  const n = 48
  const positions = new Float32Array(n * 3)
  const meta      = new Float32Array(n * 3) // phase, speedY, swayAmp
  for (let i = 0; i < n; i++) {
    positions[i*3]   = (Math.random() - 0.5) * 18
    positions[i*3+1] = Math.random() * 14
    positions[i*3+2] = (Math.random() - 0.5) * 8 - 1
    meta[i*3]   = Math.random() * Math.PI * 2
    meta[i*3+1] = 0.003 + Math.random() * 0.008
    meta[i*3+2] = 0.003 + Math.random() * 0.009
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3))
  geo.userData.meta = meta
  const pts = new THREE.Points(geo, new THREE.PointsMaterial({
    color: 0xf5cac0, size: 0.075, transparent: true, opacity: 0.80, sizeAttenuation: true,
  }))
  scene.add(pts)
  nodes.petals = pts
}

/* ════════ DUST MOTES ════════ */
function buildDust() {
  const n = 120
  const pos = new Float32Array(n * 3)
  const vel = new Float32Array(n * 3)
  for (let i = 0; i < n; i++) {
    pos[i*3]   = (Math.random() - 0.5) * 20
    pos[i*3+1] = Math.random() * 9
    pos[i*3+2] = (Math.random() - 0.5) * 14
    vel[i*3]   = (Math.random() - 0.5) * 0.0005
    vel[i*3+1] = 0.0002 + Math.random() * 0.0004
    vel[i*3+2] = (Math.random() - 0.5) * 0.0003
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  geo.userData.vel = vel
  const pts = new THREE.Points(geo, new THREE.PointsMaterial({
    color: 0xe0ecd8, size: 0.018, transparent: true, opacity: 0.30, sizeAttenuation: true,
  }))
  scene.add(pts)
  nodes.dust = pts
}

/* ════════ CORE GLOW ════════ */
function buildCoreGlow() {
  const sphere = new THREE.Mesh(
    new THREE.SphereGeometry(0.55, 32, 32),
    new THREE.MeshStandardMaterial({
      color: 0xc7ddd0, emissive: 0x8daf9a, emissiveIntensity: 0.34,
      roughness: 1, metalness: 0, transparent: true, opacity: 0.06,
    })
  )
  sphere.position.set(0, 2.4, 0)
  scene.add(sphere)
  nodes.coreGlow = sphere
}

/* ════════ GROUND ════════ */
function buildGround() {
  const disc = new THREE.Mesh(
    new THREE.CircleGeometry(9, 72),
    new THREE.ShadowMaterial({ opacity: 0.16 })
  )
  disc.rotation.x = -Math.PI / 2
  disc.position.y = 0.01
  disc.receiveShadow = true
  scene.add(disc)
}

/* ════════ STL MODEL ════════ */
function buildModel() {
  new STLLoader().load('/models/teacher/Teacher.stl', (geometry) => {
    const mat = matPorcelain()
    const obj = new THREE.Mesh(geometry, mat)
    obj.castShadow = obj.receiveShadow = true

    const wrap = new THREE.Group()
    wrap.add(obj)

    const box0 = new THREE.Box3().setFromObject(obj)
    const size0 = box0.getSize(new THREE.Vector3())
    const s = 4.3 / (Math.max(size0.x, size0.y, size0.z) || 1)
    obj.scale.setScalar(s)
    obj.rotation.x = -Math.PI / 2

    const box = new THREE.Box3().setFromObject(obj)
    const cen = box.getCenter(new THREE.Vector3())
    obj.position.x -= cen.x
    obj.position.z -= cen.z
    obj.position.y -= box.min.y

    wrap.position.set(0.06, 0.0, 0.0)
    wrap.rotation.y = 0.18
    scene.add(wrap)
    nodes.model = obj
    nodes.wrap  = wrap
  }, undefined, () => {
    nodes.model = null
    nodes.wrap  = null
  })
}

/* ════════ INIT ════════ */
function updatePaperOrbit() {
  for (const item of props.paperCards) {
    const group = nodes.paperCards.get(item.id)
    if (!group) continue

    const isFocus = item.detailReadiness > 0.6 || item.isFocus
    const targetScale = isFocus ? 1.8 : 0.8
    
    group.visible = item.visible
    if (!item.visible) continue

    group.position.lerp(new THREE.Vector3(item.position.x, item.position.y, item.position.z), 0.12)
    
    // Scale orb based on focus
    group.scale.lerp(new THREE.Vector3(targetScale, targetScale, targetScale), 0.14)
    
    const core = group.userData.core
    const halo = group.userData.halo

    if (halo && camera) {
      // 保证光晕始终正对镜头，像月晕一样
      halo.lookAt(camera.position)
    }

    if (core && halo) {
      core.material.opacity += (item.opacity - core.material.opacity) * 0.14
      // 焦点时，光晕更亮
      const targetHaloOpacity = item.opacity * (isFocus ? 0.9 : 0.3)
      halo.material.opacity += (targetHaloOpacity - halo.material.opacity) * 0.14
    }
  }
}

function init() {
  const shell = shellEl.value, canvas = canvasEl.value
  if (!shell || !canvas) return
  reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches

  renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true })
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFSoftShadowMap
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 0.90

  scene = new THREE.Scene()
  scene.fog = new THREE.FogExp2(0x1b2a1f, 0.011)

  camera = new THREE.PerspectiveCamera(20, 1, 0.1, 100)
  camera.position.set(pose.camX, pose.camY, pose.camZ)
  camera.lookAt(pose.lookX ?? 0, pose.lookY, 0)

  scene.add(new THREE.AmbientLight(0xdfe9d9, 0.92))

  const key = new THREE.DirectionalLight(0xf5f0de, 1.34)
  key.position.set(5, 8, 5); key.castShadow = true
  key.shadow.mapSize.set(2048, 2048)
  key.shadow.camera.left = -6; key.shadow.camera.right = 6
  key.shadow.camera.top  =  8; key.shadow.camera.bottom = -4
  key.shadow.camera.near = 0.2; key.shadow.camera.far = 22
  key.shadow.bias = -0.0004
  scene.add(key)

  const fill = new THREE.DirectionalLight(0xa7c4af, 0.34)
  fill.position.set(-6, 4, 3)
  scene.add(fill)

  const rim = new THREE.DirectionalLight(0xc7d2a9, 0.26)
  rim.position.set(0.5, 7, -5)
  scene.add(rim)

  const bounce = new THREE.PointLight(0xdacba2, 0.15, 8, 2)
  bounce.position.set(0, 0.2, 1)
  scene.add(bounce)

  const teal = new THREE.PointLight(0x86a892, 0.18, 8, 2)
  teal.position.set(0, 3.5, 2)
  scene.add(teal)

  buildGround()
  buildCoreGlow()
  buildOrbitRings()
  buildPaperOrbit()
  buildBloomRings()
  buildPetals()
  buildDust()
  buildModel()
  syncPaperCards()

  resizeObserver = new ResizeObserver(resize)
  resizeObserver.observe(shell)
  resize()
}

function resize() {
  if (!renderer || !camera || !shellEl.value) return
  const w = shellEl.value.clientWidth, h = shellEl.value.clientHeight
  renderer.setSize(w, h, false)
  camera.aspect = w / h
  camera.updateProjectionMatrix()
}

/* ════════ TICK ════════ */
function tick() {
  if (!renderer) return
  const now = performance.now()
  const dt  = Math.min((now - clock.lastFrame) * 0.001, 0.05)
  clock.lastFrame = now
  clock.t += dt
  const t = clock.t
  const still = reducedMotion || props.paused
  const triangleWave = (value) => {
    const cycle = value - Math.floor(value)
    return cycle < 0.5 ? cycle * 2 : (1 - cycle) * 2
  }

  /* Camera */
  const progress = Math.min(Math.max(props.progress ?? 0, 0), 1)
  const target = resolveIntroSceneTarget({
    sceneFocus: props.sceneFocus,
    progress,
    velocity: props.scrollVelocity,
  })
  const lk = 0.028
  pose.camX  += (target.camX - pose.camX) * lk
  pose.camY  += (target.camY - pose.camY) * lk
  pose.camZ  += (target.camZ - pose.camZ) * lk
  pose.lookX += (target.lookX - pose.lookX) * lk
  pose.lookY += (target.lookY - pose.lookY) * lk
  camera.position.set(pose.camX, pose.camY, pose.camZ)
  camera.lookAt(pose.lookX ?? 0, pose.lookY, 0)

  /* Model: 随滚轮旋转完整一周 */
  if (nodes.wrap) {
    const baseRotation = 0.18 // 基础正向偏角
    const desiredRotationY = resolveStatueProgressRotation({ progress, baseRotation, turns: 1 })
    const rotationLerp = still ? 1 : 0.08
    nodes.wrap.rotation.y += (desiredRotationY - nodes.wrap.rotation.y) * rotationLerp
    nodes.wrap.position.y  = 0.05
    nodes.wrap.rotation.z  += ((props.scrollVelocity * 0.03) - nodes.wrap.rotation.z) * 0.06
  }

  /* Orbit rings */
  nodes.orbitRings.forEach(ring => {
    ring.position.y = ring.userData.baseY
  })

  updatePaperOrbit()

  /* Bloom rings */
  if (!still) {
    nodes.bloomRings.forEach(ring => {
      const phase = ((t * 0.18 + ring.userData.phase) % 1)
      ring.scale.setScalar(phase * ring.userData.maxR / 0.5)
      ring.material.opacity = (1 - phase) * 0.10
      ring.position.y = 0.05 + phase * 1.5
    })
  }

  /* Core glow pulse */
  if (nodes.coreGlow && !still) {
    const wave = triangleWave(t * 0.06)
    nodes.coreGlow.material.emissiveIntensity = 0.24 + wave * 0.14
    nodes.coreGlow.material.opacity = 0.05 + wave * 0.025
    nodes.coreGlow.position.y = 2.35 + wave * 0.12
  }

  /* Petals */
  if (nodes.petals && !still) {
    const pos  = nodes.petals.geometry.attributes.position
    const meta = nodes.petals.geometry.userData.meta
    for (let i = 0; i < pos.count; i++) {
      let y = pos.getY(i) - meta[i*3+1]
      if (y < -0.5) y = 13 + Math.random() * 2
      pos.setY(i, y)
      pos.setX(i, pos.getX(i) + Math.sin(t * 0.52 + meta[i*3]) * meta[i*3+2])
    }
    pos.needsUpdate = true
    nodes.petals.rotation.y += 0.0003
  }

  /* Dust */
  if (nodes.dust && !still) {
    const p   = nodes.dust.geometry.attributes.position
    const vel = nodes.dust.geometry.userData.vel
    for (let i = 0; i < p.count; i++) {
      let py = p.getY(i) + vel[i*3+1]
      if (py > 9) py = -0.3
      p.setXYZ(i,
        p.getX(i) + vel[i*3]   + Math.sin(t * 0.07 + i * 0.13) * 0.0004,
        py,
        p.getZ(i) + vel[i*3+2]
      )
    }
    p.needsUpdate = true
  }

  /* 四季雾色同步 */
  if (scene?.fog) {
    const fogC = seasonLerp(progress, [
      [0.00, 26,  40,  29],
      [0.18, 20,  36,  18],
      [0.38, 16,  32,  14],
      [0.50, 38,  32,  20],
      [0.65, 16,  20,  34],
      [0.84, 26,  28,  34],
      [1.00, 44,  46,  52],
    ])
    scene.fog.color.setRGB(fogC[0] / 255, fogC[1] / 255, fogC[2] / 255)
  }

  renderer.render(scene, camera)
  frameId = requestAnimationFrame(tick)
}

function cleanup() {
  if (frameId) { cancelAnimationFrame(frameId); frameId = 0 }
  resizeObserver?.disconnect()
  if (scene) {
    scene.traverse(n => {
      if (!n.isMesh && !n.isPoints) return
      n.geometry?.dispose()
      const m = n.material
      if (Array.isArray(m)) m.forEach(x => x?.dispose())
      else m?.dispose()
    })
  }
  renderer?.dispose()
  renderer = null; scene = null; camera = null
  nodes.orbitRings = []; nodes.bloomRings = []
  nodes.model = null; nodes.wrap = null
  nodes.paperOrbit = null; nodes.paperCards = new Map()
  nodes.petals = null; nodes.dust = null; nodes.coreGlow = null
  textureCache.forEach((texture) => texture.dispose())
  textureCache.clear()
}

watch(
  () => props.paperCards.map((item) => item.id).join('|'),
  () => syncPaperCards(),
  { immediate: true }
)

onMounted(() => { clock.lastFrame = performance.now(); init(); tick() })
onBeforeUnmount(cleanup)
</script>

<style scoped>
.scene {
  position: absolute; inset: 0; overflow: hidden;
  pointer-events: none; /* 让滚动事件穿透到页面滚动容器 */
  background:
    radial-gradient(ellipse 80% 60% at 52% 65%, rgba(var(--bg-glow, 124,176,110),.12), transparent 66%),
    linear-gradient(168deg,
      rgb(var(--bg-g1, 73,100,70))  0%,
      rgb(var(--bg-g2, 54,77,57))   34%,
      rgb(var(--bg-g3, 38,56,39))   62%,
      rgb(var(--bg-g4, 24,35,25))   86%,
      rgb(var(--bg-g5, 16,24,17))   100%
    );
}
.scene__canvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; pointer-events: none; }

.scene__vignette {
  position: absolute; inset: 0; pointer-events: none; z-index: 2;
  background:
    linear-gradient(90deg,  rgba(var(--bg-vig, 14,22,10),.80) 0%, rgba(var(--bg-vig, 14,22,10),.28) 20%, transparent 52%),
    linear-gradient(270deg, rgba(var(--bg-vig, 12,20,8),.28)  0%, transparent 28%),
    linear-gradient(0deg,   rgba(var(--bg-vig, 10,18,8),.78)  0%, transparent 26%),
    linear-gradient(180deg, rgba(var(--bg-vig, 12,20,10),.45) 0%, transparent 18%);
}

.scene__mist {
  position: absolute; border-radius: 50%; pointer-events: none; z-index: 1; filter: blur(90px);
}
.scene__mist--l {
  width: 28rem; height: 28rem; left: -9rem; bottom: -5rem;
  background: radial-gradient(circle, rgba(var(--bg-mist, 100,160,90),.10) 0%, transparent 70%);
  animation: mist-drift 22s linear infinite;
}
.scene__mist--r {
  width: 24rem; height: 24rem; right: -6rem; top: 6%;
  background: radial-gradient(circle, rgba(var(--bg-mist, 160,210,185),.07) 0%, transparent 70%);
  animation: mist-drift 28s linear infinite reverse 3s;
}
@keyframes mist-drift {
  0%,100% { transform: translate(0,0) scale(1); }
  40%     { transform: translate(2%,3%) scale(1.08); }
  70%     { transform: translate(-1.5%,1.5%) scale(0.94); }
}

.scene__aurora {
  position: absolute; inset: 0; pointer-events: none; z-index: 1;
  background:
    radial-gradient(ellipse 55% 30% at 30% 20%, rgba(120,210,160,.05) 0%, transparent 60%),
    radial-gradient(ellipse 45% 25% at 75% 15%, rgba(100,190,200,.04) 0%, transparent 55%);
  animation: aurora-shift 18s linear infinite;
}
@keyframes aurora-shift {
  0%,100% { opacity: 0.6; }
  50%      { opacity: 1.0; }
}

@media (prefers-reduced-motion: reduce) {
  .scene__mist, .scene__aurora { animation: none; }
}

/* ═══════════════════════════════════════════════════════════
   HUD — Floating Cinema Overlay
   无框悬浮：文字直接贴在 3D 暗景上，只有一根竖线做锚
   ═══════════════════════════════════════════════════════════ */

.hud-overlay-container {
  position: absolute; inset: 0;
  pointer-events: none; z-index: 10;
}

.hud-overlay {
  position: absolute;
  top: 50%;
  left: 7%;
  width: clamp(280px, 28vw, 420px);
  z-index: 10;
  pointer-events: none;
  color: #f7f7f2;
  will-change: opacity, transform, filter;
  /* ——— 无 background / 无 border / 无 backdrop-filter ——— */
  padding: 0 0 0 36px;          /* 竖线预留 */
}

/* ─── Rail（悬浮竖线 + 光点）──────────────── */
.hud-rail {
  position: absolute;
  left: 0; top: 4px; bottom: 4px;
  width: 1px;
  display: flex; align-items: center;
}
.hud-rail-line {
  position: absolute;
  inset: 0; width: 1px;
  background: linear-gradient(
    to bottom,
    rgba(199,221,208,0) 0%,
    rgba(199,221,208,0.45) 12%,
    rgba(199,221,208,0.45) 88%,
    rgba(199,221,208,0) 100%
  );
  transform-origin: top center;
  transform: scaleY(0);
}
.hud-rail-dot {
  position: absolute;
  top: 44px;
  left: -2px;
  width: 5px; height: 5px;
  border-radius: 50%;
  background: #8acaba;
  box-shadow:
    0 0 8px 2px rgba(138,202,186,0.60),
    0 0 20px 6px rgba(138,202,186,0.20);
  transform: scale(0);
}

/* ─── 扫描光束：轻量横线从上到下一闪 ───── */
.hud-scan {
  position: absolute;
  left: 36px; right: 0;
  height: 1px;
  background: linear-gradient(
    90deg,
    rgba(199,221,208,0.50) 0%,
    rgba(138,202,186,0.10) 100%
  );
  top: 0;
  transform: translateY(-2px);
  pointer-events: none;
  opacity: 0;
}

.hud-body {
  display: flex;
  flex-direction: column;
}

/* ═══════════════════════════════════════════════
   TRANSITION  —  Leave 先走，Enter 后到
   ═══════════════════════════════════════════════ */

/* ——— Leave：整体上滑消失，各子元素同步淡 ——— */
.hud-switch-leave-active {
  transition: opacity 0.32s cubic-bezier(0.4,0,1,1),
              transform 0.32s cubic-bezier(0.4,0,1,1),
              filter 0.32s ease;
}
.hud-switch-leave-active .hud-meta,
.hud-switch-leave-active .hud-title,
.hud-switch-leave-active .hud-divider,
.hud-switch-leave-active .hud-detail,
.hud-switch-leave-active .hud-stat {
  transition: opacity 0.24s ease, transform 0.28s ease, filter 0.24s ease;
}
.hud-switch-leave-to {
  opacity: 0 !important;
  transform: translateY(calc(-50% - 18px)) scale(0.97) !important;
  filter: blur(6px) !important;
}
.hud-switch-leave-to .hud-meta   { opacity: 0; transform: translateY(-8px); filter: blur(3px); }
.hud-switch-leave-to .hud-title  { opacity: 0; transform: translateY(-10px); filter: blur(5px); }
.hud-switch-leave-to .hud-detail { opacity: 0; transform: translateY(-6px); filter: blur(2px); }
.hud-switch-leave-to .hud-stat   { opacity: 0; transform: translateY(-5px) scale(0.95); filter: blur(3px); }
.hud-switch-leave-to .hud-divider { opacity: 0; transform: scaleX(0.3); }

/* ——— Enter：stagger 分层动画 ——— */
.hud-switch-enter-active .hud-rail-line {
  animation: rail-draw 0.78s cubic-bezier(0.16,1,0.3,1) 0.02s both;
}
.hud-switch-enter-active .hud-rail-dot {
  animation: dot-pop 0.50s cubic-bezier(0.34,1.56,0.64,1) 0.50s both;
}
.hud-switch-enter-active .hud-scan {
  animation: scan-sweep 0.92s cubic-bezier(0.22,1,0.36,1) 0.05s both;
}
.hud-switch-enter-active .hud-meta {
  animation: item-reveal 0.54s cubic-bezier(0.16,1,0.3,1) 0.08s both;
}
.hud-switch-enter-active .hud-title {
  animation: title-cinematic 0.76s cubic-bezier(0.16,1,0.3,1) 0.16s both;
}
.hud-switch-enter-active .hud-divider {
  animation: divider-expand 0.52s cubic-bezier(0.16,1,0.3,1) 0.34s both;
}
.hud-switch-enter-active .hud-detail {
  animation: detail-rise 0.62s cubic-bezier(0.16,1,0.3,1) 0.42s both;
}
.hud-switch-enter-active .hud-stat {
  animation: stat-burst 0.70s cubic-bezier(0.16,1,0.3,1) 0.52s both;
}
.hud-switch-enter-active .hud-tag {
  animation: tag-slip 0.40s cubic-bezier(0.16,1,0.3,1) both;
  animation-delay: calc(0.12s + var(--ti, 0) * 70ms);
}

/* ═══════════════════════════════════════════════
   SCENE VINE — 桃李花枝全屏装饰层
   mix-blend-mode: screen  亮色叠加，枝条若现
   CSS transition 驱动 stroke-dashoffset，彻底告别 PPT 跳变
   ═══════════════════════════════════════════════ */

.scene-vine {
  position: absolute;
  inset: 0;
  width: 100%; height: 100%;
  overflow: visible;
  pointer-events: none;
  z-index: 8;
  /* ★ screen 混合：枝条以亮色叠加，暗背景处自然若现 */
  mix-blend-mode: screen;
  opacity: calc(0.85 - var(--v-fade, 0) * 0.55);
  will-change: opacity;
}

/* ── 枝干层级：共享基础属性 ── */
.scene-vine .v-stem {
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
  stroke-dasharray: 1;
  stroke: rgba(var(--v-stem-rgb, 205, 178, 145), 0.36);
  transition:
    stroke-dashoffset 0.4s cubic-bezier(0.25, 0.46, 0.45, 0.94),
    stroke 0.4s linear;
}

/* 级①：粗主干 — 率先探出，最厚实 */
.scene-vine .v-stem--trunk {
  stroke-width: 2.6;
  stroke: rgba(var(--v-stem-rgb, 215, 185, 150), 0.42);
  stroke-dashoffset: calc(1 - var(--v-trunk, 0));
  transition: stroke-dashoffset 0.4s cubic-bezier(0.25, 0.46, 0.45, 0.94), stroke 0.4s linear;
}

/* 级②：主干延伸 */
.scene-vine .v-stem--grow {
  stroke-width: 2.0;
  stroke: rgba(var(--v-stem-rgb, 205, 175, 140), 0.38);
  stroke-dashoffset: calc(1 - var(--v-grow, 0));
  transition: stroke-dashoffset 0.4s cubic-bezier(0.25, 0.46, 0.45, 0.94), stroke 0.4s linear;
}

/* 级③：二级分枝 — 用 --bd 错开各枝出现时机 */
.scene-vine .v-stem--b1 {
  stroke-width: 1.5;
  stroke: rgba(var(--v-stem-rgb, 195, 165, 130), 0.30);
  stroke-dashoffset: calc(1 - var(--v-branch, 0));
  transition:
    stroke-dashoffset 0.4s cubic-bezier(0.25, 0.46, 0.45, 0.94) calc(var(--bd, 0.2) * 0.2s),
    stroke 0.4s linear;
}

/* 级④：三级细枝 — 更细，更晚出现 */
.scene-vine .v-stem--b2 {
  stroke-width: 1.0;
  stroke: rgba(var(--v-stem-rgb, 185, 155, 120), 0.23);
  stroke-dashoffset: calc(1 - var(--v-spray, 0));
  transition:
    stroke-dashoffset 0.4s cubic-bezier(0.25, 0.46, 0.45, 0.94) calc(var(--bd, 0.4) * 0.3s),
    stroke 0.4s linear;
}

/* 级⑤：卷须 — 最细，末端微卷，带呼吸摆动 */
.scene-vine .v-tendril {
  stroke-width: 0.7;
  stroke: rgba(var(--v-stem-rgb, 195, 162, 128), 0.20);
  stroke-dasharray: 1;
  stroke-dashoffset: calc(1 - var(--v-tendril, 0));
  fill: none;
  stroke-linecap: round;
  transition:
    stroke-dashoffset 0.4s cubic-bezier(0.25, 0.46, 0.45, 0.94) calc(var(--td, 0.5) * 0.4s);
  animation: tendril-sway calc(4.5s + var(--td, 0) * 3s) ease-in-out infinite alternate;
  transform-origin: 0% 0%;
  transform-box: fill-box;
}
@keyframes tendril-sway {
  from { transform: rotate(-2deg) skewX(-1deg); }
  to   { transform: rotate(2.5deg) skewX(1deg); }
}

/* ── 叶片 ── */
.scene-vine .v-leaf {
  fill: rgba(var(--v-leaf-rgb, 148, 198, 128), 0.48);
  opacity: var(--v-leaf, 0);
  transition: opacity 0.5s ease-out calc(var(--li, 0) * 0.1s);
  animation: leaf-flutter calc(5s + var(--li, 0) * 0.8s) ease-in-out infinite alternate;
  transform-box: fill-box;
  transform-origin: center bottom;
}
@keyframes leaf-flutter {
  from { transform: rotate(-3deg); }
  to   { transform: rotate(3.5deg); }
}

/* ── 五瓣桃花（场景全屏版）── */
.scene-vine .v-blossom--scene {
  /* 花朵整体：随 blossom 生命值淡入淡出 */
  opacity: var(--v-blossom, 0);
  transition: opacity 0.5s ease-out;
  /* ★ 每朵花错开呼吸节拍：用 --bi 控制相位 */
  animation: blossom-breathe 4.5s ease-in-out infinite;
  animation-delay: calc(var(--bi, 0) * 0.72s);
  transform-origin: center;
  transform-box: fill-box;
}

.scene-vine .v-blossom-halo {
  /* 亮白光晕：screen 模式下会柔和发亮 */
  fill: rgba(255, 232, 240, 0.18);
  filter: blur(5px);
}
.scene-vine .v-blossom-petals {
  /* 花瓣整组微微自转 */
  animation: petal-sway calc(6s + var(--bi, 0) * 1.1s) ease-in-out infinite alternate;
  transform-origin: center;
  transform-box: fill-box;
}
.scene-vine .v-blossom-petal {
  /* 粉红花瓣：screen 下在暗背景呈现为柔光粉 */
  fill: rgba(255, 215, 230, 0.70);
}
.scene-vine .v-blossom-core {
  fill: rgba(255, 245, 200, 0.90);
}

/* ── 夏·繁花（光晕圆）── */
.scene-vine .v-flower-halo {
  fill: rgba(var(--v-flower-rgb, 255, 245, 230), 0.10);
  opacity: var(--v-bloom, 0);
  filter: blur(5px);
  transition: opacity 0.5s ease-out;
  animation: flower-pulse 5s ease-in-out infinite;
}
.scene-vine .v-flower-petal {
  fill: rgba(var(--v-flower-rgb, 255, 245, 230), 0.55);
  opacity: var(--v-bloom, 0);
  transition: opacity 0.5s ease-out;
}
.scene-vine .v-flower-core {
  fill: rgba(255, 240, 190, 0.85);
  opacity: var(--v-bloom, 0);
  transition: opacity 0.5s ease-out;
}

/* ── 果实 ── */
.scene-vine .v-fruit {
  fill: rgba(var(--v-fruit-rgb, 220, 175, 110), 0.60);
  opacity: var(--v-fruit, 0);
  transition: opacity 0.6s ease-out;
}

/* ── 花朵呼吸动画：scale + opacity 双轨，有机感 ── */
@keyframes blossom-breathe {
  0%   { transform: scale(0.92); filter: brightness(0.88); }
  45%  { transform: scale(1.06); filter: brightness(1.18); }
  70%  { transform: scale(1.02); filter: brightness(1.05); }
  100% { transform: scale(0.92); filter: brightness(0.88); }
}

/* ── 花瓣微风摆动 ── */
@keyframes petal-sway {
  from { transform: rotate(-4deg); }
  to   { transform: rotate(4deg); }
}

/* ── 繁花光晕脉动 ── */
@keyframes flower-pulse {
  0%, 100% { r: var(--r-base, 16); opacity: var(--v-bloom, 0); }
  50%       { r: calc(var(--r-base, 16) * 1.25); opacity: calc(var(--v-bloom, 0) * 0.6); }
}

/* ═══════════════════════════════════════════════
   KEYFRAMES
   ═══════════════════════════════════════════════ */

@keyframes rail-draw {
  from { transform: scaleY(0); }
  to   { transform: scaleY(1); }
}

@keyframes dot-pop {
  from { transform: scale(0); opacity: 0; }
  55%  { transform: scale(1.6); opacity: 1; }
  to   { transform: scale(1);  opacity: 1; }
}

/* 扫描线：从竖线位置往右扫，同时从上到下滑 */
@keyframes scan-sweep {
  0%   { transform: translateY(-2px);   opacity: 0; }
  6%   {                                opacity: 0.85; }
  88%  {                                opacity: 0.4; }
  100% { transform: translateY(480px);  opacity: 0; }
}

/* 通用块：从下方带微模糊升入 */
@keyframes item-reveal {
  from { opacity: 0; transform: translateY(12px); filter: blur(4px); }
  to   { opacity: 1; transform: translateY(0);    filter: blur(0); }
}

/* 标题：字间距从散到聚 + 纵向拉伸恢复 + 深度模糊聚焦 */
@keyframes title-cinematic {
  0% {
    opacity: 0;
    transform: translateY(8px) scaleY(0.90);
    filter: blur(12px);
    letter-spacing: 10px;
  }
  50% {
    opacity: 0.85;
    letter-spacing: 3px;
    filter: blur(2px);
  }
  100% {
    opacity: 1;
    transform: translateY(0) scaleY(1);
    filter: blur(0);
    letter-spacing: 1px;
  }
}

/* 描述文字：更柔和的升入，略慢 */
@keyframes detail-rise {
  from {
    opacity: 0;
    transform: translateY(16px);
    filter: blur(5px);
  }
  50% {
    filter: blur(1px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
    filter: blur(0);
  }
}

/* 分隔线从中心向两侧展开 */
@keyframes divider-expand {
  from { opacity: 0; transform: scaleX(0.15); }
  to   { opacity: 1; transform: scaleX(1); }
}

/* 数字爆破：先大再收 + 亮度脉冲 */
@keyframes stat-burst {
  0% {
    opacity: 0;
    transform: scale(1.25) translateY(4px);
    filter: blur(14px) brightness(2.0);
  }
  45% {
    opacity: 0.9;
    filter: blur(2px) brightness(1.35);
  }
  100% {
    opacity: 1;
    transform: scale(1) translateY(0);
    filter: blur(0) brightness(1);
  }
}

@keyframes tag-slip {
  from { opacity: 0; transform: translateX(-10px); }
  to   { opacity: 1; transform: translateX(0); }
}

/* 数字底部常驻脉冲光晕 */
@keyframes stat-pulse {
  0%, 100% { opacity: 0.30; transform: scaleX(0.82); }
  50%       { opacity: 0.55; transform: scaleX(1.06); }
}

/* ═══════════════════════════════════════════════
   ELEMENT STYLES

   ── 四季藤蔓 (Vine) ──────────────────────────
   SVG 绝对定位在 HUD 四周，用 CSS 自定义属性
   (--v-grow / --v-leaf / --v-bloom / --v-fruit / --v-wither)
   驱动生长·开花·结果·枯萎全过程。
   ═══════════════════════════════════════════════ */

.hud-vine {
  position: absolute;
  top: -26px; left: -8px; right: -16px; bottom: -26px;
  width: calc(100% + 24px);
  height: calc(100% + 52px);
  overflow: visible;
  pointer-events: none;
  opacity: calc(1 - var(--v-fade, 0) * 0.65);
}

/* HUD 卡片内藤蔓：同样使用 RGB 变量 */
.hud-vine .v-stem {
  stroke-width: 1.3;
  stroke-linecap: round;
  fill: none;
  stroke: rgba(var(--v-stem-rgb, 140,190,130), 0.45);
  stroke-dasharray: 1;
}
.hud-vine .v-stem--main  { stroke-dashoffset: calc(1 - var(--v-grow, 0)); }
.hud-vine .v-stem--top   { stroke-dashoffset: calc(1 - var(--v-branch, 0)); }
.hud-vine .v-stem--right { stroke-dashoffset: calc(1 - var(--v-branch, 0) * 0.85); stroke-width: 1.0; }

.hud-vine .v-tendril {
  stroke-width: 0.8;
  stroke-linecap: round;
  fill: none;
  stroke: rgba(var(--v-stem-rgb, 140,190,130), 0.30);
  stroke-dasharray: 1;
  stroke-dashoffset: calc(1 - var(--v-branch, 0));
}

.hud-vine .v-leaf {
  fill: rgba(var(--v-leaf-rgb, 140,190,130), 0.50);
  opacity: var(--v-leaf, 0);
}

.hud-vine .v-flower-halo {
  fill: rgba(var(--v-flower-rgb, 240,210,200), 0.08);
  opacity: var(--v-bloom, 0);
  filter: blur(3px);
}
.hud-vine .v-flower-petal {
  fill: rgba(var(--v-flower-rgb, 240,210,200), 0.55);
  opacity: var(--v-bloom, 0);
}
.hud-vine .v-flower-core {
  fill: rgba(255, 230, 180, 0.70);
  opacity: var(--v-bloom, 0);
}

.hud-vine .v-fruit {
  fill: rgba(var(--v-fruit-rgb, 200,170,100), 0.50);
  opacity: var(--v-fruit, 0);
}

/* ── 入场动画：卡片切换时藤蔓柔和渐入 ── */
.hud-switch-enter-active .hud-vine {
  animation: vine-materialize 0.9s cubic-bezier(0.16,1,0.3,1) 0.06s both;
}
@keyframes vine-materialize {
  from { opacity: 0; filter: blur(4px); }
  to   { opacity: calc(1 - var(--v-fade, 0) * 0.65); filter: blur(0); }
}

/* ═══════════════════════════════════════════════
   HUD ELEMENT STYLES
   ═══════════════════════════════════════════════ */

.hud-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 18px;
}
.hud-seq {
  font-size: 13px;
  color: #8acaba;
  opacity: 0.70;
  flex-shrink: 0;
}
.hud-tags {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.hud-tag {
  font-family: "Space Grotesk", "Noto Sans SC", sans-serif;
  font-size: 10px;
  padding: 3px 10px;
  border-bottom: 1px solid rgba(199,221,208,0.32);
  color: rgba(199,221,208,0.72);
  letter-spacing: 1.6px;
  text-transform: uppercase;
  /* 无框线胶囊：只用下划线 */
}

.hud-title {
  font-family: "Cormorant Garamond", "Noto Serif SC", serif;
  font-size: clamp(26px, 3.2vw, 44px);
  font-weight: 400;
  margin: 0 0 16px;
  line-height: 1.12;
  color: #ffffff;
  letter-spacing: 1px;
  text-shadow:
    0 0 48px rgba(138,202,186,0.14),
    0 6px 24px rgba(0,0,0,0.60),
    0 2px 6px rgba(0,0,0,0.35);
}

.hud-divider {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 18px;
  transform-origin: left center;
}
.hud-divider-wing {
  flex: 1;
  height: 1px;
  background: linear-gradient(
    90deg,
    rgba(199,221,208,0.32) 0%,
    rgba(199,221,208,0.04) 100%
  );
}
.hud-divider-wing--r {
  background: linear-gradient(
    270deg,
    rgba(199,221,208,0.12) 0%,
    rgba(199,221,208,0.02) 100%
  );
}
.hud-divider-gem {
  font-size: 9px;
  color: rgba(138,202,186,0.50);
  line-height: 1;
  flex-shrink: 0;
}

.hud-detail {
  font-family: "Noto Sans SC", sans-serif;
  font-size: 13px;
  line-height: 1.85;
  color: rgba(255,255,255,0.68);
  margin: 0 0 30px;
  font-weight: 300;
  text-shadow: 0 2px 10px rgba(0,0,0,0.50);
}

/* ─── 数据统计区 ─── */
.hud-stat {
  position: relative;
  display: flex;
  align-items: center;
  gap: 14px;
}
.hud-stat-num {
  font-family: "Cormorant Garamond", serif;
  font-size: clamp(36px, 4vw, 52px);
  font-weight: 300;
  color: #c7ddd0;
  line-height: 1;
  text-shadow:
    0 0 32px rgba(138,202,186,0.35),
    0 4px 16px rgba(0,0,0,0.45);
  flex-shrink: 0;
}
.hud-stat-right {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.hud-stat-label {
  font-family: "Space Grotesk", "Noto Sans SC", sans-serif;
  font-size: 11px;
  letter-spacing: 2.5px;
  text-transform: uppercase;
  color: rgba(255,255,255,0.40);
  text-shadow: 0 2px 6px rgba(0,0,0,0.40);
}
.hud-stat-icon {
  font-size: 15px;
  color: rgba(138,202,186,0.50);
}
.hud-stat-glow {
  position: absolute;
  bottom: -10px; left: 0;
  width: 90px; height: 20px;
  border-radius: 50%;
  background: radial-gradient(
    ellipse,
    rgba(138,202,186,0.28) 0%,
    transparent 72%
  );
  filter: blur(8px);
  animation: stat-pulse 3.6s ease-in-out infinite;
  pointer-events: none;
}

/* ═══════════════════════════════════════════════
   RESPONSIVE
   ═══════════════════════════════════════════════ */
@media (max-width: 900px) {
  .hud-overlay {
    left: 5%;
    right: 5%;
    width: auto;
    top: auto !important;
    bottom: 10%;
    transform: none !important;
    padding-left: 28px;
  }
  .hud-switch-leave-to {
    transform: translateY(-14px) scale(0.97) !important;
  }
  .hud-title {
    font-size: clamp(22px, 5.5vw, 32px);
  }
}

@media (prefers-reduced-motion: reduce) {
  .hud-switch-leave-active,
  .hud-switch-leave-active .hud-meta,
  .hud-switch-leave-active .hud-title,
  .hud-switch-leave-active .hud-divider,
  .hud-switch-leave-active .hud-detail,
  .hud-switch-leave-active .hud-stat {
    transition-duration: 0.01ms !important;
  }
  .hud-switch-enter-active .hud-rail-line,
  .hud-switch-enter-active .hud-rail-dot,
  .hud-switch-enter-active .hud-scan,
  .hud-switch-enter-active .hud-meta,
  .hud-switch-enter-active .hud-title,
  .hud-switch-enter-active .hud-divider,
  .hud-switch-enter-active .hud-detail,
  .hud-switch-enter-active .hud-stat,
  .hud-switch-enter-active .hud-tag {
    animation-duration: 0.01ms !important;
    animation-delay: 0ms !important;
  }
  .hud-stat-glow { animation: none; }
  .hud-vine { display: none; }
  /* 降低动态偏好时：禁用花朵呼吸与摆动 */
  .scene-vine .v-blossom--scene,
  .scene-vine .v-blossom-petals,
  .scene-vine .v-flower-halo {
    animation: none !important;
  }
  /* 让茎干直接到终态，无过渡 */
  .scene-vine .v-stem,
  .scene-vine .v-stem--sub {
    transition: none !important;
  }
}
</style>
