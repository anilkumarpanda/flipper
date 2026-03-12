import { useState } from 'react'

function Section({ title, defaultOpen = false, children }) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="border border-gray-800 rounded-lg overflow-hidden">
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-4 py-3 bg-gray-900 hover:bg-gray-800 transition-colors"
      >
        <span className="text-sm font-semibold text-gray-300">{title}</span>
        <span className="text-gray-500 text-xs">{open ? '−' : '+'}</span>
      </button>
      {open && <div className="px-4 py-3 bg-gray-900/50 space-y-2">{children}</div>}
    </div>
  )
}

function ModifierRow({ mod }) {
  const isPositive = mod.impact?.startsWith('+') || mod.impact?.startsWith('x')
  return (
    <div className="flex justify-between items-center text-xs py-1 border-b border-gray-800/50 last:border-0">
      <span className="text-gray-400">{mod.name}</span>
      <span className={isPositive ? 'text-emerald-400 font-mono' : 'text-red-400 font-mono'}>
        {mod.impact}
      </span>
    </div>
  )
}

function ScoreBar({ label, score, weight, detail, max = 10 }) {
  const pct = Math.min(100, (score / max) * 100)
  const color = score >= 7 ? 'bg-emerald-500' : score >= 4 ? 'bg-yellow-500' : 'bg-red-500'
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs">
        <span className="text-gray-400">{label} ({(weight * 100).toFixed(0)}%)</span>
        <span className="text-white font-mono">{score.toFixed(1)}</span>
      </div>
      <div className="h-1.5 bg-gray-800 rounded-full overflow-hidden">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
      {detail && <p className="text-[10px] text-gray-500 font-mono">{detail}</p>}
    </div>
  )
}

function CheckItem({ check }) {
  const icon = check.triggered ? '!' : check.passed === false ? 'x' : '✓'
  const color = check.triggered
    ? 'text-red-400'
    : check.passed === false
    ? 'text-gray-500'
    : 'text-emerald-400'
  return (
    <div className="flex items-start gap-2 text-xs py-1">
      <span className={`${color} font-bold shrink-0 w-3`}>{icon}</span>
      <div>
        <span className="text-gray-300">{check.check}</span>
        {check.detail && <p className="text-gray-600 text-[10px]">{check.detail}</p>}
      </div>
    </div>
  )
}

export default function ReasoningPanel({ reasoning }) {
  if (!reasoning) return null

  const { pricing, score, verdict, lazy_seller, red_flags } = reasoning

  return (
    <div className="space-y-3">
      <h3 className="text-lg font-bold text-white">Reasoning</h3>

      {/* Pricing Reasoning */}
      <Section title="Pricing Logic" defaultOpen={true}>
        <div className="text-xs space-y-2">
          <div className="flex justify-between text-gray-400">
            <span>Base price source</span>
            <span className="text-white font-mono">{pricing?.base_price_source || 'N/A'}</span>
          </div>
          <div className="flex justify-between text-gray-400">
            <span>Base range</span>
            <span className="text-white font-mono">
              €{pricing?.base_low || 0} - €{pricing?.base_high || 0}
            </span>
          </div>

          {pricing?.modifiers_applied?.length > 0 && (
            <div className="pt-1">
              <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Modifiers</p>
              {pricing.modifiers_applied.map((mod, i) => (
                <ModifierRow key={i} mod={mod} />
              ))}
            </div>
          )}

          {pricing?.macos_multiplier && (
            <div className="flex justify-between text-gray-400 pt-1">
              <span>macOS multiplier ({pricing.macos_version})</span>
              <span className="text-yellow-400 font-mono">x{pricing.macos_multiplier}</span>
            </div>
          )}

          <div className="flex justify-between text-gray-400 pt-1 border-t border-gray-800">
            <span>Final range</span>
            <span className="text-white font-bold font-mono">
              €{pricing?.final_low || 0} - €{pricing?.final_high || 0}
            </span>
          </div>

          {pricing?.buy_target_formula && (
            <div className="pt-2 space-y-1">
              <p className="text-gray-500 text-[10px] uppercase tracking-wider">Formulas</p>
              <p className="text-[10px] text-gray-500 font-mono">{pricing.buy_target_formula}</p>
              <p className="text-[10px] text-gray-500 font-mono">{pricing.sweet_spot_formula}</p>
              <p className="text-[10px] text-gray-500 font-mono">{pricing.max_bid_formula}</p>
              <p className="text-[10px] text-gray-500 font-mono">{pricing.profit_formula}</p>
            </div>
          )}
        </div>
      </Section>

      {/* Score Breakdown */}
      <Section title="Score Breakdown" defaultOpen={true}>
        <div className="space-y-3">
          <ScoreBar label="Margin" score={score?.margin_score || 0} weight={0.40} detail={score?.margin_detail} />
          <ScoreBar label="Spec Quality" score={score?.spec_score || 0} weight={0.20} detail={score?.spec_detail} />
          <ScoreBar label="Lazy Seller" score={score?.lazy_score || 0} weight={0.20} detail={score?.lazy_detail} />
          <ScoreBar label="Convenience" score={score?.convenience_score || 0} weight={0.10} detail={score?.convenience_detail} />
          <ScoreBar label="Velocity" score={score?.velocity_score || 0} weight={0.10} detail={score?.velocity_detail} />
          {score?.total_formula && (
            <p className="text-[10px] text-gray-500 font-mono pt-1 border-t border-gray-800">
              {score.total_formula}
            </p>
          )}
        </div>
      </Section>

      {/* Verdict Logic */}
      <Section title="Verdict Logic">
        {verdict?.decision_path && (
          <p className="text-xs text-yellow-400 font-mono mb-2">{verdict.decision_path}</p>
        )}
        {verdict?.checks?.map((check, i) => (
          <CheckItem key={i} check={check} />
        ))}
      </Section>

      {/* Lazy Seller Breakdown */}
      <Section title="Lazy Seller Breakdown">
        {lazy_seller?.components?.length > 0 ? (
          <div className="space-y-1">
            {lazy_seller.components.map((c, i) => (
              <div key={i} className="flex justify-between text-xs py-1 border-b border-gray-800/50 last:border-0">
                <span className="text-gray-400">{c.factor}</span>
                <span className="text-emerald-400 font-mono">+{c.points}</span>
              </div>
            ))}
            <div className="flex justify-between text-xs pt-1 border-t border-gray-800">
              <span className="text-gray-300 font-semibold">Total</span>
              <span className="text-white font-bold font-mono">{lazy_seller.total}</span>
            </div>
          </div>
        ) : (
          <p className="text-xs text-gray-500">No lazy seller signals detected</p>
        )}
      </Section>

      {/* Red Flag Checks */}
      <Section title="Red Flag Checks">
        {red_flags?.checks_performed?.map((check, i) => (
          <CheckItem key={i} check={check} />
        ))}
      </Section>
    </div>
  )
}
