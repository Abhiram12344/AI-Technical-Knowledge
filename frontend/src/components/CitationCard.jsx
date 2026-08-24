import React, { useState } from 'react';
import { FileText, ChevronDown, ChevronUp, ExternalLink } from 'lucide-react';

const CitationCard = ({ citation, onNavigateDoc }) => {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="inline-block">
      <button
        type="button"
        onClick={() => setExpanded(!expanded)}
        className="flex items-center gap-2 px-3 py-1.5 bg-surface-container-low dark:bg-surface-container border border-outline-variant/60 dark:border-outline-variant/30 rounded-lg hover:border-primary/50 transition-all text-left group shadow-2xs"
      >
        <FileText className="w-3.5 h-3.5 text-secondary group-hover:text-primary transition-colors shrink-0" />
        <span className="font-technical-sm text-xs text-on-surface font-medium max-w-[150px] truncate">
          {citation.document_name}
        </span>
        <span className="font-technical-sm text-[10px] text-outline px-1.5 py-0.5 bg-surface dark:bg-surface-container-lowest rounded border border-outline-variant/20">
          Pg {citation.page_number}
        </span>
        <span className="font-technical-sm text-[10px] text-primary bg-primary/10 px-1.5 py-0.5 rounded font-semibold">
          Sim: {citation.similarity_score.toFixed(2)}
        </span>
        {expanded ? (
          <ChevronUp className="w-3 h-3 text-secondary" />
        ) : (
          <ChevronDown className="w-3 h-3 text-secondary" />
        )}
      </button>

      {/* Expanded Snippet Popover/Card */}
      {expanded && citation.snippet && (
        <div className="mt-2 p-3 bg-surface-container-lowest dark:bg-surface-container border border-outline-variant/50 rounded-xl shadow-md text-xs font-technical-sm text-on-surface space-y-2 animate-in fade-in zoom-in-95 duration-100 max-w-md">
          <div className="flex justify-between items-center text-secondary border-b border-outline-variant/20 pb-1.5">
            <span className="font-medium text-primary">Source Excerpt (Chunk #{citation.chunk_id})</span>
            {onNavigateDoc && (
              <button
                onClick={() => onNavigateDoc(citation.document_id)}
                className="flex items-center gap-1 text-[11px] text-primary hover:underline"
              >
                Inspect Doc <ExternalLink className="w-3 h-3" />
              </button>
            )}
          </div>
          <p className="text-on-surface leading-relaxed whitespace-pre-line text-[11px] bg-surface-container-low dark:bg-surface/50 p-2 rounded-lg border border-outline-variant/20">
            "{citation.snippet}"
          </p>
        </div>
      )}
    </div>
  );
};

export default CitationCard;
