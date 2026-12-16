import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api, tokenStore } from './api'

const Ctx = createContext(null)
export const useAuth = () => useContext(Ctx)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [lang, setLang] = useState('kn')
  const [loading, setLoading] = useState(!!tokenStore.get())

  useEffect(() => {
    if (!tokenStore.get()) return
    api.me()
      .then((p) => { setUser(p); setLang(p.preferred_language || 'kn') })
      .catch(() => tokenStore.clear())
      .finally(() => setLoading(false))
  }, [])

  const login = useCallback(async (email, password) => {
    const r = await api.login(email, password)
    tokenStore.set(r.access_token)
    setUser(r.profile)
    setLang(r.profile.preferred_language || 'kn')
    return r.profile
  }, [])

  const farmerAccess = useCallback(async (data) => {
    const r = await api.farmerAccess(data)
    tokenStore.set(r.access_token)
    setUser(r.profile)
    setLang(r.profile.preferred_language || 'kn')
    return r.profile
  }, [])

  const register = useCallback(async (data) => {
    const r = await api.register(data)
    if (!r.access_token || !r.profile) {
      throw new Error(r.detail || 'Registration succeeded. Please confirm your email, then log in.')
    }
    tokenStore.set(r.access_token)
    setUser(r.profile)
    setLang(r.profile.preferred_language || 'kn')
    return r.profile
  }, [])

  const adminRegister = useCallback(async (data) => {
    const r = await api.adminRegister(data)
    if (!r.access_token || !r.profile) {
      throw new Error(r.detail || 'Administrator registration succeeded. Please confirm your email, then log in.')
    }
    tokenStore.set(r.access_token)
    setUser(r.profile)
    setLang(r.profile.preferred_language || 'kn')
    return r.profile
  }, [])

  const logout = useCallback(() => { tokenStore.clear(); setUser(null) }, [])

  const value = useMemo(
    () => ({ user, loading, lang, setLang, login, farmerAccess, register, adminRegister, logout }),
    [user, loading, lang, login, farmerAccess, register, adminRegister, logout],
  )
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
