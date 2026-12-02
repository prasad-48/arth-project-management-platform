import { createContext, useContext, useEffect, useState } from 'react'
import { authApi } from '../api/client.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const token = localStorage.getItem('arth_access_token')
    if (!token) {
      setLoading(false)
      return
    }

    authApi.me()
      .then(setUser)
      .catch(() => {
        localStorage.removeItem('arth_access_token')
        localStorage.removeItem('arth_user')
      })
      .finally(() => setLoading(false))
  }, [])

  const login = async (payload) => {
    const response = await authApi.login(payload)
    localStorage.setItem('arth_access_token', response.access_token)
    localStorage.setItem('arth_user', JSON.stringify(response.user))
    setUser(response.user)
    return response.user
  }

  const register = async (payload) => {
    await authApi.register(payload)
  }

  const logout = async () => {
    try {
      await authApi.logout()
    } finally {
      localStorage.removeItem('arth_access_token')
      localStorage.removeItem('arth_user')
      setUser(null)
    }
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
