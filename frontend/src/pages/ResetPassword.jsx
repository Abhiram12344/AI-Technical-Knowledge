import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { extractErrorMessage } from '../utils/errorHandler';
import { evaluatePasswordStrength } from '../utils/passwordStrength';
import {
  Brain,
  Lock,
  Eye,
  EyeOff,
  AlertCircle,
  Loader2,
  ArrowLeft,
  Check,
  X,
  KeyRound,
} from 'lucide-react';

const ResetPassword = () => {
  const { resetPassword } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [token, setToken] = useState(searchParams.get('token') || '');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);

  const strength = evaluatePasswordStrength(newPassword);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg(null);

    if (!token.trim()) {
      setErrorMsg('Missing password reset token. Please request a new reset link.');
      return;
    }
    if (!strength.isStrong) {
      setErrorMsg(
        'Password must be at least 8 characters and include uppercase, lowercase, a number, and a special character.'
      );
      return;
    }
    if (newPassword !== confirmPassword) {
      setErrorMsg('Passwords do not match.');
      return;
    }

    try {
      setLoading(true);
      await resetPassword(token.trim(), newPassword);
      navigate('/login?reason=reset', { replace: true });
    } catch (err) {
      setErrorMsg(extractErrorMessage(err, 'Could not reset password. The link may be invalid or expired.'));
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
      <div className="text-center mb-6 flex flex-col items-center">
        <div className="w-12 h-12 bg-surface-container dark:bg-surface-container-high flex items-center justify-center rounded-xl border border-outline-variant/60 shadow-xs mb-3">
          <Brain className="w-6 h-6 text-primary" />
        </div>
        <h1 className="font-headline-lg text-2xl font-bold text-on-surface">Set a new password</h1>
        <p className="font-body-md text-sm text-secondary mt-1">
          Choose a strong password for your account
        </p>
      </div>

      <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 md:p-8 shadow-sm">
        {errorMsg && (
          <div
            role="alert"
            className="mb-4 p-3 rounded-xl bg-error-container/40 border border-error/30 text-on-surface flex items-start gap-2.5 text-xs"
          >
            <AlertCircle className="w-4 h-4 text-error shrink-0 mt-0.5" />
            <span className="flex-1 font-medium">{errorMsg}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          {!searchParams.get('token') && (
            <div>
              <label
                className="block font-label-caps text-xs font-semibold text-on-surface-variant uppercase tracking-wider mb-1.5"
                htmlFor="reset-token"
              >
                Reset Token
              </label>
              <div className="relative">
                <KeyRound className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  id="reset-token"
                  type="text"
                  required
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  placeholder="Paste your reset token"
                  className="w-full pl-10 pr-3.5 py-2.5 border border-outline-variant/60 dark:border-outline-variant/30 rounded-lg bg-surface-container-low text-on-surface font-technical-sm text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
                />
              </div>
            </div>
          )}

          <div>
            <div className="flex justify-between items-center mb-1.5">
              <label
                className="block font-label-caps text-xs font-semibold text-on-surface-variant uppercase tracking-wider"
                htmlFor="new-password"
              >
                New Password
              </label>
              {newPassword.length > 0 && (
                <span className={`text-[11px] font-technical-sm font-semibold ${strength.textClass}`}>
                  {strength.label}
                </span>
              )}
            </div>
            <div className="relative">
              <Lock className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="new-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                required
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Enter new strong password"
                className="w-full pl-10 pr-10 py-2.5 border border-outline-variant/60 dark:border-outline-variant/30 rounded-lg bg-surface-container-low text-on-surface font-technical-sm text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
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

            {newPassword.length > 0 && (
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

          <div>
            <label
              className="block font-label-caps text-xs font-semibold text-on-surface-variant uppercase tracking-wider mb-1.5"
              htmlFor="confirm-new-password"
            >
              Confirm New Password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="confirm-new-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter new password"
                className="w-full pl-10 pr-3.5 py-2.5 border border-outline-variant/60 dark:border-outline-variant/30 rounded-lg bg-surface-container-low text-on-surface font-technical-sm text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 px-4 rounded-lg bg-primary text-on-primary font-body-md text-sm font-medium hover:bg-primary/90 transition-all flex items-center justify-center gap-2 shadow-sm disabled:opacity-60"
          >
            {loading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                Updating password...
              </>
            ) : (
              'Update Password'
            )}
          </button>

          <div className="pt-2 text-center">
            <Link
              to="/login"
              className="text-xs font-medium text-secondary hover:text-primary inline-flex items-center gap-1"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Back to Sign In
            </Link>
          </div>
        </form>
      </div>
    </div>
  );
};

export default ResetPassword;
