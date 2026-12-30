import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import api, { getAccessToken } from '../services/api';

const AIStatusContext = createContext(null);

export const AIStatusProvider = ({ children }) => {
  const [statusInfo, setStatusInfo] = useState({
    active_provider: 'ollama',
    connected: false,
    status_text: 'Checking...',
    ollama_url: 'http://localhost:11434',
    current_model: 'llama3.2',
    available_models: [],
    gemini_available: false,
    gemini_model: 'gemini-1.5-flash',
    providers: {
      ollama: { connected: false, status_text: 'Checking...', model: 'llama3.2', available_models: [] },
      gemini: { connected: false, status_text: 'Checking...', model: 'gemini-1.5-flash', available_models: [] },
    },
    error: null,
  });

  const [selectedProvider, setSelectedProviderState] = useState(() => {
    return localStorage.getItem('tech_km_llm_provider') || 'ollama';
  });

  const [loading, setLoading] = useState(false);

  const setSelectedProvider = useCallback((provider) => {
    const cleaned = (provider || 'ollama').toLowerCase();
    setSelectedProviderState(cleaned);
    localStorage.setItem('tech_km_llm_provider', cleaned);
  }, []);

  const fetchStatus = useCallback(async () => {
    if (!getAccessToken()) return;
    try {
      setLoading(true);
      const resp = await api.get('/ai/status');
      const data = resp.data;
      setStatusInfo(data);

      // If user has not explicitly set a provider in localStorage, align with backend active_provider
      const stored = localStorage.getItem('tech_km_llm_provider');
      if (!stored && data.active_provider) {
        setSelectedProviderState(data.active_provider);
      }
    } catch {
      setStatusInfo((prev) => ({
        ...prev,
        connected: false,
        status_text: 'Offline',
        error: 'Unable to reach AI status service.',
      }));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let interval = null;
    const startPolling = () => {
      if (getAccessToken()) {
        fetchStatus();
        if (!interval) {
          interval = setInterval(fetchStatus, 30000);
        }
      }
    };

    const stopPolling = () => {
      if (interval) {
        clearInterval(interval);
        interval = null;
      }
    };

    startPolling();
    window.addEventListener('auth:authenticated', startPolling);
    window.addEventListener('auth:sessionExpired', stopPolling);

    return () => {
      stopPolling();
      window.removeEventListener('auth:authenticated', startPolling);
      window.removeEventListener('auth:sessionExpired', stopPolling);
    };
  }, [fetchStatus]);

  // Derive active provider info based on user's current selection
  const currentProviderStatus = statusInfo.providers?.[selectedProvider] || {
    connected: statusInfo.connected,
    status_text: statusInfo.status_text,
    model: statusInfo.current_model,
    available_models: statusInfo.available_models,
  };

  return (
    <AIStatusContext.Provider
      value={{
        ...statusInfo,
        selectedProvider,
        setSelectedProvider,
        currentProviderStatus,
        refreshStatus: fetchStatus,
        loading,
      }}
    >
      {children}
    </AIStatusContext.Provider>
  );
};

export const useAIStatus = () => useContext(AIStatusContext);
