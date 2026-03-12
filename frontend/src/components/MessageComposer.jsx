import { useState } from 'react'
import { Copy, Check, Loader2 } from 'lucide-react'
import { api } from '../api'

const TEMPLATES = [
  { value: 'opening_bid_low', label: 'Opening Bid' },
  { value: 'counter_offer', label: 'Counter Offer' },
  { value: 'info_request_with_bid', label: 'Info Request + Bid' },
  { value: 'rejection_with_price', label: 'Rejection with Price' },
]

export default function MessageComposer({ dealId, buyTarget }) {
  const [template, setTemplate] = useState('opening_bid_low')
  const [language, setLanguage] = useState('nl')
  const [bidAmount, setBidAmount] = useState(buyTarget || '')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const [copied, setCopied] = useState(false)

  const generate = async () => {
    setLoading(true)
    try {
      const res = await api.generateMessage(dealId, {
        template,
        language,
        bid_amount: Number(bidAmount) || undefined,
      })
      setMessage(res.message)
    } catch (err) {
      setMessage(`Error: ${err.message}`)
    } finally {
      setLoading(false)
    }
  }

  const copyToClipboard = () => {
    navigator.clipboard.writeText(message)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="bg-gray-900 rounded-xl p-5 border border-gray-800">
      <h3 className="text-sm font-semibold text-gray-400 mb-4">Message Composer</h3>
      <div className="grid grid-cols-3 gap-3 mb-4">
        <select
          value={template}
          onChange={(e) => setTemplate(e.target.value)}
          className="px-3 py-2 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm"
        >
          {TEMPLATES.map((t) => (
            <option key={t.value} value={t.value}>{t.label}</option>
          ))}
        </select>
        <select
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
          className="px-3 py-2 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm"
        >
          <option value="nl">Nederlands</option>
          <option value="en">English</option>
        </select>
        <input
          type="number"
          value={bidAmount}
          onChange={(e) => setBidAmount(e.target.value)}
          placeholder="Bid amount"
          className="px-3 py-2 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm"
        />
      </div>
      <button
        onClick={generate}
        disabled={loading}
        className="px-4 py-2 rounded-lg bg-emerald-600 text-white text-sm hover:bg-emerald-500 disabled:opacity-40 flex items-center gap-2 mb-4"
      >
        {loading && <Loader2 size={14} className="animate-spin" />}
        Generate Message
      </button>
      {message && (
        <div className="relative">
          <pre className="bg-gray-800 rounded-lg p-4 text-sm text-gray-200 whitespace-pre-wrap">{message}</pre>
          <button
            onClick={copyToClipboard}
            className="absolute top-2 right-2 p-2 rounded-lg bg-gray-700 hover:bg-gray-600 text-gray-300"
          >
            {copied ? <Check size={14} /> : <Copy size={14} />}
          </button>
        </div>
      )}
    </div>
  )
}
