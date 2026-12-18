import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import './index.css'
import Chat from './pages/Chat'
import AdminLayout from './pages/admin/AdminLayout'
import { AuthProvider } from './pages/admin/auth'
import Enquiries from './pages/admin/Enquiries'
import Feedback from './pages/admin/Feedback'
import Overview from './pages/admin/Overview'
import Sources from './pages/admin/Sources'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/" element={<Chat />} />
          <Route path="/admin" element={<AdminLayout />}>
            <Route index element={<Overview />} />
            <Route path="sources" element={<Sources />} />
            <Route path="enquiries" element={<Enquiries />} />
            <Route path="feedback" element={<Feedback />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)
