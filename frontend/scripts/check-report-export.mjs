import { exportJsonReport } from '../src/utils/reportExport.js'

if (typeof exportJsonReport !== 'function') {
  throw new Error('exportJsonReport missing')
}

console.log('report export util ok')
