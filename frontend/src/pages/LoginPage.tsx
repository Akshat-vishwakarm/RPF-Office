import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Navigate, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { Lock, Shield } from 'lucide-react'

import { useAuth } from '../hooks/useAuth'
import { LanguageSwitcher } from '../components/LanguageSwitcher'
import { Button, Card, ErrorBanner, Input } from '../components/ui/Primitives'

const DEMO_ACCOUNTS = [
  { username: 'admin_demo', role: 'Admin' },
  { username: 'ipf_demo', role: 'IPF / Approver' },
  { username: 'officer_demo', role: 'Duty Officer' },
  { username: 'viewer_demo', role: 'Viewer' },
]

export function LoginPage() {
  const { t } = useTranslation()
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const [serverError, setServerError] = useState<string | null>(null)

  const schema = z.object({
    username: z.string().min(1, t('auth.validationUsername')),
    password: z.string().min(6, t('auth.validationPassword')),
  })

  type FormValues = z.infer<typeof schema>

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { username: '', password: '' },
  })

  if (user) {
    return <Navigate to="/" replace />
  }

  const onSubmit = async (values: FormValues) => {
    setServerError(null)
    try {
      await login(values.username, values.password)
      navigate('/')
    } catch (err) {
      setServerError(err instanceof Error ? err.message : t('auth.loginError'))
    }
  }

  const fillDemo = (username: string) => {
    setValue('username', username)
    setValue('password', 'RpfDemo@2026!')
  }

  return (
    <div className="flex min-h-screen flex-col bg-slate-100">
      <div className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-md bg-[#0F2942] text-white">
            <Shield className="h-4 w-4" />
          </div>
          <span className="text-sm font-semibold text-[#0F2942]">{t('app.name')}</span>
        </div>
        <LanguageSwitcher />
      </div>

      <div className="flex flex-1 items-center justify-center p-4">
        <div className="w-full max-w-md space-y-4">
          <Card className="p-6 sm:p-8">
            <div className="mb-6 text-center">
              <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-blue-50 text-[#0F2942]">
                <Lock className="h-5 w-5" />
              </div>
              <h1 className="text-xl font-bold text-slate-900">{t('auth.title')}</h1>
              <p className="mt-1 text-sm text-slate-600">{t('auth.subtitle')}</p>
            </div>

            {serverError && (
              <div className="mb-4">
                <ErrorBanner message={serverError} />
              </div>
            )}

            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
              <div>
                <label htmlFor="username" className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                  {t('auth.username')}
                </label>
                <Input
                  id="username"
                  autoComplete="username"
                  placeholder={t('auth.usernamePlaceholder')}
                  {...register('username')}
                />
                {errors.username && (
                  <p className="mt-1 text-xs text-red-600">{errors.username.message}</p>
                )}
              </div>

              <div>
                <label htmlFor="password" className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                  {t('auth.password')}
                </label>
                <Input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  placeholder={t('auth.passwordPlaceholder')}
                  {...register('password')}
                />
                {errors.password && (
                  <p className="mt-1 text-xs text-red-600">{errors.password.message}</p>
                )}
              </div>

              <Button type="submit" className="w-full" disabled={isSubmitting}>
                {isSubmitting ? t('auth.signingIn') : t('auth.signIn')}
              </Button>
            </form>
          </Card>

          <Card className="border-blue-200 bg-blue-50/70 p-4">
            <div className="text-xs font-semibold text-[#0F2942]">{t('auth.demoTitle')}</div>
            <p className="mt-0.5 text-[11px] text-slate-600">{t('auth.demoNote')}</p>
            <div className="mt-2.5 grid grid-cols-2 gap-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.username}
                  type="button"
                  onClick={() => fillDemo(acc.username)}
                  className="rounded border border-blue-200 bg-white px-2.5 py-1.5 text-left text-xs hover:bg-blue-50 cursor-pointer"
                >
                  <div className="font-semibold text-[#0F2942]">{acc.role}</div>
                  <div className="text-[11px] text-slate-500">{acc.username}</div>
                </button>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </div>
  )
}
