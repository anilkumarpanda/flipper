const API_BASE = '/api'
const API_KEY = localStorage.getItem('flipradar_api_key') || 'change-me-to-a-random-api-key'

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${API_KEY}`,
      ...options.headers,
    },
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || 'Request failed')
  }
  return res.json()
}

export function setApiKey(key) {
  localStorage.setItem('flipradar_api_key', key)
}

export const api = {
  analyzeDeal: async (url, onStep, { additionalContext, images } = {}) => {
    const form = new FormData()
    form.append('url', url)
    if (additionalContext) form.append('additional_context', additionalContext)
    if (images) images.forEach((img) => form.append('images', img))

    const res = await fetch(`${API_BASE}/deals/analyze`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${API_KEY}`,
      },
      body: form,
    })
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }))
      throw new Error(err.detail || 'Request failed')
    }

    // Read SSE stream
    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let result = null

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })

      // Parse SSE events from buffer
      const lines = buffer.split('\n')
      buffer = lines.pop() || '' // keep incomplete line

      let eventType = ''
      for (const line of lines) {
        if (line.startsWith('event: ')) {
          eventType = line.slice(7).trim()
        } else if (line.startsWith('data: ')) {
          const data = JSON.parse(line.slice(6))
          if (eventType === 'step' && onStep) {
            onStep(data)
          } else if (eventType === 'error') {
            throw new Error(data.detail || 'Pipeline error')
          } else if (eventType === 'result') {
            result = data
          }
          eventType = ''
        }
      }
    }

    if (!result) throw new Error('No result received from analysis pipeline')
    return result
  },
  getDeals: (params = {}) => {
    const q = new URLSearchParams(params).toString()
    return request(`/deals${q ? '?' + q : ''}`)
  },
  getDeal: (id) => request(`/deals/${id}`),
  updateDeal: (id, data) => request(`/deals/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  deleteDeal: (id) => request(`/deals/${id}`, { method: 'DELETE' }),
  generateMessage: (id, data) => request(`/deals/${id}/message`, { method: 'POST', body: JSON.stringify(data) }),
  reEvaluateDeal: async (id, userOverrides, onStep, { images } = {}) => {
    const form = new FormData()
    form.append('user_overrides', userOverrides)
    if (images) images.forEach((img) => form.append('images', img))

    const res = await fetch(`${API_BASE}/deals/${id}/re-evaluate`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${API_KEY}` },
      body: form,
    })
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }))
      throw new Error(err.detail || 'Re-evaluation failed')
    }

    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let result = null

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      let eventType = ''
      for (const line of lines) {
        if (line.startsWith('event: ')) {
          eventType = line.slice(7).trim()
        } else if (line.startsWith('data: ')) {
          const data = JSON.parse(line.slice(6))
          if (eventType === 'step' && onStep) onStep(data)
          else if (eventType === 'error') throw new Error(data.detail || 'Re-evaluation error')
          else if (eventType === 'result') result = data
          eventType = ''
        }
      }
    }
    if (!result) throw new Error('No result received from re-evaluation')
    return result
  },
  uploadScreenshot: async (id, file) => {
    const form = new FormData()
    form.append('file', file)
    const res = await fetch(`${API_BASE}/deals/${id}/screenshot`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${API_KEY}` },
      body: form,
    })
    if (!res.ok) throw new Error('Upload failed')
    return res.json()
  },
  getMonitors: () => request('/monitors'),
  createMonitor: (data) => request('/monitors', { method: 'POST', body: JSON.stringify(data) }),
  updateMonitor: (id, data) => request(`/monitors/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  deleteMonitor: (id) => request(`/monitors/${id}`, { method: 'DELETE' }),
  checkMonitorsNow: () => request('/monitors/check-now', { method: 'POST' }),
  getStats: () => request('/stats'),
  getMonthlyStats: () => request('/stats/monthly'),
  getPricingEstimate: (params) => {
    const q = new URLSearchParams(params).toString()
    return request(`/pricing/estimate?${q}`)
  },
}
