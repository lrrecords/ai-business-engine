import type { FormEvent } from 'react'
import type { Idea } from '../types/dashboard'

type Props = {
  isSubmitting: boolean
  latestIdea?: Idea
  onSubmit: (event: FormEvent<HTMLFormElement>) => Promise<void>
}

export function IdeaIntakePanel({ isSubmitting, latestIdea, onSubmit }: Props) {
  return (
    <article className="panel idea-intake">
      <h3>Idea Intake</h3>
      <form onSubmit={onSubmit}>
        <label>
          Title
          <input name="title" placeholder="AI pre-order launch automations" required />
        </label>
        <label>
          Business
          <select name="business">
            <option>LR Records</option>
            <option>Studio Ops</option>
            <option>Digital Products</option>
          </select>
        </label>
        <label>
          Outcome
          <textarea
            name="outcome"
            rows={2}
            placeholder="Generate, test, and deploy campaign sequence in 24h"
          />
        </label>
        <div className="form-row">
          <label>
            Priority
            <select name="priority">
              <option>High</option>
              <option>Medium</option>
              <option>Low</option>
            </select>
          </label>
          <label>
            Risk
            <select name="risk">
              <option>Medium</option>
              <option>High</option>
              <option>Low</option>
            </select>
          </label>
        </div>
        <button type="submit" className="btn primary wide" disabled={isSubmitting}>
          {isSubmitting ? 'Submitting...' : 'Send to Agent Build Queue'}
        </button>
      </form>
      <div className="mini-note">
        {latestIdea
          ? `Latest idea: ${latestIdea.title} (${latestIdea.business}, ${latestIdea.priority})${latestIdea.requestId ? ` | Request ${latestIdea.requestId.slice(0, 8)}` : ''}`
          : 'No submitted ideas yet in this session.'}
      </div>
    </article>
  )
}
