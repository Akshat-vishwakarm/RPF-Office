import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useTranslation } from 'react-i18next';
import { Shield } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { ApiError } from '../services/api';
import { LanguageSwitcher } from '../components/LanguageSwitcher';

const loginSchema = z.object({
  username: z.string().min(2),
  password: z.string().min(1),
});

type LoginFormValues = z.infer<typeof loginSchema>;

const DEMO_ACCOUNTS = [
  { username: 'officer_demo', role: 'Duty Officer (BUD)' },
  { username: 'approver_demo', role: 'IPF / Approver (BUD)' },
  { username: 'admin_demo', role: 'Administrator (All Posts)' },
  { username: 'viewer_demo', role: 'Viewer (BUD)' },
];

export function LoginPage() {
  const { t } = useTranslation();
  const { login } = useAuth();
  const [serverError, setServerError] = useState('');

  const {
    register,
    handleSubmit,
    setValue,
    formState: { isSubmitting, errors },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { username: '', password: '' },
  });

  const onSubmit = async (values: LoginFormValues) => {
    setServerError('');
    try {
      await login(values.username, values.password);
    } catch (err) {
      if (err instanceof ApiError && typeof err.detail === 'string') {
        setServerError(err.detail);
      } else {
        setServerError(t('auth.invalidCredentials'));
      }
    }
  };

  return (
    <div className="min-h-screen bg-slate-100 flex flex-col">
      <div className="bg-[#123B66] text-white px-6 py-3 flex items-center justify-between border-b-2 border-[#0B1F36]">
        <div className="flex items-center gap-2">
          <Shield className="w-5 h-5" />
          <div>
            <div className="font-bold text-sm">{t('app.title')}</div>
            <div className="text-[11px] text-slate-200">{t('app.subtitle')}</div>
          </div>
        </div>
        <LanguageSwitcher />
      </div>

      <div className="flex-1 flex items-center justify-center p-4">
        <div className="w-full max-w-md bg-white border border-slate-300 shadow-sm rounded p-6 space-y-5">
          <div>
            <h1 className="text-xl font-bold text-[#123B66]">{t('auth.loginTitle')}</h1>
            <p className="text-xs text-slate-600 mt-1">{t('auth.loginSubtitle')}</p>
          </div>

          {serverError && (
            <div className="p-2.5 bg-red-50 border border-red-300 rounded text-xs text-red-800">
              {serverError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-800 mb-1">
                {t('auth.username')}
              </label>
              <input
                type="text"
                autoComplete="username"
                placeholder={t('auth.usernamePlaceholder')}
                {...register('username')}
                className="w-full px-3 py-2 border border-slate-400 rounded text-sm focus:outline-none focus:border-[#123B66]"
              />
              {errors.username && (
                <p className="text-[11px] text-red-700 mt-0.5">{t('auth.usernamePlaceholder')}</p>
              )}
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-800 mb-1">
                {t('auth.password')}
              </label>
              <input
                type="password"
                autoComplete="current-password"
                placeholder={t('auth.passwordPlaceholder')}
                {...register('password')}
                className="w-full px-3 py-2 border border-slate-400 rounded text-sm focus:outline-none focus:border-[#123B66]"
              />
              {errors.password && (
                <p className="text-[11px] text-red-700 mt-0.5">{t('auth.passwordPlaceholder')}</p>
              )}
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full py-2 px-4 bg-[#123B66] hover:bg-[#0B1F36] text-white font-semibold text-sm rounded transition-colors cursor-pointer disabled:opacity-60"
            >
              {isSubmitting ? t('auth.signingIn') : t('auth.signIn')}
            </button>
          </form>

          <div className="border-t border-slate-200 pt-4">
            <div className="text-[11px] font-bold text-slate-700 uppercase tracking-wide mb-1.5">
              {t('auth.demoHelperTitle')}
            </div>
            <p className="text-[11px] text-slate-600 mb-2">
              {t('auth.demoPasswordNote')}:{' '}
              <code className="px-1 py-0.5 bg-slate-100 border border-slate-300 rounded font-mono text-slate-900">
                RpfDeskDemo@2026!
              </code>
            </p>
            <div className="grid grid-cols-2 gap-1.5">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.username}
                  type="button"
                  onClick={() => {
                    setValue('username', acc.username);
                    setValue('password', 'RpfDeskDemo@2026!');
                  }}
                  className="text-left p-1.5 border border-slate-300 rounded hover:bg-slate-50 text-[11px] cursor-pointer"
                >
                  <div className="font-semibold text-[#123B66]">{acc.username}</div>
                  <div className="text-slate-600 text-[10px]">{acc.role}</div>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
