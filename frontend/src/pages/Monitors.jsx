import { useState, useEffect } from 'react'
import { Loader2, Plus, Trash2 } from 'lucide-react'
import { api } from '../api'

export default function Monitors() {
  const [monitors, setMonitors] = useState([])
  const [showForm, setShowForm] = useState(false)
  const [checking, setChecking] = useState(false)
  const [form, setForm] = useState({ name: '', query: '', max_price: '', min_score: '6.0' })

  const load = () => api.getMonitors().then(setMonitors).catch(() => {})
  useEffect(() => { load() }, [])

  const handleCreate = async (e) => {
    e.preventDefault()
    await api.createMonitor({
      name: form.name,
      query: form.query,
      max_price: form.max_price ? Number(form.max_price) : null,
      min_score: Number(form.min_score) || 6.0,
    })
    setForm({ name: '', query: '', max_price: '', min_score: '6.0' })
    setShowForm(false)
    load()
  }

  const toggleEnabled = async (m) => {
    await api.updateMonitor(m.id, { enabled: !m.enabled })
    load()
  }

  const handleCheckNow = async () => {
    setChecking(true)
    try {
      await api.checkMonitorsNow()
    } catch {}
    setChecking(false)
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-white">Search Monitors</h1>
        <div className="flex gap-3">
          <button
            onClick={handleCheckNow}
            disabled={checking}
            className="px-4 py-2 rounded-lg bg-gray-800 text-gray-300 text-sm hover:bg-gray-700 flex items-center gap-2"
          >
            {checking && <Loader2 size={14} className="animate-spin" />}
            Check Now
          </button>
          <button
            onClick={() => setShowForm(!showForm)}
            className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-sm hover:bg-emerald-500 flex items-center gap-2"
          >
            <Plus size={14} /> Add Monitor
          </button>
        </div>
      </div>

      {showForm && (
        <form onSubmit={handleCreate} className="bg-gray-900 border border-gray-800 rounded-xl p-5 space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <input
              placeholder="Name (e.g. iMac 27)"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              required
              className="px-3 py-2 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm"
            />
            <input
              placeholder="Search query"
              value={form.query}
              onChange={(e) => setForm({ ...form, query: e.target.value })}
              required
              className="px-3 py-2 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm"
            />
            <input
              type="number"
              placeholder="Max price"
              value={form.max_price}
              onChange={(e) => setForm({ ...form, max_price: e.target.value })}
              className="px-3 py-2 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm"
            />
            <input
              type="number"
              step="0.5"
              placeholder="Min score (default 6.0)"
              value={form.min_score}
              onChange={(e) => setForm({ ...form, min_score: e.target.value })}
              className="px-3 py-2 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm"
            />
          </div>
          <button type="submit" className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-sm hover:bg-emerald-500">
            Create Monitor
          </button>
        </form>
      )}

      <div className="space-y-3">
        {monitors.map((m) => (
          <div key={m.id} className="bg-gray-900 border border-gray-800 rounded-xl p-4 flex items-center justify-between">
            <div>
              <div className="flex items-center gap-3">
                <h3 className="text-white font-medium">{m.name}</h3>
                <span className={`w-2 h-2 rounded-full ${m.enabled ? 'bg-emerald-400' : 'bg-gray-600'}`} />
              </div>
              <div className="text-sm text-gray-400 mt-1">
                Query: "{m.query}" | Max: {m.max_price ? `€${m.max_price}` : 'any'} | Min score: {m.min_score}
              </div>
              {m.last_checked_at && (
                <div className="text-xs text-gray-500 mt-1">Last checked: {m.last_checked_at}</div>
              )}
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => toggleEnabled(m)}
                className={`px-3 py-1 text-xs rounded-lg ${
                  m.enabled ? 'bg-emerald-600/20 text-emerald-400' : 'bg-gray-800 text-gray-500'
                }`}
              >
                {m.enabled ? 'Enabled' : 'Disabled'}
              </button>
              <button
                onClick={() => { api.deleteMonitor(m.id); load() }}
                className="p-2 text-gray-500 hover:text-red-400"
              >
                <Trash2 size={14} />
              </button>
            </div>
          </div>
        ))}
        {monitors.length === 0 && (
          <p className="text-gray-500 text-center py-8">No monitors yet. Add one to start tracking deals.</p>
        )}
      </div>
    </div>
  )
}
