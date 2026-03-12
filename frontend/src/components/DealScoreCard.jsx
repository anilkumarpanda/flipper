import { useState } from 'react'
import VerdictBadge from './VerdictBadge'

function PhotoGallery({ photos }) {
  const [selected, setSelected] = useState(0)
  if (!photos?.length) return null

  return (
    <div className="bg-gray-900 rounded-xl p-4 border border-gray-800">
      <h3 className="text-sm font-semibold text-gray-400 mb-3">Photos ({photos.length})</h3>
      {/* Main image */}
      <div className="relative aspect-video bg-gray-950 rounded-lg overflow-hidden mb-2">
        <img
          src={photos[selected]}
          alt={`Listing photo ${selected + 1}`}
          className="w-full h-full object-contain"
        />
        {photos.length > 1 && (
          <>
            <button
              onClick={() => setSelected((selected - 1 + photos.length) % photos.length)}
              className="absolute left-1 top-1/2 -translate-y-1/2 w-7 h-7 rounded-full bg-black/60 text-white text-sm flex items-center justify-center hover:bg-black/80"
            >
              &lt;
            </button>
            <button
              onClick={() => setSelected((selected + 1) % photos.length)}
              className="absolute right-1 top-1/2 -translate-y-1/2 w-7 h-7 rounded-full bg-black/60 text-white text-sm flex items-center justify-center hover:bg-black/80"
            >
              &gt;
            </button>
          </>
        )}
        <span className="absolute bottom-1 right-2 text-[10px] text-gray-400 bg-black/50 px-1.5 py-0.5 rounded">
          {selected + 1}/{photos.length}
        </span>
      </div>
      {/* Thumbnails */}
      {photos.length > 1 && (
        <div className="flex gap-1.5 overflow-x-auto pb-1">
          {photos.map((url, i) => (
            <button
              key={i}
              onClick={() => setSelected(i)}
              className={`shrink-0 w-14 h-14 rounded-md overflow-hidden border-2 transition-colors ${
                i === selected ? 'border-blue-500' : 'border-transparent hover:border-gray-600'
              }`}
            >
              <img src={url} alt={`Thumb ${i + 1}`} className="w-full h-full object-cover" />
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

function StatRow({ label, value, sub }) {
  return (
    <div className="flex justify-between items-baseline py-1.5 border-b border-gray-800 last:border-0">
      <span className="text-gray-400 text-sm">{label}</span>
      <span className="text-white font-medium">
        {value}
        {sub && <span className="text-gray-500 text-xs ml-1">{sub}</span>}
      </span>
    </div>
  )
}

function ScoreBar({ value, max = 10 }) {
  const pct = Math.min(100, (value / max) * 100)
  const color =
    value >= 7 ? 'bg-emerald-500' : value >= 5 ? 'bg-yellow-500' : 'bg-red-500'
  return (
    <div className="flex items-center gap-3">
      <div className="flex-1 h-2 bg-gray-800 rounded-full overflow-hidden">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-white font-bold text-lg w-10 text-right">{value}</span>
    </div>
  )
}

export default function DealScoreCard({ data }) {
  if (!data) return null
  const { listing, specs, pricing, analysis, reasoning } = data
  const photos = listing?.photo_urls || data.photos || []
  const photoAnalysis = reasoning?.photo_analysis

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white">{listing?.title || data.title}</h2>
          <p className="text-gray-400 text-sm mt-1">{listing?.location} {analysis?.travel_minutes ? `(${analysis.travel_minutes} min)` : ''}</p>
        </div>
        <VerdictBadge verdict={analysis?.verdict || data.verdict} />
      </div>

      {/* Photo Gallery */}
      <PhotoGallery photos={photos} />

      {/* Photo-detected defects */}
      {photoAnalysis?.defects_detected?.length > 0 && (
        <div className="bg-red-500/10 border border-red-500/20 rounded-xl p-4">
          <h3 className="text-sm font-semibold text-red-400 mb-2">Photo-Detected Defects</h3>
          <ul className="space-y-1">
            {photoAnalysis.defects_detected.map((d, i) => (
              <li key={i} className="text-red-300 text-sm flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-red-400 shrink-0" />
                {d}
              </li>
            ))}
          </ul>
          {photoAnalysis.condition_notes?.length > 0 && (
            <div className="mt-2 pt-2 border-t border-red-500/20">
              {photoAnalysis.condition_notes.map((n, i) => (
                <p key={i} className="text-gray-400 text-xs">{n}</p>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Condition notes (when no defects but has notes) */}
      {!photoAnalysis?.defects_detected?.length && photoAnalysis?.condition_notes?.length > 0 && (
        <div className="bg-gray-900 rounded-xl p-4 border border-gray-800">
          <h3 className="text-sm font-semibold text-gray-400 mb-2">Photo Condition Notes</h3>
          {photoAnalysis.condition_notes.map((n, i) => (
            <p key={i} className="text-gray-300 text-xs">{n}</p>
          ))}
        </div>
      )}

      {/* Score */}
      <div className="bg-gray-900 rounded-xl p-5 border border-gray-800">
        <div className="text-sm text-gray-400 mb-2">Deal Score</div>
        <ScoreBar value={analysis?.deal_score || data.deal_score || 0} />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Pricing */}
        <div className="bg-gray-900 rounded-xl p-5 border border-gray-800">
          <h3 className="text-sm font-semibold text-gray-400 mb-3">Pricing</h3>
          <StatRow label="Asking" value={listing?.asking_price ? `€${listing.asking_price}` : 'Bieden'} />
          <StatRow label="Fair Value" value={`€${pricing?.fair_value_low || 0} - €${pricing?.fair_value_high || 0}`} />
          <StatRow label="Buy Target" value={`€${pricing?.buy_target || 0}`} />
          <StatRow label="Max Bid" value={`€${pricing?.max_bid || 0}`} />
          <StatRow
            label="Est. Profit"
            value={`€${pricing?.estimated_profit_low || 0} - €${pricing?.estimated_profit_high || 0}`}
          />
        </div>

        {/* Specs */}
        <div className="bg-gray-900 rounded-xl p-5 border border-gray-800">
          <h3 className="text-sm font-semibold text-gray-400 mb-3">Specs</h3>
          {specs?.product_type && <StatRow label="Type" value={specs.product_type} />}
          {specs?.model_year && <StatRow label="Year" value={specs.model_year} />}
          {specs?.screen_size && <StatRow label="Screen" value={`${specs.screen_size}"`} />}
          {specs?.cpu_type && <StatRow label="CPU" value={specs.cpu_type} sub={specs.cpu_speed} />}
          {specs?.ram_gb && <StatRow label="RAM" value={`${specs.ram_gb} GB`} sub={specs.ram_upgradeable ? '(upgradeable)' : ''} />}
          {specs?.storage_gb && <StatRow label="Storage" value={`${specs.storage_gb} GB ${specs.storage_type || ''}`} />}
          {specs?.max_macos && <StatRow label="Max macOS" value={specs.max_macos} />}
        </div>
      </div>

      {/* Lazy Seller + Red Flags */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-gray-900 rounded-xl p-5 border border-gray-800">
          <h3 className="text-sm font-semibold text-gray-400 mb-3">Lazy Seller Index</h3>
          <ScoreBar value={analysis?.lazy_seller_index || 0} max={100} />
        </div>
        <div className="bg-gray-900 rounded-xl p-5 border border-gray-800">
          <h3 className="text-sm font-semibold text-gray-400 mb-3">Red Flags</h3>
          {(analysis?.red_flags || []).length === 0 ? (
            <p className="text-emerald-400 text-sm">None detected</p>
          ) : (
            <ul className="space-y-1">
              {analysis.red_flags.map((flag, i) => (
                <li key={i} className="text-red-400 text-sm flex items-center gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-red-400 shrink-0" />
                  {flag.replace(/_/g, ' ')}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Warnings */}
      {pricing?.warnings?.length > 0 && (
        <div className="bg-yellow-500/10 border border-yellow-500/20 rounded-xl p-4">
          {pricing.warnings.map((w, i) => (
            <p key={i} className="text-yellow-400 text-sm">{w}</p>
          ))}
        </div>
      )}
    </div>
  )
}
