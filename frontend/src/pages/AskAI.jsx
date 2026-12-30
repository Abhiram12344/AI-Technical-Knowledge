import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useAIStatus } from '../context/AIStatusContext';
import api from '../services/api';
import CitationCard from '../components/CitationCard';
import {
  Bot,
  User,
  Send,
  Loader2,
  FileText,
  Copy,
  Check,
  ThumbsUp,
  ThumbsDown,
  RotateCcw,
  Sparkles,
  Sliders,
  AlertCircle,
  HelpCircle,
  CheckSquare,
  Square,
  BookOpen,
  Cpu,
  Cloud,
  Zap,
} from 'lucide-react';

const STYLE_METADATA = {
  Simple: {
    label: 'Simple',
    icon: '💡',
    tag: '💡 Simple Mode (ELI5)',
    description: 'Plain English, analogies & step-by-step breakdown',
    badgeColor: 'bg-amber-500/10 text-amber-800 dark:text-amber-300 border-amber-500/30',
  },
  Technical: {
    label: 'Technical',
    icon: '🏛️',
    tag: '🏛️ Technical Mode (Architecture)',
    description: 'Rigorous system specs, mechanics & invariants',
    badgeColor: 'bg-blue-500/10 text-blue-800 dark:text-blue-300 border-blue-500/30',
  },
  Interview: {
    label: 'Interview',
    icon: '🎙️',
    tag: '🎙️ Interview Mode (Pitch & Q&A)',
    description: '30s elevator pitch, whiteboard points & follow-up Q&A',
    badgeColor: 'bg-emerald-500/10 text-emerald-800 dark:text-emerald-300 border-emerald-500/30',
  },
  Detailed: {
    label: 'Detailed',
    icon: '📖',
    tag: '📖 Detailed Mode (Deep Dive)',
    description: 'Exhaustive background, operational details & deep synthesis',
    badgeColor: 'bg-purple-500/10 text-purple-800 dark:text-purple-300 border-purple-500/30',
  },
};

const STYLES = ['Simple', 'Technical', 'Interview', 'Detailed'];

const SUGGESTED_QUERIES = [
  'What are the 4 conditions required for deadlock?',
  'Explain database ACID properties with real-world examples.',
  'How does virtual memory paging and page fault handling work?',
  'What is the CAP theorem and what tradeoffs does it imply?'
];

const AskAI = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { selectedProvider, setSelectedProvider, providers } = useAIStatus();

  const [documents, setDocuments] = useState([]);
  const [selectedDocIds, setSelectedDocIds] = useState([]); // empty = All
  const [allDocsSelected, setAllDocsSelected] = useState(true);

  const [conversationId, setConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [inputQuery, setInputQuery] = useState('');
  const [answerStyle, setAnswerStyle] = useState('Technical');
  const [isGenerating, setIsGenerating] = useState(false);
  const [copiedMsgId, setCopiedMsgId] = useState(null);

  const messagesEndRef = useRef(null);

  const isOllamaOffline = selectedProvider === 'ollama' && providers?.ollama?.connected === false;

  // Fetch documents for the left filter selector
  const fetchDocuments = useCallback(async () => {
    try {
      const resp = await api.get('/documents');
      setDocuments(resp.data);

      if (location.state?.selectedDocId) {
        setSelectedDocIds([location.state.selectedDocId]);
        setAllDocsSelected(false);
      }
    } catch (err) {
      console.error('Failed to load documents for chat filter:', err);
    }
  }, [location.state]);

  useEffect(() => {
    fetchDocuments();

    if (location.state?.query) {
      setInputQuery(location.state.query);
    }
  }, [fetchDocuments, location.state]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isGenerating]);

  const toggleDocSelection = (docId) => {
    if (allDocsSelected) {
      setAllDocsSelected(false);
      setSelectedDocIds([docId]);
    } else {
      setSelectedDocIds(prev => {
        const next = prev.includes(docId) ? prev.filter(id => id !== docId) : [...prev, docId];
        if (next.length === 0) setAllDocsSelected(true);
        return next;
      });
    }
  };

  const handleSelectAllDocs = () => {
    setAllDocsSelected(true);
    setSelectedDocIds([]);
  };

  const handleSendMessage = async (e, retryQuestion = null) => {
    if (e) e.preventDefault();
    const queryToSend = retryQuestion || inputQuery.trim();
    if (!queryToSend || isGenerating) return;

    const currentActiveStyle = answerStyle;
    const currentActiveProvider = selectedProvider;

    const tempUserMsg = {
      id: Date.now(),
      role: 'user',
      content: queryToSend,
      answer_style: currentActiveStyle,
      created_at: new Date().toISOString()
    };

    setMessages(prev => [...prev, tempUserMsg]);
    if (!retryQuestion) setInputQuery('');
    setIsGenerating(true);

    try {
      const resp = await api.post('/chat/ask', {
        question: queryToSend,
        conversation_id: conversationId,
        selected_document_ids: allDocsSelected ? null : selectedDocIds,
        answer_style: currentActiveStyle,
        provider: currentActiveProvider
      });

      const assistantMsg = resp.data;
      setConversationId(assistantMsg.conversation_id);
      setMessages(prev => [...prev, assistantMsg]);
    } catch (err) {
      console.error('Ask AI error:', err);
      const errorDetail = err.response?.data?.detail || "An issue occurred generating the response. Check your AI provider configuration.";
      const errorReply = {
        id: Date.now() + 1,
        role: 'assistant',
        content: `I encountered an issue generating the response from ${currentActiveProvider === 'gemini' ? 'Google Gemini' : 'Local Ollama'}.\n\n${errorDetail}`,
        sources: [],
        latency_seconds: 0,
        model_name: "Error Handler",
        answer_style: currentActiveStyle,
        created_at: new Date().toISOString()
      };
      setMessages(prev => [...prev, errorReply]);
    } finally {
      setIsGenerating(false);
    }
  };

  const handleCopyMessage = (msgId, content) => {
    navigator.clipboard.writeText(content);
    setCopiedMsgId(msgId);
    setTimeout(() => setCopiedMsgId(null), 2000);
  };

  const handleFeedback = async (msgId, feedback) => {
    try {
      await api.post(`/chat/messages/${msgId}/feedback`, { feedback });
      setMessages(prev =>
        prev.map(m => (m.id === msgId ? { ...m, feedback } : m))
      );
    } catch (err) {
      console.error('Feedback error:', err);
    }
  };

  return (
    <div className="flex flex-col lg:flex-row gap-6 h-[calc(100vh-120px)] min-h-[600px] animate-in fade-in duration-200">
      {/* Left Panel: Knowledge Base Document Filter */}
      <aside className="w-full lg:w-72 bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl flex flex-col overflow-hidden shadow-2xs shrink-0">
        <div className="p-4 border-b border-outline-variant/30 bg-surface-container-low/50">
          <h3 className="font-headline-md text-sm font-semibold text-on-surface flex items-center gap-2">
            <FileText className="w-4 h-4 text-primary" />
            Knowledge Base Filter
          </h3>
          <p className="font-body-sm text-[11px] text-secondary mt-0.5">
            Select files to ground responses
          </p>
        </div>

        <div className="p-3 flex-1 overflow-y-auto custom-scrollbar space-y-1.5 font-technical-sm text-xs">
          {/* All Documents Option */}
          <button
            type="button"
            onClick={handleSelectAllDocs}
            className={`w-full flex items-center gap-2.5 p-2.5 rounded-xl border transition-all text-left ${
              allDocsSelected
                ? 'bg-primary/10 border-primary/40 text-primary font-semibold'
                : 'bg-surface border-outline-variant/30 text-on-surface hover:bg-surface-container-low'
            }`}
          >
            {allDocsSelected ? (
              <CheckSquare className="w-4 h-4 text-primary shrink-0" />
            ) : (
              <Square className="w-4 h-4 text-outline shrink-0" />
            )}
            <div className="flex-1 truncate">
              <span className="block truncate">All Documents ({documents.length})</span>
              <span className="text-[10px] text-secondary block">Query entire vector database</span>
            </div>
          </button>

          {/* Individual Documents */}
          <div className="pt-2">
            <p className="font-label-caps text-[10px] uppercase tracking-wider text-secondary px-2 mb-1.5 font-semibold">
              Individual Documents
            </p>
            {documents.length === 0 ? (
              <p className="text-xs text-secondary italic px-2">No documents indexed yet.</p>
            ) : (
              documents.map((doc) => {
                const isChecked = !allDocsSelected && selectedDocIds.includes(doc.id);
                return (
                  <button
                    key={doc.id}
                    type="button"
                    onClick={() => toggleDocSelection(doc.id)}
                    className={`w-full flex items-start gap-2.5 p-2 rounded-xl border mb-1 transition-all text-left ${
                      isChecked
                        ? 'bg-primary/10 border-primary/40 text-primary font-medium'
                        : 'bg-transparent border-transparent hover:bg-surface-container-low text-on-surface'
                    }`}
                  >
                    {isChecked ? (
                      <CheckSquare className="w-3.5 h-3.5 text-primary mt-0.5 shrink-0" />
                    ) : (
                      <Square className="w-3.5 h-3.5 text-outline mt-0.5 shrink-0" />
                    )}
                    <div className="flex-1 min-w-0">
                      <span className="block text-xs truncate">{doc.filename}</span>
                      <span className="text-[10px] text-secondary block">
                        {doc.page_count} pages • {doc.chunk_count} chunks
                      </span>
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </div>

        {/* Selected Context Summary Footer */}
        <div className="p-3 border-t border-outline-variant/30 bg-surface-container-low/30 font-technical-sm text-[11px] text-secondary">
          Active Context:{' '}
          <span className="font-medium text-on-surface">
            {allDocsSelected ? 'Entire Knowledge Base' : `${selectedDocIds.length} file(s) selected`}
          </span>
        </div>
      </aside>

      {/* Main Chat Canvas */}
      <section className="flex-1 bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl flex flex-col overflow-hidden shadow-2xs">
        {/* Top Provider Bar */}
        <div className="px-4 py-2.5 border-b border-outline-variant/30 bg-surface-container-low/40 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="font-label-caps text-xs font-semibold text-secondary uppercase tracking-wider">
              LLM Provider:
            </span>
            <div className="inline-flex p-1 rounded-xl bg-surface-container dark:bg-surface-container-low border border-outline-variant/40 text-xs font-technical-sm gap-1">
              <button
                type="button"
                onClick={() => setSelectedProvider('ollama')}
                className={`px-3 py-1 rounded-lg font-medium transition-all flex items-center gap-1.5 ${
                  selectedProvider === 'ollama'
                    ? 'bg-surface dark:bg-surface text-primary font-bold shadow-xs border border-primary/20'
                    : 'text-secondary hover:text-on-surface'
                }`}
              >
                <Cpu className="w-3.5 h-3.5 text-primary" />
                <span>Local Ollama</span>
                <span
                  className={`w-1.5 h-1.5 rounded-full ${
                    providers?.ollama?.connected ? 'bg-emerald-500' : 'bg-amber-500'
                  }`}
                  title={providers?.ollama?.connected ? 'Ollama Online' : 'Ollama Offline'}
                />
              </button>

              <button
                type="button"
                onClick={() => setSelectedProvider('gemini')}
                className={`px-3 py-1 rounded-lg font-medium transition-all flex items-center gap-1.5 ${
                  selectedProvider === 'gemini'
                    ? 'bg-surface dark:bg-surface text-primary font-bold shadow-xs border border-primary/20'
                    : 'text-secondary hover:text-on-surface'
                }`}
              >
                <Sparkles className="w-3.5 h-3.5 text-amber-500" />
                <span>Google Gemini</span>
                <span
                  className={`w-1.5 h-1.5 rounded-full ${
                    providers?.gemini?.connected ? 'bg-emerald-500' : 'bg-secondary'
                  }`}
                  title={providers?.gemini?.connected ? 'Gemini Ready' : 'Gemini Configured on Server'}
                />
              </button>
            </div>
          </div>

          <div className="font-technical-sm text-[11px] text-secondary flex items-center gap-2">
            <span>Model:</span>
            <span className="font-medium text-on-surface">
              {selectedProvider === 'gemini'
                ? providers?.gemini?.model || 'gemini-1.5-flash'
                : providers?.ollama?.model || 'llama3.2'}
            </span>
          </div>
        </div>

        {/* Offline Fallback Banner */}
        {isOllamaOffline && (
          <div className="mx-4 mt-3 p-3 bg-amber-500/10 border border-amber-500/30 rounded-xl flex items-center justify-between text-xs text-amber-800 dark:text-amber-200 animate-in fade-in duration-150">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
              <span>
                Local Ollama is offline (`http://localhost:11434`). You can switch to Google Gemini for instant cloud inference.
              </span>
            </div>
            <button
              type="button"
              onClick={() => setSelectedProvider('gemini')}
              className="px-3 py-1 bg-primary text-on-primary rounded-lg font-semibold hover:bg-primary/90 transition-all text-xs shrink-0 flex items-center gap-1 shadow-xs"
            >
              <Sparkles className="w-3 h-3" />
              Switch to Gemini
            </button>
          </div>
        )}

        {/* Messages Stream */}
        <div className="flex-1 overflow-y-auto p-4 md:p-6 space-y-6 custom-scrollbar">
          {messages.length === 0 ? (
            /* Empty State */
            <div className="h-full flex flex-col items-center justify-center text-center p-6 max-w-xl mx-auto space-y-4 my-auto">
              <div className="w-16 h-16 rounded-2xl bg-primary/10 text-primary flex items-center justify-center shadow-xs">
                <Bot className="w-8 h-8" />
              </div>
              <div>
                <h3 className="font-headline-lg text-lg font-bold text-on-surface">
                  Ask Your Technical Knowledge Base
                </h3>
                <p className="font-body-md text-xs text-secondary mt-1 max-w-md">
                  Choose an explanation style below (Simple, Technical, Interview, or Detailed) and ask any question grounded strictly in your documents.
                </p>
              </div>

              {/* Sample Prompts */}
              <div className="w-full space-y-2 pt-2">
                <p className="font-label-caps text-[11px] uppercase tracking-wider text-secondary font-semibold">
                  Sample Prompts
                </p>
                {SUGGESTED_QUERIES.map((q, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => {
                      setInputQuery(q);
                      handleSendMessage(null, q);
                    }}
                    className="w-full p-2.5 rounded-xl bg-surface-container-low dark:bg-surface-container border border-outline-variant/40 hover:border-primary/50 text-xs font-body-sm text-on-surface text-left transition-all hover:bg-surface-container-high flex items-center justify-between group"
                  >
                    <span>"{q}"</span>
                    <Send className="w-3.5 h-3.5 text-secondary group-hover:text-primary transition-colors opacity-0 group-hover:opacity-100" />
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg, index) => {
              const styleMeta = STYLE_METADATA[msg.answer_style] || STYLE_METADATA.Technical;
              return (
                <div
                  key={msg.id || index}
                  className={`flex flex-col ${
                    msg.role === 'user' ? 'items-end' : 'items-start'
                  }`}
                >
                  {msg.role === 'user' ? (
                    /* User Bubble */
                    <div className="max-w-[85%] md:max-w-[75%] bg-surface-container-high dark:bg-surface-container border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl rounded-tr-xs p-4 text-on-surface shadow-2xs">
                      <p className="font-body-md text-sm whitespace-pre-wrap">{msg.content}</p>
                      <div className="mt-1 text-[10px] font-technical-sm text-secondary flex items-center justify-end gap-1">
                        <span>Mode:</span>
                        <span className="font-semibold text-primary">{msg.answer_style || answerStyle}</span>
                      </div>
                    </div>
                  ) : (
                    /* AI Grounded Bubble */
                    <div className="flex items-start gap-3 max-w-[95%] md:max-w-[88%]">
                      <div className="w-8 h-8 rounded-xl bg-primary-container text-on-primary flex items-center justify-center shrink-0 mt-1 shadow-xs">
                        <Bot className="w-4 h-4 text-white" />
                      </div>

                      <div className="flex-1 min-w-0 space-y-2">
                        <div className="bg-surface dark:bg-surface-container-low border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl rounded-tl-xs p-5 shadow-xs space-y-3">
                          {/* Style Identity Badge Header */}
                          <div className="flex items-center justify-between border-b border-outline-variant/20 pb-2.5">
                            <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-xs font-semibold font-technical-sm ${styleMeta.badgeColor}`}>
                              {styleMeta.tag}
                            </span>
                            <span className="text-[11px] font-technical-sm text-secondary">
                              {styleMeta.description}
                            </span>
                          </div>

                          {/* Markdown / Formatted Text */}
                          <div className="font-body-md text-sm text-on-surface leading-relaxed whitespace-pre-wrap space-y-3">
                            {msg.content}
                          </div>

                          {/* Source Citations */}
                          {msg.sources && msg.sources.length > 0 && (
                            <div className="mt-4 pt-3.5 border-t border-outline-variant/30">
                              <p className="font-label-caps text-[11px] font-semibold text-secondary uppercase tracking-wider mb-2 flex items-center gap-1.5">
                                <Sparkles className="w-3.5 h-3.5 text-primary" />
                                Grounded Citations
                              </p>
                              <div className="flex flex-wrap gap-2">
                                {msg.sources.map((cit, cIdx) => (
                                  <CitationCard
                                    key={cIdx}
                                    citation={cit}
                                    onNavigateDoc={(docId) => navigate(`/documents/${docId}`)}
                                  />
                                ))}
                              </div>
                            </div>
                          )}

                          {/* Action Controls: Copy, Feedback, Regenerate */}
                          <div className="mt-3 pt-2.5 flex items-center justify-between border-t border-outline-variant/20 text-secondary text-xs">
                            <div className="flex items-center gap-3">
                              <button
                                type="button"
                                onClick={() => handleCopyMessage(msg.id, msg.content)}
                                className="flex items-center gap-1 p-1 hover:text-on-surface rounded transition-colors text-[11px]"
                              >
                                {copiedMsgId === msg.id ? (
                                  <>
                                    <Check className="w-3.5 h-3.5 text-emerald-500" />
                                    <span className="text-emerald-600 font-medium">Copied</span>
                                  </>
                                ) : (
                                  <>
                                    <Copy className="w-3.5 h-3.5" />
                                    <span>Copy</span>
                                  </>
                                )}
                              </button>
                              <button
                                type="button"
                                onClick={() => handleSendMessage(null, messages[index - 1]?.content || '')}
                                className="flex items-center gap-1 p-1 hover:text-on-surface rounded transition-colors text-[11px]"
                                title="Regenerate answer"
                              >
                                <RotateCcw className="w-3.5 h-3.5" />
                                <span>Regenerate in {answerStyle} Mode</span>
                              </button>
                            </div>

                            <div className="flex items-center gap-1">
                              <button
                                type="button"
                                onClick={() => handleFeedback(msg.id, 'up')}
                                className={`p-1 rounded transition-colors ${
                                  msg.feedback === 'up' ? 'text-primary' : 'hover:text-on-surface'
                                }`}
                                title="Helpful answer"
                              >
                                <ThumbsUp className="w-3.5 h-3.5" />
                              </button>
                              <button
                                type="button"
                                onClick={() => handleFeedback(msg.id, 'down')}
                                className={`p-1 rounded transition-colors ${
                                  msg.feedback === 'down' ? 'text-error' : 'hover:text-on-surface'
                                }`}
                                title="Needs improvement"
                              >
                                <ThumbsDown className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          </div>
                        </div>

                        {/* Technical Response Metadata */}
                        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 font-technical-sm text-[11px] text-outline pl-2">
                          <span>Latency: {msg.latency_seconds || 1.2}s</span>
                          <span>•</span>
                          <span>Retrieved: {msg.retrieved_chunks_count || msg.sources?.length || 0} chunks</span>
                          {msg.top_similarity > 0 && (
                            <>
                              <span>•</span>
                              <span>Similarity: {msg.top_similarity}</span>
                            </>
                          )}
                          <span>•</span>
                          <span>LLM: {msg.model_name || (selectedProvider === 'gemini' ? 'Google Gemini' : 'llama3.2')}</span>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              );
            })
          )}

          {/* Live Thinking State */}
          {isGenerating && (
            <div className="flex items-start gap-3 max-w-[85%] animate-in fade-in duration-150">
              <div className="w-8 h-8 rounded-xl bg-primary-container text-on-primary flex items-center justify-center shrink-0">
                <Bot className="w-4 h-4 text-white" />
              </div>
              <div className="p-4 bg-surface dark:bg-surface-container-low border border-outline-variant/60 rounded-2xl rounded-tl-xs shadow-xs space-y-2">
                <div className="flex items-center gap-2 text-xs font-technical-sm text-primary font-medium">
                  <Loader2 className="w-4 h-4 animate-spin text-primary" />
                  <span>Synthesizing in <span className="font-bold underline">{answerStyle}</span> mode...</span>
                </div>
                <div className="space-y-1 font-technical-sm text-[11px] text-secondary">
                  <p>✓ Matching semantic vectors in FAISS index</p>
                  <p>✓ Grounding passages & citations</p>
                  <p className="text-primary font-medium animate-pulse">
                    ● Running {selectedProvider === 'gemini' ? 'Google Gemini cloud' : 'Ollama local'} LLM inference...
                  </p>
                </div>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Bottom Input Area */}
        <div className="p-4 border-t border-outline-variant/40 bg-surface-bright dark:bg-surface/90">
          <div className="max-w-4xl mx-auto space-y-3">
            {/* Style Selector Toolbar */}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-label-caps text-xs font-semibold text-secondary uppercase tracking-wider">
                  Explanation Style:
                </span>
                <div className="flex flex-wrap bg-surface-container-low dark:bg-surface-container p-1 rounded-xl border border-outline-variant/40 font-technical-sm text-xs gap-1">
                  {STYLES.map((style) => {
                    const meta = STYLE_METADATA[style];
                    const isActive = answerStyle === style;
                    return (
                      <button
                        key={style}
                        type="button"
                        onClick={() => setAnswerStyle(style)}
                        className={`px-3 py-1.5 rounded-lg flex items-center gap-1.5 transition-all ${
                          isActive
                            ? 'bg-surface dark:bg-surface-container-lowest text-primary font-bold shadow-xs border border-primary/20'
                            : 'text-secondary hover:text-on-surface hover:bg-surface/60'
                        }`}
                        title={meta.description}
                      >
                        <span>{meta.icon}</span>
                        <span>{meta.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <span className="font-technical-sm text-[11px] text-secondary hidden sm:inline">
                Shift + Enter for newline
              </span>
            </div>

            {/* Active Style Description Helper */}
            <div className="text-[11px] text-secondary font-technical-sm flex items-center gap-1.5 px-1">
              <span className="font-semibold text-on-surface">
                {STYLE_METADATA[answerStyle]?.tag}:
              </span>
              <span>{STYLE_METADATA[answerStyle]?.description}</span>
            </div>

            {/* Input Box */}
            <form onSubmit={handleSendMessage} className="relative">
              <textarea
                value={inputQuery}
                onChange={(e) => setInputQuery(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    handleSendMessage(e);
                  }
                }}
                disabled={isGenerating}
                placeholder={`Ask a question in ${answerStyle} mode with ${selectedProvider === 'gemini' ? 'Google Gemini' : 'Local Ollama'}...`}
                rows={3}
                className="w-full p-3.5 pr-24 bg-surface-container-low dark:bg-surface-container border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl font-body-md text-sm text-on-surface focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary resize-none transition-all placeholder:text-outline disabled:opacity-60"
              />

              <div className="absolute bottom-3 right-3 flex items-center gap-2">
                <button
                  type="submit"
                  disabled={!inputQuery.trim() || isGenerating}
                  className="px-4 py-2 bg-primary text-on-primary rounded-lg font-body-sm text-xs font-semibold hover:bg-primary/90 transition-all flex items-center gap-1.5 shadow-sm disabled:opacity-50 disabled:hover:bg-primary"
                >
                  {isGenerating ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      Thinking...
                    </>
                  ) : (
                    <>
                      Send
                      <Send className="w-3.5 h-3.5" />
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      </section>
    </div>
  );
};

export default AskAI;
