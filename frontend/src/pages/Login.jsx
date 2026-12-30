import React, { useState, useEffect } from 'react';
import { Link, useNavigate, useLocation, useSearchParams } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { extractErrorMessage } from '../utils/errorHandler';
import {
  Brain,
  Mail,
  Lock,
  Eye,
  EyeOff,
  AlertCircle,
  CheckCircle2,
  Loader2,
  ArrowRight,
  UserPlus,
  ShieldCheck,
} from 'lucide-react';

const Login = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [capsLockOn, setCapsLockOn] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);
  const [infoMsg, setInfoMsg] = useState(null);
  const [isAuthFailure, setIsAuthFailure] = useState(false);
  const [isLocked, setIsLocked] = useState(false);

  useEffect(() => {
    if (location.state?.prefillEmail) {
      setEmail(location.state.prefillEmail);
    }
    if (location.state?.notice) {
      setInfoMsg(location.state.notice);
    } else if (searchParams.get('reason') === 'expired') {
      setInfoMsg('Your session has expired. Please sign in again to continue.');
    } else if (searchParams.get('reason') === 'reset') {
      setInfoMsg('Password reset complete. Sign in with your new password.');
    }
  }, [location.state, searchParams]);

  const handleKeyEvent = (e) => {
    if (typeof e.getModifierState === 'function') {
      setCapsLockOn(e.getModifierState('CapsLock'));
    }
  };

  const handleSubmit = async (e) => {
    if (e) e.preventDefault();
    setErrorMsg(null);
    setInfoMsg(null);
    setIsAuthFailure(false);
    setIsLocked(false);

    const trimmedEmail = email.trim().toLowerCase();
    if (!trimmedEmail || !trimmedEmail.includes('@')) {
      setErrorMsg('Please enter a valid email address.');
      return;
    }
    if (!password) {
      setErrorMsg('Please enter your password.');
      return;
    }

    try {
      setLoading(true);
      await login(trimmedEmail, password, rememberMe);
      const from = location.state?.from?.pathname || '/dashboard';
      navigate(from, { replace: true });
    } catch (err) {
      console.error('Login error:', err);
      const parsed = extractErrorMessage(err, 'Invalid email or password. Please check your credentials.');
      setErrorMsg(parsed);

      const status = err.response?.status;
      if (status === 401 || status === 404) {
        setIsAuthFailure(true);
      } else if (status === 429) {
        setIsLocked(true);
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-full">
      {/* Header & Logo */}
      <div className="text-center mb-6 flex flex-col items-center">
        <div className="w-12 h-12 bg-surface-container dark:bg-surface-container-high flex items-center justify-center rounded-xl border border-outline-variant/60 shadow-xs mb-3">
          <Brain className="w-6 h-6 text-primary" />
        </div>
        <h1 className="font-headline-lg text-2xl font-bold text-on-surface">Technical KM</h1>
        <p className="font-body-md text-sm text-secondary mt-1">Sign in to your AI knowledge workspace</p>
      </div>

      {/* Login Card */}
      <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 md:p-8 shadow-sm">
        {infoMsg && (
          <div className="mb-4 p-3 rounded-xl bg-primary/10 border border-primary/25 text-on-surface flex items-start gap-2.5 text-xs">
            <CheckCircle2 className="w-4 h-4 text-primary shrink-0 mt-0.5" />
            <span className="flex-1 font-medium">{infoMsg}</span>
          </div>
        )}

        {errorMsg && (
          <div
            role="alert"
            className="mb-4 p-3 rounded-xl bg-error-container/40 border border-error/30 text-on-surface flex flex-col gap-2 text-xs"
          >
            <div className="flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 text-error shrink-0 mt-0.5" />
              <span className="flex-1 font-medium">{errorMsg}</span>
            </div>

            {isAuthFailure && !isLocked && (
              <div className="pt-1.5 border-t border-error/20 flex items-center justify-between gap-2">
                <Link
                  to="/forgot-password"
                  state={{ prefillEmail: email.trim().toLowerCase() }}
                  className="text-xs font-medium text-secondary hover:text-primary hover:underline"
                >
                  Forgot password?
                </Link>
                <Link
                  to="/register"
                  state={{ prefillEmail: email.trim().toLowerCase() }}
                  className="px-3 py-1.5 bg-primary text-on-primary rounded-lg text-xs font-semibold hover:bg-primary/90 flex items-center gap-1.5 transition-all shadow-xs"
                >
                  <UserPlus className="w-3.5 h-3.5" />
                  Create Account
                </Link>
              </div>
            )}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          {/* Email */}
          <div>
            <label
              className="block font-label-caps text-xs font-semibold text-on-surface-variant uppercase tracking-wider mb-1.5"
              htmlFor="email"
            >
              Email Address
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="email"
                name="email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                className="w-full pl-10 pr-3.5 py-2.5 border border-outline-variant/60 dark:border-outline-variant/30 rounded-lg bg-surface-container-low dark:bg-surface-container-low text-on-surface font-technical-sm text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all placeholder:text-outline"
              />
            </div>
          </div>

          {/* Password */}
          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label
                className="block font-label-caps text-xs font-semibold text-on-surface-variant uppercase tracking-wider"
                htmlFor="password"
              >
                Password
              </label>
              <Link
                to="/forgot-password"
                state={{ prefillEmail: email.trim().toLowerCase() }}
                className="text-xs font-medium text-primary hover:underline"
              >
                Forgot password?
              </Link>
            </div>
            <div className="relative">
              <Lock className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                onKeyUp={handleKeyEvent}
                onKeyDown={handleKeyEvent}
                placeholder="Enter your password"
                className="w-full pl-10 pr-10 py-2.5 border border-outline-variant/60 dark:border-outline-variant/30 rounded-lg bg-surface-container-low dark:bg-surface-container-low text-on-surface font-technical-sm text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all placeholder:text-outline"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-outline hover:text-on-surface p-1"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
            {capsLockOn && (
              <p className="mt-1 text-[11px] font-technical-sm text-amber-600 dark:text-amber-400">
                Caps Lock is on
              </p>
            )}
          </div>

          {/* Remember me */}
          <div className="flex items-center justify-between text-xs pt-1">
            <label className="flex items-center gap-2 cursor-pointer text-secondary select-none">
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
                className="rounded border-outline-variant text-primary focus:ring-primary w-4 h-4"
              />
              <span>Keep me signed in (30 days)</span>
            </label>
          </div>

          {/* Submit */}
          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 px-4 rounded-lg bg-primary text-on-primary font-body-md text-sm font-medium hover:bg-primary/90 focus:outline-none focus:ring-2 focus:ring-primary/30 transition-all flex items-center justify-center gap-2 shadow-sm disabled:opacity-60"
          >
            {loading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                Signing in...
              </>
            ) : (
              <>
                Sign in
                <ArrowRight className="w-4 h-4" />
              </>
            )}
          </button>
        </form>

        {/* Security Assurance Note */}
        <div className="mt-4 pt-3 border-t border-outline-variant/30 flex items-center justify-center gap-1.5 text-[11px] text-secondary font-technical-sm">
          <ShieldCheck className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
          <span>Protected by bcrypt hashing, lockout &amp; rotating JWT sessions</span>
        </div>

        {/* Link to Register */}
        <div className="mt-4 pt-3 border-t border-outline-variant/30 text-center">
          <p className="text-xs text-secondary mb-1.5">Don&apos;t have an account yet?</p>
          <Link
            to="/register"
            className="font-body-sm text-xs font-semibold text-primary hover:underline inline-flex items-center gap-1"
          >
            Create your account →
          </Link>
        </div>
      </div>
    </div>
  );
};

export default Login;
