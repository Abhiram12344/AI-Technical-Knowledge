import React, { useState, useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { extractErrorMessage } from '../utils/errorHandler';
import {
  Brain,
  Mail,
  ArrowLeft,
  ArrowRight,
  AlertCircle,
  CheckCircle2,
  Loader2,
  KeyRound,
} from 'lucide-react';

const ForgotPassword = () => {
  const { forgotPassword } = useAuth();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);
  const [result, setResult] = useState(null);

  useEffect(() => {
    if (location.state?.prefillEmail) {
      setEmail(location.state.prefillEmail);
    }
  }, [location.state]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg(null);
    setResult(null);

    const trimmedEmail = email.trim().toLowerCase();
    if (!trimmedEmail || !trimmedEmail.includes('@')) {
      setErrorMsg('Please enter a valid email address.');
      return;
    }

    try {
      setLoading(true);
      const data = await forgotPassword(trimmedEmail);
      setResult(data);
    } catch (err) {
      setErrorMsg(extractErrorMessage(err, 'Unable to process your request right now.'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-full">
      <div className="text-center mb-6 flex flex-col items-center">
        <div className="w-12 h-12 bg-surface-container dark:bg-surface-container-high flex items-center justify-center rounded-xl border border-outline-variant/60 shadow-xs mb-3">
          <Brain className="w-6 h-6 text-primary" />
        </div>
        <h1 className="font-headline-lg text-2xl font-bold text-on-surface">Reset your password</h1>
        <p className="font-body-md text-sm text-secondary mt-1">
          Enter your account email to receive a reset link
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

        {result ? (
          <div className="space-y-4">
            <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/25 text-on-surface flex items-start gap-2.5 text-xs">
              <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
              <div className="space-y-1">
                <p className="font-semibold">Check your email</p>
                <p className="text-secondary leading-relaxed">{result.message}</p>
              </div>
            </div>

            {result.dev_reset_token && (
              <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 text-xs space-y-2">
                <div className="flex items-center gap-1.5 font-semibold text-amber-700 dark:text-amber-400">
                  <KeyRound className="w-3.5 h-3.5" />
                  <span>Development Mode Preview (SMTP not configured)</span>
                </div>
                <p className="text-secondary">
                  A real expiring reset token was saved in your database. Use the link below to complete the reset flow:
                </p>
                <Link
                  to={`/reset-password?token=${encodeURIComponent(result.dev_reset_token)}`}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-primary text-on-primary font-semibold hover:bg-primary/90 transition-all"
                >
                  Continue to Reset Password
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            )}

            <Link
              to="/login"
              className="w-full py-2.5 px-4 rounded-lg border border-outline-variant/60 text-on-surface font-body-sm text-xs font-semibold hover:bg-surface-container flex items-center justify-center gap-2 transition-all"
            >
              <ArrowLeft className="w-4 h-4" />
              Back to Sign In
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            <div>
              <label
                className="block font-label-caps text-xs font-semibold text-on-surface-variant uppercase tracking-wider mb-1.5"
                htmlFor="reset-email"
              >
                Email Address
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  id="reset-email"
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

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 px-4 rounded-lg bg-primary text-on-primary font-body-md text-sm font-medium hover:bg-primary/90 transition-all flex items-center justify-center gap-2 shadow-sm disabled:opacity-60"
            >
              {loading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Sending reset link...
                </>
              ) : (
                <>
                  Send Reset Link
                  <ArrowRight className="w-4 h-4" />
                </>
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
        )}
      </div>
    </div>
  );
};

export default ForgotPassword;
