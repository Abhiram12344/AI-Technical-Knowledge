import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import api from '../services/api';
import {
  Upload,
  Search,
  FileText,
  CheckCircle2,
  AlertCircle,
  Loader2,
  RefreshCw,
  Trash2,
  Bot,
  Eye,
  MoreVertical,
  Filter
} from 'lucide-react';

const Documents = () => {
  const navigate = useNavigate();
  const { openUploadModal } = useOutletContext();

  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL'); // ALL, INDEXED, PROCESSING, FAILED
  const [reindexingId, setReindexingId] = useState(null);

  const fetchDocuments = useCallback(async () => {
    try {
      setLoading(true);
      const resp = await api.get('/documents');
      setDocuments(resp.data);
    } catch (err) {
      console.error('Failed to load documents:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDocuments();

    const handleDocUploaded = () => fetchDocuments();
    window.addEventListener('documentUploaded', handleDocUploaded);
    return () => window.removeEventListener('documentUploaded', handleDocUploaded);
  }, [fetchDocuments]);

  const handleReindex = async (docId, e) => {
    e.stopPropagation();
    try {
      setReindexingId(docId);
      await api.post(`/documents/${docId}/reindex`);
      await fetchDocuments();
    } catch (err) {
      console.error('Reindex error:', err);
      alert('Failed to reindex document.');
    } finally {
      setReindexingId(null);
    }
  };

  const handleDelete = async (docId, filename, e) => {
    e.stopPropagation();
    if (!window.confirm(`Are you sure you want to delete '${filename}'? This will remove its vectors from FAISS.`)) {
      return;
    }
    try {
      await api.delete(`/documents/${docId}`);
      setDocuments(prev => prev.filter(d => d.id !== docId));
    } catch (err) {
      console.error('Delete error:', err);
      alert('Failed to delete document.');
    }
  };

  const handleAskAI = (docId, e) => {
    e.stopPropagation();
    navigate('/ask', { state: { selectedDocId: docId } });
  };

  // Filtered documents list
  const filteredDocs = documents.filter(doc => {
    const matchesSearch = doc.filename.toLowerCase().includes(searchQuery.toLowerCase());
    if (!matchesSearch) return false;

    if (statusFilter === 'INDEXED') return doc.status === 'INDEXED';
    if (statusFilter === 'PROCESSING') return ['PENDING', 'EXTRACTING', 'CHUNKING', 'EMBEDDING'].includes(doc.status);
    if (statusFilter === 'FAILED') return doc.status === 'FAILED';
    return true;
  });

  return (
    <div className="space-y-6 pb-12 animate-in fade-in duration-200">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h2 className="font-headline-lg text-2xl font-bold text-on-surface">
            Documents Management
          </h2>
          <p className="font-body-md text-sm text-secondary mt-0.5">
            Manage, inspect chunks, and vectorize technical notes in your knowledge base.
          </p>
        </div>

        <button
          onClick={openUploadModal}
          className="bg-primary text-on-primary font-body-md text-sm font-medium px-4 py-2.5 rounded-xl hover:bg-primary/90 transition-all flex items-center gap-2 shadow-sm whitespace-nowrap active:scale-[0.98]"
        >
          <Upload className="w-4 h-4" />
          <span>Upload Document</span>
        </button>
      </div>

      {/* Filter & Search Bar */}
      <div className="flex flex-col sm:flex-row gap-3 justify-between items-stretch sm:items-center">
        {/* Search */}
        <div className="relative flex-1 max-w-md">
          <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-outline" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search documents by name..."
            className="w-full pl-9 pr-4 py-2 bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl font-body-sm text-sm text-on-surface focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-all placeholder:text-outline"
          />
        </div>

        {/* Status Tabs */}
        <div className="flex items-center bg-surface-container-low dark:bg-surface-container p-1 rounded-xl border border-outline-variant/40 text-xs font-technical-sm">
          {['ALL', 'INDEXED', 'PROCESSING', 'FAILED'].map((tab) => (
            <button
              key={tab}
              onClick={() => setStatusFilter(tab)}
              className={`px-3 py-1.5 rounded-lg capitalize transition-all ${
                statusFilter === tab
                  ? 'bg-surface-container-lowest dark:bg-surface text-primary font-semibold shadow-xs'
                  : 'text-secondary hover:text-on-surface'
              }`}
            >
              {tab.toLowerCase()}
            </button>
          ))}
        </div>
      </div>

      {/* Documents Table */}
      <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl overflow-hidden shadow-2xs">
        {loading ? (
          <div className="p-12 text-center space-y-3">
            <Loader2 className="w-6 h-6 text-primary animate-spin mx-auto" />
            <p className="font-technical-sm text-xs text-secondary">Loading documents...</p>
          </div>
        ) : filteredDocs.length === 0 ? (
          <div className="p-12 text-center space-y-3">
            <FileText className="w-10 h-10 text-outline mx-auto" />
            <h4 className="font-headline-md text-base font-semibold text-on-surface">No documents found</h4>
            <p className="font-body-sm text-xs text-secondary max-w-sm mx-auto">
              {searchQuery || statusFilter !== 'ALL'
                ? 'No documents match your active search or filter criteria.'
                : 'Your knowledge base is empty. Upload your first PDF technical notes to get started.'}
            </p>
            {searchQuery || statusFilter !== 'ALL' ? (
              <button
                onClick={() => {
                  setSearchQuery('');
                  setStatusFilter('ALL');
                }}
                className="text-xs text-primary font-semibold hover:underline"
              >
                Clear filters
              </button>
            ) : (
              <button
                onClick={openUploadModal}
                className="text-xs text-primary font-semibold hover:underline"
              >
                + Upload PDF Document
              </button>
            )}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-outline-variant/40 bg-surface-container-low/60 text-on-surface-variant font-label-caps text-[11px] uppercase tracking-wider">
                  <th className="py-3 px-5 font-semibold">Document</th>
                  <th className="py-3 px-4 font-semibold">Pages</th>
                  <th className="py-3 px-4 font-semibold">Chunks</th>
                  <th className="py-3 px-4 font-semibold">Status</th>
                  <th className="py-3 px-4 font-semibold">Uploaded</th>
                  <th className="py-3 px-5 text-right font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant/20 font-body-sm text-sm text-on-surface">
                {filteredDocs.map((doc) => (
                  <tr
                    key={doc.id}
                    onClick={() => navigate(`/documents/${doc.id}`)}
                    className="hover:bg-surface-container-low/70 dark:hover:bg-surface-container transition-colors cursor-pointer group"
                  >
                    {/* Title */}
                    <td className="py-3.5 px-5">
                      <div className="flex items-center gap-3">
                        <div className="w-9 h-9 rounded-lg bg-surface-container flex items-center justify-center text-secondary group-hover:text-primary group-hover:bg-primary/10 transition-colors shrink-0">
                          <FileText className="w-4 h-4" />
                        </div>
                        <div className="min-w-0 max-w-xs sm:max-w-md">
                          <p className="font-medium text-on-surface truncate group-hover:text-primary transition-colors">
                            {doc.filename}
                          </p>
                          <p className="font-technical-sm text-[11px] text-secondary">
                            {(doc.file_size / (1024 * 1024)).toFixed(2)} MB
                          </p>
                        </div>
                      </div>
                    </td>

                    {/* Pages */}
                    <td className="py-3.5 px-4 font-technical-sm text-xs text-secondary">
                      {doc.page_count} pages
                    </td>

                    {/* Chunks */}
                    <td className="py-3.5 px-4 font-technical-sm text-xs font-semibold text-primary">
                      {doc.chunk_count}
                    </td>

                    {/* Status */}
                    <td className="py-3.5 px-4">
                      {doc.status === 'INDEXED' ? (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium text-emerald-700 dark:text-emerald-300 bg-emerald-500/10 border border-emerald-500/20">
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
                          Indexed
                        </span>
                      ) : doc.status === 'FAILED' ? (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium text-error bg-error-container/30 border border-error/20">
                          <AlertCircle className="w-3.5 h-3.5 text-error" />
                          Failed
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium text-primary bg-primary/10 border border-primary/20">
                          <Loader2 className="w-3.5 h-3.5 animate-spin" />
                          {doc.status_message || 'Processing'}
                        </span>
                      )}
                    </td>

                    {/* Upload Date */}
                    <td className="py-3.5 px-4 font-technical-sm text-xs text-secondary">
                      {new Date(doc.created_at).toLocaleDateString(undefined, {
                        month: 'short',
                        day: 'numeric',
                        year: 'numeric'
                      })}
                    </td>

                    {/* Actions */}
                    <td className="py-3.5 px-5 text-right">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          type="button"
                          onClick={(e) => handleAskAI(doc.id, e)}
                          title="Ask AI using this document"
                          className="p-1.5 text-secondary hover:text-primary hover:bg-surface-container rounded-lg transition-colors"
                        >
                          <Bot className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={(e) => handleReindex(doc.id, e)}
                          disabled={reindexingId === doc.id}
                          title="Re-index document"
                          className="p-1.5 text-secondary hover:text-primary hover:bg-surface-container rounded-lg transition-colors disabled:opacity-50"
                        >
                          <RefreshCw className={`w-4 h-4 ${reindexingId === doc.id ? 'animate-spin text-primary' : ''}`} />
                        </button>
                        <button
                          type="button"
                          onClick={(e) => handleDelete(doc.id, doc.filename, e)}
                          title="Delete document"
                          className="p-1.5 text-secondary hover:text-error hover:bg-error-container/20 rounded-lg transition-colors"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export default Documents;
