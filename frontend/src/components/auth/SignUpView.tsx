import React, { useState } from 'react';
import { InteractiveGridPattern } from '../ui/InteractiveGridPattern';
import { cn } from '../../lib/utils';

export interface SignUpFormData {
  fullName: string;
  mobile: string;
  email: string;
  dob: string;
  gender: string;
}

interface SignUpViewProps {
  initialData?: Partial<SignUpFormData>;
  onProceedToPassword: (data: SignUpFormData) => void;
  onGoToSignIn: () => void;
}

export const SignUpView: React.FC<SignUpViewProps> = ({
  initialData,
  onProceedToPassword,
  onGoToSignIn,
}) => {
  const [fullName, setFullName] = useState(initialData?.fullName || '');
  const [mobile, setMobile] = useState(initialData?.mobile || '');
  const [email, setEmail] = useState(initialData?.email || '');
  const [dob, setDob] = useState(initialData?.dob || '');
  const [gender, setGender] = useState(initialData?.gender || '');
  const [validationError, setValidationError] = useState<string | null>(null);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setValidationError(null);

    if (!fullName.trim()) {
      setValidationError('Please enter your full name.');
      return;
    }
    if (!email.trim() || !email.includes('@')) {
      setValidationError('Please enter a valid email address.');
      return;
    }

    onProceedToPassword({
      fullName: fullName.trim(),
      mobile: mobile.trim(),
      email: email.trim(),
      dob,
      gender,
    });
  };

  return (
    <div className="bg-background text-on-background min-h-screen flex flex-col antialiased font-body-md relative overflow-hidden">
      <InteractiveGridPattern
        className={cn(
          "[mask-image:radial-gradient(600px_circle_at_center,white,transparent)]",
          "inset-x-0 inset-y-[-30%] h-[200%] skew-y-12"
        )}
        squares={[50, 40]}
      />

      {/* TopNavBar */}
      <header className="bg-surface dark:bg-inverse-surface border-b border-outline-variant dark:border-outline shadow-sm dark:shadow-none w-full sticky top-0 z-50">
        <div className="flex justify-between items-center px-4 sm:px-6 md:px-10 w-full h-16 max-w-[1440px] mx-auto">
          <div className="flex items-center gap-2">
            <span className="material-symbols-outlined text-primary text-2xl">hub</span>
            <span className="text-xl font-bold text-primary dark:text-inverse-primary tracking-tight">
              Nexus CRM
            </span>
          </div>
        </div>
      </header>

      {/* Main Content Canvas */}
      <main className="flex-grow flex items-center justify-center p-4 sm:p-6 md:p-10 relative z-10 pointer-events-none">
        <div className="w-full max-w-lg bg-white rounded-xl border border-surface-variant shadow-[0_10px_25px_-5px_rgba(0,0,0,0.1),0_8px_10px_-6px_rgba(0,0,0,0.06)] overflow-hidden flex flex-col relative z-10 p-6 sm:p-8 pointer-events-auto">
          <div className="mb-6 text-center">
            <h1 className="text-2xl sm:text-3xl font-bold text-on-surface mb-1">Create an Account</h1>
            <p className="text-sm text-on-surface-variant">Join Nexus CRM to supercharge your sales.</p>
          </div>

          {validationError && (
            <div className="mb-4 p-3 bg-red-50 text-red-800 border border-red-200 rounded-lg text-xs font-medium flex items-center gap-2 animate-in fade-in">
              <span className="material-symbols-outlined text-red-600 text-base shrink-0">error</span>
              <span>{validationError}</span>
            </div>
          )}

          <form className="space-y-4" onSubmit={handleSubmit}>
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1" htmlFor="fullname">
                Full Name
              </label>
              <div className="relative">
                <span className="absolute inset-y-0 left-0 flex items-center pl-3">
                  <span className="material-symbols-outlined text-outline text-[20px]">person</span>
                </span>
                <input
                  className="w-full pl-[40px] pr-3 py-2 bg-white border border-outline-variant rounded-lg text-sm text-on-surface placeholder-outline focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary-fixed transition-shadow"
                  id="fullname"
                  name="fullname"
                  placeholder="Jane Doe"
                  required
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1" htmlFor="mobile">
                Mobile Number
              </label>
              <div className="relative">
                <span className="absolute inset-y-0 left-0 flex items-center pl-3">
                  <span className="material-symbols-outlined text-outline text-[20px]">call</span>
                </span>
                <input
                  className="w-full pl-[40px] pr-3 py-2 bg-white border border-outline-variant rounded-lg text-sm text-on-surface placeholder-outline focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary-fixed transition-shadow"
                  id="mobile"
                  name="mobile"
                  placeholder="+1 (555) 000-0000"
                  type="tel"
                  value={mobile}
                  onChange={(e) => setMobile(e.target.value)}
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1" htmlFor="email">
                Email Address
              </label>
              <div className="relative">
                <span className="absolute inset-y-0 left-0 flex items-center pl-3">
                  <span className="material-symbols-outlined text-outline text-[20px]">mail</span>
                </span>
                <input
                  className="w-full pl-[40px] pr-3 py-2 bg-white border border-outline-variant rounded-lg text-sm text-on-surface placeholder-outline focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary-fixed transition-shadow"
                  id="email"
                  name="email"
                  placeholder="name@company.com"
                  required
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1" htmlFor="dob">
                Date of Birth
              </label>
              <div className="relative">
                <span className="absolute inset-y-0 left-0 flex items-center pl-3">
                  <span className="material-symbols-outlined text-outline text-[20px]">calendar_today</span>
                </span>
                <input
                  className="w-full pl-[40px] pr-3 py-2 bg-white border border-outline-variant rounded-lg text-sm text-on-surface placeholder-outline focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary-fixed transition-shadow"
                  id="dob"
                  name="dob"
                  type="date"
                  value={dob}
                  onChange={(e) => setDob(e.target.value)}
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-on-surface-variant mb-1" htmlFor="gender">
                Gender
              </label>
              <div className="relative">
                <span className="absolute inset-y-0 left-0 flex items-center pl-3 pointer-events-none">
                  <span className="material-symbols-outlined text-outline text-[20px]">group</span>
                </span>
                <select
                  className="w-full pl-[40px] pr-3 py-2 bg-white border border-outline-variant rounded-lg text-sm text-on-surface placeholder-outline focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary-fixed transition-shadow cursor-pointer"
                  id="gender"
                  name="gender"
                  value={gender}
                  onChange={(e) => setGender(e.target.value)}
                >
                  <option value="">Select gender</option>
                  <option value="male">Male</option>
                  <option value="female">Female</option>
                  <option value="other">Other</option>
                  <option value="prefer-not">Prefer not to say</option>
                </select>
              </div>
            </div>

            <div className="pt-2">
              <button
                className="w-full bg-primary hover:bg-primary-container text-on-primary text-xs font-semibold uppercase tracking-wider py-3 px-4 rounded-lg shadow-sm transition-colors active:scale-[0.98] flex items-center justify-center gap-2 cursor-pointer"
                type="submit"
              >
                <span>Continue to Set Password</span>
                <span className="material-symbols-outlined text-[18px]">arrow_forward</span>
              </button>
            </div>
          </form>

          <div className="mt-6 text-center">
            <p className="text-xs text-on-surface-variant">
              Already have an account?{' '}
              <button
                type="button"
                onClick={onGoToSignIn}
                className="font-semibold text-primary hover:text-primary-container transition-colors ml-1 cursor-pointer"
              >
                Sign In
              </button>
            </p>
          </div>
        </div>
      </main>
    </div>
  );
};
