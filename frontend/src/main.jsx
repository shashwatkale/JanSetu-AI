import React from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { GoogleOAuthProvider } from '@react-oauth/google'
import App from './App'
import Landing from './pages/Landing'
import Upload from './pages/Upload'
import Admin from './pages/Admin'
import Tracking from './pages/Tracking'
import HowItWorks from './pages/HowItWorks'
import Features from './pages/Features'
import LoginPage from './pages/LoginPage'
import RegisterPage from './pages/RegisterPage'
import ProtectedRoute from './components/ProtectedRoute'
import { AuthProvider } from './contexts/AuthContext'
import './styles.css'

const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID || ''

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <GoogleOAuthProvider clientId={googleClientId}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<App />}>
              <Route index element={<Landing />} />
              <Route path="login" element={<LoginPage />} />
              <Route path="register" element={<RegisterPage />} />
              <Route path="dashboard" element={<Navigate to="/new" replace />} />
              <Route path="new" element={<ProtectedRoute><Upload /></ProtectedRoute>} />
              <Route path="admin" element={<ProtectedRoute><Admin /></ProtectedRoute>} />
              <Route path="tracking" element={<ProtectedRoute><Tracking /></ProtectedRoute>} />
              <Route path="how-it-works" element={<HowItWorks />} />
              <Route path="features" element={<Features />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </GoogleOAuthProvider>
  </React.StrictMode>
)
