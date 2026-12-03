import { useEffect, useState } from 'react'
import './App.css'

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

function App() {
  const [health, setHealth] = useState<string>('checking…')

  useEffect(() => {
    fetch(`${API_URL}/health`)
      .then((res) => res.json())
      .then((data) => setHealth(data.status ?? 'unknown'))
      .catch(() => setHealth('offline'))
  }, [])

  return (
    <main className="app">
      <h1>PayNova</h1>
      <p>AI Payment Assistant</p>
      <p className="status">
        Backend: <strong>{health}</strong>
      </p>
    </main>
  )
}

export default App
