import '@fontsource/ibm-plex-sans/400.css'
import '@fontsource/ibm-plex-sans/500.css'
import '@fontsource/ibm-plex-sans/600.css'
import '@fontsource/ibm-plex-sans/700.css'
import '@fontsource/ibm-plex-sans-arabic/400.css'
import '@fontsource/ibm-plex-sans-arabic/500.css'
import '@fontsource/ibm-plex-sans-arabic/600.css'
import './styles.css'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import Report from './pages/Report'
import { LangProvider } from './i18n'
import { SimProvider } from './sim'

// The RM case report is a standalone printable document: no app shell and no live stream, so it prints cleanly
// (including headless, for the PDF download) and does not touch the user's language preference.
const reportMatch = window.location.pathname.match(/^\/cases\/([^/]+)\/report\/?$/)

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {reportMatch ? <Report id={decodeURIComponent(reportMatch[1])} /> : (
      <BrowserRouter>
        <LangProvider>
          <SimProvider>
            <App />
          </SimProvider>
        </LangProvider>
      </BrowserRouter>
    )}
  </StrictMode>,
)
