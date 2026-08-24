import React, { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import api from '../services/api';
import {
  ArrowLeft,
  FileText,
  CheckCircle2,
  AlertCircle,
  Loader2,
  RefreshCw,
  Trash2,
  Bot,
  Database,
  Layers,
  Sparkles,
  Search,
  Copy,
  Check
} from 'lucide-react';

const DocumentDetails = () => {
  const { id } = useParams();
  const navigate = useNavigate();

  const [doc, setDoc] = useState(null);
  const [chunks, setChunks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('chunks'); // 'overview', 'chunks', 'ask'
  const [chunkSearch, setChunkSearch] = useState('');
  const [copiedChunkId, setCopiedChunkId] = useState(null);
  const [reindexing, setReindexing] = useState(false);

  const fetchDocDetails = useCallback(async () => {
    try {
      setLoading(true);
      const resp = await api.get(`/documents/${id}`);
      setDoc(resp.data);
      setChunks(resp.data.chunks || []);
    } catch (err) {
      console.error('Failed to load document details:', err);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchDocDetails();
  }, [fetchDocDetails]);

  const handleReindex = async () => {
    try {
      setReindexing(true);
      await api.post(`/documents/${id}/reindex`);
      await fetchDocDetails();
    } catch (err) {
      console.error('Reindex error:', err);
      alert('Failed to reindex document.');
    } finally {
      setReindexing(false);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm(`Are you sure you want to delete '${doc?.filename}'?`)) return;
    try {
      await api.delete(`/documents/${id}`);
      navigate('/documents');
    } catch (err) {
      console.error('Delete error:', err);
      alert('Failed to delete document.');
    }
  };

  const copyChunkContent = (chunkId, text) => {
    navigator.clipboard.writeText(text);
    setCopiedChunkId(chunkId);
    setTimeout(() => setCopiedChunkId(null), 2000);
  };

  const filteredChunks = chunks.filter(c =>
    c.content.toLowerCase().includes(chunkSearch.toLowerCase()) ||
    `page ${c.page_number}`.includes(chunkSearch.toLowerCase())
  );

  if (loading) {
    return (
      <div className="p-12 text-center space-y-3">
        <Loader2 className="w-8 h-8 text-primary animate-spin mx-auto" />
        <p className="font-technical-sm text-xs text-secondary">Loading document metadata...</p>
      </div>
    );
  }

  if (!doc) {
    return (
      <div className="p-12 text-center space-y-3">
        <AlertCircle className="w-10 h-10 text-error mx-auto" />
        <h3 className="font-headline-md text-lg font-semibold text-on-surface">Document Not Found</h3>
        <Link to="/documents" className="text-xs text-primary font-semibold hover:underline">
          ← Back to Documents
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6 pb-16 animate-in fade-in duration-200">
      {/* Top Breadcrumb & Actions */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3">
        <Link
          to="/documents"
          className="inline-flex items-center gap-1.5 text-xs font-technical-sm text-secondary hover:text-primary transition-colors"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>Back to Documents</span>
        </Link>

        <div className="flex items-center gap-2">
          <button
            onClick={() => navigate('/ask', { state: { selectedDocId: doc.id } })}
            className="px-3.5 py-1.5 bg-primary text-on-primary rounded-lg text-xs font-medium hover:bg-primary/90 transition-all flex items-center gap-1.5 shadow-xs"
          >
            <Bot className="w-3.5 h-3.5" />
            <span>Ask AI with this Doc</span>
          </button>
          <button
            onClick={handleReindex}
            disabled={reindexing}
            title="Re-index document"
            className="p-1.5 border border-outline-variant/60 rounded-lg text-secondary hover:text-primary hover:bg-surface-container transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${reindexing ? 'animate-spin text-primary' : ''}`} />
          </button>
          <button
            onClick={handleDelete}
            title="Delete document"
            className="p-1.5 border border-outline-variant/60 rounded-lg text-secondary hover:text-error hover:bg-error-container/20 transition-colors"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Document Header Card */}
      <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 shadow-2xs space-y-4">
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
          <div className="flex items-start gap-3">
            <div className="w-12 h-12 rounded-xl bg-primary/10 text-primary flex items-center justify-center shrink-0">
              <FileText className="w-6 h-6" />
            </div>
            <div>
              <h2 className="font-headline-lg text-xl md:text-2xl font-bold text-on-surface">
                {doc.filename}
              </h2>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 mt-1 font-technical-sm text-xs text-secondary">
                <span>{(doc.file_size / (1024 * 1024)).toFixed(2)} MB</span>
                <span>•</span>
                <span>{doc.page_count} Pages</span>
                <span>•</span>
                <span className="text-primary font-semibold">{doc.chunk_count} Indexed Chunks</span>
                <span>•</span>
                <span>Uploaded {new Date(doc.created_at).toLocaleDateString()}</span>
              </div>
            </div>
          </div>

          <div>
            {doc.status === 'INDEXED' ? (
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold text-emerald-700 dark:text-emerald-300 bg-emerald-500/10 border border-emerald-500/20">
                <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                Indexed & Ready
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold text-primary bg-primary/10 border border-primary/20">
                <Loader2 className="w-4 h-4 animate-spin" />
                {doc.status_message}
              </span>
            )}
          </div>
        </div>

        {/* Processing Pipeline Visual Timeline */}
        <div className="pt-4 border-t border-outline-variant/30">
          <p className="font-label-caps text-xs font-semibold text-on-surface-variant uppercase tracking-wider mb-3">
            RAG Processing Pipeline
          </p>
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 font-technical-sm text-xs">
            {[
              { title: '1. PDF Upload', status: 'Done' },
              { title: '2. Text Extraction', status: `${doc.page_count} pages` },
              { title: '3. Chunking', status: `${doc.chunk_count} chunks` },
              { title: '4. Embeddings', status: '384 dimensions' },
              { title: '5. FAISS Index', status: 'Isolated Store' },
            ].map((step, idx) => (
              <div
                key={idx}
                className="p-2.5 rounded-xl bg-surface-container-low dark:bg-surface-container border border-outline-variant/30 flex flex-col justify-between gap-1"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-on-surface text-[11px]">{step.title}</span>
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
                </div>
                <span className="text-[10px] text-secondary">{step.status}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-outline-variant/40">
        <button
          onClick={() => setActiveTab('chunks')}
          className={`pb-3 px-3 font-headline-md text-sm font-semibold border-b-2 transition-all ${
            activeTab === 'chunks'
              ? 'border-primary text-primary'
              : 'border-transparent text-secondary hover:text-on-surface'
          }`}
        >
          Chunks Inspector ({chunks.length})
        </button>
      </div>

      {/* Tab Content: Chunks Inspector */}
      {activeTab === 'chunks' && (
        <div className="space-y-4">
          <div className="flex justify-between items-center gap-4">
            <div className="relative flex-1 max-w-md">
              <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-outline" />
              <input
                type="text"
                value={chunkSearch}
                onChange={(e) => setChunkSearch(e.target.value)}
                placeholder="Filter chunks by keyword or 'page 2'..."
                className="w-full pl-9 pr-4 py-1.5 bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 rounded-xl font-technical-sm text-xs text-on-surface focus:outline-none focus:border-primary"
              />
            </div>
            <span className="font-technical-sm text-xs text-secondary hidden sm:inline">
              Showing {filteredChunks.length} of {chunks.length} chunks
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {filteredChunks.map((chunk) => (
              <div
                key={chunk.id}
                className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl p-4 shadow-2xs hover:border-primary/40 transition-all flex flex-col justify-between gap-3 group"
              >
                <div className="flex justify-between items-center border-b border-outline-variant/20 pb-2 text-xs font-technical-sm">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-primary">Chunk #{chunk.chunk_index}</span>
                    <span className="px-2 py-0.5 rounded bg-surface-container text-secondary text-[10px]">
                      Page {chunk.page_number}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-primary/10 text-primary text-[10px] font-semibold">
                      384 dim
                    </span>
                  </div>
                  <button
                    onClick={() => copyChunkContent(chunk.id, chunk.content)}
                    className="p-1 text-secondary hover:text-primary transition-colors rounded"
                    title="Copy chunk text"
                  >
                    {copiedChunkId === chunk.id ? (
                      <Check className="w-3.5 h-3.5 text-emerald-500" />
                    ) : (
                      <Copy className="w-3.5 h-3.5" />
                    )}
                  </button>
                </div>

                <p className="font-technical-sm text-xs text-on-surface leading-relaxed whitespace-pre-line bg-surface-container-low dark:bg-surface-container/50 p-3 rounded-lg border border-outline-variant/20 max-h-48 overflow-y-auto custom-scrollbar">
                  {chunk.content}
                </p>

                <div className="flex justify-between items-center text-[10px] font-technical-sm text-secondary pt-1">
                  <span>Tokens: ~{chunk.token_count}</span>
                  <span className="text-outline">Dense FAISS Vector</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default DocumentDetails;
