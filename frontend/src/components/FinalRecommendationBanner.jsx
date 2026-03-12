import { useState, useRef } from 'react'

export default function FinalRecommendationBanner({ recommendation, onReEvaluate, reEvaluating }) {
  if (!recommendation) return null

  const [showOverride, setShowOverride] = useState(false)
  const [overrideText, setOverrideText] = useState('')
  const [overrideImages, setOverrideImages] = useState([])
  const fileInputRef = useRef(null)

  const isYes = recommendation.decision === 'YES'

  const handleSubmitOverride = () => {
    if (!overrideText.trim()) return
    onReEvaluate(overrideText.trim(), overrideImages)
    setShowOverride(false)
    setOverrideText('')
    setOverrideImages([])
  }

  const handleImageAdd = (e) => {
    const files = Array.from(e.target.files)
    setOverrideImages((prev) => [...prev, ...files])
    e.target.value = ''
  }

  const removeImage = (index) => {
    setOverrideImages((prev) => prev.filter((_, i) => i !== index))
  }

  return (
    <div>
      <div
        className={`rounded-xl p-5 border-2 ${
          isYes
            ? 'bg-emerald-500/10 border-emerald-500/40'
            : 'bg-red-500/10 border-red-500/40'
        }`}
      >
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center gap-3">
            <span
              className={`text-2xl font-black ${
                isYes ? 'text-emerald-400' : 'text-red-400'
              }`}
            >
              {isYes ? 'YES' : 'NO'}
            </span>
            <span className="text-sm text-gray-400">
              {isYes ? 'Buy this deal' : 'Blocked'}
            </span>
          </div>

          <div className="flex items-center gap-3">
            {isYes && recommendation.buying_price_low != null && (
              <div className="text-right">
                <div className="text-xs text-gray-400">Buying Price Range</div>
                <div className="text-lg font-bold text-emerald-400 font-mono">
                  €{recommendation.buying_price_low} – €{recommendation.buying_price_high}
                </div>
              </div>
            )}

            {onReEvaluate && !reEvaluating && (
              <button
                onClick={() => setShowOverride(!showOverride)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                  showOverride
                    ? 'bg-gray-700 border-gray-600 text-gray-300'
                    : 'bg-gray-800 border-gray-700 text-gray-400 hover:border-amber-500/50 hover:text-amber-400'
                }`}
              >
                {showOverride ? 'Cancel' : 'I disagree'}
              </button>
            )}
          </div>
        </div>

        {recommendation.reason && (
          <p className={`text-sm leading-relaxed ${isYes ? 'text-emerald-300' : 'text-red-300'}`}>
            {recommendation.reason}
          </p>
        )}
      </div>

      {/* Re-evaluation override panel */}
      {showOverride && !reEvaluating && (
        <div className="mt-3 rounded-xl p-4 bg-gray-900 border border-amber-500/30">
          <p className="text-xs text-amber-400 mb-2 font-medium">
            What did the AI get wrong? Your corrections will be treated as facts.
          </p>
          <textarea
            value={overrideText}
            onChange={(e) => setOverrideText(e.target.value)}
            placeholder="e.g. There are no screen defects — those are reflections in the photos. The device is in excellent condition."
            className="w-full bg-gray-800 border border-gray-700 rounded-lg p-3 text-sm text-gray-200 placeholder-gray-500 focus:outline-none focus:border-amber-500/50 resize-none"
            rows={3}
          />

          {/* Image upload area */}
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              multiple
              onChange={handleImageAdd}
              className="hidden"
            />
            <button
              onClick={() => fileInputRef.current?.click()}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-gray-800 border border-gray-700 text-xs text-gray-400 hover:border-gray-600 hover:text-gray-300 transition-colors"
            >
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
              </svg>
              Add photos
            </button>

            {overrideImages.map((img, i) => (
              <div key={i} className="flex items-center gap-1 px-2 py-1 bg-gray-800 rounded text-xs text-gray-400 border border-gray-700">
                <span className="max-w-[120px] truncate">{img.name}</span>
                <button onClick={() => removeImage(i)} className="text-gray-500 hover:text-red-400 ml-1">
                  <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>
              </div>
            ))}
          </div>

          <div className="mt-3 flex justify-end">
            <button
              onClick={handleSubmitOverride}
              disabled={!overrideText.trim()}
              className="px-4 py-2 rounded-lg bg-amber-600 text-white text-sm font-medium hover:bg-amber-500 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              Re-evaluate
            </button>
          </div>
        </div>
      )}

      {/* Re-evaluating spinner */}
      {reEvaluating && (
        <div className="mt-3 rounded-xl p-4 bg-gray-900 border border-amber-500/30 flex items-center gap-3">
          <div className="w-5 h-5 border-2 border-amber-500 border-t-transparent rounded-full animate-spin" />
          <span className="text-sm text-amber-400">Re-evaluating with your corrections...</span>
        </div>
      )}
    </div>
  )
}
