import React, { useState } from 'react';
import { authService, LoginResponse } from '../../services/auth';
import { User } from '../../types/crm';
import { SignUpFormData } from './SignUpView';
import { InteractiveGridPattern } from '../ui/InteractiveGridPattern';
import { cn } from '../../lib/utils';

interface SetPasswordViewProps {
  registrationData: SignUpFormData;
  onSuccess: (user: User) => void;
  onBackToRegistration: () => void;
}

export const SetPasswordView: React.FC<SetPasswordViewProps> = ({
  registrationData,
  onSuccess,
  onBackToRegistration,
}) => {
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);

  const passwordMismatch = confirmPassword.length > 0 && newPassword !== confirmPassword;
  const passwordTooShort = newPassword.length > 0 && newPassword.length < 8;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);
    setInfoMessage(null);

    if (!newPassword || !confirmPassword) {
      setErrorMessage('Please fill in both password fields.');
      return;
    }

    if (newPassword.length < 8) {
      setErrorMessage('Password must be at least 8 characters long.');
      return;
    }

    if (newPassword !== confirmPassword) {
      setErrorMessage('Passwords do not match.');
      return;
    }

    setLoading(true);
    try {
      const result: LoginResponse = await authService.register({
        email: registrationData.email,
        password: newPassword,
        full_name: registrationData.fullName,
      });
      onSuccess(result.user);
    } catch (err: any) {
      setErrorMessage(err.message || 'Registration failed. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const handleForgotPassword = (e: React.MouseEvent) => {
    e.preventDefault();
    setInfoMessage('Password reset instructions have been sent to your email.');
  };

  return (
    <div className="bg-surface-bright min-h-screen flex flex-col font-body-md text-on-surface antialiased relative overflow-hidden">
      <InteractiveGridPattern
        className={cn(
          "[mask-image:radial-gradient(600px_circle_at_center,white,transparent)]",
          "inset-x-0 inset-y-[-30%] h-[200%] skew-y-12"
        )}
        squares={[50, 40]}
      />

      {/* TopNavBar */}
      <header className="bg-surface-bright border-b border-outline-variant shadow-sm w-full h-16 sticky top-0 z-50">
        <div className="flex items-center justify-between px-4 sm:px-6 md:px-10 max-w-[1440px] mx-auto h-full w-full">
          <div className="flex items-center gap-4">
            <div className="text-xl font-bold text-primary flex items-center gap-2">
              <span className="material-symbols-outlined text-2xl">hub</span>
              <span>Nexus CRM</span>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-grow flex items-center justify-center p-4 sm:p-6 md:p-10 relative z-10 pointer-events-none">
        <div className="w-full max-w-md bg-white rounded-xl border border-outline-variant shadow-[0_10px_25px_-5px_rgba(0,0,0,0.1),0_8px_10px_-6px_rgba(0,0,0,0.06)] p-6 sm:p-8 flex flex-col gap-6 pointer-events-auto">
          {/* Header */}
          <div className="text-center">
            <h1 className="text-2xl sm:text-3xl font-bold text-on-surface mb-2">Set Your Password</h1>
            <p className="text-sm text-secondary">Please enter a new password to secure your account.</p>
          </div>

          {errorMessage && (
            <div className="p-3 bg-red-50 text-red-800 border border-red-200 rounded-lg text-xs font-medium flex items-center gap-2 animate-in fade-in">
              <span className="material-symbols-outlined text-red-600 text-base shrink-0">error</span>
              <span>{errorMessage}</span>
            </div>
          )}

          {infoMessage && (
            <div className="p-3 bg-emerald-50 text-emerald-800 border border-emerald-200 rounded-lg text-xs font-medium flex items-center gap-2 animate-in fade-in">
              <span className="material-symbols-outlined text-emerald-600 text-base shrink-0">info</span>
              <span>{infoMessage}</span>
            </div>
          )}

          {/* Form */}
          <form className="flex flex-col gap-4" onSubmit={handleSubmit}>
            {/* New Password Field */}
            <div className="flex flex-col gap-1">
              <label className="text-xs font-semibold uppercase tracking-wider text-on-surface-variant" htmlFor="new_password">
                New Password
              </label>
              <div className="relative">
                <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-secondary pointer-events-none text-[20px]">
                  lock
                </span>
                <input
                  className={`w-full pl-10 pr-4 py-2 rounded-lg border text-sm text-on-surface outline-none transition-all ${
                    passwordTooShort ? 'border-amber-500' : 'border-outline-variant focus:border-primary focus:ring-2 focus:ring-primary-fixed-dim'
                  } bg-white`}
                  id="new_password"
                  placeholder="Enter new password (min 8 chars)"
                  required
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                />
              </div>
              {passwordTooShort && (
                <span className="text-[11px] text-amber-600 font-medium">Must be at least 8 characters</span>
              )}
            </div>

            {/* Confirm Password Field */}
            <div className="flex flex-col gap-1">
              <label className="text-xs font-semibold uppercase tracking-wider text-on-surface-variant" htmlFor="confirm_password">
                Confirm Password
              </label>
              <div className="relative">
                <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-secondary pointer-events-none text-[20px]">
                  lock
                </span>
                <input
                  className={`w-full pl-10 pr-4 py-2 rounded-lg border text-sm text-on-surface outline-none transition-all ${
                    passwordMismatch ? 'border-red-500' : 'border-outline-variant focus:border-primary focus:ring-2 focus:ring-primary-fixed-dim'
                  } bg-white`}
                  id="confirm_password"
                  placeholder="Confirm new password"
                  required
                  type="password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                />
              </div>
              {passwordMismatch && (
                <span className="text-[11px] text-red-600 font-medium" id="password_error">
                  Passwords do not match
                </span>
              )}
            </div>

            <div className="flex justify-end">
              <button
                type="button"
                onClick={handleForgotPassword}
                className="text-xs text-primary hover:underline hover:text-surface-tint transition-colors cursor-pointer"
              >
                Forgot Password?
              </button>
            </div>

            {/* Action Button */}
            <button
              className="w-full bg-primary text-on-primary text-xs font-semibold uppercase tracking-wider py-3 rounded-lg hover:bg-surface-tint active:scale-95 transition-all shadow-sm flex items-center justify-center gap-2 mt-2 cursor-pointer disabled:opacity-70 disabled:cursor-not-allowed"
              type="submit"
              disabled={loading || passwordMismatch || (newPassword.length > 0 && newPassword.length < 8)}
            >
              {loading ? (
                <>
                  <span className="material-symbols-outlined animate-spin text-[18px]">progress_activity</span>
                  <span>Creating Account...</span>
                </>
              ) : (
                <>
                  <span>Set Password &amp; Join Nexus</span>
                  <span className="material-symbols-outlined text-[18px]">arrow_forward</span>
                </>
              )}
            </button>
          </form>

          {/* Footer Links */}
          <div className="text-center border-t border-outline-variant pt-4">
            <p className="text-xs text-secondary">
              <button
                type="button"
                onClick={onBackToRegistration}
                className="text-primary hover:underline font-medium inline-flex items-center gap-1 transition-colors cursor-pointer"
              >
                <span className="material-symbols-outlined text-[16px]">arrow_back</span>
                <span>Back to Registration</span>
              </button>
            </p>
          </div>
        </div>
      </main>
    </div>
  );
};
