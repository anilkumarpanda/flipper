import VerdictBadge from './VerdictBadge'

export default function PipelineCard({ deal, onClick }) {
  return (
    <div
      onClick={() => onClick?.(deal)}
      className="bg-gray-900 border border-gray-800 rounded-xl p-4 cursor-pointer hover:border-gray-600 transition-colors"
    >
      <div className="flex items-start justify-between mb-2">
        <h4 className="text-sm font-medium text-white line-clamp-2 flex-1">{deal.title}</h4>
        <VerdictBadge verdict={deal.verdict} />
      </div>
      <div className="flex items-center gap-4 text-xs text-gray-400 mt-2">
        <span>Score: <span className="text-white font-medium">{deal.deal_score}</span></span>
        <span>Ask: <span className="text-white">{deal.asking_price ? `€${deal.asking_price}` : 'Bieden'}</span></span>
      </div>
      <div className="flex items-center gap-4 text-xs text-gray-400 mt-1">
        {deal.buy_target && <span>Target: <span className="text-emerald-400">€{deal.buy_target}</span></span>}
        {deal.estimated_profit_high && <span>Profit: <span className="text-emerald-400">€{deal.estimated_profit_low}-{deal.estimated_profit_high}</span></span>}
      </div>
    </div>
  )
}
