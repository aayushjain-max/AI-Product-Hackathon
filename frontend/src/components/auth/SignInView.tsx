import React, { useState } from 'react';
import { authService, LoginResponse } from '../../services/auth';
import { User } from '../../types/crm';
import { InteractiveGridPattern } from '../ui/InteractiveGridPattern';
import { cn } from '../../lib/utils';

interface SignInViewProps {
  onSuccess: (user: User) => void;
  onGoToSignUp: () => void;
}

export const SignInView: React.FC<SignInViewProps> = ({ onSuccess, onGoToSignUp }) => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(true);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);
    setInfoMessage(null);

    if (!email.trim() || !password) {
      setErrorMessage('Please enter both email and password.');
      return;
    }

    setLoading(true);
    try {
      const result: LoginResponse = await authService.login(email.trim(), password);
      onSuccess(result.user);
    } catch (err: any) {
      setErrorMessage(err.message || 'Incorrect email or password. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const handleForgotPassword = (e: React.MouseEvent) => {
    e.preventDefault();
    setInfoMessage('A password reset link has been dispatched to your email address.');
  };

  return (
    <div className="bg-surface-container-low min-h-screen flex flex-col font-body-md text-body-md text-on-surface antialiased relative overflow-hidden">
      <InteractiveGridPattern
        className={cn(
          "[mask-image:radial-gradient(600px_circle_at_center,white,transparent)]",
          "inset-x-0 inset-y-[-30%] h-[200%] skew-y-12"
        )}
        squares={[50, 40]}
      />

      {/* TopNavBar (Simplified for Login Flow) */}
      <header className="bg-surface-bright dark:bg-surface-dim w-full h-16 shadow-sm border-b border-outline-variant flex items-center justify-between px-4 sm:px-6 md:px-10 max-w-[1440px] mx-auto z-10 shrink-0 relative">
        <div className="text-xl font-bold text-primary dark:text-inverse-primary flex items-center gap-2">
          <span className="material-symbols-outlined text-2xl">hub</span>
          <span>Nexus CRM</span>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 flex flex-col items-center justify-center p-4 sm:p-6 md:p-10 w-full max-w-[1440px] mx-auto relative z-10 pointer-events-none">
        <div className="w-full max-w-md bg-white rounded-xl shadow-[0_10px_25px_-5px_rgba(0,0,0,0.1),0_8px_10px_-6px_rgba(0,0,0,0.06)] border border-outline-variant p-6 sm:p-8 pointer-events-auto">
          <div className="text-center mb-8">
            <h1 className="text-2xl sm:text-3xl font-bold text-on-surface mb-2">Welcome Back</h1>
            <p className="text-sm text-on-surface-variant">Sign in to continue to your dashboard.</p>
          </div>

          {errorMessage && (
            <div className="mb-4 p-3 bg-red-50 text-red-800 border border-red-200 rounded-lg text-xs font-medium flex items-center gap-2 animate-in fade-in">
              <span className="material-symbols-outlined text-red-600 text-base shrink-0">error</span>
              <span>{errorMessage}</span>
            </div>
          )}

          {infoMessage && (
            <div className="mb-4 p-3 bg-emerald-50 text-emerald-800 border border-emerald-200 rounded-lg text-xs font-medium flex items-center gap-2 animate-in fade-in">
              <span className="material-symbols-outlined text-emerald-600 text-base shrink-0">info</span>
              <span>{infoMessage}</span>
            </div>
          )}

          <form className="space-y-4" onSubmit={handleSubmit}>
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface mb-1" htmlFor="email">
                Email Address
              </label>
              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                  <span className="material-symbols-outlined text-outline" style={{ fontSize: 20 }}>mail</span>
                </div>
                <input
                  className="w-full pl-[40px] pr-3 py-2 bg-white border border-outline-variant rounded-lg text-sm text-on-surface focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary-fixed transition-shadow placeholder:text-outline"
                  id="email"
                  name="email"
                  placeholder="you@company.com"
                  required
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface" htmlFor="password">
                  Password
                </label>
                <button
                  type="button"
                  onClick={handleForgotPassword}
                  className="text-xs text-primary hover:text-primary-container transition-colors cursor-pointer"
                >
                  Forgot Password?
                </button>
              </div>
              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                  <span className="material-symbols-outlined text-outline" style={{ fontSize: 20 }}>lock</span>
                </div>
                <input
                  className="w-full pl-[40px] pr-3 py-2 bg-white border border-outline-variant rounded-lg text-sm text-on-surface focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary-fixed transition-shadow placeholder:text-outline"
                  id="password"
                  name="password"
                  placeholder="••••••••"
                  required
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>
            </div>

            <div className="flex items-center">
              <input
                className="h-4 w-4 text-primary focus:ring-primary-fixed border-outline-variant rounded bg-white cursor-pointer"
                id="remember-me"
                name="remember-me"
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
              />
              <label className="ml-2 block text-xs text-on-surface-variant cursor-pointer" htmlFor="remember-me">
                Remember me for 30 days
              </label>
            </div>

            <button
              className="w-full bg-primary hover:bg-primary-container text-on-primary text-xs font-semibold uppercase tracking-wider py-2.5 px-4 rounded-lg shadow-sm transition-colors active:scale-95 duration-150 flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-70 disabled:cursor-not-allowed"
              type="submit"
              disabled={loading}
            >
              {loading ? (
                <>
                  <span className="material-symbols-outlined animate-spin" style={{ fontSize: 18 }}>progress_activity</span>
                  <span>Signing In...</span>
                </>
              ) : (
                <>
                  <span>Sign In</span>
                  <span className="material-symbols-outlined" style={{ fontSize: 18 }}>arrow_forward</span>
                </>
              )}
            </button>
          </form>

          <div className="mt-6 text-center">
            <p className="text-xs text-on-surface-variant">
              Don't have an account?{' '}
              <button
                type="button"
                onClick={onGoToSignUp}
                className="text-primary font-medium hover:text-primary-container transition-colors cursor-pointer"
              >
                Create one
              </button>
            </p>
          </div>
        </div>
      </main>

      {/* Footer (Simplified) */}
      <footer className="bg-surface-container-low w-full py-6 border-t border-outline-variant flex items-center justify-center px-4 sm:px-6 md:px-10 shrink-0 relative z-10">
        <p className="text-xs text-secondary">
          © 2024 Nexus CRM Solutions. All rights reserved.
        </p>
      </footer>
    </div>
  );
};
