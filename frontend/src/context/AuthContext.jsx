import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import api, {
  clearAuthSession,
  getAccessToken,
  getRefreshToken,
  getStoredUser,
  saveAuthSession,
} from '../services/api';

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(() => getStoredUser());
  const [token, setToken] = useState(() => getAccessToken());
  const [loading, setLoading] = useState(true);

  const clearLocalState = useCallback(() => {
    clearAuthSession();
    setToken(null);
    setUser(null);
  }, []);

  const refreshUser = useCallback(async () => {
    const resp = await api.get('/auth/me');
    setUser(resp.data);
    setToken(getAccessToken());
    saveAuthSession({
      accessToken: getAccessToken(),
      refreshToken: getRefreshToken(),
      user: resp.data,
    });
    return resp.data;
  }, []);

  useEffect(() => {
    const initAuth = async () => {
      const savedToken = getAccessToken();
      const savedRefresh = getRefreshToken();

      if (savedToken || savedRefresh) {
        try {
          const resp = await api.get('/auth/me');
          setUser(resp.data);
          setToken(getAccessToken());
          saveAuthSession({
            accessToken: getAccessToken(),
            refreshToken: getRefreshToken(),
            user: resp.data,
          });
        } catch (err) {
          console.error('Session validation failed:', err);
          clearLocalState();
        }
      } else {
        clearLocalState();
      }
      setLoading(false);
    };

    const handleSessionExpired = () => {
      clearLocalState();
    };

    window.addEventListener('auth:sessionExpired', handleSessionExpired);
    initAuth();
    return () => window.removeEventListener('auth:sessionExpired', handleSessionExpired);
  }, [clearLocalState]);

  const login = async (email, password, rememberMe = true) => {
    const resp = await api.post('/auth/login', {
      email,
      password,
      remember_me: rememberMe,
    });
    const { access_token, refresh_token, user: userData } = resp.data;
    saveAuthSession({
      accessToken: access_token,
      refreshToken: refresh_token,
      user: userData,
      rememberMe,
    });
    setToken(access_token);
    setUser(userData);
    window.dispatchEvent(new CustomEvent('auth:authenticated'));
    return userData;
  };

  const register = async (name, email, password, rememberMe = true) => {
    const resp = await api.post('/auth/register', {
      name,
      email,
      password,
      remember_me: rememberMe,
    });
    const { access_token, refresh_token, user: userData } = resp.data;
    saveAuthSession({
      accessToken: access_token,
      refreshToken: refresh_token,
      user: userData,
      rememberMe,
    });
    setToken(access_token);
    setUser(userData);
    window.dispatchEvent(new CustomEvent('auth:authenticated'));
    return userData;
  };

  const logout = async () => {
    const refreshToken = getRefreshToken();
    try {
      await api.post('/auth/logout', { refresh_token: refreshToken });
    } catch {
      // Still clear client session even if server is temporarily unreachable
    } finally {
      clearLocalState();
    }
  };

  const logoutAll = async () => {
    try {
      const resp = await api.post('/auth/logout-all');
      return resp.data;
    } finally {
      clearLocalState();
    }
  };

  const updateProfile = async (name) => {
    const resp = await api.put('/auth/me', { name });
    setUser(resp.data);
    saveAuthSession({
      accessToken: getAccessToken(),
      refreshToken: getRefreshToken(),
      user: resp.data,
    });
    return resp.data;
  };

  const changePassword = async (currentPassword, newPassword) => {
    const resp = await api.post('/auth/change-password', {
      current_password: currentPassword,
      new_password: newPassword,
    });
    return resp.data;
  };

  const forgotPassword = async (email) => {
    const resp = await api.post('/auth/forgot-password', { email });
    return resp.data;
  };

  const resetPassword = async (resetToken, newPassword) => {
    const resp = await api.post('/auth/reset-password', {
      token: resetToken,
      new_password: newPassword,
    });
    return resp.data;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        isAuthenticated: Boolean(token && user),
        login,
        register,
        logout,
        logoutAll,
        updateProfile,
        changePassword,
        forgotPassword,
        resetPassword,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);
