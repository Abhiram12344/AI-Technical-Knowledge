import React from 'react';
import { Outlet, Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { Brain, Sparkles, ShieldCheck, Database, Cpu } from 'lucide-react';

const AuthLayout = () => {
  const { token, loading } = useAuth();

  if (!loading && token) {
    return <Navigate to="/dashboard" replace />;
  }

  return (
    <div className="min-h-screen bg-background flex flex-col justify-center items-center p-4 selection:bg-primary/20 selection:text-primary">
      <div className="w-full max-w-md">
        <Outlet />
      </div>

      {/* Zero-Cost Stack Badges Footer */}
      <div className="mt-8 flex flex-wrap justify-center items-center gap-3 text-secondary text-xs font-technical-sm opacity-80">
        <span className="flex items-center gap-1">
          <Cpu className="w-3.5 h-3.5 text-primary" /> Local Ollama LLM
        </span>
        <span>•</span>
        <span className="flex items-center gap-1">
          <Database className="w-3.5 h-3.5 text-emerald-500" /> Isolated FAISS
        </span>
        <span>•</span>
        <span className="flex items-center gap-1">
          <ShieldCheck className="w-3.5 h-3.5 text-indigo-500" /> JWT Security
        </span>
      </div>
    </div>
  );
};

export default AuthLayout;
