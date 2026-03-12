import { useState, useEffect } from 'react'
import { api } from '../api'
import VerdictBadge from '../components/VerdictBadge'
import MessageComposer from '../components/MessageComposer'

const STATES = [
  { key: 'evaluating', label: 'Evaluating', color: 'border-blue-500' },
  { key: 'bid_sent', label: 'Bid Sent', color: 'border-yellow-500' },
  { key: 'negotiating', label: 'Negotiating', color: 'border-orange-500' },
  { key: 'bought', label: 'Bought', color: 'border-emerald-500' },
  { key: 'listed', label: 'Listed', color: 'border-purple-500' },
  { key: 'sold', label: 'Sold', color: 'border-pink-500' },
]

export default function Pipeline() {
  const [deals, setDeals] = useState([])
  const [selected, setSelected] = useState(null)

  const load = () => api.getDeals().then(setDeals).catch(() => {})
  useEffect(() => { load() }, [])

  const moveToState = async (dealId, newState) => {
    await api.updateDeal(dealId, { state: newState })
    load()
    if (selected?.id === dealId) {
      setSelected((prev) => ({ ...prev, state: newState }))
    }
  }

  return (
    <div className="flex gap-6 h-[calc(100vh-4rem)] overflow-hidden">
      {/* Kanban board */}
      <div className="flex-1 flex gap-4 overflow-x-auto pb-4">
        {STATES.map(({ key, label, color }) => {
          const columnDeals = deals.filter((d) => d.state === key)
          return (
            <div key={key} className="min-w-[220px] flex flex-col">
              <div className={`text-sm font-semibold text-gray-400 mb-3 pb-2 border-b-2 ${color}`}>
                {label} <span className="text-gray-600 ml-1">({columnDeals.length})</span>
              </div>
              <div className="flex-1 overflow-y-auto space-y-2">
                {columnDeals.map((deal) => (
                  <div
                    key={deal.id}
                    onClick={() => setSelected(deal)}
                    className={`bg-gray-900 border rounded-lg p-3 cursor-pointer transition-colors ${
                      selected?.id === deal.id ? 'border-emerald-500' : 'border-gray-800 hover:border-gray-600'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-1 mb-1">
                      <span className="text-xs font-medium text-white line-clamp-2">{deal.title}</span>
                    </div>
                    <div className="flex items-center gap-2 mt-1">
                      <VerdictBadge verdict={deal.verdict} />
                      <span className="text-xs text-gray-500">{deal.deal_score}/10</span>
                    </div>
                    <div className="text-xs text-gray-500 mt-1">
                      {deal.asking_price ? `€${deal.asking_price}` : 'Bieden'}
                      {deal.estimated_profit_high ? ` | +€${deal.estimated_profit_high}` : ''}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )
        })}
      </div>

      {/* Detail panel */}
      {selected && (
        <div className="w-96 bg-gray-900 border-l border-gray-800 p-5 overflow-y-auto shrink-0">
          <div className="flex justify-between items-start mb-4">
            <h3 className="text-lg font-bold text-white">{selected.title}</h3>
            <button onClick={() => setSelected(null)} className="text-gray-500 hover:text-white text-lg">&times;</button>
          </div>

          <div className="space-y-3 mb-6">
            <div className="flex justify-between text-sm">
              <span className="text-gray-400">Score</span>
              <span className="text-white font-medium">{selected.deal_score}/10</span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-gray-400">Asking</span>
              <span className="text-white">{selected.asking_price ? `€${selected.asking_price}` : 'Bieden'}</span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-gray-400">Fair Value</span>
              <span className="text-white">€{selected.fair_value_low} - €{selected.fair_value_high}</span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-gray-400">Buy Target</span>
              <span className="text-emerald-400">€{selected.buy_target}</span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-gray-400">Location</span>
              <span className="text-white">{selected.location} ({selected.travel_minutes} min)</span>
            </div>
          </div>

          {/* Move to state */}
          <div className="mb-6">
            <label className="text-sm text-gray-400 block mb-2">Move to:</label>
            <div className="flex flex-wrap gap-2">
              {STATES.filter(s => s.key !== selected.state).map(({ key, label }) => (
                <button
                  key={key}
                  onClick={() => moveToState(selected.id, key)}
                  className="px-3 py-1 text-xs rounded-lg bg-gray-800 text-gray-300 hover:bg-gray-700"
                >
                  {label}
                </button>
              ))}
              <button
                onClick={() => moveToState(selected.id, 'passed')}
                className="px-3 py-1 text-xs rounded-lg bg-red-900/30 text-red-400 hover:bg-red-900/50"
              >
                Pass
              </button>
            </div>
          </div>

          {/* Link */}
          <a
            href={selected.url}
            target="_blank"
            rel="noreferrer"
            className="block text-sm text-emerald-400 hover:underline mb-6"
          >
            Open on Marktplaats
          </a>

          {/* Message composer */}
          <MessageComposer dealId={selected.id} buyTarget={selected.buy_target} />
        </div>
      )}
    </div>
  )
}
