const clamp01 = (value) => Math.max(0, Math.min(1, value))

export const introScenePoses = {
  arrival:   { orbitRadius: 22.0, azimuth: 0,           camY: 3.2, lookX: 0, lookY: 2.4, dolly: 0 },
  diagnosis: { orbitRadius: 16.0, azimuth: Math.PI*0.5, camY: 3.8, lookX: 0, lookY: 2.4, dolly: 0 },
  graph:     { orbitRadius: 14.0, azimuth: Math.PI,     camY: 4.2, lookX: 0, lookY: 2.4, dolly: 0 },
  warning:   { orbitRadius: 16.0, azimuth: Math.PI*1.5, camY: 3.8, lookX: 0, lookY: 2.4, dolly: 0 },
  delivery:  { orbitRadius: 22.0, azimuth: Math.PI*2,   camY: 3.2, lookX: 0, lookY: 2.4, dolly: 0 },
}

export function resolveIntroSceneTarget({
  sceneFocus = 'arrival',
  progress = 0,
  pointerX = 0,
  pointerY = 0,
  velocity = 0,
} = {}) {
  const clamped = clamp01(progress)
  
  // 摄像机环绕感：相机左右做轻微的平移/环绕，头尾回到中线，以确保首尾正面
  const orbitSweep = Math.sin(clamped * Math.PI) * 0.85
  
  // 电影级推拉镜头 (Dolly)：一开始较远，中间靠近，最后再拉远
  const baseRadius = 24.0
  const dollyIn = Math.sin(clamped * Math.PI) * 10.0
  const radius = baseRadius - dollyIn
  
  // 俯视 -> 仰视 -> 正视
  let camY, lookY;
  if (clamped < 0.5) {
    const t = clamped / 0.5; 
    const e = t * t * (3 - 2 * t); // smoothstep
    camY = 5.0 - 4.0 * e;  // 5.0 -> 1.0 (高到低)
    lookY = 1.0 + 2.0 * e; // 1.0 -> 3.0 (低到高)
  } else {
    const t = (clamped - 0.5) / 0.5;
    const e = t * t * (3 - 2 * t);
    camY = 1.0 + 1.6 * e;  // 1.0 -> 2.6 (低到平)
    lookY = 3.0 - 0.4 * e; // 3.0 -> 2.6 (高到平)
  }
  
  const velocityLead = Math.max(-1, Math.min(1, velocity)) * 0.25
  const azimuth = orbitSweep + velocityLead
  
  const camX = Math.sin(azimuth) * radius
  const camZ = Math.cos(azimuth) * radius

  return {
    camX: camX + pointerX * 0.15,
    camY: camY + pointerY * -0.15,
    camZ: camZ,
    lookX: pointerX * 0.05,
    lookY: lookY + pointerY * -0.05,
  }
}

export function resolveStatueProgressRotation({
  progress = 0,
  baseRotation = 0.18,
  turns = 1,
} = {}) {
  // 保证首尾时角度回到 baseRotation，中间旋转完整的一周 (Math.PI * 2)
  return baseRotation + clamp01(progress) * Math.PI * 2 * turns
}
