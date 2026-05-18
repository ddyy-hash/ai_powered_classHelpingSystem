import { summarizeWarningTrends } from '../src/utils/warningInsights.js'

const trends = summarizeWarningTrends(
  [{ level: 'high', trigger: '循环控制' }],
  { by_level: { high: 1, medium: 2, low: 3 } }
)

if (trends.length !== 3) throw new Error('trend length mismatch')
if (!trends[0].description.includes('1')) throw new Error('high trend mismatch')
if (!trends[2].description.includes('循环控制')) throw new Error('trigger trend mismatch')

console.log('warning trends ok')
