import React, { useState, useEffect, useCallback } from 'react';
import api from '../services/api';
import {
  BarChart3,
  Play,
  Download,
  CheckCircle2,
  AlertCircle,
  Clock,
  TrendingUp,
  Loader2,
  Sparkles,
  Database,
  FileCheck
} from 'lucide-react';

const Evaluation = () => {
  const [summary, setSummary] = useState({
    total_questions: 0,
    retrieval_accuracy: 0.0,
    answer_accuracy: 0.0,
    avg_latency_seconds: 0.0,
    logs: [],
    last_run_time: null
  });
  const [loading, setLoading] = useState(true);
  const [runningEval, setRunningEval] = useState(false);

  const fetchSummary = useCallback(async () => {
    try {
      setLoading(true);
      const resp = await api.get('/evaluation/summary');
      setSummary(resp.data);
    } catch (err) {
      console.error('Failed to load evaluation summary:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchSummary();
  }, [fetchSummary]);

  const handleRunEvaluation = async () => {
    try {
      setRunningEval(true);
      const resp = await api.post('/evaluation/run');
      setSummary(resp.data);
    } catch (err) {
      console.error('Evaluation run error:', err);
      alert('Evaluation failed. Please make sure documents are indexed.');
    } finally {
      setRunningEval(false);
    }
  };

  const handleExportCSV = () => {
    window.open(`${api.defaults.baseURL}/evaluation/export`, '_blank');
  };

  return (
    <div className="space-y-6 pb-16 animate-in fade-in duration-200">
      {/* Header & Benchmark Trigger */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h2 className="font-headline-lg text-2xl font-bold text-on-surface flex items-center gap-2">
            <BarChart3 className="w-6 h-6 text-primary" />
            RAG Evaluation Dashboard
          </h2>
          <p className="font-body-md text-sm text-secondary mt-0.5">
            Measure retrieval precision, cosine similarity grounding, and pipeline latency across benchmark datasets.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            onClick={handleExportCSV}
            disabled={summary.logs.length === 0}
            className="px-3.5 py-2 rounded-xl border border-outline-variant/60 dark:border-outline-variant/30 text-xs font-technical-sm font-medium text-secondary hover:text-on-surface hover:bg-surface-container transition-colors flex items-center gap-1.5 disabled:opacity-40"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export CSV</span>
          </button>

          <button
            onClick={handleRunEvaluation}
            disabled={runningEval}
            className="bg-primary text-on-primary px-4 py-2 rounded-xl text-xs font-body-sm font-medium hover:bg-primary/90 transition-all flex items-center gap-2 shadow-sm disabled:opacity-60 active:scale-[0.98]"
          >
            {runningEval ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Running Benchmark...</span>
              </>
            ) : (
              <>
                <Play className="w-3.5 h-3.5 fill-current" />
                <span>Run Evaluation</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Bento Grid Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Metric 1: Total Test Questions */}
        <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl p-5 shadow-2xs flex flex-col justify-between">
          <span className="font-technical-sm text-xs font-medium text-secondary uppercase tracking-wider">
            Test Questions
          </span>
          <div className="font-display-lg text-3xl font-bold text-on-surface my-2">
            {summary.total_questions}
          </div>
          <div className="w-full h-1 bg-surface-container-high rounded-full overflow-hidden">
            <div className="h-full bg-primary rounded-full w-full" />
          </div>
        </div>

        {/* Metric 2: Retrieval Accuracy */}
        <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl p-5 shadow-2xs flex flex-col justify-between">
          <span className="font-technical-sm text-xs font-medium text-secondary uppercase tracking-wider">
            Retrieval Accuracy
          </span>
          <div className="font-display-lg text-3xl font-bold text-on-surface my-2 flex items-baseline gap-1">
            {summary.retrieval_accuracy}
            <span className="text-sm text-secondary font-normal">%</span>
          </div>
          <div className="flex items-center gap-1.5 font-technical-sm text-xs text-emerald-600 dark:text-emerald-400">
            <TrendingUp className="w-3.5 h-3.5" />
            <span>Semantic FAISS matching</span>
          </div>
        </div>

        {/* Metric 3: Answer Quality */}
        <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl p-5 shadow-2xs flex flex-col justify-between">
          <span className="font-technical-sm text-xs font-medium text-secondary uppercase tracking-wider">
            Answer Grounding
          </span>
          <div className="font-display-lg text-3xl font-bold text-on-surface my-2 flex items-baseline gap-1">
            {summary.answer_accuracy}
            <span className="text-sm text-secondary font-normal">%</span>
          </div>
          <div className="flex items-center gap-1.5 font-technical-sm text-xs text-emerald-600 dark:text-emerald-400">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Cosine similarity index</span>
          </div>
        </div>

        {/* Metric 4: Average Latency */}
        <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-xl p-5 shadow-2xs flex flex-col justify-between">
          <span className="font-technical-sm text-xs font-medium text-secondary uppercase tracking-wider">
            Avg Latency
          </span>
          <div className="font-display-lg text-3xl font-bold text-on-surface my-2 flex items-baseline gap-1">
            {summary.avg_latency_seconds}
            <span className="text-sm text-secondary font-normal">s</span>
          </div>
          <div className="flex items-center gap-1.5 font-technical-sm text-xs text-secondary">
            <Clock className="w-3.5 h-3.5 text-primary" />
            <span>Vector + Generation time</span>
          </div>
        </div>
      </div>

      {/* Query Evaluation Log Table */}
      <div className="bg-surface-container-lowest dark:bg-surface border border-outline-variant/60 dark:border-outline-variant/30 rounded-2xl overflow-hidden shadow-2xs">
        <div className="px-5 py-4 border-b border-outline-variant/30 bg-surface-container-low/50 flex justify-between items-center">
          <h3 className="font-headline-md text-base font-semibold text-on-surface">
            Query Evaluation Log
          </h3>
          {summary.last_run_time && (
            <span className="font-technical-sm text-xs text-secondary">
              Last run: {new Date(summary.last_run_time).toLocaleTimeString()}
            </span>
          )}
        </div>

        {summary.logs.length === 0 ? (
          <div className="p-12 text-center space-y-3">
            <FileCheck className="w-10 h-10 text-outline mx-auto" />
            <h4 className="font-headline-md text-base font-semibold text-on-surface">
              No Evaluation Runs Yet
            </h4>
            <p className="font-body-sm text-xs text-secondary max-w-sm mx-auto">
              Click "Run Evaluation" above to test retrieval precision, cosine similarity, and latency across your documents.
            </p>
            <button
              onClick={handleRunEvaluation}
              disabled={runningEval}
              className="text-xs text-primary font-semibold hover:underline"
            >
              + Run Benchmark Now
            </button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse font-body-sm text-xs">
              <thead>
                <tr className="border-b border-outline-variant/40 bg-surface-container-low/60 text-secondary font-label-caps text-[11px] uppercase tracking-wider">
                  <th className="py-3 px-5 font-semibold">Test Question</th>
                  <th className="py-3 px-4 font-semibold">Expected Source</th>
                  <th className="py-3 px-4 font-semibold">Retrieved Document</th>
                  <th className="py-3 px-4 font-semibold">Similarity</th>
                  <th className="py-3 px-4 font-semibold">Latency</th>
                  <th className="py-3 px-5 text-right font-semibold">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant/20 text-on-surface">
                {summary.logs.map((log) => (
                  <tr key={log.id} className="hover:bg-surface-container-low/60 transition-colors">
                    <td className="py-3.5 px-5 font-medium max-w-xs truncate">
                      {log.question}
                    </td>
                    <td className="py-3.5 px-4 font-technical-sm text-secondary">
                      {log.expected_source || 'Any Document'}
                    </td>
                    <td className="py-3.5 px-4 font-technical-sm text-on-surface">
                      {log.retrieved_source || 'None'}
                    </td>
                    <td className="py-3.5 px-4 font-technical-sm font-semibold text-primary">
                      {log.similarity_score.toFixed(3)}
                    </td>
                    <td className="py-3.5 px-4 font-technical-sm text-secondary">
                      {log.latency_seconds}s
                    </td>
                    <td className="py-3.5 px-5 text-right">
                      {log.is_success ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-technical-sm text-[11px] font-semibold text-emerald-700 dark:text-emerald-300 bg-emerald-500/10 border border-emerald-500/20">
                          <CheckCircle2 className="w-3 h-3 text-emerald-500" />
                          PASS
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-technical-sm text-[11px] font-semibold text-amber-700 dark:text-amber-300 bg-amber-500/10 border border-amber-500/20">
                          <AlertCircle className="w-3 h-3 text-amber-500" />
                          MISMATCH
                        </span>
                      )}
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

export default Evaluation;
