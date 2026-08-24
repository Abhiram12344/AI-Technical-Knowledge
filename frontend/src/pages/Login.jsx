import React, { useState, useEffect } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { extractErrorMessage } from '../utils/errorHandler';
import {
  Brain,
  Mail,
  Lock,
  Eye,
  EyeOff,
  AlertCircle,
  Loader2,
  Cpu,
  ArrowRight,
  Sparkles,
  UserPlus
} from 'lucide-react';

const Login = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);
  const [isAuthFailure, setIsAuthFailure] = useState(false);

  // Prefill email if passed from Register or navigation state
  useEffect(() => {
    if (location.state?.prefillEmail) {
      setEmail(location.state.prefillEmail);
    }
  }, [location.state]);

  const handleSubmit = async (e) => {
    if (e) e.preventDefault();
    setErrorMsg(null);
    setIsAuthFailure(false);

    const trimmedEmail = email.trim().toLowerCase();
    if (!trimmedEmail || !password) {
      setErrorMsg('Please enter your email and password.');
      return;
    }

    try {
      setLoading(true);
      await login(trimmedEmail, password);
      navigate('/dashboard');
    } catch (err) {
      console.error('Login error:', err);
      const parsed = extractErrorMessage(err, 'Invalid email or password. Please check your credentials.');
      setErrorMsg(parsed);

      if (err.response && (err.response.status === 401 || err.response.status === 404)) {
        setIsAuthFailure(true);
      }
    } finally {
      setLoading(false);
    }
  };

  const handleQuickDemoLogin = async () => {
    setErrorMsg(null);
    setIsAuthFailure(false);
    const demoEmail = 'demo@knowledge.ai';
    const demoPassword = 'Demo1234!';
    setEmail(demoEmail);
    setPassword(demoPassword);

    try {
      setLoading(true);
      await login(demoEmail, demoPassword);
      navigate('/dashboard');
    } catch (err) {
      console.error('Demo login error:', err);
      const parsed = extractErrorMessage(err, 'Could not log in with demo account. Try registering a new account.');
      setErrorMsg(parsed);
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
        <p className="font-body-md text-sm text-secondary mt-1">Sign in to access AI Operations</p>
      </div>

      {/* Login Card */}
      <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 md:p-8 shadow-sm">
        {errorMsg && (
          <div className="mb-4 p-3 rounded-xl bg-error-container/40 border border-error/30 text-on-surface flex flex-col gap-2 text-xs">
            <div className="flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 text-error shrink-0 mt-0.5" />
              <span className="flex-1 font-medium">{errorMsg}</span>
            </div>

            {isAuthFailure && (
              <div className="pt-1.5 border-t border-error/20 flex justify-end">
                <Link
                  to="/register"
                  className="px-3 py-1.5 bg-primary text-on-primary rounded-lg text-xs font-semibold hover:bg-primary/90 flex items-center gap-1.5 transition-all shadow-xs"
                >
                  <UserPlus className="w-3.5 h-3.5" />
                  Create New Account →
                </Link>
              </div>
            )}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {/* Email */}
          <div>
            <label className="block font-label-caps text-xs font-semibold text-on-surface-variant uppercase tracking-wider mb-1.5" htmlFor="email">
              Email Address
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="developer@company.com"
                className="w-full pl-10 pr-3.5 py-2.5 border border-outline-variant/60 dark:border-outline-variant/30 rounded-lg bg-surface-container-low dark:bg-surface-container-low text-on-surface font-technical-sm text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all placeholder:text-outline"
              />
            </div>
          </div>

          {/* Password */}
          <div>
            <label className="block font-label-caps text-xs font-semibold text-on-surface-variant uppercase tracking-wider mb-1.5" htmlFor="password">
              Password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="password"
                type={showPassword ? 'text' : 'password'}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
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
          </div>

          {/* Remember me */}
          <div className="flex items-center justify-between text-xs pt-1">
            <label className="flex items-center gap-2 cursor-pointer text-secondary">
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
                className="rounded border-outline-variant text-primary focus:ring-primary w-4 h-4"
              />
              <span>Remember me</span>
            </label>
            <span className="text-secondary text-xs">Local zero-cost auth</span>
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

        {/* Quick Demo One-Click Login */}
        <div className="mt-4 pt-3 border-t border-outline-variant/30">
          <button
            type="button"
            onClick={handleQuickDemoLogin}
            disabled={loading}
            className="w-full py-2 px-3.5 rounded-lg bg-primary/10 hover:bg-primary/15 text-primary border border-primary/25 font-technical-sm text-xs font-semibold flex items-center justify-center gap-2 transition-all"
          >
            <Sparkles className="w-3.5 h-3.5 text-primary" />
            Quick 1-Click Demo Login (`demo@knowledge.ai`)
          </button>
        </div>

        {/* Link to Register */}
        <div className="mt-4 pt-3 border-t border-outline-variant/30 text-center">
          <p className="text-xs text-secondary mb-1.5">New to the assistant?</p>
          <Link
            to="/register"
            className="font-body-sm text-xs font-semibold text-primary hover:underline inline-flex items-center gap-1"
          >
            Create an account →
          </Link>
        </div>
      </div>
    </div>
  );
};

export default Login;
