import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { Provider } from 'react-redux'
import { BrowserRouter } from 'react-router'

import App from './app'
import { store } from './store'
import './styles/globals.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Provider store={store}>
      <BrowserRouter basename="/shiftpro/">
        <App />
      </BrowserRouter>
    </Provider>
  </StrictMode>,
)
