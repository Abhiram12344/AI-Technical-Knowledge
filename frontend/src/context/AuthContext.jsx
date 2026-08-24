import React, { createContext, useContext, useState, useEffect } from 'react';
import api from '../services/api';

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(localStorage.getItem('tech_km_token') || null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const initAuth = async () => {
      const savedToken = localStorage.getItem('tech_km_token');
      if (savedToken) {
        try {
          const resp = await api.get('/auth/me');
          setUser(resp.data);
        } catch (err) {
          console.error('Session validation failed:', err);
          logout();
        }
      }
      setLoading(false);
    };
    initAuth();
  }, []);

  const login = async (email, password) => {
    const resp = await api.post('/auth/login', { email, password });
    const { access_token, user: userData } = resp.data;
    localStorage.setItem('tech_km_token', access_token);
    localStorage.setItem('tech_km_user', JSON.stringify(userData));
    setToken(access_token);
    setUser(userData);
    return userData;
  };

  const register = async (name, email, password) => {
    const resp = await api.post('/auth/register', { name, email, password });
    const { access_token, user: userData } = resp.data;
    localStorage.setItem('tech_km_token', access_token);
    localStorage.setItem('tech_km_user', JSON.stringify(userData));
    setToken(access_token);
    setUser(userData);
    return userData;
  };

  const logout = () => {
    localStorage.removeItem('tech_km_token');
    localStorage.removeItem('tech_km_user');
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, token, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);
