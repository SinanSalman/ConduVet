import React, { useState, useEffect } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import {
  userLogin,
  requestPIN,
  verifyPIN,
  setUserToken,
  setUserId,
  setUserName,
  setUserRole,
  setUserGroup,
  getAppTitle,
  getAuthMode,
} from '../api'

export default function UserLogin() {
  const navigate = useNavigate()

  // Step control: "user-id" (initial) | "pin" (PIN entry) | "password" (password auth)
  const [authStep, setAuthStep] = useState('user-id')
  const [userid, setUserid] = useState('')
  const [password, setPassword] = useState('')
  const [pin, setPin] = useState('')
  const [maskedEmail, setMaskedEmail] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [resendTimer, setResendTimer] = useState(0)
  // Instance-wide auth mode chosen by the administrator: 'otp' | 'password'.
  // null while loading — no form is rendered until the mode is known.
  const [authMode, setAuthMode] = useState(null)

  const title = getAppTitle()

  // Fetch the auth mode configured for this instance
  useEffect(() => {
    let cancelled = false
    getAuthMode().then(mode => {
      if (!cancelled) setAuthMode(mode)
    })
    return () => {
      cancelled = true
    }
  }, [])

  // Effective step: in password mode the password form is the only step;
  // in otp mode the flow starts at user-id and moves to pin.
  const step = authMode === 'password' ? 'password' : authStep

  // Resend PIN timer
  useEffect(() => {
    let interval
    if (resendTimer > 0) {
      interval = setInterval(() => {
        setResendTimer(prev => prev - 1)
      }, 1000)
    }
    return () => clearInterval(interval)
  }, [resendTimer])

  async function handleRequestPIN(e) {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const data = await requestPIN(userid)
      setMaskedEmail(data.email)
      setAuthStep('pin')
      setResendTimer(30)
      setPin('')
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to send PIN. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  async function handleVerifyPIN(e) {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const data = await verifyPIN(userid, pin)
      setUserToken(data.access_token)
      if (data.name) {
        setUserName(data.name)
      }
      if (data.userid) {
        setUserId(data.userid)
      }
      if (data.role) {
        setUserRole(data.role)
      }
      if (data.group) {
        setUserGroup(data.group)
      }
      navigate('/dashboard')
    } catch (err) {
      setError(err.response?.data?.detail || 'Invalid PIN. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  async function handlePasswordLogin(e) {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const data = await userLogin(userid, password)
      setUserToken(data.access_token)
      if (data.name) {
        setUserName(data.name)
      }
      if (data.userid) {
        setUserId(data.userid)
      }
      if (data.role) {
        setUserRole(data.role)
      }
      if (data.group) {
        setUserGroup(data.group)
      }
      navigate('/dashboard')
    } catch (err) {
      setError(err.response?.data?.detail || 'Invalid credentials')
    } finally {
      setLoading(false)
    }
  }

  async function handleResendPIN(e) {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const data = await requestPIN(userid)
      setMaskedEmail(data.email)
      setResendTimer(30)
      setPin('')
      setError(null) // Clear any previous error
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to resend PIN. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  function handleBackToUserID() {
    setAuthStep('user-id')
    setPin('')
    setPassword('')
    setError(null)
  }

  return (
    <div className="min-h-screen bg-gray-100 flex items-center justify-center p-4">
      <div className="bg-white rounded-xl shadow-lg w-full max-w-sm p-8">
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold text-gray-900 tracking-tight">
            ConduVet{title ? `: ${title}` : ''}
          </h1>
          <p className="text-gray-500 mt-1 text-sm">
            {authMode === null && 'Loading…'}
            {step === 'user-id' && 'Please sign in to continue'}
            {step === 'pin' && 'Enter your PIN'}
            {step === 'password' && 'Enter your password'}
          </p>
        </div>

        {error && (
          <div className="bg-red-50 border border-red-300 text-red-700 rounded-lg p-3 mb-4 text-sm">
            {error}
          </div>
        )}

        {authMode === null && (
          <p className="text-center text-gray-400 text-sm py-6">Loading…</p>
        )}

        {/* Step 1: User ID Entry (PIN login only) */}
        {authMode === 'otp' && step === 'user-id' && (
          <form onSubmit={handleRequestPIN} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                User ID
              </label>
              <input
                type="text"
                value={userid}
                onChange={e => setUserid(e.target.value.toUpperCase())}
                required
                autoComplete="username"
                placeholder="Enter your user ID"
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            <button
              type="submit"
              disabled={loading || !userid.trim()}
              className="w-full bg-blue-600 hover:bg-blue-700 text-white font-semibold py-2.5 px-4 rounded-lg transition-colors disabled:opacity-50"
            >
              {loading ? 'Sending PIN…' : 'Login with PIN'}
            </button>
          </form>
        )}

        {/* Step 2: PIN Entry */}
        {authMode === 'otp' && step === 'pin' && (
          <form onSubmit={handleVerifyPIN} className="space-y-4">
            <div className="text-center mb-4">
              <p className="text-sm text-gray-600">
                PIN sent to <span className="font-semibold">{maskedEmail}</span>
              </p>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Enter 5-digit PIN
              </label>
              <input
                type="text"
                value={pin}
                onChange={e => {
                  const val = e.target.value.replace(/\D/g, '').slice(0, 5)
                  setPin(val)
                }}
                maxLength="5"
                required
                placeholder="00000"
                className="w-full text-center text-2xl tracking-widest border border-gray-300 rounded-lg px-3 py-3 focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            <button
              type="submit"
              disabled={loading || pin.length !== 5}
              className="w-full bg-blue-600 hover:bg-blue-700 text-white font-semibold py-2.5 px-4 rounded-lg transition-colors disabled:opacity-50"
            >
              {loading ? 'Verifying…' : 'Verify PIN'}
            </button>

            <button
              type="button"
              onClick={handleResendPIN}
              disabled={loading || resendTimer > 0}
              className="w-full text-blue-600 hover:text-blue-700 font-medium text-sm py-2 disabled:opacity-50"
            >
              {resendTimer > 0 ? `Resend PIN (${resendTimer}s)` : 'Resend PIN'}
            </button>

            <button
              type="button"
              onClick={handleBackToUserID}
              className="w-full text-gray-600 hover:text-gray-700 font-medium text-sm py-2"
            >
              ← Back to User ID
            </button>
          </form>
        )}

        {/* Password Login — the only step when the instance uses password auth */}
        {step === 'password' && (
          <form onSubmit={handlePasswordLogin} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                User ID
              </label>
              <input
                type="text"
                value={userid}
                onChange={e => setUserid(e.target.value)}
                required
                autoComplete="username"
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Password
              </label>
              <input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                required
                autoComplete="current-password"
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-blue-600 hover:bg-blue-700 text-white font-semibold py-2.5 px-4 rounded-lg transition-colors disabled:opacity-50"
            >
              {loading ? 'Signing in…' : 'Sign In'}
            </button>
          </form>
        )}

        <div className="mt-6 text-center">
          <Link to="/admin/login" className="text-xs text-gray-400 hover:text-gray-600">
            Admin login →
          </Link>
        </div>
      </div>
    </div>
  )
}
