<template>
  <div class="media-deck" aria-hidden="true">
    <article
      v-for="card in cards"
      :key="card.id"
      class="media-card"
      :class="[
        `media-card--${card.kind || 'image'}`,
        { 'media-card--focus': card.isFocus },
      ]"
      :style="cardStyle(card)"
    >
      <div class="media-card__surface"></div>
      <div class="media-card__eyebrow">
        <span class="media-card__accent" :style="{ background: card.accent || '#49C5B6' }"></span>
        <span>{{ card.meta }}</span>
      </div>

      <div v-if="card.kind === 'video'" class="media-card__play">
        <span class="media-card__play-ring"></span>
        <span class="media-card__play-icon"></span>
      </div>

      <h3>{{ card.title }}</h3>
      <p>{{ card.body }}</p>
    </article>
  </div>
</template>

<script setup>
const props = defineProps({
  cards: {
    type: Array,
    default: () => [],
  },
})

function cardStyle(card) {
  return {
    '--card-x': `${card.x}%`,
    '--card-y': `${card.y}%`,
    '--card-rotate': `${card.rotate}deg`,
    '--card-scale': card.scale,
    '--card-opacity': card.opacity,
    '--card-blur': `${card.blur}px`,
    zIndex: card.zIndex,
  }
}
</script>

<style scoped>
.media-deck {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.media-card {
  position: absolute;
  left: 50%;
  top: 50%;
  width: clamp(12rem, 16vw, 18rem);
  min-height: 12rem;
  padding: 1.1rem 1rem 1rem;
  border: none;
  overflow: hidden;
  color: rgba(255, 255, 255, 0.94);
  background: linear-gradient(160deg, rgba(13, 18, 15, 0.84), rgba(26, 34, 28, 0.72));
  box-shadow:
    0 28px 48px rgba(0, 0, 0, 0.22),
    0 0 0 1px rgba(255, 255, 255, 0.08);
  opacity: var(--card-opacity);
  transform:
    translate3d(var(--card-x), var(--card-y), 0)
    rotateZ(var(--card-rotate))
    scale(var(--card-scale));
  filter: blur(var(--card-blur));
  transition:
    transform 360ms cubic-bezier(0.16, 1, 0.3, 1),
    opacity 260ms ease,
    filter 260ms ease;
}

.media-card__surface {
  position: absolute;
  inset: 0;
  background:
    linear-gradient(135deg, rgba(73, 197, 182, 0.22), transparent 38%),
    radial-gradient(circle at 80% 18%, rgba(255, 255, 255, 0.14), transparent 24%),
    linear-gradient(180deg, transparent, rgba(255, 255, 255, 0.04));
}

.media-card--focus {
  width: clamp(16rem, 21vw, 24rem);
  min-height: 15rem;
  box-shadow:
    0 36px 60px rgba(0, 0, 0, 0.3),
    0 0 0 1px rgba(255, 255, 255, 0.12);
}

.media-card--quote {
  background: linear-gradient(155deg, rgba(18, 21, 18, 0.72), rgba(34, 45, 39, 0.62));
}

.media-card--signal {
  min-height: 10rem;
  background: linear-gradient(160deg, rgba(17, 22, 18, 0.68), rgba(31, 39, 34, 0.54));
}

.media-card__eyebrow {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  color: rgba(255, 255, 255, 0.72);
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
}

.media-card__accent {
  width: 1.5rem;
  height: 1px;
}

.media-card h3,
.media-card p,
.media-card__play {
  position: relative;
  z-index: 1;
}

.media-card h3 {
  margin-top: 1rem;
  max-width: 12ch;
  font-family: 'Cormorant Garamond', 'Noto Serif SC', serif;
  font-size: clamp(2rem, 2.7vw, 3.2rem);
  line-height: 0.94;
  letter-spacing: -0.04em;
}

.media-card p {
  margin-top: 0.85rem;
  max-width: 20ch;
  color: rgba(255, 255, 255, 0.72);
  font-size: 0.92rem;
  line-height: 1.7;
}

.media-card__play {
  margin-top: 1.2rem;
  width: 4.4rem;
  height: 4.4rem;
}

.media-card__play-ring,
.media-card__play-icon {
  position: absolute;
  inset: 0;
  border-radius: 999px;
}

.media-card__play-ring {
  border: 1px solid rgba(255, 255, 255, 0.46);
  background: rgba(255, 255, 255, 0.04);
}

.media-card__play-icon {
  inset: 50% auto auto 50%;
  width: 0;
  height: 0;
  border-left: 0.9rem solid rgba(255, 255, 255, 0.9);
  border-top: 0.55rem solid transparent;
  border-bottom: 0.55rem solid transparent;
  transform: translate(-32%, -50%);
}

@media (max-width: 960px) {
  .media-card {
    width: min(17rem, 70vw);
    min-height: auto;
  }

  .media-card--focus {
    width: min(18rem, 76vw);
  }
}

@media (max-width: 720px) {
  .media-card:not(.media-card--focus) {
    opacity: 0;
  }

  .media-card--focus {
    left: auto;
    right: 1rem;
    top: auto;
    bottom: 6rem;
    transform: none;
    filter: none;
    width: min(17rem, calc(100% - 2rem));
  }
}
</style>
