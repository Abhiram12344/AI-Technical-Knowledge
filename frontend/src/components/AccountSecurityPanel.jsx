import React, { useState, useEffect, useCallback } from 'react';
import { useAuth } from '../context/AuthContext';
import api from '../services/api';
import { extractErrorMessage } from '../utils/errorHandler';
import { evaluatePasswordStrength } from '../utils/passwordStrength';
import {
  User,
  Lock,
  Shield,
  Laptop,
  History,
  LogOut,
  CheckCircle2,
  AlertCircle,
  Loader2,
  Trash2,
  Save,
} from 'lucide-react';

const EVENT_LABELS = {
  register: 'Account created',
  login_success: 'Signed in',
  login_failed: 'Failed sign-in attempt',
  login_locked: 'Account temporarily locked',
  login_blocked: 'Blocked sign-in attempt',
  logout: 'Signed out',
  logout_all: 'Signed out of all devices',
  profile_updated: 'Profile updated',
  password_changed: 'Password changed',
  password_change_failed: 'Failed password change',
  password_reset_requested: 'Password reset requested',
  password_reset_completed: 'Password reset completed',
};

function formatDate(iso) {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

const AccountSecurityPanel = () => {
  const { user, logout, logoutAll, updateProfile, changePassword } = useAuth();

  const [displayName, setDisplayName] = useState(user?.name || '');
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileMsg, setProfileMsg] = useState(null);

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmNewPassword, setConfirmNewPassword] = useState('');
  const [pwSaving, setPwSaving] = useState(false);
  const [pwMsg, setPwMsg] = useState(null);

  const [sessions, setSessions] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [securityLoading, setSecurityLoading] = useState(true);
  const [revokingId, setRevokingId] = useState(null);

  useEffect(() => {
    if (user?.name) setDisplayName(user.name);
  }, [user?.name]);

  const loadSecurityData = useCallback(async () => {
    try {
      setSecurityLoading(true);
      const [sessResp, logResp] = await Promise.all([
        api.get('/auth/sessions'),
        api.get('/auth/audit-logs'),
      ]);
      setSessions(sessResp.data || []);
      setAuditLogs(logResp.data || []);
    } catch (err) {
      console.error('Failed to load security data:', err);
    } finally {
      setSecurityLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSecurityData();
  }, [loadSecurityData]);

  const handleSaveProfile = async () => {
    setProfileMsg(null);
    const trimmed = displayName.trim();
    if (trimmed.length < 2) {
      setProfileMsg({ type: 'error', text: 'Display name must be at least 2 characters.' });
      return;
    }
    try {
      setProfileSaving(true);
      await updateProfile(trimmed);
      setProfileMsg({ type: 'success', text: 'Profile updated.' });
      loadSecurityData();
    } catch (err) {
      setProfileMsg({ type: 'error', text: extractErrorMessage(err, 'Failed to update profile.') });
    } finally {
      setProfileSaving(false);
    }
  };

  const strength = evaluatePasswordStrength(newPassword);

  const handleChangePassword = async () => {
    setPwMsg(null);
    if (!currentPassword) {
      setPwMsg({ type: 'error', text: 'Enter your current password.' });
      return;
    }
    if (!strength.isStrong) {
      setPwMsg({
        type: 'error',
        text: 'New password must be 8+ chars with uppercase, lowercase, number, and symbol.',
      });
      return;
    }
    if (newPassword !== confirmNewPassword) {
      setPwMsg({ type: 'error', text: 'New passwords do not match.' });
      return;
    }
    try {
      setPwSaving(true);
      const resp = await changePassword(currentPassword, newPassword);
      setCurrentPassword('');
      setNewPassword('');
      setConfirmNewPassword('');
      setPwMsg({ type: 'success', text: resp.message || 'Password updated.' });
      loadSecurityData();
    } catch (err) {
      setPwMsg({ type: 'error', text: extractErrorMessage(err, 'Failed to change password.') });
    } finally {
      setPwSaving(false);
    }
  };

  const handleRevokeSession = async (sessionId) => {
    try {
      setRevokingId(sessionId);
      await api.delete(`/auth/sessions/${sessionId}`);
      await loadSecurityData();
    } catch (err) {
      console.error('Failed to revoke session:', err);
    } finally {
      setRevokingId(null);
    }
  };

  return (
    <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 shadow-2xs space-y-6">
      {/* Header */}
      <div className="border-b border-outline-variant/30 pb-3 flex flex-wrap justify-between items-center gap-2">
        <h3 className="font-headline-md text-base font-semibold text-on-surface flex items-center gap-2">
          <User className="w-5 h-5 text-primary" />
          Account &amp; Security
        </h3>
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={logoutAll}
            className="text-xs text-secondary hover:text-error hover:underline flex items-center gap-1 font-medium"
          >
            <Shield className="w-3.5 h-3.5" />
            <span>Sign out all devices</span>
          </button>
          <button
            type="button"
            onClick={logout}
            className="text-xs text-error hover:underline flex items-center gap-1 font-medium"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span>Log out</span>
          </button>
        </div>
      </div>

      {/* Profile Editor */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="block font-label-caps text-xs font-semibold text-secondary uppercase tracking-wider mb-1.5">
            Display Name
          </label>
          <div className="flex gap-2">
            <input
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              className="flex-1 px-3.5 py-2 border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl bg-surface-container-low dark:bg-surface-container font-body-sm text-xs text-on-surface focus:outline-none focus:border-primary"
            />
            <button
              type="button"
              onClick={handleSaveProfile}
              disabled={profileSaving}
              className="px-3.5 py-2 rounded-xl bg-primary text-on-primary text-xs font-semibold hover:bg-primary/90 flex items-center gap-1.5 disabled:opacity-60"
            >
              {profileSaving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
              Save
            </button>
          </div>
          {profileMsg && (
            <p
              className={`mt-1.5 text-[11px] font-technical-sm flex items-center gap-1 ${
                profileMsg.type === 'success' ? 'text-emerald-600' : 'text-error'
              }`}
            >
              {profileMsg.type === 'success' ? <CheckCircle2 className="w-3 h-3" /> : <AlertCircle className="w-3 h-3" />}
              {profileMsg.text}
            </p>
          )}
        </div>

        <div className="font-technical-sm text-xs space-y-1">
          <span className="text-secondary uppercase font-label-caps tracking-wider font-semibold block">
            Email Address
          </span>
          <div className="px-3.5 py-2 border border-outline-variant/40 rounded-xl bg-surface-container-low/60 dark:bg-surface-container/60 text-on-surface truncate">
            {user?.email || 'N/A'}
          </div>
          <p className="text-[11px] text-secondary">
            Last sign-in: {formatDate(user?.last_login_at)}
          </p>
        </div>
      </div>

      {/* Change Password */}
      <div className="border-t border-outline-variant/30 pt-5 space-y-3">
        <h4 className="font-body-sm text-sm font-semibold text-on-surface flex items-center gap-2">
          <Lock className="w-4 h-4 text-primary" />
          Change Password
        </h4>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <input
            type="password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
            placeholder="Current password"
            autoComplete="current-password"
            className="px-3.5 py-2 border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl bg-surface-container-low dark:bg-surface-container font-technical-sm text-xs text-on-surface focus:outline-none focus:border-primary"
          />
          <input
            type="password"
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            placeholder="New strong password"
            autoComplete="new-password"
            className="px-3.5 py-2 border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl bg-surface-container-low dark:bg-surface-container font-technical-sm text-xs text-on-surface focus:outline-none focus:border-primary"
          />
          <input
            type="password"
            value={confirmNewPassword}
            onChange={(e) => setConfirmNewPassword(e.target.value)}
            placeholder="Confirm new password"
            autoComplete="new-password"
            className="px-3.5 py-2 border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl bg-surface-container-low dark:bg-surface-container font-technical-sm text-xs text-on-surface focus:outline-none focus:border-primary"
          />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-[11px] font-technical-sm">
            {pwMsg ? (
              <span className={`inline-flex items-center gap-1 ${pwMsg.type === 'success' ? 'text-emerald-600' : 'text-error'}`}>
                {pwMsg.type === 'success' ? <CheckCircle2 className="w-3.5 h-3.5" /> : <AlertCircle className="w-3.5 h-3.5" />}
                {pwMsg.text}
              </span>
            ) : newPassword ? (
              <span className={strength.textClass}>Strength: {strength.label}</span>
            ) : (
              <span className="text-secondary">Changing your password signs out all other active sessions.</span>
            )}
          </div>
          <button
            type="button"
            onClick={handleChangePassword}
            disabled={pwSaving}
            className="px-4 py-1.5 border border-outline-variant/60 rounded-xl text-xs font-semibold text-on-surface hover:bg-surface-container transition-colors flex items-center gap-1.5 disabled:opacity-60"
          >
            {pwSaving && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
            Update Password
          </button>
        </div>
      </div>

      {/* Active Sessions */}
      <div className="border-t border-outline-variant/30 pt-5 space-y-3">
        <h4 className="font-body-sm text-sm font-semibold text-on-surface flex items-center gap-2">
          <Laptop className="w-4 h-4 text-primary" />
          Active Sessions ({sessions.length})
        </h4>
        {securityLoading ? (
          <p className="text-xs text-secondary font-technical-sm">Loading active sessions...</p>
        ) : sessions.length === 0 ? (
          <p className="text-xs text-secondary font-technical-sm">No active refresh sessions found.</p>
        ) : (
          <div className="space-y-2 max-h-48 overflow-y-auto custom-scrollbar pr-1">
            {sessions.map((s) => (
              <div
                key={s.id}
                className="flex items-center justify-between gap-3 p-3 rounded-xl bg-surface-container-low dark:bg-surface-container border border-outline-variant/30 text-xs font-technical-sm"
              >
                <div className="min-w-0 flex-1">
                  <p className="text-on-surface font-medium truncate">
                    {s.user_agent || 'Unknown device'}
                  </p>
                  <p className="text-[11px] text-secondary truncate">
                    IP: {s.ip_address || 'unknown'} • Created {formatDate(s.created_at)} • Expires {formatDate(s.expires_at)}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => handleRevokeSession(s.id)}
                  disabled={revokingId === s.id}
                  title="Revoke session"
                  className="p-1.5 rounded-lg text-secondary hover:text-error hover:bg-error/10 transition-colors shrink-0"
                >
                  {revokingId === s.id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Trash2 className="w-3.5 h-3.5" />}
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Recent Security Events */}
      <div className="border-t border-outline-variant/30 pt-5 space-y-3">
        <h4 className="font-body-sm text-sm font-semibold text-on-surface flex items-center gap-2">
          <History className="w-4 h-4 text-primary" />
          Recent Security Activity
        </h4>
        {securityLoading ? (
          <p className="text-xs text-secondary font-technical-sm">Loading activity...</p>
        ) : auditLogs.length === 0 ? (
          <p className="text-xs text-secondary font-technical-sm">No security events recorded yet.</p>
        ) : (
          <div className="space-y-1.5 max-h-48 overflow-y-auto custom-scrollbar pr-1">
            {auditLogs.map((log) => (
              <div
                key={log.id}
                className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-lg bg-surface-container-low/60 dark:bg-surface-container/60 text-[11px] font-technical-sm"
              >
                <div className="flex items-center gap-2 min-w-0">
                  <span className="font-semibold text-on-surface">
                    {EVENT_LABELS[log.event_type] || log.event_type}
                  </span>
                  {log.details && <span className="text-secondary truncate">• {log.details}</span>}
                </div>
                <span className="text-secondary shrink-0">
                  {log.ip_address || 'unknown'} • {formatDate(log.created_at)}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default AccountSecurityPanel;
