import VerdictBadge from './VerdictBadge'

function ModelCard({ evaluation }) {
  const { model_name, success, error, verdict, fair_value_low, fair_value_high,
    buy_target, confidence, reasoning, red_flags, strengths, risks, response_time_ms } = evaluation

  if (!success) {
    return (
      <div className="bg-gray-900 rounded-xl p-4 border border-gray-800 opacity-60">
        <div className="flex items-center justify-between mb-2">
          <h4 className="text-sm font-semibold text-gray-400">{model_name}</h4>
          <span className="text-xs text-red-400">Failed</span>
        </div>
        <p className="text-xs text-red-400">{error}</p>
      </div>
    )
  }

  return (
    <div className="bg-gray-900 rounded-xl p-4 border border-gray-800">
      <div className="flex items-center justify-between mb-3">
        <h4 className="text-sm font-semibold text-white">{model_name}</h4>
        <div className="flex items-center gap-2">
          <span className="text-[10px] text-gray-500">{response_time_ms}ms</span>
          <VerdictBadge verdict={verdict} />
        </div>
      </div>

      <div className="space-y-2 text-xs">
        <div className="flex justify-between">
          <span className="text-gray-400">Fair Value</span>
          <span className="text-white font-mono">€{fair_value_low} - €{fair_value_high}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-gray-400">Buy Target</span>
          <span className="text-emerald-400 font-mono">€{buy_target}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-gray-400">Confidence</span>
          <div className="flex items-center gap-2">
            <div className="w-16 h-1.5 bg-gray-800 rounded-full overflow-hidden">
              <div
                className="h-full rounded-full bg-blue-500"
                style={{ width: `${(confidence || 0) * 100}%` }}
              />
            </div>
            <span className="text-white font-mono">{((confidence || 0) * 100).toFixed(0)}%</span>
          </div>
        </div>

        {reasoning && (
          <p className="text-gray-400 text-[11px] pt-1 border-t border-gray-800 leading-relaxed">
            {reasoning}
          </p>
        )}

        {red_flags?.length > 0 && (
          <div className="pt-1">
            <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Flags</p>
            {red_flags.map((f, i) => (
              <span key={i} className="inline-block text-[10px] text-red-400 bg-red-500/10 rounded px-1.5 py-0.5 mr-1 mb-1">
                {f}
              </span>
            ))}
          </div>
        )}

        {strengths?.length > 0 && (
          <div className="pt-1">
            <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Strengths</p>
            {strengths.map((s, i) => (
              <span key={i} className="inline-block text-[10px] text-emerald-400 bg-emerald-500/10 rounded px-1.5 py-0.5 mr-1 mb-1">
                {s}
              </span>
            ))}
          </div>
        )}

        {risks?.length > 0 && (
          <div className="pt-1">
            <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Risks</p>
            {risks.map((r, i) => (
              <span key={i} className="inline-block text-[10px] text-yellow-400 bg-yellow-500/10 rounded px-1.5 py-0.5 mr-1 mb-1">
                {r}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

function ConsensusCard({ aggregated }) {
  const agreementColor = {
    strong: 'text-emerald-400 bg-emerald-500/10',
    moderate: 'text-yellow-400 bg-yellow-500/10',
    divergent: 'text-red-400 bg-red-500/10',
    none: 'text-gray-400 bg-gray-500/10',
  }[aggregated.agreement_level] || 'text-gray-400 bg-gray-500/10'

  return (
    <div className="bg-gray-900 rounded-xl p-5 border border-blue-500/30">
      <div className="flex items-center justify-between mb-3">
        <h4 className="text-sm font-semibold text-blue-400">AI Consensus</h4>
        <div className="flex items-center gap-2">
          <span className={`text-[10px] rounded px-2 py-0.5 ${agreementColor}`}>
            {aggregated.agreement_level} agreement
          </span>
          <span className="text-xs text-gray-500">
            {aggregated.models_succeeded}/{aggregated.models_succeeded + aggregated.models_failed} models
          </span>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 text-xs mb-3">
        <div>
          <span className="text-gray-400 block">Fair Value</span>
          <span className="text-white font-mono text-sm">
            €{aggregated.consensus_fair_value_low} - €{aggregated.consensus_fair_value_high}
          </span>
        </div>
        <div>
          <span className="text-gray-400 block">Buy Target</span>
          <span className="text-emerald-400 font-mono text-sm">€{aggregated.consensus_buy_target}</span>
        </div>
      </div>

      {aggregated.areas_of_agreement?.length > 0 && (
        <div className="mb-2">
          <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Agreement</p>
          {aggregated.areas_of_agreement.map((a, i) => (
            <p key={i} className="text-emerald-400 text-xs">{a}</p>
          ))}
        </div>
      )}

      {aggregated.areas_of_disagreement?.length > 0 && (
        <div>
          <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Disagreement</p>
          {aggregated.areas_of_disagreement.map((d, i) => (
            <p key={i} className="text-yellow-400 text-xs">{d}</p>
          ))}
        </div>
      )}
    </div>
  )
}

function ChallengerCard({ challenger }) {
  const severityColor = { high: 'text-red-400', medium: 'text-yellow-400', low: 'text-gray-400' }

  return (
    <div className="bg-gray-900 rounded-xl p-5 border border-orange-500/30">
      <h4 className="text-sm font-semibold text-orange-400 mb-3">Challenger Review</h4>

      {challenger.challenges?.length > 0 && (
        <div className="space-y-2 mb-3">
          {challenger.challenges.map((c, i) => (
            <div key={i} className="text-xs border-l-2 border-orange-500/50 pl-3 py-1">
              <div className="flex items-center gap-2 mb-0.5">
                <span className={`text-[10px] uppercase font-bold ${severityColor[c.severity] || 'text-gray-400'}`}>
                  {c.severity}
                </span>
              </div>
              <p className="text-gray-300">{c.claim}</p>
              <p className="text-orange-300 mt-0.5">{c.counter_argument}</p>
            </div>
          ))}
        </div>
      )}

      {challenger.missed_risks?.length > 0 && (
        <div className="mb-2">
          <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Missed Risks</p>
          {challenger.missed_risks.map((r, i) => (
            <p key={i} className="text-red-400 text-xs">- {r}</p>
          ))}
        </div>
      )}

      {challenger.overconfident_claims?.length > 0 && (
        <div className="mb-2">
          <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Overconfident Claims</p>
          {challenger.overconfident_claims.map((c, i) => (
            <p key={i} className="text-yellow-400 text-xs">- {c}</p>
          ))}
        </div>
      )}

      {challenger.final_recommendation && (
        <div className="pt-2 border-t border-gray-800">
          <p className="text-gray-500 text-[10px] uppercase tracking-wider mb-1">Challenger Reasoning</p>
          <p className="text-white text-xs leading-relaxed">{challenger.final_recommendation}</p>
        </div>
      )}
    </div>
  )
}

export default function AIEvaluationPanel({ aiEvaluation }) {
  if (!aiEvaluation) return null

  const { aggregated, challenger, total_time_ms } = aiEvaluation

  return (
    <div className="space-y-4">
      <h3 className="text-lg font-bold text-white">AI Evaluation</h3>

      {/* Individual model cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {aggregated?.model_evaluations?.map((e, i) => (
          <ModelCard key={i} evaluation={e} />
        ))}
      </div>

      {/* Consensus */}
      {aggregated && <ConsensusCard aggregated={aggregated} />}

      {/* Challenger */}
      {challenger && <ChallengerCard challenger={challenger} />}

      {/* Timing */}
      <p className="text-[10px] text-gray-600 text-right">
        Total AI evaluation time: {total_time_ms}ms
      </p>
    </div>
  )
}
