import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { useAIStatus } from '../context/AIStatusContext';
import api from '../services/api';
import {
  Settings as SettingsIcon,
  Cpu,
  Sliders,
  Sun,
  Moon,
  User,
  CheckCircle2,
  AlertCircle,
  Loader2,
  RefreshCw,
  LogOut,
  Save
} from 'lucide-react';

const Settings = () => {
  const { user, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const { connected, available_models, refreshStatus } = useAIStatus();

  const [settingsData, setSettingsData] = useState({
    ollama_url: 'http://localhost:11434',
    ollama_model: 'llama3',
    top_k: 5,
    similarity_threshold: 0.55,
    chunk_size: 800,
    chunk_overlap: 100,
    theme: 'light'
  });

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const [testingOllama, setTestingOllama] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);

  useEffect(() => {
    const fetchSettings = async () => {
      try {
        setLoading(true);
        const resp = await api.get('/ai/settings');
        setSettingsData(resp.data);
      } catch (err) {
        console.error('Failed to load settings:', err);
      } finally {
        setLoading(false);
      }
    };
    fetchSettings();
  }, []);

  const handleSaveSettings = async (e) => {
    e.preventDefault();
    try {
      setSaving(true);
      const resp = await api.put('/ai/settings', settingsData);
      setSettingsData(resp.data);
      setTheme(settingsData.theme);
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 3000);
      refreshStatus();
    } catch (err) {
      console.error('Failed to save settings:', err);
      alert('Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const handleTestConnection = async () => {
    try {
      setTestingOllama(true);
      setTestResult(null);
      const resp = await api.get('/ai/status');
      setTestResult(resp.data);
      refreshStatus();
    } catch (err) {
      setTestResult({
        connected: false,
        error: 'Could not connect to Ollama.'
      });
    } finally {
      setTestingOllama(false);
    }
  };

  if (loading) {
    return (
      <div className="p-12 text-center space-y-3">
        <Loader2 className="w-8 h-8 text-primary animate-spin mx-auto" />
        <p className="font-technical-sm text-xs text-secondary">Loading settings...</p>
      </div>
    );
  }

  return (
    <div className="max-w-4xl space-y-6 pb-20 animate-in fade-in duration-200">
      {/* Header */}
      <div>
        <h2 className="font-headline-lg text-2xl font-bold text-on-surface flex items-center gap-2">
          <SettingsIcon className="w-6 h-6 text-primary" />
          Settings & AI Configuration
        </h2>
        <p className="font-body-md text-sm text-secondary mt-0.5">
          Configure local Ollama LLM runtime, FAISS retrieval thresholds, and workspace appearance.
        </p>
      </div>

      <form onSubmit={handleSaveSettings} className="space-y-6">
        {/* Section 1: AI Model & Ollama Runtime */}
        <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 shadow-2xs space-y-4">
          <div className="flex items-center justify-between border-b border-outline-variant/30 pb-3">
            <h3 className="font-headline-md text-base font-semibold text-on-surface flex items-center gap-2">
              <Cpu className="w-5 h-5 text-primary" />
              Local AI Model (Ollama)
            </h3>
            <div className="flex items-center gap-2">
              <span
                className={`w-2.5 h-2.5 rounded-full ${
                  connected ? 'bg-emerald-500 animate-pulse' : 'bg-amber-500'
                }`}
              />
              <span className="font-technical-sm text-xs font-semibold text-on-surface">
                {connected ? 'Connected' : 'Offline'}
              </span>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {/* Ollama URL */}
            <div>
              <label className="block font-label-caps text-xs font-semibold text-secondary uppercase tracking-wider mb-1.5">
                Ollama Endpoint URL
              </label>
              <input
                type="text"
                value={settingsData.ollama_url}
                onChange={(e) =>
                  setSettingsData({ ...settingsData, ollama_url: e.target.value })
                }
                placeholder="http://localhost:11434"
                className="w-full px-3.5 py-2 border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl bg-surface-container-low dark:bg-surface-container font-technical-sm text-xs text-on-surface focus:outline-none focus:border-primary"
              />
            </div>

            {/* Model Name */}
            <div>
              <label className="block font-label-caps text-xs font-semibold text-secondary uppercase tracking-wider mb-1.5">
                Model Name
              </label>
              <select
                value={settingsData.ollama_model}
                onChange={(e) =>
                  setSettingsData({ ...settingsData, ollama_model: e.target.value })
                }
                className="w-full px-3.5 py-2 border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl bg-surface-container-low dark:bg-surface-container font-technical-sm text-xs text-on-surface focus:outline-none focus:border-primary"
              >
                <option value="llama3.2">Llama 3.2 3B (Meta) - Installed & Recommended</option>
                <option value="llama3">Llama 3 8B (Meta)</option>
                <option value="mistral">Mistral 7B (Mistral AI)</option>
                <option value="qwen2">Qwen 2.5 (Alibaba)</option>
                <option value="gemma2">Gemma 2 (Google)</option>
                <option value="phi3">Phi-3 Mini (Microsoft)</option>
                {available_models &&
                  available_models
                    .filter((m) => !['llama3.2', 'llama3', 'mistral', 'qwen2', 'gemma2', 'phi3'].includes(m))
                    .map((m) => (
                      <option key={m} value={m}>
                        {m} (Installed in Ollama)
                      </option>
                    ))}
              </select>
            </div>
          </div>

          {/* Test Connection Button */}
          <div className="flex items-center gap-3 pt-2">
            <button
              type="button"
              onClick={handleTestConnection}
              disabled={testingOllama}
              className="px-4 py-2 border border-outline-variant/60 rounded-xl text-xs font-technical-sm font-medium text-secondary hover:text-on-surface hover:bg-surface-container transition-colors flex items-center gap-1.5"
            >
              {testingOllama ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <RefreshCw className="w-3.5 h-3.5" />
              )}
              <span>Test Ollama Connection</span>
            </button>

            {testResult && (
              <span
                className={`font-technical-sm text-xs flex items-center gap-1 ${
                  testResult.connected ? 'text-emerald-600' : 'text-amber-600'
                }`}
              >
                {testResult.connected ? (
                  <>
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Ollama reachable! Ready for local LLM inference.
                  </>
                ) : (
                  <>
                    <AlertCircle className="w-3.5 h-3.5" />
                    Ollama offline. Run `ollama serve` in terminal.
                  </>
                )}
              </span>
            )}
          </div>
        </div>

        {/* Section 2: Retrieval Parameters */}
        <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 shadow-2xs space-y-5">
          <div className="border-b border-outline-variant/30 pb-3">
            <h3 className="font-headline-md text-base font-semibold text-on-surface flex items-center gap-2">
              <Sliders className="w-5 h-5 text-primary" />
              RAG Retrieval Parameters
            </h3>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
            {/* Top K */}
            <div className="space-y-2">
              <div className="flex justify-between text-xs font-technical-sm">
                <span className="font-semibold text-on-surface">Top K Chunks:</span>
                <span className="text-primary font-bold">{settingsData.top_k} chunks</span>
              </div>
              <input
                type="range"
                min="1"
                max="10"
                value={settingsData.top_k}
                onChange={(e) =>
                  setSettingsData({ ...settingsData, top_k: parseInt(e.target.value) })
                }
                className="w-full accent-primary"
              />
              <p className="font-technical-sm text-[11px] text-secondary">
                Number of most similar technical passages retrieved for context.
              </p>
            </div>

            {/* Similarity Threshold */}
            <div className="space-y-2">
              <div className="flex justify-between text-xs font-technical-sm">
                <span className="font-semibold text-on-surface">Similarity Threshold:</span>
                <span className="text-primary font-bold">{settingsData.similarity_threshold}</span>
              </div>
              <input
                type="range"
                min="0.30"
                max="0.90"
                step="0.05"
                value={settingsData.similarity_threshold}
                onChange={(e) =>
                  setSettingsData({
                    ...settingsData,
                    similarity_threshold: parseFloat(e.target.value)
                  })
                }
                className="w-full accent-primary"
              />
              <p className="font-technical-sm text-[11px] text-secondary">
                Cosine similarity cutoff to reject irrelevant queries and avoid hallucinations.
              </p>
            </div>

            {/* Chunk Size */}
            <div>
              <label className="block font-label-caps text-xs font-semibold text-secondary uppercase tracking-wider mb-1.5">
                Chunk Size (characters)
              </label>
              <input
                type="number"
                min="300"
                max="2000"
                step="50"
                value={settingsData.chunk_size}
                onChange={(e) =>
                  setSettingsData({
                    ...settingsData,
                    chunk_size: parseInt(e.target.value)
                  })
                }
                className="w-full px-3.5 py-2 border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl bg-surface-container-low dark:bg-surface-container font-technical-sm text-xs text-on-surface"
              />
            </div>

            {/* Chunk Overlap */}
            <div>
              <label className="block font-label-caps text-xs font-semibold text-secondary uppercase tracking-wider mb-1.5">
                Chunk Overlap (characters)
              </label>
              <input
                type="number"
                min="0"
                max="300"
                step="25"
                value={settingsData.chunk_overlap}
                onChange={(e) =>
                  setSettingsData({
                    ...settingsData,
                    chunk_overlap: parseInt(e.target.value)
                  })
                }
                className="w-full px-3.5 py-2 border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl bg-surface-container-low dark:bg-surface-container font-technical-sm text-xs text-on-surface"
              />
            </div>
          </div>
        </div>

        {/* Section 3: Appearance */}
        <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 shadow-2xs space-y-4">
          <div className="border-b border-outline-variant/30 pb-3">
            <h3 className="font-headline-md text-base font-semibold text-on-surface flex items-center gap-2">
              <Sun className="w-5 h-5 text-primary" />
              Appearance & Theme
            </h3>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            {[
              { key: 'light', label: 'Light Mode', icon: Sun },
              { key: 'dark', label: 'Dark Mode', icon: Moon },
            ].map((th) => {
              const Icon = th.icon;
              const isSelected = settingsData.theme === th.key;
              return (
                <button
                  key={th.key}
                  type="button"
                  onClick={() => {
                    setSettingsData({ ...settingsData, theme: th.key });
                    setTheme(th.key);
                  }}
                  className={`p-3.5 rounded-xl border flex items-center gap-2.5 text-xs font-body-sm font-medium transition-all ${
                    isSelected
                      ? 'bg-primary/10 border-primary text-primary shadow-xs'
                      : 'bg-surface-container-low dark:bg-surface-container border-outline-variant/40 text-on-surface hover:bg-surface-container-high'
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  <span>{th.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Section 4: Account & Profile */}
        <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 shadow-2xs space-y-4">
          <div className="border-b border-outline-variant/30 pb-3 flex justify-between items-center">
            <h3 className="font-headline-md text-base font-semibold text-on-surface flex items-center gap-2">
              <User className="w-5 h-5 text-primary" />
              Account Profile
            </h3>
            <button
              type="button"
              onClick={logout}
              className="text-xs text-error hover:underline flex items-center gap-1 font-medium"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>Log out</span>
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 font-technical-sm text-xs">
            <div>
              <span className="text-secondary block mb-1">User Name</span>
              <span className="font-medium text-on-surface">{user?.name || 'Engineer'}</span>
            </div>
            <div>
              <span className="text-secondary block mb-1">Email Address</span>
              <span className="font-medium text-on-surface">{user?.email || 'N/A'}</span>
            </div>
          </div>
        </div>

        {/* Save Bar */}
        <div className="flex items-center justify-end gap-3 pt-2">
          {saveSuccess && (
            <span className="text-xs text-emerald-600 font-technical-sm flex items-center gap-1">
              <CheckCircle2 className="w-3.5 h-3.5" />
              Settings saved successfully!
            </span>
          )}
          <button
            type="submit"
            disabled={saving}
            className="bg-primary text-on-primary px-6 py-2.5 rounded-xl font-body-sm text-xs font-semibold hover:bg-primary/90 transition-all flex items-center gap-2 shadow-sm disabled:opacity-60"
          >
            {saving ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Save className="w-4 h-4" />
            )}
            <span>Save Settings</span>
          </button>
        </div>
      </form>
    </div>
  );
};

export default Settings;
