const BASE = import.meta.env.VITE_API_URL || ''

export const tokenStore = {
  get: () => { try { return localStorage.getItem('krishi_token') } catch { return null } },
  set: (t) => { try { localStorage.setItem('krishi_token', t) } catch { /* ignore */ } },
  clear: () => { try { localStorage.removeItem('krishi_token') } catch { /* ignore */ } },
}

async function request(path, { method = 'GET', body, form } = {}) {
  const headers = {}
  const token = tokenStore.get()
  if (token) headers.Authorization = `Bearer ${token}`
  let payload
  if (form) payload = form
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }

  const res = await fetch(`${BASE}${path}`, { method, headers, body: payload })
  if (!res.ok) {
    let detail = res.statusText
    try { detail = (await res.json()).detail || detail } catch { /* not json */ }
    const err = new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
    err.status = res.status
    throw err
  }
  return res.json()
}

function audioExtension(type) {
  return type.includes('mp4') ? 'm4a'
    : type.includes('ogg') ? 'ogg'
      : type.includes('wav') ? 'wav'
        : 'webm'
}

export const api = {
  login: (email, password) => request('/api/auth/login', { method: 'POST', body: { email, password } }),
  farmerAccess: (data) => request('/api/auth/farmer/access', { method: 'POST', body: data }),
  register: (data) => request('/api/auth/register', { method: 'POST', body: data }),
  adminRegister: (data) => request('/api/auth/admin/register', { method: 'POST', body: data }),
  me: () => request('/api/auth/me'),

  ask: (question, language) => request('/api/query', { method: 'POST', body: { question, language, want_audio: true } }),
  askVoice: (blob, language) => {
    const form = new FormData()
    form.append('audio', blob, `voice.${audioExtension(blob.type)}`)
    form.append('language', language)
    form.append('want_audio', 'true')
    return request('/api/query/voice', { method: 'POST', form })
  },
  transcribe: (blob, language) => {
    const form = new FormData()
    form.append('audio', blob, `voice.${audioExtension(blob.type)}`)
    form.append('language', language)
    return request('/api/query/transcribe', { method: 'POST', form })
  },

  dashboard: {
    options: () => request('/api/dashboard/options'),
    summary: (p) => request(`/api/dashboard/summary?${new URLSearchParams(Object.entries(p).filter(([, v]) => v !== '' && v != null))}`),
  },
  schemes: (level) => request(`/api/schemes${level ? `?level=${level}` : ''}`),
  schemeAudio: (id, language) => request(`/api/schemes/${id}/audio?language=${language}`, { method: 'POST' }),

  admin: {
    importCsv: (file, { source, dryRun, verified = true }) => {
      const f = new FormData()
      f.append('file', file); f.append('source_name', source); f.append('dry_run', dryRun); f.append('verified', verified)
      return request('/api/admin/import/csv', { method: 'POST', form: f })
    },
    schemes: () => request('/api/admin/schemes'),
    saveScheme: (s) => request(`/api/admin/schemes/${s.id}`, { method: 'PUT', body: s }),
    loadSchemeSeed: () => request('/api/admin/schemes/load-seed', { method: 'POST' }),
    verifyScheme: (id, v) => request(`/api/admin/schemes/${id}/verify?verified=${v}`, { method: 'PATCH' }),
    stats: () => request('/api/admin/stats'),
    records: (filters = {}) => {
      const params = new URLSearchParams(Object.entries(filters).filter(([, v]) => v !== '' && v != null))
      return request(`/api/admin/records${params.size ? `?${params}` : ''}`)
    },
    createRecord: (r) => request('/api/admin/records', { method: 'POST', body: r }),
    updateRecord: (id, r) => request(`/api/admin/records/${id}`, { method: 'PATCH', body: r }),
    setVerified: (id, v) => request(`/api/admin/records/${id}/verify?verified=${v}`, { method: 'PATCH' }),
    deleteRecord: (id) => request(`/api/admin/records/${id}`, { method: 'DELETE' }),
    sources: () => request('/api/admin/sources'),
    createSource: (s) => request('/api/admin/sources', { method: 'POST', body: s }),
    deleteSource: (id) => request(`/api/admin/sources/${id}`, { method: 'DELETE' }),
    ingest: () => request('/api/admin/ingest/agmarknet', { method: 'POST' }),
    users: () => request('/api/admin/users'),
    setRole: (id, role) => request(`/api/admin/users/${id}/role`, { method: 'PATCH', body: { role } }),
  },
}
