import { useState, useRef } from 'react'
import { Search, Loader2, ChevronDown, ImagePlus, X } from 'lucide-react'

export default function URLInput({ onAnalyze, loading }) {
  const [url, setUrl] = useState('')
  const [expanded, setExpanded] = useState(false)
  const [context, setContext] = useState('')
  const [images, setImages] = useState([])
  const fileRef = useRef(null)

  const handleSubmit = (e) => {
    e.preventDefault()
    if (url.trim()) {
      onAnalyze(url.trim(), context.trim() || null, images.length ? images : null)
    }
  }

  const handleFiles = (e) => {
    const files = Array.from(e.target.files || [])
    if (files.length) {
      setImages((prev) => [...prev, ...files].slice(0, 5))
    }
    if (fileRef.current) fileRef.current.value = ''
  }

  const removeImage = (idx) => {
    setImages((prev) => prev.filter((_, i) => i !== idx))
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div className="flex gap-3">
        <input
          type="url"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="Paste Marktplaats URL..."
          className="flex-1 px-4 py-3 rounded-xl bg-gray-900 border border-gray-700 text-white placeholder-gray-500 focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500"
        />
        <button
          type="submit"
          disabled={loading || !url.trim()}
          className="px-6 py-3 rounded-xl bg-emerald-600 text-white font-medium hover:bg-emerald-500 disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-2 transition-colors"
        >
          {loading ? <Loader2 size={18} className="animate-spin" /> : <Search size={18} />}
          Analyze
        </button>
      </div>

      {/* Collapsible extra context */}
      <button
        type="button"
        onClick={() => setExpanded(!expanded)}
        className="flex items-center gap-1.5 text-sm text-gray-400 hover:text-gray-300 transition-colors"
      >
        <ChevronDown
          size={14}
          className={`transition-transform ${expanded ? 'rotate-180' : ''}`}
        />
        Add details (optional)
      </button>

      {expanded && (
        <div className="space-y-3 bg-gray-900/50 rounded-xl p-4 border border-gray-800">
          <textarea
            value={context}
            onChange={(e) => setContext(e.target.value)}
            placeholder="Add notes about this deal (e.g., seller mentioned battery health, condition details, reason for selling...)"
            rows={3}
            className="w-full px-3 py-2 rounded-lg bg-gray-900 border border-gray-700 text-white text-sm placeholder-gray-500 focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 resize-none"
          />

          {/* Image upload area */}
          <div>
            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              className="flex items-center gap-2 px-3 py-2 rounded-lg border border-dashed border-gray-700 text-sm text-gray-400 hover:border-gray-500 hover:text-gray-300 transition-colors"
            >
              <ImagePlus size={16} />
              Upload images (e.g., About This Mac screenshot)
            </button>
            <input
              ref={fileRef}
              type="file"
              accept="image/*"
              multiple
              onChange={handleFiles}
              className="hidden"
            />
          </div>

          {/* Image thumbnails */}
          {images.length > 0 && (
            <div className="flex gap-2 flex-wrap">
              {images.map((file, i) => (
                <div key={i} className="relative group">
                  <img
                    src={URL.createObjectURL(file)}
                    alt={file.name}
                    className="w-16 h-16 rounded-lg object-cover border border-gray-700"
                  />
                  <button
                    type="button"
                    onClick={() => removeImage(i)}
                    className="absolute -top-1.5 -right-1.5 w-5 h-5 rounded-full bg-red-600 text-white flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity"
                  >
                    <X size={12} />
                  </button>
                  <span className="text-[10px] text-gray-500 block text-center mt-0.5 truncate w-16">
                    {file.name}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </form>
  )
}
