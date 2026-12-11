import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './styles/app.css'
import './styles/theme-team.css'
import './styles/theme-light.css'
import './styles/theme-dark.css'
import './styles/mascot.css'
import './styles/intro.css'
import './styles/buddy.css'
import App from './App'
import { applyMode, savedMode } from './app/mode'

applyMode(savedMode())

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
