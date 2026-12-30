import React from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { useAIStatus } from '../context/AIStatusContext';
import {
  LayoutDashboard,
  FileText,
  Bot,
  History,
  BarChart3,
  Settings,
  Terminal,
  Activity,
  LifeBuoy,
  X
} from 'lucide-react';

const Sidebar = ({ mobileOpen, setMobileOpen }) => {
  const { selectedProvider, currentProviderStatus } = useAIStatus();
  const location = useLocation();

  const navItems = [
    { name: 'Dashboard', path: '/dashboard', icon: LayoutDashboard },
    { name: 'Documents', path: '/documents', icon: FileText },
    { name: 'Ask AI', path: '/ask', icon: Bot },
    { name: 'History', path: '/history', icon: History },
    { name: 'Evaluation', path: '/evaluation', icon: BarChart3 },
    { name: 'Settings', path: '/settings', icon: Settings },
  ];

  return (
    <>
      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-black/40 z-30 md:hidden backdrop-blur-sm transition-opacity"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        className={`w-[240px] h-screen fixed left-0 top-0 bg-surface-container-low dark:bg-surface border-r border-outline-variant dark:border-outline-variant/30 flex flex-col py-stack_lg z-40 transition-transform duration-300 md:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        {/* Header */}
        <div className="px-gutter mb-stack_lg flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-lg bg-primary-container text-on-primary flex items-center justify-center shadow-sm">
              <Terminal className="w-4 h-4 text-white" />
            </div>
            <div>
              <h1 className="font-headline-md text-[18px] font-semibold text-on-surface leading-tight">
                Technical KM
              </h1>
              <p className="font-technical-sm text-[11px] text-on-surface-variant">
                AI Operations Platform
              </p>
            </div>
          </div>
          {setMobileOpen && (
            <button
              onClick={() => setMobileOpen(false)}
              className="md:hidden text-secondary hover:text-on-surface p-1"
            >
              <X className="w-5 h-5" />
            </button>
          )}
        </div>

        {/* Navigation List */}
        <div className="flex-1 px-3 space-y-1 overflow-y-auto custom-scrollbar">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = location.pathname.startsWith(item.path);

            return (
              <NavLink
                key={item.path}
                to={item.path}
                onClick={() => setMobileOpen && setMobileOpen(false)}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg font-body-sm text-body-sm transition-colors duration-200 cursor-pointer ${
                  isActive
                    ? 'text-primary font-semibold bg-secondary-container/40 dark:bg-primary/10'
                    : 'text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high dark:hover:bg-surface-container-low'
                }`}
              >
                <Icon className={`w-4 h-4 ${isActive ? 'text-primary' : 'text-on-surface-variant'}`} />
                <span>{item.name}</span>
              </NavLink>
            );
          })}
        </div>

        {/* Bottom Footer Status & Info */}
        <div className="px-4 mt-auto space-y-2 pt-4 border-t border-outline-variant/30">
          <div className="px-3 py-2 rounded-lg bg-surface-container dark:bg-surface-container-low border border-outline-variant/30 flex items-center justify-between shadow-xs">
            <div className="flex flex-col min-w-0 pr-1">
              <span className="font-technical-sm text-[11px] font-medium text-on-surface truncate">
                {selectedProvider === 'gemini' ? 'Google Gemini' : 'Local Ollama'}
              </span>
              <span className="font-technical-sm text-[10px] text-on-surface-variant truncate max-w-[120px]">
                {currentProviderStatus?.connected
                  ? currentProviderStatus.model || 'Ready'
                  : currentProviderStatus?.status_text || 'Offline'}
              </span>
            </div>
            <span
              className={`w-2.5 h-2.5 rounded-full shrink-0 ${
                currentProviderStatus?.connected
                  ? 'bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.6)] animate-pulse'
                  : 'bg-amber-500'
              }`}
              title={`${selectedProvider === 'gemini' ? 'Gemini' : 'Ollama'}: ${currentProviderStatus?.connected ? 'Active' : 'Offline'}`}
            />
          </div>

          <div className="space-y-0.5">
            <a
              href={selectedProvider === 'gemini' ? 'https://aistudio.google.com/' : 'https://github.com/ollama/ollama'}
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high text-xs transition-colors"
            >
              <LifeBuoy className="w-3.5 h-3.5" />
              <span>{selectedProvider === 'gemini' ? 'Gemini AI Studio' : 'Ollama Docs'}</span>
            </a>
            <NavLink
              to="/settings"
              className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high text-xs transition-colors"
            >
              <Activity className="w-3.5 h-3.5" />
              <span>System Settings</span>
            </NavLink>
          </div>
        </div>
      </aside>
    </>
  );
};

export default Sidebar;
