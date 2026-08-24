import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import api from '../services/api';

const AIStatusContext = createContext(null);

export const AIStatusProvider = ({ children }) => {
  const [statusInfo, setStatusInfo] = useState({
    connected: false,
    status_text: 'Checking...',
    ollama_url: 'http://localhost:11434',
    current_model: 'llama3',
    available_models: [],
    error: null,
  });
  const [loading, setLoading] = useState(false);

  const fetchStatus = useCallback(async () => {
    try {
      setLoading(true);
      const resp = await api.get('/ai/status');
      setStatusInfo(resp.data);
    } catch (err) {
      setStatusInfo(prev => ({
        ...prev,
        connected: false,
        status_text: 'Offline',
        error: 'Ollama is unreachable',
      }));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // Only check if user is logged in
    const token = localStorage.getItem('tech_km_token');
    if (token) {
      fetchStatus();
      const interval = setInterval(fetchStatus, 30000); // Check every 30s
      return () => clearInterval(interval);
    }
  }, [fetchStatus]);

  return (
    <AIStatusContext.Provider value={{ ...statusInfo, refreshStatus: fetchStatus, loading }}>
      {children}
    </AIStatusContext.Provider>
  );
};

export const useAIStatus = () => useContext(AIStatusContext);
