import React, { useState, useRef, useEffect } from 'react';
import { useLocation, useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { useAIStatus } from '../context/AIStatusContext';
import {
  Search,
  Moon,
  Sun,
  Bell,
  User as UserIcon,
  LogOut,
  Settings as SettingsIcon,
  Menu,
  Sparkles,
  Cpu,
} from 'lucide-react';

const Topbar = ({ onMenuClick }) => {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { selectedProvider, setSelectedProvider, currentProviderStatus } = useAIStatus();
  const location = useLocation();
  const navigate = useNavigate();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const dropdownRef = useRef(null);

  // Close dropdown on outside click
  useEffect(() => {
    const handleClickOutside = (event) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
        setDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const getPageTitle = () => {
    const path = location.pathname;
    if (path.startsWith('/dashboard')) return 'Dashboard';
    if (path.startsWith('/documents')) return 'Documents Management';
    if (path.startsWith('/ask')) return 'Ask AI Assistant';
    if (path.startsWith('/history')) return 'Conversation History';
    if (path.startsWith('/evaluation')) return 'RAG Evaluation';
    if (path.startsWith('/settings')) return 'Profile & Settings';
    return 'Technical KM';
  };

  return (
    <header className="h-16 ml-0 md:ml-[240px] sticky top-0 w-full md:w-[calc(100%-240px)] bg-surface/90 dark:bg-surface/80 backdrop-blur-md border-b border-outline-variant dark:border-outline-variant/30 flex justify-between items-center px-4 md:px-gutter z-30 transition-colors">
      {/* Mobile Menu & Page Title */}
      <div className="flex items-center gap-3">
        <button
          onClick={onMenuClick}
          className="md:hidden text-secondary hover:text-on-surface p-1.5 rounded-lg hover:bg-surface-container"
          aria-label="Open menu"
        >
          <Menu className="w-5 h-5" />
        </button>
        <span className="font-headline-md text-[17px] md:text-[20px] text-on-surface font-semibold truncate">
          {getPageTitle()}
        </span>
      </div>

      {/* Global Concept Search Bar */}
      <div className="hidden lg:flex items-center relative w-80">
        <Search className="w-4 h-4 absolute left-3 text-outline pointer-events-none" />
        <input
          type="text"
          placeholder="Search concepts or ask query..."
          onKeyDown={(e) => {
            if (e.key === 'Enter' && e.target.value.trim()) {
              navigate('/ask', { state: { query: e.target.value.trim() } });
            }
          }}
          className="w-full h-9 pl-9 pr-4 bg-surface-container-low dark:bg-surface-container border border-outline-variant/60 dark:border-outline-variant/30 rounded-lg font-body-sm text-body-sm text-on-surface focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-all placeholder:text-outline"
        />
      </div>

      {/* Trailing Action Controls */}
      <div className="flex items-center gap-2 md:gap-3">
        {/* Provider Quick Badge */}
        <button
          onClick={() => setSelectedProvider(selectedProvider === 'gemini' ? 'ollama' : 'gemini')}
          title={`Active Provider: ${selectedProvider === 'gemini' ? 'Google Gemini' : 'Local Ollama'}. Click to toggle.`}
          className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-surface-container-low dark:bg-surface-container border border-outline-variant/50 text-xs font-technical-sm text-on-surface hover:bg-surface-container-high transition-colors"
        >
          {selectedProvider === 'gemini' ? (
            <Sparkles className="w-3.5 h-3.5 text-amber-500" />
          ) : (
            <Cpu className="w-3.5 h-3.5 text-primary" />
          )}
          <span className="font-medium">
            {selectedProvider === 'gemini' ? 'Gemini' : 'Ollama'}
          </span>
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              currentProviderStatus?.connected ? 'bg-emerald-500' : 'bg-amber-500'
            }`}
          />
        </button>

        {/* Theme Toggle */}
        <button
          onClick={toggleTheme}
          title={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
          className="text-secondary hover:text-primary transition-colors p-2 rounded-full hover:bg-surface-container-highest dark:hover:bg-surface-container"
        >
          {theme === 'dark' ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
        </button>

        {/* Notifications Mock */}
        <button
          title="System notifications"
          className="text-secondary hover:text-primary transition-colors p-2 rounded-full hover:bg-surface-container-highest dark:hover:bg-surface-container relative"
        >
          <Bell className="w-4 h-4" />
          <span className="absolute top-1.5 right-1.5 w-2 h-2 rounded-full bg-emerald-500" />
        </button>

        {/* User Avatar & Dropdown */}
        <div className="relative" ref={dropdownRef}>
          <button
            onClick={() => setDropdownOpen(!dropdownOpen)}
            className="flex items-center gap-2 p-1.5 rounded-lg hover:bg-surface-container-highest dark:hover:bg-surface-container transition-colors"
          >
            <div className="w-8 h-8 rounded-full bg-primary-container/20 border border-primary/30 text-primary flex items-center justify-center font-semibold text-sm">
              {user?.name ? user.name.charAt(0).toUpperCase() : 'U'}
            </div>
            <span className="hidden sm:inline font-body-sm text-sm font-medium text-on-surface max-w-[120px] truncate">
              {user?.name || 'User'}
            </span>
          </button>

          {/* Dropdown Menu */}
          {dropdownOpen && (
            <div className="absolute right-0 mt-2 w-56 bg-surface-container-lowest dark:bg-surface border border-outline-variant/50 dark:border-outline-variant/30 rounded-xl shadow-lg py-2 z-50 animate-in fade-in slide-in-from-top-2 duration-150">
              <div className="px-4 py-2 border-b border-outline-variant/30">
                <p className="font-body-sm font-medium text-on-surface truncate">{user?.name}</p>
                <p className="font-technical-sm text-xs text-on-surface-variant truncate">{user?.email}</p>
              </div>

              <div className="py-1">
                <Link
                  to="/settings"
                  onClick={() => setDropdownOpen(false)}
                  className="flex items-center gap-2.5 px-4 py-2 text-sm text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high transition-colors"
                >
                  <SettingsIcon className="w-4 h-4" />
                  <span>Profile & Settings</span>
                </Link>
                <button
                  onClick={() => {
                    setDropdownOpen(false);
                    logout();
                    navigate('/login');
                  }}
                  className="w-full flex items-center gap-2.5 px-4 py-2 text-sm text-error hover:bg-error/10 transition-colors text-left"
                >
                  <LogOut className="w-4 h-4" />
                  <span>Sign Out</span>
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};

export default Topbar;
