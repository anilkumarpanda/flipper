import { useState, useEffect } from 'react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, BarChart, Bar } from 'recharts'
import { api } from '../api'

export default function Stats() {
  const [stats, setStats] = useState(null)
  const [monthly, setMonthly] = useState({})

  useEffect(() => {
    api.getStats().then(setStats).catch(() => {})
    api.getMonthlyStats().then((r) => setMonthly(r.monthly || {})).catch(() => {})
  }, [])

  const chartData = Object.entries(monthly).map(([month, data]) => ({
    month,
    profit: data.profit,
    revenue: data.revenue,
    cost: data.cost,
    deals: data.count,
  }))

  const pipeline = stats?.pipeline || {}
  const funnelData = [
    { stage: 'Evaluated', count: stats?.total_evaluated || 0 },
    { stage: 'Bid Sent', count: pipeline.bid_sent || 0 },
    { stage: 'Bought', count: stats?.total_bought || 0 },
    { stage: 'Sold', count: stats?.total_sold || 0 },
  ]

  return (
    <div className="space-y-8 max-w-5xl">
      <h1 className="text-2xl font-bold text-white">Stats</h1>

      {/* Summary */}
      {stats && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <div className="text-gray-400 text-sm">Total Profit</div>
            <div className="text-2xl font-bold text-emerald-400 mt-1">€{stats.total_profit}</div>
          </div>
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <div className="text-gray-400 text-sm">Avg Margin</div>
            <div className="text-2xl font-bold text-white mt-1">€{stats.avg_margin}</div>
          </div>
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <div className="text-gray-400 text-sm">Deals Sold</div>
            <div className="text-2xl font-bold text-white mt-1">{stats.total_sold}</div>
          </div>
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <div className="text-gray-400 text-sm">Conversion</div>
            <div className="text-2xl font-bold text-white mt-1">{stats.conversion_rate}%</div>
          </div>
        </div>
      )}

      {/* Profit chart */}
      {chartData.length > 0 && (
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
          <h2 className="text-lg font-semibold text-white mb-4">Monthly Profit</h2>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis dataKey="month" stroke="#9ca3af" fontSize={12} />
              <YAxis stroke="#9ca3af" fontSize={12} tickFormatter={(v) => `€${v}`} />
              <Tooltip
                contentStyle={{ backgroundColor: '#1f2937', border: '1px solid #374151', borderRadius: '8px' }}
                labelStyle={{ color: '#9ca3af' }}
              />
              <Line type="monotone" dataKey="profit" stroke="#22c55e" strokeWidth={2} dot={{ fill: '#22c55e' }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Funnel */}
      <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
        <h2 className="text-lg font-semibold text-white mb-4">Deal Funnel</h2>
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={funnelData} layout="vertical">
            <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
            <XAxis type="number" stroke="#9ca3af" fontSize={12} />
            <YAxis dataKey="stage" type="category" stroke="#9ca3af" fontSize={12} width={80} />
            <Tooltip
              contentStyle={{ backgroundColor: '#1f2937', border: '1px solid #374151', borderRadius: '8px' }}
            />
            <Bar dataKey="count" fill="#6366f1" radius={[0, 4, 4, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Monthly P&L table */}
      {Object.keys(monthly).length > 0 && (
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
          <h2 className="text-lg font-semibold text-white mb-4">Monthly P&L</h2>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-gray-400 border-b border-gray-800">
                <th className="text-left py-2">Month</th>
                <th className="text-right py-2">Revenue</th>
                <th className="text-right py-2">Cost</th>
                <th className="text-right py-2">Profit</th>
                <th className="text-right py-2">Deals</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(monthly).map(([month, data]) => (
                <tr key={month} className="border-b border-gray-800/50">
                  <td className="py-2 text-white">{month}</td>
                  <td className="py-2 text-right text-white">€{Math.round(data.revenue)}</td>
                  <td className="py-2 text-right text-gray-400">€{Math.round(data.cost)}</td>
                  <td className={`py-2 text-right font-medium ${data.profit >= 0 ? 'text-emerald-400' : 'text-red-400'}`}>
                    €{Math.round(data.profit)}
                  </td>
                  <td className="py-2 text-right text-gray-400">{data.count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
