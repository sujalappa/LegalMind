import React, { createContext, useContext, useEffect, useMemo, useState } from 'react'

import { signup as apiSignup, login as apiLogin, getMe, logout as apiLogout } from '../api/auth'
import { setAuthFailureHandler, tokenManager } from '../api/client'
import type { TokenResponse, UserOut, LoginRequest, SignupRequest } from '../api/types'

type AuthStatus = 'unknown' | 'authenticated' | 'unauthenticated'

export interface AuthContextValue {
  status: AuthStatus
  user: UserOut | null
  accessToken: string | null
  login: (data: LoginRequest) => Promise<void>
  signup: (data: SignupRequest) => Promise<void>
  clearSession: () => void
  refreshUser: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

const ACCESS_KEY = 'legalmind.access_token'
const REFRESH_KEY = 'legalmind.refresh_token'

function readStoredToken(key: string): string | null {
  try {
    return sessionStorage.getItem(key)
  } catch {
    return null
  }
}

function writeStoredToken(key: string, value: string | null) {
  try {
    if (value === null) sessionStorage.removeItem(key)
    else sessionStorage.setItem(key, value)
  } catch {
    // ignore
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [accessToken, setAccessToken] = useState<string | null>(() =>
    readStoredToken(ACCESS_KEY)
  )
  const [user, setUser] = useState<UserOut | null>(null)
  const [status, setStatus] = useState<AuthStatus>('unknown')

  const clearSession = () => {
    try {
      void apiLogout()
    } catch {
      // ignore
    }
    setAccessToken(null)
    setUser(null)
    setStatus('unauthenticated')
    tokenManager.clear()
    writeStoredToken(ACCESS_KEY, null)
    writeStoredToken(REFRESH_KEY, null)
  }

  const setTokenPair = (tokens: TokenResponse) => {
    setAccessToken(tokens.access_token)
    tokenManager.setTokens(tokens.access_token, tokens.refresh_token)
    writeStoredToken(ACCESS_KEY, tokens.access_token)
    writeStoredToken(REFRESH_KEY, tokens.refresh_token)
  }

  const login = async (data: LoginRequest) => {
    const tokens = await apiLogin(data)
    setTokenPair(tokens)
    const me = await getMe()
    setUser(me)
    setStatus('authenticated')
  }

  const signup = async (data: SignupRequest) => {
    const tokens = await apiSignup(data)
    setTokenPair(tokens)
    const me = await getMe()
    setUser(me)
    setStatus('authenticated')
  }

  const refreshUser = async () => {
    if (!tokenManager.getAccessToken()) {
      setStatus('unauthenticated')
      setUser(null)
      return
    }
    try {
      const me = await getMe()
      setUser(me)
      setStatus('authenticated')
    } catch {
      clearSession()
    }
  }

  // Restore tokens from sessionStorage into tokenManager
  useEffect(() => {
    const storedAccess = readStoredToken(ACCESS_KEY)
    const storedRefresh = readStoredToken(REFRESH_KEY)
    if (storedAccess && storedRefresh) {
      tokenManager.setTokens(storedAccess, storedRefresh)
      setAccessToken(storedAccess)
    } else {
      tokenManager.clear()
      setStatus('unauthenticated')
    }
  }, [])

  // On auth failure from API client: clear tokens.
  useEffect(() => {
    setAuthFailureHandler(() => {
      clearSession()
    })
  }, [])

  // Validate existing tokens by fetching /me on mount or when accessToken changes.
  useEffect(() => {
    let cancelled = false
    const run = async () => {
      if (!accessToken) {
        if (!cancelled) {
          setUser(null)
          setStatus('unauthenticated')
        }
        return
      }
      try {
        const me = await getMe()
        if (cancelled) return
        setUser(me)
        setStatus('authenticated')
      } catch {
        if (cancelled) return
        clearSession()
      }
    }
    run()
    return () => {
      cancelled = true
    }
  }, [accessToken])

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      accessToken,
      login,
      signup,
      clearSession,
      refreshUser,
    }),
    [status, user, accessToken]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return ctx
}

export function useAuthReady(): boolean {
  const { status } = useAuth()
  return status !== 'unknown'
}
