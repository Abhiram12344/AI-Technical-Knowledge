import React, { useState, useEffect } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { extractErrorMessage } from '../utils/errorHandler';
import { evaluatePasswordStrength } from '../utils/passwordStrength';
import {
  Brain,
  User,
  Mail,
  Lock,
  Eye,
  EyeOff,
  AlertCircle,
  Loader2,
  ArrowRight,
  LogIn,
  Check,
  X,
} from 'lucide-react';

const Register = () => {
  const { register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);
  const [isExistingEmail, setIsExistingEmail] = useState(false);

  useEffect(() => {
    if (location.state?.prefillEmail) {
      setEmail(location.state.prefillEmail);
    }
  }, [location.state]);

  const strength = evaluatePasswordStrength(password);
  const passwordsMatch = confirmPassword.length > 0 && password === confirmPassword;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg(null);
    setIsExistingEmail(false);

    const trimmedName = name.trim();
    const trimmedEmail = email.trim().toLowerCase();

    if (!trimmedName || trimmedName.length < 2) {
      setErrorMsg('Please enter your full name (at least 2 characters).');
      return;
    }
    if (!trimmedEmail || !trimmedEmail.includes('@') || !trimmedEmail.includes('.')) {
      setErrorMsg('Please enter a valid email address.');
      return;
    }
    if (!strength.isStrong) {
      setErrorMsg(
        'Password must be at least 8 characters and include uppercase, lowercase, a number, and a special character.'
      );
      return;
    }
    if (password !== confirmPassword) {
      setErrorMsg('Passwords do not match. Please re-type your password confirmation.');
      return;
    }

    try {
      setLoading(true);
      await register(trimmedName, trimmedEmail, password, rememberMe);
      navigate('/dashboard', { replace: true });
    } catch (err) {
      console.error('Registration error:', err);
      const parsed = extractErrorMessage(err, 'Registration failed. Please verify your details.');
      setErrorMsg(parsed);

      if (
        (err.response && err.response.status === 400) ||
        parsed.toLowerCase().includes('already registered') ||
        parsed.toLowerCase().includes('already in use')
      ) {
        setIsExistingEmail(true);
      }
    } finally {
      setLoading(false);
    }
  };

  const requirements = [
    { key: 'length', label: '8+ chars', ok: strength.checks.length },
    { key: 'uppercase', label: 'Uppercase', ok: strength.checks.uppercase },
    { key: 'lowercase', label: 'Lowercase', ok: strength.checks.lowercase },
    { key: 'number', label: 'Number', ok: strength.checks.number },
    { key: 'special', label: 'Symbol', ok: strength.checks.special },
  ];

  return (
    <div className="w-full">
      {/* Header */}
      <div className="text-center mb-6 flex flex-col items-center">
        <div className="w-12 h-12 bg-surface-container dark:bg-surface-container-high flex items-center justify-center rounded-xl border border-outline-variant/60 shadow-xs mb-3">
          <Brain className="w-6 h-6 text-primary" />
        </div>
        <h1 className="font-headline-lg text-2xl font-bold text-on-surface">Create your account</h1>
        <p className="font-body-md text-sm text-secondary mt-1">
          Get started with AI Technical Knowledge Assistant
        </p>
      </div>

      {/* Card */}
      <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 md:p-8 shadow-sm">
        {errorMsg && (
          <div
            role="alert"
            className="mb-4 p-3 rounded-xl bg-error-container/40 border border-error/30 text-on-surface flex flex-col gap-2 text-xs"
          >
            <div className="flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 text-error shrink-0 mt-0.5" />
              <span className="flex-1 font-medium">{errorMsg}</span>
            </div>

            {isExistingEmail && (
              <div className="pt-1.5 border-t border-error/20 flex justify-end">
                <button
                  type="button"
                  onClick={() =>
                    navigate('/login', { state: { prefillEmail: email.trim().toLowerCase() } })
                  }
                  className="px-3 py-1.5 bg-primary text-on-primary rounded-lg text-xs font-semibold hover:bg-primary/90 flex items-center gap-1.5 transition-all shadow-xs"
                >
                  <LogIn className="w-3.5 h-3.5" />
                  Sign In with this Email →
                </button>
              </div>
            )}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          {/* Name */}
          <div>
            <label
              className="block font-label-caps text-xs font-semibold text-on-surface-variant uppercase tracking-wider mb-1.5"
              htmlFor="name"
            >
              Full Name
            </label>
            <div className="relative">
              <User className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="name"
                name="name"
                type="text"
                autoComplete="name"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Alex Rivera"
                className="w-full pl-10 pr-3.5 py-2.5 border border-outline-variant/60 dark:border-outline-variant/30 rounded-lg bg-surface-container-low dark:bg-surface-container-low text-on-surface font-body-sm text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all placeholder:text-outline"
              />
            </div>
          </div>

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
            <div className="flex justify-between items-center mb-1.5">
              <label
                className="block font-label-caps text-xs font-semibold text-on-surface-variant uppercase tracking-wider"
                htmlFor="password"
              >
                Password
              </label>
              {password.length > 0 && (
                <span className={`text-[11px] font-technical-sm font-semibold ${strength.textClass}`}>
                  {strength.label}
                </span>
              )}
            </div>
            <div className="relative">
              <Lock className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Create a strong password"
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

            {/* Password Strength Bar & Checklist */}
            {password.length > 0 && (
              <div className="mt-2 space-y-2">
                <div className="grid grid-cols-5 gap-1">
                  {[1, 2, 3, 4, 5].map((step) => (
                    <div
                      key={step}
                      className={`h-1 rounded-full transition-colors ${
                        strength.score >= step ? strength.colorClass : 'bg-outline-variant/40'
                      }`}
                    />
                  ))}
                </div>
                <div className="flex flex-wrap gap-x-3 gap-y-1">
                  {requirements.map((req) => (
                    <span
                      key={req.key}
                      className={`text-[10px] font-technical-sm inline-flex items-center gap-1 ${
                        req.ok ? 'text-emerald-600 dark:text-emerald-400' : 'text-secondary'
                      }`}
                    >
                      {req.ok ? <Check className="w-3 h-3" /> : <X className="w-3 h-3 opacity-60" />}
                      {req.label}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Confirm Password */}
          <div>
            <div className="flex justify-between items-center mb-1.5">
              <label
                className="block font-label-caps text-xs font-semibold text-on-surface-variant uppercase tracking-wider"
                htmlFor="confirmPassword"
              >
                Confirm Password
              </label>
              {confirmPassword.length > 0 && (
                <span
                  className={`text-[11px] font-technical-sm ${
                    passwordsMatch ? 'text-emerald-600 dark:text-emerald-400' : 'text-error'
                  }`}
                >
                  {passwordsMatch ? 'Matches' : 'Mismatch'}
                </span>
              )}
            </div>
            <div className="relative">
              <Lock className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="confirmPassword"
                name="confirmPassword"
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter your password"
                className="w-full pl-10 pr-3.5 py-2.5 border border-outline-variant/60 dark:border-outline-variant/30 rounded-lg bg-surface-container-low dark:bg-surface-container-low text-on-surface font-technical-sm text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all placeholder:text-outline"
              />
            </div>
          </div>

          {/* Remember Me */}
          <label className="flex items-center gap-2 cursor-pointer text-xs text-secondary select-none pt-0.5">
            <input
              type="checkbox"
              checked={rememberMe}
              onChange={(e) => setRememberMe(e.target.checked)}
              className="rounded border-outline-variant text-primary focus:ring-primary w-4 h-4"
            />
            <span>Keep me signed in on this device</span>
          </label>

          {/* Submit */}
          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 px-4 rounded-lg bg-primary text-on-primary font-body-md text-sm font-medium hover:bg-primary/90 focus:outline-none focus:ring-2 focus:ring-primary/30 transition-all flex items-center justify-center gap-2 shadow-sm disabled:opacity-60 mt-2"
          >
            {loading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                Creating account...
              </>
            ) : (
              <>
                Create Account
                <ArrowRight className="w-4 h-4" />
              </>
            )}
          </button>
        </form>

        <div className="mt-5 pt-4 border-t border-outline-variant/30 text-center">
          <p className="text-xs text-secondary mb-2">Already have an account?</p>
          <Link
            to="/login"
            className="font-body-sm text-xs font-semibold text-primary hover:underline inline-flex items-center gap-1"
          >
            Sign in instead →
          </Link>
        </div>
      </div>
    </div>
  );
};

export default Register;
