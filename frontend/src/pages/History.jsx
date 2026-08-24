import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../services/api';
import {
  History as HistoryIcon,
  Search,
  MessageSquare,
  Trash2,
  Bot,
  Calendar,
  Clock,
  ArrowRight,
  Loader2,
  FileText
} from 'lucide-react';

const History = () => {
  const navigate = useNavigate();
  const [conversations, setConversations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedConv, setSelectedConv] = useState(null);
  const [loadingConv, setLoadingConv] = useState(false);

  const fetchHistory = useCallback(async () => {
    try {
      setLoading(true);
      const resp = await api.get('/chat/history');
      setConversations(resp.data);
    } catch (err) {
      console.error('Failed to load chat history:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchHistory();
  }, [fetchHistory]);

  const handleDeleteConversation = async (convId, e) => {
    e.stopPropagation();
    if (!window.confirm('Are you sure you want to delete this conversation?')) return;
    try {
      await api.delete(`/chat/conversations/${convId}`);
      setConversations(prev => prev.filter(c => c.id !== convId));
      if (selectedConv?.id === convId) setSelectedConv(null);
    } catch (err) {
      console.error('Delete error:', err);
    }
  };

  const handleSelectConversation = async (convId) => {
    try {
      setLoadingConv(true);
      const resp = await api.get(`/chat/conversations/${convId}`);
      setSelectedConv(resp.data);
    } catch (err) {
      console.error('Error fetching conversation details:', err);
    } finally {
      setLoadingConv(false);
    }
  };

  const filteredConversations = conversations.filter(c =>
    c.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
    (c.last_message_preview && c.last_message_preview.toLowerCase().includes(searchQuery.toLowerCase()))
  );

  return (
    <div className="space-y-6 pb-16 animate-in fade-in duration-200">
      {/* Header */}
      <div>
        <h2 className="font-headline-lg text-2xl font-bold text-on-surface flex items-center gap-2">
          <HistoryIcon className="w-6 h-6 text-primary" />
          Conversation History
        </h2>
        <p className="font-body-md text-sm text-secondary mt-0.5">
          Review past questions, grounded answers, and cited sources.
        </p>
      </div>

      {/* Search Bar */}
      <div className="relative max-w-md">
        <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-outline" />
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          placeholder="Search past conversations..."
          className="w-full pl-9 pr-4 py-2 bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl font-body-sm text-sm text-on-surface focus:outline-none focus:border-primary"
        />
      </div>

      {/* Main Grid: List + Detail Preview */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Conversations List (5 Cols) */}
        <div className="lg:col-span-5 bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl overflow-hidden shadow-2xs flex flex-col max-h-[600px]">
          <div className="px-4 py-3 border-b border-outline-variant/30 bg-surface-container-low/50 font-technical-sm text-xs font-semibold text-secondary">
            <span>Sessions ({filteredConversations.length})</span>
          </div>

          <div className="flex-1 overflow-y-auto divide-y divide-outline-variant/20 custom-scrollbar">
            {loading ? (
              <div className="p-8 text-center space-y-2">
                <Loader2 className="w-6 h-6 text-primary animate-spin mx-auto" />
                <p className="font-technical-sm text-xs text-secondary">Loading history...</p>
              </div>
            ) : filteredConversations.length === 0 ? (
              <div className="p-8 text-center space-y-2">
                <MessageSquare className="w-8 h-8 text-outline mx-auto" />
                <p className="text-sm font-body-sm text-secondary">No conversations found.</p>
              </div>
            ) : (
              filteredConversations.map((conv) => {
                const isSelected = selectedConv?.id === conv.id;
                return (
                  <div
                    key={conv.id}
                    onClick={() => handleSelectConversation(conv.id)}
                    className={`p-4 transition-colors cursor-pointer group flex items-start justify-between gap-3 ${
                      isSelected
                        ? 'bg-primary/10 border-l-4 border-primary'
                        : 'hover:bg-surface-container-low dark:hover:bg-surface-container'
                    }`}
                  >
                    <div className="min-w-0 flex-1">
                      <p className="font-headline-md text-sm font-semibold text-on-surface truncate group-hover:text-primary transition-colors">
                        {conv.title}
                      </p>
                      {conv.last_message_preview && (
                        <p className="font-body-sm text-xs text-secondary line-clamp-2 mt-1">
                          {conv.last_message_preview}
                        </p>
                      )}
                      <div className="flex items-center gap-2 mt-2 font-technical-sm text-[10px] text-secondary">
                        <span className="flex items-center gap-1">
                          <Clock className="w-3 h-3" />
                          {new Date(conv.updated_at).toLocaleDateString()}
                        </span>
                        <span>•</span>
                        <span>{conv.message_count} messages</span>
                      </div>
                    </div>

                    <button
                      onClick={(e) => handleDeleteConversation(conv.id, e)}
                      title="Delete conversation"
                      className="text-secondary hover:text-error p-1 rounded transition-colors opacity-0 group-hover:opacity-100"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Right: Selected Conversation Messages (7 Cols) */}
        <div className="lg:col-span-7 bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl p-6 shadow-2xs flex flex-col min-h-[400px] max-h-[600px] overflow-hidden">
          {loadingConv ? (
            <div className="m-auto text-center space-y-2">
              <Loader2 className="w-6 h-6 text-primary animate-spin mx-auto" />
              <p className="font-technical-sm text-xs text-secondary">Loading thread messages...</p>
            </div>
          ) : selectedConv ? (
            <div className="flex-1 flex flex-col h-full overflow-hidden">
              {/* Thread Header */}
              <div className="flex justify-between items-center pb-4 border-b border-outline-variant/30">
                <h3 className="font-headline-md text-base font-bold text-on-surface truncate max-w-md">
                  {selectedConv.title}
                </h3>
                <span className="font-technical-sm text-xs text-secondary">
                  {new Date(selectedConv.created_at).toLocaleString()}
                </span>
              </div>

              {/* Message List */}
              <div className="flex-1 overflow-y-auto py-4 space-y-4 custom-scrollbar">
                {selectedConv.messages.map((m) => (
                  <div
                    key={m.id}
                    className={`flex flex-col ${m.role === 'user' ? 'items-end' : 'items-start'}`}
                  >
                    <div
                      className={`max-w-[85%] p-3.5 rounded-2xl text-xs font-body-md ${
                        m.role === 'user'
                          ? 'bg-surface-container-high dark:bg-surface-container text-on-surface rounded-tr-xs'
                          : 'bg-surface dark:bg-surface-container-low border border-outline-variant/40 text-on-surface rounded-tl-xs shadow-xs'
                      }`}
                    >
                      <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>

                      {/* Sources summary in history */}
                      {m.sources && m.sources.length > 0 && (
                        <div className="mt-2 pt-2 border-t border-outline-variant/20 flex flex-wrap gap-1 font-technical-sm text-[10px]">
                          <span className="text-secondary font-medium">Sources:</span>
                          {m.sources.map((s, idx) => (
                            <span
                              key={idx}
                              className="px-1.5 py-0.5 rounded bg-surface-container text-on-surface border border-outline-variant/20"
                            >
                              {s.document_name} (Pg {s.page_number})
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="m-auto text-center space-y-3 max-w-xs">
              <HistoryIcon className="w-10 h-10 text-outline mx-auto" />
              <h4 className="font-headline-md text-base font-semibold text-on-surface">Select a Conversation</h4>
              <p className="font-body-sm text-xs text-secondary">
                Click any conversation from the list to view the full dialogue and source citations.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default History;
