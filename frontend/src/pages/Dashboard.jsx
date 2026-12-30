import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useOutletContext, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useAIStatus } from '../context/AIStatusContext';
import api from '../services/api';
import {
  Upload,
  FolderOpen,
  MessageSquare,
  FileText,
  CheckCircle2,
  AlertCircle,
  Loader2,
  Send,
  ArrowUpRight,
  TrendingUp,
  Cpu,
  Database,
  Layers,
  Sparkles
} from 'lucide-react';

const SUGGESTED_PROMPTS = [
  "What are the four conditions for deadlock?",
  "Explain ACID properties with an example",
  "Compare TCP and UDP protocols",
  "Explain database normalization (1NF, 2NF, 3NF)"
];

const Dashboard = () => {
  const { user } = useAuth();
  const { selectedProvider, currentProviderStatus } = useAIStatus();
  const { openUploadModal } = useOutletContext();
  const navigate = useNavigate();
  const isGemini = selectedProvider === 'gemini';

  const [stats, setStats] = useState({
    total_documents: 0,
    total_questions: 0,
    total_chunks: 0,
    ai_status: 'Offline',
    ai_model: 'llama3',
    recent_documents: [],
    weekly_docs_count: 0
  });
  const [loading, setLoading] = useState(true);
  const [quickQuery, setQuickQuery] = useState('');

  const fetchStats = useCallback(async () => {
    try {
      setLoading(true);
      const resp = await api.get('/dashboard/stats');
      setStats(resp.data);
    } catch (err) {
      console.error('Failed to load dashboard stats:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchStats();

    // Listen for custom upload event
    const handleDocUploaded = () => fetchStats();
    window.addEventListener('documentUploaded', handleDocUploaded);
    return () => window.removeEventListener('documentUploaded', handleDocUploaded);
  }, [fetchStats]);

  const handleAskQuick = (e) => {
    e.preventDefault();
    if (!quickQuery.trim()) return;
    navigate('/ask', { state: { query: quickQuery.trim() } });
  };

  const getGreeting = () => {
    const hour = new Date().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 18) return 'Good afternoon';
    return 'Good evening';
  };

  return (
    <div className="space-y-stack_lg pb-12 animate-in fade-in duration-200">
      {/* Welcome Header & CTA */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-end gap-4">
        <div>
          <p className="font-body-md text-sm text-on-surface-variant mb-1 font-medium">
            {getGreeting()}, {user?.name || 'Engineer'} 👋
          </p>
          <h2 className="font-headline-lg text-2xl md:text-3xl text-on-surface font-bold">
            Your Technical Knowledge Workspace
          </h2>
          <p className="font-body-md text-sm text-secondary max-w-2xl mt-1">
            Upload documents, ask natural language questions, and explore your knowledge base using local AI.
          </p>
        </div>

        <button
          onClick={openUploadModal}
          className="bg-primary text-on-primary font-body-md text-sm font-medium px-5 py-2.5 rounded-xl hover:bg-primary/90 transition-all flex items-center gap-2 whitespace-nowrap shadow-sm hover:shadow active:scale-[0.98]"
        >
          <Upload className="w-4 h-4" />
          <span>Upload Document</span>
        </button>
      </div>

      {/* Bento Grid Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Stat Card 1: Documents */}
        <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl p-5 hover:border-outline-variant transition-colors flex flex-col justify-between shadow-2xs">
          <p className="font-technical-sm text-xs text-on-surface-variant uppercase tracking-wider mb-2 font-medium">
            Documents
          </p>
          <div className="flex items-baseline gap-2 mb-2">
            <span className="font-headline-lg text-3xl font-bold text-on-surface">
              {stats.total_documents}
            </span>
            <span className="font-body-sm text-xs text-emerald-600 dark:text-emerald-400 flex items-center font-medium">
              <TrendingUp className="w-3.5 h-3.5 mr-0.5" />
              {stats.weekly_docs_count} this week
            </span>
          </div>
          <div className="w-full h-1 bg-surface-container-high dark:bg-surface-container rounded-full overflow-hidden mt-3">
            <div
              className="h-full bg-primary rounded-full transition-all duration-500"
              style={{ width: `${Math.min(100, (stats.total_documents / 10) * 100)}%` }}
            />
          </div>
        </div>

        {/* Stat Card 2: Questions Asked */}
        <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl p-5 hover:border-outline-variant transition-colors flex flex-col justify-between shadow-2xs">
          <p className="font-technical-sm text-xs text-on-surface-variant uppercase tracking-wider mb-2 font-medium">
            Questions Asked
          </p>
          <div className="flex items-baseline gap-2 mb-2">
            <span className="font-headline-lg text-3xl font-bold text-on-surface">
              {stats.total_questions}
            </span>
            <span className="font-body-sm text-xs text-on-surface-variant">RAG queries</span>
          </div>
          {/* Mini sparkline visualization */}
          <div className="flex items-end h-5 gap-1.5 mt-3 opacity-70">
            <div className="flex-1 bg-secondary/30 h-1/3 rounded-t-xs" />
            <div className="flex-1 bg-secondary/40 h-2/3 rounded-t-xs" />
            <div className="flex-1 bg-secondary/30 h-1/2 rounded-t-xs" />
            <div className="flex-1 bg-secondary/50 h-4/5 rounded-t-xs" />
            <div className="flex-1 bg-primary h-full rounded-t-xs" />
          </div>
        </div>

        {/* Stat Card 3: Indexed Chunks */}
        <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl p-5 hover:border-outline-variant transition-colors flex flex-col justify-between shadow-2xs">
          <p className="font-technical-sm text-xs text-on-surface-variant uppercase tracking-wider mb-2 font-medium">
            Indexed Chunks
          </p>
          <div className="flex items-baseline gap-2 mb-2">
            <span className="font-technical-md text-2xl font-bold text-on-surface">
              {stats.total_chunks.toLocaleString()}
            </span>
            <span className="font-body-sm text-[11px] text-emerald-600 bg-emerald-500/10 px-2 py-0.5 rounded-full font-medium">
              384-dim Ready
            </span>
          </div>
          <div className="mt-3 flex gap-1">
            <div className="h-1 bg-emerald-500 rounded-full flex-1" />
            <div className="h-1 bg-emerald-500 rounded-full flex-1" />
            <div className="h-1 bg-emerald-500 rounded-full flex-1" />
            <div className="h-1 bg-emerald-500 rounded-full flex-1" />
            <div className="h-1 bg-surface-container-high rounded-full flex-1" />
          </div>
        </div>

        {/* Stat Card 4: AI Status */}
        <div className="bg-surface-container-low dark:bg-surface-container border border-outline-variant/40 dark:border-outline-variant/20 rounded-xl p-5 flex flex-col justify-between relative overflow-hidden shadow-2xs">
          <p className="font-technical-sm text-xs text-on-surface-variant uppercase tracking-wider mb-1 font-medium">
            AI Status
          </p>
          <div className="flex flex-col gap-2 my-1">
            <div className="flex items-center gap-2">
              <span
                className={`w-2.5 h-2.5 rounded-full ${
                  currentProviderStatus?.connected || (!isGemini && stats.ai_status === 'Online')
                    ? 'bg-emerald-500 animate-pulse shadow-[0_0_8px_rgba(16,185,129,0.6)]'
                    : 'bg-amber-500'
                }`}
              />
              <span className="font-headline-md text-xl font-semibold text-on-surface">
                {currentProviderStatus?.connected || (!isGemini && stats.ai_status === 'Online') ? 'Online' : 'Offline'}
              </span>
            </div>
            <span className="font-technical-sm text-xs text-secondary bg-surface-container-highest/60 dark:bg-surface/50 px-2 py-0.5 rounded inline-block w-fit border border-outline-variant/30">
              Model: {isGemini ? 'Gemini' : 'Ollama'} ({currentProviderStatus?.model || (isGemini ? 'gemini-1.5-flash' : stats.ai_model || 'llama3.2')})
            </span>
          </div>
          <p className="text-[11px] text-on-surface-variant font-technical-sm">
            {currentProviderStatus?.connected || (!isGemini && stats.ai_status === 'Online')
              ? (isGemini ? 'Google Gemini cloud inference ready' : 'Local LLM inference active')
              : (isGemini ? 'Set GEMINI_API_KEY in backend env' : 'Start Ollama via `ollama serve`')}
          </p>
        </div>
      </div>

      {/* Main Workspace Layout: Quick Ask & Recent Docs */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Quick Ask Section (7 Cols) */}
        <div className="lg:col-span-7 bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 shadow-2xs flex flex-col justify-between">
          <div>
            <h3 className="font-headline-md text-lg font-semibold text-on-surface mb-3 flex items-center gap-2">
              <MessageSquare className="w-5 h-5 text-primary" />
              Query Knowledge Base
            </h3>

            <form onSubmit={handleAskQuick} className="relative mt-2">
              <textarea
                value={quickQuery}
                onChange={(e) => setQuickQuery(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    handleAskQuick(e);
                  }
                }}
                rows={4}
                placeholder="Ask a technical question about your uploaded documents..."
                className="w-full p-4 pb-14 bg-surface-container-low dark:bg-surface-container-low border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl font-body-md text-sm text-on-surface focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary resize-none transition-all placeholder:text-outline"
              />

              <div className="absolute bottom-3 right-3 flex items-center gap-2">
                <button
                  type="submit"
                  disabled={!quickQuery.trim()}
                  className="bg-primary text-on-primary px-4 py-2 rounded-lg font-body-sm text-xs font-medium flex items-center gap-1.5 hover:bg-primary/90 transition-all shadow-xs disabled:opacity-50"
                >
                  <span>Ask AI</span>
                  <Send className="w-3.5 h-3.5" />
                </button>
              </div>
            </form>
          </div>

          {/* Suggested Prompts */}
          <div className="mt-6 pt-4 border-t border-outline-variant/30">
            <p className="font-label-caps text-xs font-semibold text-on-surface-variant uppercase tracking-wider mb-2.5">
              Suggested Prompts
            </p>
            <div className="flex flex-wrap gap-2">
              {SUGGESTED_PROMPTS.map((prompt, idx) => (
                <button
                  key={idx}
                  onClick={() => setQuickQuery(prompt)}
                  className="px-3 py-1.5 bg-surface-container dark:bg-surface-container-low text-on-surface border border-outline-variant/40 rounded-full font-body-sm text-xs hover:bg-surface-container-high hover:border-primary/40 transition-colors text-left"
                >
                  "{prompt}"
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Recent Documents (5 Cols) */}
        <div className="lg:col-span-5 bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl overflow-hidden shadow-2xs flex flex-col">
          <div className="px-5 py-4 border-b border-outline-variant/30 flex justify-between items-center bg-surface-container-low/50">
            <h3 className="font-headline-md text-base font-semibold text-on-surface flex items-center gap-2">
              <FolderOpen className="w-4 h-4 text-secondary" />
              Recent Documents
            </h3>
            <Link to="/documents" className="text-primary font-body-sm text-xs font-semibold hover:underline">
              View All
            </Link>
          </div>

          <div className="flex-1 overflow-y-auto max-h-[340px] divide-y divide-outline-variant/20 custom-scrollbar">
            {stats.recent_documents.length === 0 ? (
              <div className="p-8 text-center space-y-3">
                <FileText className="w-8 h-8 text-outline mx-auto" />
                <p className="font-body-sm text-sm text-secondary">No documents uploaded yet.</p>
                <button
                  onClick={openUploadModal}
                  className="text-xs text-primary font-semibold hover:underline"
                >
                  + Upload your first PDF
                </button>
              </div>
            ) : (
              stats.recent_documents.map((doc) => (
                <div
                  key={doc.id}
                  onClick={() => navigate(`/documents/${doc.id}`)}
                  className="px-5 py-3.5 hover:bg-surface-container-low dark:hover:bg-surface-container transition-colors cursor-pointer group flex items-start gap-3"
                >
                  <div className="mt-1 text-secondary group-hover:text-primary transition-colors">
                    <FileText className="w-5 h-5" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="font-body-sm text-sm font-medium text-on-surface truncate group-hover:text-primary transition-colors mb-0.5">
                      {doc.filename}
                    </p>
                    <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 font-technical-sm text-xs text-secondary">
                      <span>{doc.page_count} pages</span>
                      <span className="w-1 h-1 rounded-full bg-outline-variant" />
                      <span>{doc.chunk_count} chunks</span>
                      <span className="w-1 h-1 rounded-full bg-outline-variant" />
                      {doc.status === 'INDEXED' ? (
                        <span className="flex items-center text-emerald-600 dark:text-emerald-400 gap-0.5 font-medium">
                          <CheckCircle2 className="w-3 h-3" /> Indexed
                        </span>
                      ) : doc.status === 'FAILED' ? (
                        <span className="flex items-center text-error gap-0.5 font-medium">
                          <AlertCircle className="w-3 h-3" /> Failed
                        </span>
                      ) : (
                        <span className="flex items-center text-primary gap-0.5 font-medium">
                          <Loader2 className="w-3 h-3 animate-spin" /> Processing
                        </span>
                      )}
                    </div>
                  </div>
                  <ArrowUpRight className="w-4 h-4 text-outline group-hover:text-primary opacity-0 group-hover:opacity-100 transition-all shrink-0 mt-1" />
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
