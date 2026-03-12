import { useState } from 'react'
import { api } from '../api'
import URLInput from '../components/URLInput'
import DealScoreCard from '../components/DealScoreCard'
import MessageComposer from '../components/MessageComposer'
import ReasoningPanel from '../components/ReasoningPanel'
import AIEvaluationPanel from '../components/AIEvaluationPanel'
import FinalRecommendationBanner from '../components/FinalRecommendationBanner'

const STEP_LABELS = [
  'Scraping listing',
  'Extracting specs',
  'Analyzing photos with AI',
  'Calculating fair value',
  'Calculating lazy seller index',
  'Detecting red flags',
  'Calculating deal score',
  'Determining verdict',
  'Estimating travel time',
  'Running AI evaluation (GPT-5.4, Gemini 3.1, Claude 4.5)',
]

function PipelineProgress({ currentStep }) {
  return (
    <div className="bg-gray-900 rounded-xl p-6 border border-gray-800">
      <div className="space-y-2">
        {STEP_LABELS.map((label, i) => {
          const stepNum = i + 1
          const isDone = stepNum < currentStep.step
          const isActive = stepNum === currentStep.step
          const isPending = stepNum > currentStep.step

          return (
            <div key={i} className="flex items-center gap-3">
              {/* Status icon */}
              <div className="w-5 h-5 flex items-center justify-center shrink-0">
                {isDone && (
                  <svg className="w-4 h-4 text-emerald-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                  </svg>
                )}
                {isActive && (
                  <div className="w-4 h-4 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
                )}
                {isPending && (
                  <div className="w-2 h-2 rounded-full bg-gray-700" />
                )}
              </div>

              {/* Label */}
              <span
                className={`text-sm ${
                  isDone ? 'text-gray-500' : isActive ? 'text-white font-medium' : 'text-gray-600'
                }`}
              >
                {label}
              </span>
            </div>
          )
        })}
      </div>

      {/* Progress bar */}
      <div className="mt-4 h-1.5 bg-gray-800 rounded-full overflow-hidden">
        <div
          className="h-full bg-blue-500 rounded-full transition-all duration-500"
          style={{ width: `${(currentStep.step / currentStep.total) * 100}%` }}
        />
      </div>
      <p className="text-xs text-gray-500 mt-2 text-right">
        Step {currentStep.step} of {currentStep.total}
      </p>
    </div>
  )
}

export default function Analyze() {
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [currentStep, setCurrentStep] = useState(null)
  const [reEvaluating, setReEvaluating] = useState(false)

  const handleAnalyze = async (url, additionalContext, images) => {
    setLoading(true)
    setError('')
    setResult(null)
    setCurrentStep(null)
    try {
      const data = await api.analyzeDeal(url, (step) => {
        setCurrentStep(step)
      }, { additionalContext, images })
      setResult(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
      setCurrentStep(null)
    }
  }

  const handleReEvaluate = async (overrideText, images) => {
    if (!result?.id) return
    setReEvaluating(true)
    setError('')
    try {
      const data = await api.reEvaluateDeal(result.id, overrideText, null, { images })
      setResult((prev) => ({
        ...prev,
        ai_evaluation: data.ai_evaluation,
        final_recommendation: data.final_recommendation,
      }))
    } catch (err) {
      setError(err.message)
    } finally {
      setReEvaluating(false)
    }
  }

  return (
    <div className="space-y-8 max-w-7xl">
      <div>
        <h1 className="text-2xl font-bold text-white mb-4">Analyze Deal</h1>
        <URLInput onAnalyze={handleAnalyze} loading={loading} />
      </div>

      {error && (
        <div className="bg-red-500/10 border border-red-500/20 rounded-xl p-4 text-red-400">
          {error}
        </div>
      )}

      {loading && currentStep && (
        <PipelineProgress currentStep={currentStep} />
      )}

      {loading && !currentStep && (
        <div className="text-center py-12 text-gray-400">
          <div className="inline-block w-8 h-8 border-2 border-emerald-500 border-t-transparent rounded-full animate-spin mb-3" />
          <p>Connecting...</p>
        </div>
      )}

      {result && (
        <>
          {/* Final Recommendation — top of results */}
          <FinalRecommendationBanner
            recommendation={result.final_recommendation}
            onReEvaluate={handleReEvaluate}
            reEvaluating={reEvaluating}
          />

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Left column: analysis results */}
            <div className="lg:col-span-2 space-y-6">
              <DealScoreCard data={result} />

              {/* Actions */}
              <div className="flex gap-3">
                <a
                  href={result.url}
                  target="_blank"
                  rel="noreferrer"
                  className="px-4 py-2 rounded-lg bg-gray-800 text-gray-300 text-sm hover:bg-gray-700"
                >
                  Open Listing
                </a>
                <button
                  onClick={() => api.updateDeal(result.id, { state: 'evaluating' })}
                  className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-sm hover:bg-emerald-500"
                >
                  Add to Pipeline
                </button>
                <button
                  onClick={() => api.updateDeal(result.id, { state: 'passed' })}
                  className="px-4 py-2 rounded-lg bg-gray-800 text-gray-400 text-sm hover:bg-gray-700"
                >
                  Pass
                </button>
              </div>

              {/* AI Evaluation (inline) */}
              <AIEvaluationPanel aiEvaluation={result.ai_evaluation} />

              {/* Message composer */}
              <MessageComposer dealId={result.id} buyTarget={result.pricing?.buy_target} />
            </div>

            {/* Right column: reasoning panel */}
            <div className="lg:col-span-1">
              <ReasoningPanel reasoning={result.reasoning} />
            </div>
          </div>
        </>
      )}
    </div>
  )
}
