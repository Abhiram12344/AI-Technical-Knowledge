import React, { useState, useEffect } from 'react';
import { useTheme } from '../context/ThemeContext';
import { useAIStatus } from '../context/AIStatusContext';
import AccountSecurityPanel from '../components/AccountSecurityPanel';
import api from '../services/api';
import {
  Settings as SettingsIcon,
  Cpu,
  Sparkles,
  Sliders,
  Sun,
  Moon,
  CheckCircle2,
  AlertCircle,
  Loader2,
  RefreshCw,
  Save,
  ShieldCheck,
} from 'lucide-react';

const Settings = () => {
  const { setTheme } = useTheme();
  const { available_models, providers, setSelectedProvider, refreshStatus } = useAIStatus();

  const [settingsData, setSettingsData] = useState({
    llm_provider: 'ollama',
    ollama_url: 'http://localhost:11434',
    ollama_model: 'llama3.2',
    gemini_model: 'gemini-1.5-flash',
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
  const [testingGemini, setTestingGemini] = useState(false);
  const [geminiTestResult, setGeminiTestResult] = useState(null);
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
      if (resp.data.llm_provider) {
        setSelectedProvider(resp.data.llm_provider);
      }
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

  const handleTestOllamaConnection = async () => {
    try {
      setTestingOllama(true);
      setTestResult(null);
      const resp = await api.get('/ai/status');
      const ollamaData = resp.data.providers?.ollama || {
        connected: resp.data.connected,
        error: resp.data.error
      };
      setTestResult(ollamaData);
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

  const handleTestGeminiConnection = async () => {
    try {
      setTestingGemini(true);
      setGeminiTestResult(null);
      const resp = await api.get('/ai/status');
      const geminiData = resp.data.providers?.gemini || {
        connected: false,
        error: 'Gemini status unavailable'
      };
      setGeminiTestResult(geminiData);
      refreshStatus();
    } catch (err) {
      setGeminiTestResult({
        connected: false,
        error: 'Could not reach backend AI status endpoint.'
      });
    } finally {
      setTestingGemini(false);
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
          Configure local Ollama, Google Gemini cloud LLM, FAISS retrieval thresholds, and workspace appearance.
        </p>
      </div>

      <form onSubmit={handleSaveSettings} className="space-y-6">
        {/* Section 1: Active LLM Provider Selection */}
        <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 shadow-2xs space-y-4">
          <div className="border-b border-outline-variant/30 pb-3">
            <h3 className="font-headline-md text-base font-semibold text-on-surface flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-primary" />
              Default LLM Provider
            </h3>
            <p className="font-body-sm text-xs text-secondary mt-0.5">
              Select which AI engine executes RAG synthesis by default.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {/* Ollama Card Option */}
            <button
              type="button"
              onClick={() => setSettingsData({ ...settingsData, llm_provider: 'ollama' })}
              className={`p-4 rounded-xl border text-left transition-all ${
                settingsData.llm_provider === 'ollama'
                  ? 'bg-primary/10 border-primary shadow-xs'
                  : 'bg-surface-container-low dark:bg-surface-container border-outline-variant/40 hover:bg-surface-container-high'
              }`}
            >
              <div className="flex items-center justify-between mb-1.5">
                <span className="font-headline-md text-sm font-bold text-on-surface flex items-center gap-2">
                  <Cpu className="w-4 h-4 text-primary" />
                  Local Ollama (Offline)
                </span>
                <span
                  className={`w-2 h-2 rounded-full ${
                    providers?.ollama?.connected ? 'bg-emerald-500' : 'bg-amber-500'
                  }`}
                />
              </div>
              <p className="font-body-sm text-xs text-secondary">
                100% private, zero API cost local inference. Recommended for local development.
              </p>
            </button>

            {/* Google Gemini Card Option */}
            <button
              type="button"
              onClick={() => setSettingsData({ ...settingsData, llm_provider: 'gemini' })}
              className={`p-4 rounded-xl border text-left transition-all ${
                settingsData.llm_provider === 'gemini'
                  ? 'bg-primary/10 border-primary shadow-xs'
                  : 'bg-surface-container-low dark:bg-surface-container border-outline-variant/40 hover:bg-surface-container-high'
              }`}
            >
              <div className="flex items-center justify-between mb-1.5">
                <span className="font-headline-md text-sm font-bold text-on-surface flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-amber-500" />
                  Google Gemini (Cloud)
                </span>
                <span
                  className={`w-2 h-2 rounded-full ${
                    providers?.gemini?.connected ? 'bg-emerald-500' : 'bg-secondary'
                  }`}
                />
              </div>
              <p className="font-body-sm text-xs text-secondary">
                Fast, highly accurate cloud LLM via Google AI. Used for production deployment on Render & Vercel.
              </p>
            </button>
          </div>
        </div>

        {/* Section 2: Google Gemini Cloud Configuration */}
        <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 shadow-2xs space-y-4">
          <div className="flex items-center justify-between border-b border-outline-variant/30 pb-3">
            <h3 className="font-headline-md text-base font-semibold text-on-surface flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-amber-500" />
              Google Gemini Cloud LLM
            </h3>
            <div className="flex items-center gap-2">
              <span
                className={`w-2.5 h-2.5 rounded-full ${
                  providers?.gemini?.connected ? 'bg-emerald-500 animate-pulse' : 'bg-secondary'
                }`}
              />
              <span className="font-technical-sm text-xs font-semibold text-on-surface">
                {providers?.gemini?.connected ? 'Ready' : (providers?.gemini?.status_text || 'Configured via Env')}
              </span>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {/* Gemini Model */}
            <div>
              <label className="block font-label-caps text-xs font-semibold text-secondary uppercase tracking-wider mb-1.5">
                Gemini Model
              </label>
              <select
                value={settingsData.gemini_model || 'gemini-1.5-flash'}
                onChange={(e) =>
                  setSettingsData({ ...settingsData, gemini_model: e.target.value })
                }
                className="w-full px-3.5 py-2 border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl bg-surface-container-low dark:bg-surface-container font-technical-sm text-xs text-on-surface focus:outline-none focus:border-primary"
              >
                <option value="gemini-3.6-flash">gemini-3.6-flash (Fast & Recommended)</option>
                <option value="gemini-3.7-flash">gemini-3.7-flash (Latest Flash)</option>
                <option value="gemini-flash-latest">gemini-flash-latest</option>
                <option value="gemini-2.5-pro">gemini-2.5-pro (High Reasoning)</option>
                <option value="gemini-1.5-flash">gemini-1.5-flash</option>
                <option value="gemini-2.0-flash">gemini-2.0-flash</option>
                <option value="gemini-1.5-pro">gemini-1.5-pro</option>
              </select>
            </div>

            {/* API Key Security Notice */}
            <div className="p-3 bg-surface-container-low dark:bg-surface-container border border-outline-variant/40 rounded-xl flex items-start gap-2.5 text-xs text-secondary font-technical-sm">
              <ShieldCheck className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
              <div>
                <span className="font-semibold text-on-surface block">Server-Side Key Protection</span>
                <span>`GEMINI_API_KEY` is loaded securely on the backend server and never exposed to the browser.</span>
              </div>
            </div>
          </div>

          {/* Test Gemini Connection Button */}
          <div className="flex items-center gap-3 pt-2">
            <button
              type="button"
              onClick={handleTestGeminiConnection}
              disabled={testingGemini}
              className="px-4 py-2 border border-outline-variant/60 rounded-xl text-xs font-technical-sm font-medium text-secondary hover:text-on-surface hover:bg-surface-container transition-colors flex items-center gap-1.5"
            >
              {testingGemini ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <RefreshCw className="w-3.5 h-3.5" />
              )}
              <span>Verify Gemini API Status</span>
            </button>

            {geminiTestResult && (
              <span
                className={`font-technical-sm text-xs flex items-center gap-1 ${
                  geminiTestResult.connected ? 'text-emerald-600' : 'text-amber-600'
                }`}
              >
                {geminiTestResult.connected ? (
                  <>
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Gemini API verified and ready for cloud generation!
                  </>
                ) : (
                  <>
                    <AlertCircle className="w-3.5 h-3.5" />
                    {geminiTestResult.error || 'Gemini unconfigured.'}
                  </>
                )}
              </span>
            )}
          </div>
        </div>

        {/* Section 3: AI Model & Ollama Runtime */}
        <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 shadow-2xs space-y-4">
          <div className="flex items-center justify-between border-b border-outline-variant/30 pb-3">
            <h3 className="font-headline-md text-base font-semibold text-on-surface flex items-center gap-2">
              <Cpu className="w-5 h-5 text-primary" />
              Local AI Model (Ollama)
            </h3>
            <div className="flex items-center gap-2">
              <span
                className={`w-2.5 h-2.5 rounded-full ${
                  providers?.ollama?.connected ? 'bg-emerald-500 animate-pulse' : 'bg-amber-500'
                }`}
              />
              <span className="font-technical-sm text-xs font-semibold text-on-surface">
                {providers?.ollama?.connected ? 'Connected' : 'Offline'}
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
              onClick={handleTestOllamaConnection}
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

        {/* Section 4: Retrieval Parameters */}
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

        {/* Section 5: Appearance */}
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

      {/* Section 6: Account Profile, Password, Active Sessions & Audit Log */}
      <AccountSecurityPanel />
    </div>
  );
};

export default Settings;
