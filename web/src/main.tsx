import '@fontsource/ibm-plex-sans/400.css'
import '@fontsource/ibm-plex-sans/500.css'
import '@fontsource/ibm-plex-sans/600.css'
import '@fontsource/ibm-plex-sans/700.css'
import '@fontsource/ibm-plex-sans-arabic/400.css'
import '@fontsource/ibm-plex-sans-arabic/500.css'
import '@fontsource/ibm-plex-sans-arabic/600.css'
import './styles.css'
import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import Report from './pages/Report'
import { LangProvider } from './i18n'
import { SimProvider } from './sim'
import AppV3 from './v3/AppV3'
import { useUiV2 } from './uiv2'

// The RM case report is a standalone printable document: no app shell and no live stream, so it prints cleanly
// (including headless, for the PDF download) and does not touch the user's language preference.
const reportMatch = window.location.pathname.match(/^\/cases\/([^/]+)\/report\/?$/)

// New interface when the flag is on, or whenever the server requires sign-in (sign-in exists only in the new interface).
function Root() {
  const flag = useUiV2()
  const [required, setRequired] = useState<boolean | null>(null)
  useEffect(() => { fetch('/api/auth/me').then((r) => r.json()).then((d) => setRequired(!!d.auth_required)).catch(() => setRequired(false)) }, [])
  if (required === null) return null
  return flag || required ? <AppV3 /> : <SimProvider><App /></SimProvider>
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {reportMatch ? <Report id={decodeURIComponent(reportMatch[1])} /> : (
      <BrowserRouter>
        <LangProvider>
          <Root />
        </LangProvider>
      </BrowserRouter>
    )}
  </StrictMode>,
)
