import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import URLInput from '../components/URLInput'
import PipelineCard from '../components/PipelineCard'

export default function Dashboard() {
  const [stats, setStats] = useState(null)
  const [recentDeals, setRecentDeals] = useState([])
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  useEffect(() => {
    api.getStats().then(setStats).catch(() => {})
    api.getDeals().then((d) => setRecentDeals(d.slice(0, 5))).catch(() => {})
  }, [])

  const handleQuickAnalyze = async (url, additionalContext, images) => {
    setLoading(true)
    try {
      await api.analyzeDeal(url, undefined, { additionalContext, images })
      navigate('/analyze')
    } catch {
      // handled in analyze page
    } finally {
      setLoading(false)
    }
  }

  const pipeline = stats?.pipeline || {}

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-white mb-2">Dashboard</h1>
        <URLInput onAnalyze={handleQuickAnalyze} loading={loading} />
      </div>

      {/* Pipeline cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: 'Evaluating', key: 'evaluating', color: 'text-blue-400' },
          { label: 'Bid Sent', key: 'bid_sent', color: 'text-yellow-400' },
          { label: 'Bought', key: 'bought', color: 'text-emerald-400' },
          { label: 'Sold', key: 'sold', color: 'text-purple-400' },
        ].map(({ label, key, color }) => (
          <div key={key} className="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <div className="text-gray-400 text-sm">{label}</div>
            <div className={`text-3xl font-bold mt-1 ${color}`}>{pipeline[key] || 0}</div>
          </div>
        ))}
      </div>

      {/* Quick stats */}
      {stats && (
        <div className="grid grid-cols-3 gap-4">
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <div className="text-gray-400 text-sm">Total Profit</div>
            <div className="text-2xl font-bold text-emerald-400 mt-1">€{stats.total_profit}</div>
          </div>
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <div className="text-gray-400 text-sm">Avg Margin</div>
            <div className="text-2xl font-bold text-white mt-1">€{stats.avg_margin}</div>
          </div>
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <div className="text-gray-400 text-sm">Conversion Rate</div>
            <div className="text-2xl font-bold text-white mt-1">{stats.conversion_rate}%</div>
          </div>
        </div>
      )}

      {/* Recent deals */}
      {recentDeals.length > 0 && (
        <div>
          <h2 className="text-lg font-semibold text-white mb-3">Recent Deals</h2>
          <div className="space-y-3">
            {recentDeals.map((deal) => (
              <PipelineCard key={deal.id} deal={deal} onClick={() => navigate(`/pipeline`)} />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
