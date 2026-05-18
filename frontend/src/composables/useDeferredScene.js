import { onBeforeUnmount, onMounted, ref } from 'vue'

function shouldSkipHeavyScene() {
  if (typeof window === 'undefined') return true

  const reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches ?? false
  const connection = navigator.connection || navigator.mozConnection || navigator.webkitConnection
  const saveData = Boolean(connection?.saveData)
  const slowNetwork = ['slow-2g', '2g'].includes(connection?.effectiveType)

  return reduceMotion || saveData || slowNetwork
}

export function useDeferredScene(options = {}) {
  const { delay = 250 } = options
  const showScene = ref(false)
  let timeoutId = null
  let idleId = null

  onMounted(() => {
    if (shouldSkipHeavyScene()) return

    const reveal = () => {
      timeoutId = window.setTimeout(() => {
        showScene.value = true
      }, delay)
    }

    if (typeof window.requestIdleCallback === 'function') {
      idleId = window.requestIdleCallback(reveal, { timeout: delay + 500 })
    } else {
      reveal()
    }
  })

  onBeforeUnmount(() => {
    if (timeoutId !== null) window.clearTimeout(timeoutId)
    if (idleId !== null && typeof window.cancelIdleCallback === 'function') {
      window.cancelIdleCallback(idleId)
    }
  })

  return { showScene }
}
