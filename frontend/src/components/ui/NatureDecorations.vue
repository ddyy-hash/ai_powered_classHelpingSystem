<template>
  <!-- 精致植物装饰组件 - 用于功能页角落 -->
  <div class="nature-decorations" aria-hidden="true">
    <!-- 左上角 - 蕨类植物 -->
    <svg class="nature-deco nature-deco--tl" viewBox="0 0 200 300" fill="none">
      <!-- 主茎 -->
      <path d="M100 300 Q100 200 120 100" stroke="rgba(120, 53, 15, 0.15)" stroke-width="2" fill="none"/>
      <!-- 蕨叶 - 左侧 -->
      <path d="M100 280 Q60 260 40 230" stroke="rgba(120, 53, 15, 0.12)" stroke-width="1.5" fill="none"/>
      <path d="M100 250 Q55 225 35 190" stroke="rgba(120, 53, 15, 0.10)" stroke-width="1.5" fill="none"/>
      <path d="M100 220 Q65 195 45 160" stroke="rgba(120, 53, 15, 0.12)" stroke-width="1.5" fill="none"/>
      <path d="M100 190 Q70 165 50 130" stroke="rgba(120, 53, 15, 0.10)" stroke-width="1.5" fill="none"/>
      <path d="M100 160 Q75 135 60 100" stroke="rgba(120, 53, 15, 0.08)" stroke-width="1.5" fill="none"/>
      <!-- 蕨叶 - 右侧 -->
      <path d="M105 275 Q145 255 165 225" stroke="rgba(120, 53, 15, 0.12)" stroke-width="1.5" fill="none"/>
      <path d="M108 245 Q150 220 170 185" stroke="rgba(120, 53, 15, 0.10)" stroke-width="1.5" fill="none"/>
      <path d="M112 215 Q148 190 165 155" stroke="rgba(120, 53, 15, 0.08)" stroke-width="1.5" fill="none"/>
      <path d="M115 185 Q145 160 160 125" stroke="rgba(120, 53, 15, 0.06)" stroke-width="1.5" fill="none"/>
    </svg>

    <!-- 右上角 - 悬挂藤蔓 -->
    <svg class="nature-deco nature-deco--tr" viewBox="0 0 180 250" fill="none">
      <!-- 主藤蔓 -->
      <path d="M90 0 Q95 50 85 100 Q80 150 90 200" stroke="rgba(120, 53, 15, 0.12)" stroke-width="1.5" fill="none"/>
      <!-- 叶子 -->
      <ellipse cx="70" cy="40" rx="12" ry="8" fill="rgba(167, 139, 111, 0.15)" transform="rotate(-30 70 40)"/>
      <ellipse cx="105" cy="70" rx="10" ry="6" fill="rgba(167, 139, 111, 0.12)" transform="rotate(25 105 70)"/>
      <ellipse cx="75" cy="110" rx="11" ry="7" fill="rgba(167, 139, 111, 0.14)" transform="rotate(-20 75 110)"/>
      <ellipse cx="95" cy="150" rx="9" ry="6" fill="rgba(167, 139, 111, 0.10)" transform="rotate(30 95 150)"/>
      <ellipse cx="80" cy="190" rx="10" ry="7" fill="rgba(167, 139, 111, 0.12)" transform="rotate(-25 80 190)"/>
      <!-- 小圆点装饰 -->
      <circle cx="88" cy="60" r="2" fill="rgba(180, 83, 9, 0.2)"/>
      <circle cx="82" cy="130" r="1.5" fill="rgba(180, 83, 9, 0.15)"/>
      <circle cx="92" cy="175" r="2" fill="rgba(180, 83, 9, 0.18)"/>
    </svg>

    <!-- 左下角 - 小花丛 -->
    <svg class="nature-deco nature-deco--bl" viewBox="0 0 220 180" fill="none">
      <!-- 花茎 -->
      <path d="M40 180 Q35 140 45 100" stroke="rgba(120, 53, 15, 0.12)" stroke-width="1.5" fill="none"/>
      <path d="M80 180 Q85 145 75 110" stroke="rgba(120, 53, 15, 0.10)" stroke-width="1.5" fill="none"/>
      <path d="M120 180 Q115 150 125 115" stroke="rgba(120, 53, 15, 0.11)" stroke-width="1.5" fill="none"/>
      <path d="M160 180 Q165 140 155 105" stroke="rgba(120, 53, 15, 0.09)" stroke-width="1.5" fill="none"/>
      
      <!-- 花朵1 -->
      <circle cx="45" cy="95" r="6" fill="rgba(217, 119, 67, 0.2)"/>
      <circle cx="45" cy="95" r="3" fill="rgba(251, 191, 36, 0.25)"/>
      
      <!-- 花朵2 -->
      <circle cx="75" cy="105" r="5" fill="rgba(217, 119, 67, 0.18)"/>
      <circle cx="75" cy="105" r="2.5" fill="rgba(251, 191, 36, 0.22)"/>
      
      <!-- 花朵3 -->
      <circle cx="125" cy="110" r="7" fill="rgba(217, 119, 67, 0.22)"/>
      <circle cx="125" cy="110" r="3.5" fill="rgba(251, 191, 36, 0.28)"/>
      
      <!-- 花朵4 -->
      <circle cx="155" cy="100" r="5.5" fill="rgba(217, 119, 67, 0.16)"/>
      <circle cx="155" cy="100" r="2.8" fill="rgba(251, 191, 36, 0.2)"/>
      
      <!-- 叶子 -->
      <ellipse cx="25" cy="150" rx="15" ry="8" fill="rgba(120, 150, 100, 0.12)" transform="rotate(-15 25 150)"/>
      <ellipse cx="95" cy="160" rx="18" ry="10" fill="rgba(120, 150, 100, 0.10)" transform="rotate(10 95 160)"/>
      <ellipse cx="180" cy="155" rx="16" ry="9" fill="rgba(120, 150, 100, 0.11)" transform="rotate(-8 180 155)"/>
    </svg>

    <!-- 右下角 - 单片大叶子 -->
    <svg class="nature-deco nature-deco--br" viewBox="0 0 200 200" fill="none">
      <!-- 龟背竹叶 -->
      <path d="M50 150 Q30 120 40 80 Q50 40 100 30 Q150 25 170 60 Q185 100 160 140 Q140 175 100 180 Q60 185 50 150Z" 
            fill="rgba(120, 150, 100, 0.08)" stroke="rgba(120, 53, 15, 0.08)" stroke-width="1"/>
      <!-- 叶脉 -->
      <path d="M100 180 Q105 130 100 80 Q95 50 100 30" stroke="rgba(120, 53, 15, 0.1)" stroke-width="1" fill="none"/>
      <path d="M100 120 Q70 100 50 90" stroke="rgba(120, 53, 15, 0.08)" stroke-width="0.8" fill="none"/>
      <path d="M100 100 Q130 85 155 75" stroke="rgba(120, 53, 15, 0.08)" stroke-width="0.8" fill="none"/>
      <path d="M100 140 Q75 125 55 115" stroke="rgba(120, 53, 15, 0.06)" stroke-width="0.8" fill="none"/>
      <path d="M100 70 Q125 55 145 50" stroke="rgba(120, 53, 15, 0.06)" stroke-width="0.8" fill="none"/>
      <!-- 孔洞装饰 -->
      <ellipse cx="75" cy="70" rx="8" ry="6" fill="rgba(250, 250, 249, 0.5)"/>
      <ellipse cx="135" cy="95" rx="6" ry="4" fill="rgba(250, 250, 249, 0.5)"/>
      <ellipse cx="115" cy="145" rx="7" ry="5" fill="rgba(250, 250, 249, 0.5)"/>
    </svg>

    <!-- 散落的叶子装饰 -->
    <svg class="nature-deco nature-deco--scattered" viewBox="0 0 100 100" fill="none">
      <ellipse cx="20" cy="80" rx="8" ry="4" fill="rgba(167, 139, 111, 0.15)" transform="rotate(45 20 80)"/>
      <ellipse cx="85" cy="20" rx="6" ry="3" fill="rgba(167, 139, 111, 0.12)" transform="rotate(-30 85 20)"/>
      <ellipse cx="90" cy="75" rx="5" ry="2.5" fill="rgba(167, 139, 111, 0.10)" transform="rotate(60 90 75)"/>
    </svg>
  </div>
</template>

<style scoped>
.nature-decorations {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 0;
  overflow: hidden;
}

.nature-deco {
  position: absolute;
  opacity: 0.6;
}

/* 左上角蕨类 */
.nature-deco--tl {
  top: 60px;
  left: 280px;
  width: 180px;
  height: 270px;
  animation: gentle-sway 8s ease-in-out infinite;
}

/* 右上角藤蔓 */
.nature-deco--tr {
  top: 0;
  right: 0;
  width: 150px;
  height: 200px;
  animation: gentle-float 10s ease-in-out infinite;
}

/* 左下角花丛 */
.nature-deco--bl {
  bottom: 0;
  left: 280px;
  width: 200px;
  height: 160px;
  animation: gentle-bloom 12s ease-in-out infinite;
}

/* 右下角叶子 */
.nature-deco--br {
  bottom: 0;
  right: 0;
  width: 180px;
  height: 180px;
  animation: gentle-sway 9s ease-in-out infinite reverse;
}

/* 散落叶子 */
.nature-deco--scattered {
  top: 50%;
  right: 5%;
  width: 100px;
  height: 100px;
  opacity: 0.4;
}

/* 动画效果 */
@keyframes gentle-sway {
  0%, 100% { transform: rotate(-2deg) scale(1); }
  50% { transform: rotate(2deg) scale(1.02); }
}

@keyframes gentle-float {
  0%, 100% { transform: translateY(0) rotate(0deg); }
  50% { transform: translateY(-5px) rotate(1deg); }
}

@keyframes gentle-bloom {
  0%, 100% { transform: scale(1); opacity: 0.6; }
  50% { transform: scale(1.03); opacity: 0.7; }
}

/* 响应式 - 小屏幕隐藏 */
@media (max-width: 1200px) {
  .nature-deco--tl,
  .nature-deco--scattered {
    display: none;
  }
}

@media (max-width: 900px) {
  .nature-deco {
    opacity: 0.3;
  }
  .nature-deco--tl,
  .nature-deco--tr {
    width: 100px;
    height: 150px;
  }
  .nature-deco--bl,
  .nature-deco--br {
    width: 120px;
    height: 120px;
  }
}
</style>
