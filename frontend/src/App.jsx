import { useState } from 'react'
import './App.css'

function App() {
  const [userInput, setUserInput] = useState('')
  const [result, setResult] = useState(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setResult(null)

    if (userInput.trim().length < 5) {
      setError('Please enter at least 5 characters.')
      return
    }

    setIsLoading(true)

    try {
      const response = await fetch('http://127.0.0.1:8000/api/v1/analyze', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ user_input: userInput }),
      })

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data?.detail || 'Request failed.')
      }

      setResult(data)
    } catch (submitError) {
      setError(submitError.message || 'Something went wrong.')
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <main className="app">
      <h1>Text Analyzer</h1>
      <p className="subtitle">
        Paste long text, get a 4-line summary, sentiment, and emoji-based highlights.
      </p>

      <form className="card" onSubmit={handleSubmit}>
        <label htmlFor="user-input">User Input</label>
        <textarea
          id="user-input"
          value={userInput}
          onChange={(event) => setUserInput(event.target.value)}
          placeholder="Type your text here..."
          rows={10}
        />

        <button type="submit" disabled={isLoading}>
          {isLoading ? 'Analyzing...' : 'Analyze Text'}
        </button>
      </form>

      {error && <p className="error">{error}</p>}

      {result && (
        <section className="card output" aria-live="polite">
          <h2>Four-Line Summary</h2>
          <ol className="summary-list">
            {result.summary_lines?.map((line, index) => (
              <li key={`${index}-${line}`}>{line}</li>
            ))}
          </ol>

          <h2>Sentiment</h2>
          <p className={`sentiment sentiment-${result.sentiment}`}>
            {String(result.sentiment || '').toUpperCase()}
          </p>

          <h2>Highlights With Emojis</h2>
          <div className="highlights">
            {result.highlights?.map((item, index) => (
              <article className="highlight-item" key={`${index}-${item.sentence}`}>
                <p className="highlight-sentence">
                  <span className="emoji">{item.emoji}</span> {item.sentence}
                </p>
                <p className="highlight-reason">{item.reason}</p>
              </article>
            ))}
          </div>
        </section>
      )}
    </main>
  )
}

export default App
