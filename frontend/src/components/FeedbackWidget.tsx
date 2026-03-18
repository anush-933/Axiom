import { useState } from 'react'
import { ThumbsUp, ThumbsDown, Star } from 'lucide-react'
import axios from 'axios'
import clsx from 'clsx'

interface Props {
  sessionId: string
  onSubmit?: () => void
}

export function FeedbackWidget({ sessionId, onSubmit }: Props) {
  const [rating, setRating] = useState(0)
  const [helpful, setHelpful] = useState<boolean | null>(null)
  const [comment, setComment] = useState('')
  const [submitted, setSubmitted] = useState(false)
  const [loading, setLoading] = useState(false)

  const submit = async () => {
    if (!rating) return
    setLoading(true)
    try {
      await axios.post(`/api/feedback/${sessionId}`, {
        rating,
        was_helpful: helpful ?? rating >= 3,
        comment: comment || undefined,
      })
      setSubmitted(true)
      onSubmit?.()
    } catch (e) {
      console.error('Feedback submit failed', e)
    } finally {
      setLoading(false)
    }
  }

  if (submitted) {
    return (
      <div className="flex items-center gap-2 text-xs text-green-500 pt-2">
        <span>✓ Feedback submitted. Thank you!</span>
      </div>
    )
  }

  return (
    <div className="pt-2 mt-2 border-t border-gray-800">
      <div className="flex items-center gap-3">
        <span className="text-xs text-gray-500">Rate this response:</span>
        <div className="flex gap-0.5">
          {[1, 2, 3, 4, 5].map((n) => (
            <button
              key={n}
              onClick={() => setRating(n)}
              className={clsx(
                'transition-colors',
                n <= rating ? 'text-orange-400' : 'text-gray-600 hover:text-gray-400'
              )}
            >
              <Star className="w-3.5 h-3.5 fill-current" />
            </button>
          ))}
        </div>
        <div className="flex gap-1 ml-1">
          <button
            onClick={() => setHelpful(true)}
            className={clsx('p-1 rounded transition-colors', helpful === true ? 'text-green-400' : 'text-gray-600 hover:text-gray-400')}
          >
            <ThumbsUp className="w-3 h-3" />
          </button>
          <button
            onClick={() => setHelpful(false)}
            className={clsx('p-1 rounded transition-colors', helpful === false ? 'text-red-400' : 'text-gray-600 hover:text-gray-400')}
          >
            <ThumbsDown className="w-3 h-3" />
          </button>
        </div>
        {rating > 0 && (
          <button
            onClick={submit}
            disabled={loading}
            className="ml-auto text-xs px-2 py-0.5 bg-orange-600 hover:bg-orange-500 text-white rounded transition-colors disabled:opacity-50"
          >
            {loading ? '...' : 'Submit'}
          </button>
        )}
      </div>
    </div>
  )
}
