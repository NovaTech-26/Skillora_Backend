import React, { useState } from 'react';
import { AlertCircle, ArrowLeft, ArrowRight, CheckCircle2, Eye, EyeOff, Loader2 } from 'lucide-react';
import { BrandLogo } from '../components/BrandLogo';
import { ThemeToggle } from '../components/ThemeToggle';
import { useSkillora } from '../context/SkilloraContext';
import type { ValidationErrors } from '../types/skillora';
import { validateSignInInput, validateSignUpInput } from '../utils/careerEngine';

export function AuthPage() {
  const {
    authMode,
    setAuthMode,
    navigate,
    registerAccount,
    signIn,
    authNotice,
    clearAuthNotice,
  } = useSkillora();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [errors, setErrors] = useState<ValidationErrors>({});
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const switchMode = (next: 'signin' | 'signup') => {
    setAuthMode(next);
    setErrors({});
    setSubmitError(null);
    setSuccessMessage(null);
    clearAuthNotice();
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSuccessMessage(null);
    setSubmitError(null);
    clearAuthNotice();

    if (authMode === 'signup') {
      const nextErrors = validateSignUpInput({
        fullName,
        email,
        password,
        confirmPassword,
      });
      setErrors(nextErrors);
      if (Object.keys(nextErrors).length > 0) return;

      try {
        setSubmitting(true);
        setSuccessMessage('Creating your Skillora account…');
        await registerAccount({ email, fullName, password });
      } catch (err) {
        setSuccessMessage(null);
        setSubmitError(err instanceof Error ? err.message : 'Registration failed.');
      } finally {
        setSubmitting(false);
      }
      return;
    }

    const nextErrors = validateSignInInput({ email, password });
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    try {
      setSubmitting(true);
      setSuccessMessage('Signing in to Skillora…');
      await signIn({ email, password });
    } catch (err) {
      setSuccessMessage(null);
      setSubmitError(err instanceof Error ? err.message : 'Unable to sign in.');
    } finally {
      setSubmitting(false);
    }
  };

  const inputClasses = (hasError?: boolean) =>
    `w-full h-11 px-3.5 rounded-lg border text-sm bg-[#FAF8F3] dark:bg-[#0C0B09] text-[#171512] dark:text-[#F7F4ED] placeholder:text-[#787062] dark:placeholder:text-[#787062] focus:outline-none focus:ring-2 transition-colors ${
      hasError
        ? 'border-[#DC2626] focus:ring-[#DC2626]/30'
        : 'border-[#E4DDD0] dark:border-[#29241D] focus:border-[#D99B0E] dark:focus:border-[#F5B82E] focus:ring-[#F5B82E]/25'
    }`;

  const activeError = submitError || authNotice;

  return (
    <div className="min-h-screen bg-[#FAF8F3] dark:bg-[#0C0B09] text-[#171512] dark:text-[#F7F4ED] flex flex-col">
      <header className="border-b border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#0C0B09]">
        <div className="max-w-[1200px] mx-auto px-4 sm:px-8 h-16 flex items-center justify-between gap-4">
          <BrandLogo onClick={() => navigate('landing')} />
          <div className="flex items-center gap-3">
            <ThemeToggle />
            <button
              type="button"
              onClick={() => navigate('landing')}
              className="inline-flex items-center gap-1.5 h-10 px-3.5 rounded-lg text-sm font-medium text-[#5C5549] dark:text-[#B5AEA1] hover:text-[#171512] dark:hover:text-[#F7F4ED] cursor-pointer"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              <span>Back to Home</span>
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center px-4 py-10 sm:py-16">
        <div className="w-full max-w-[460px]">
          <div className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8">
            {/* Mode Switcher */}
            <div
              className="grid grid-cols-2 gap-1 p-1 rounded-lg bg-[#F3EFE6] dark:bg-[#1B1813] mb-6"
              role="tablist"
              aria-label="Authentication mode"
            >
              <button
                type="button"
                role="tab"
                aria-selected={authMode === 'signin'}
                onClick={() => switchMode('signin')}
                className={`h-10 rounded-md text-sm font-semibold transition-colors cursor-pointer ${
                  authMode === 'signin'
                    ? 'bg-[#FFFFFF] dark:bg-[#14120F] text-[#171512] dark:text-[#F7F4ED] shadow-xs'
                    : 'text-[#5C5549] dark:text-[#B5AEA1] hover:text-[#171512] dark:hover:text-[#F7F4ED]'
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={authMode === 'signup'}
                onClick={() => switchMode('signup')}
                className={`h-10 rounded-md text-sm font-semibold transition-colors cursor-pointer ${
                  authMode === 'signup'
                    ? 'bg-[#FFFFFF] dark:bg-[#14120F] text-[#171512] dark:text-[#F7F4ED] shadow-xs'
                    : 'text-[#5C5549] dark:text-[#B5AEA1] hover:text-[#171512] dark:hover:text-[#F7F4ED]'
                }`}
              >
                Create Account
              </button>
            </div>

            <div className="mb-6">
              <h1 className="font-display text-2xl font-bold text-[#171512] dark:text-[#F7F4ED]">
                {authMode === 'signup' ? 'Create your Skillora account' : 'Sign in to Skillora'}
              </h1>
              <p className="mt-1.5 text-sm text-[#5C5549] dark:text-[#B5AEA1]">
                {authMode === 'signup'
                  ? 'Set up your student profile and run AI-powered career readiness analysis.'
                  : 'Access your saved resumes, readiness scores, learning roadmap, and interview sessions.'}
              </p>
            </div>

            {activeError && (
              <div
                role="alert"
                className="mb-5 rounded-lg border border-[#DC2626]/40 bg-[#DC2626]/10 px-3.5 py-3 flex items-start gap-2.5 text-xs font-medium text-[#DC2626] dark:text-[#F87171]"
              >
                <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
                <span>{activeError}</span>
              </div>
            )}

            {successMessage && !activeError && (
              <div
                role="status"
                className="mb-5 rounded-lg border border-[#16A34A]/40 bg-[#16A34A]/10 px-3.5 py-3 flex items-center gap-2.5 text-xs font-medium text-[#15803D] dark:text-[#4ADE80]"
              >
                <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{successMessage}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} noValidate className="space-y-4">
              {authMode === 'signup' && (
                <div>
                  <label
                    htmlFor="auth-fullname"
                    className="block text-xs font-semibold text-[#171512] dark:text-[#F7F4ED] mb-1.5"
                  >
                    Full Name
                  </label>
                  <input
                    id="auth-fullname"
                    type="text"
                    autoComplete="name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="e.g. Priya Nair"
                    className={inputClasses(Boolean(errors.fullName))}
                  />
                  {errors.fullName && (
                    <p role="alert" className="mt-1.5 text-xs text-[#DC2626] dark:text-[#F87171]">
                      {errors.fullName}
                    </p>
                  )}
                </div>
              )}

              <div>
                <label
                  htmlFor="auth-email"
                  className="block text-xs font-semibold text-[#171512] dark:text-[#F7F4ED] mb-1.5"
                >
                  Email Address
                </label>
                <input
                  id="auth-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@university.edu"
                  className={inputClasses(Boolean(errors.email))}
                />
                {errors.email && (
                  <p role="alert" className="mt-1.5 text-xs text-[#DC2626] dark:text-[#F87171]">
                    {errors.email}
                  </p>
                )}
              </div>

              <div>
                <label
                  htmlFor="auth-password"
                  className="block text-xs font-semibold text-[#171512] dark:text-[#F7F4ED] mb-1.5"
                >
                  Password
                </label>
                <div className="relative">
                  <input
                    id="auth-password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete={authMode === 'signup' ? 'new-password' : 'current-password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={authMode === 'signup' ? 'Minimum 8 characters' : 'Enter your password'}
                    className={`${inputClasses(Boolean(errors.password))} pr-11`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? 'Hide password text' : 'Reveal password text'}
                    className="absolute right-1.5 top-1/2 -translate-y-1/2 h-8 w-8 inline-flex items-center justify-center rounded-md text-[#787062] hover:text-[#171512] dark:hover:text-[#F7F4ED] cursor-pointer"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                {errors.password && (
                  <p role="alert" className="mt-1.5 text-xs text-[#DC2626] dark:text-[#F87171]">
                    {errors.password}
                  </p>
                )}
              </div>

              {authMode === 'signup' && (
                <div>
                  <label
                    htmlFor="auth-confirm-password"
                    className="block text-xs font-semibold text-[#171512] dark:text-[#F7F4ED] mb-1.5"
                  >
                    Confirm Password
                  </label>
                  <div className="relative">
                    <input
                      id="auth-confirm-password"
                      type={showConfirmPassword ? 'text' : 'password'}
                      autoComplete="new-password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Re-enter your password"
                      className={`${inputClasses(Boolean(errors.confirmPassword))} pr-11`}
                    />
                    <button
                      type="button"
                      onClick={() => setShowConfirmPassword((prev) => !prev)}
                      aria-label={
                        showConfirmPassword
                          ? 'Hide confirmation text'
                          : 'Reveal confirmation text'
                      }
                      className="absolute right-1.5 top-1/2 -translate-y-1/2 h-8 w-8 inline-flex items-center justify-center rounded-md text-[#787062] hover:text-[#171512] dark:hover:text-[#F7F4ED] cursor-pointer"
                    >
                      {showConfirmPassword ? (
                        <EyeOff className="h-4 w-4" />
                      ) : (
                        <Eye className="h-4 w-4" />
                      )}
                    </button>
                  </div>
                  {errors.confirmPassword && (
                    <p role="alert" className="mt-1.5 text-xs text-[#DC2626] dark:text-[#F87171]">
                      {errors.confirmPassword}
                    </p>
                  )}
                </div>
              )}

              <button
                type="submit"
                disabled={submitting}
                className="w-full h-11 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold inline-flex items-center justify-center gap-2 transition-colors cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed mt-2"
              >
                {submitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    <span>Processing…</span>
                  </>
                ) : (
                  <>
                    <span>{authMode === 'signup' ? 'Create Account' : 'Sign In'}</span>
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </>
                )}
              </button>
            </form>
          </div>
        </div>
      </main>
    </div>
  );
}
