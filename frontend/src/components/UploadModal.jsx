import React, { useState, useRef } from 'react';
import api from '../services/api';
import { extractErrorMessage } from '../utils/errorHandler';
import {
  UploadCloud,
  FileText,
  CheckCircle2,
  AlertCircle,
  X,
  Loader2,
  Sparkles,
  BookOpen
} from 'lucide-react';

const STAGES = [
  { step: 1, label: 'Document uploaded', key: 'upload' },
  { step: 2, label: 'Text extracted via PyMuPDF', key: 'extract' },
  { step: 3, label: 'Creating page-aware chunks', key: 'chunk' },
  { step: 4, label: 'Generating SentenceTransformer embeddings (384-dim)', key: 'embed' },
  { step: 5, label: 'Building isolated FAISS vector index', key: 'index' },
];

const UploadModal = ({ isOpen, onClose, onUploadSuccess }) => {
  const [file, setFile] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [currentStep, setCurrentStep] = useState(0);
  const [progressPercent, setProgressPercent] = useState(0);
  const [errorMsg, setErrorMsg] = useState(null);
  const [successDoc, setSuccessDoc] = useState(null);
  const fileInputRef = useRef(null);

  if (!isOpen) return null;

  const handleFileDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      validateAndSetFile(e.dataTransfer.files[0]);
    }
  };

  const handleFileSelect = (e) => {
    if (e.target.files && e.target.files[0]) {
      validateAndSetFile(e.target.files[0]);
    }
  };

  const validateAndSetFile = (selectedFile) => {
    setErrorMsg(null);
    if (!selectedFile.name.toLowerCase().endsWith('.pdf')) {
      setErrorMsg('Please select a valid PDF document.');
      return;
    }
    if (selectedFile.size > 50 * 1024 * 1024) {
      setErrorMsg('File exceeds maximum size of 50MB.');
      return;
    }
    setFile(selectedFile);
  };

  const simulateStepProgress = async () => {
    setCurrentStep(1);
    setProgressPercent(20);
    await new Promise(r => setTimeout(r, 400));
    setCurrentStep(2);
    setProgressPercent(40);
    await new Promise(r => setTimeout(r, 500));
    setCurrentStep(3);
    setProgressPercent(65);
    await new Promise(r => setTimeout(r, 600));
    setCurrentStep(4);
    setProgressPercent(85);
  };

  const handleUpload = async () => {
    if (!file) return;

    setIsProcessing(true);
    setErrorMsg(null);
    setSuccessDoc(null);

    const formData = new FormData();
    formData.append('file', file);

    // Simulate animated timeline while backend processes
    const progressPromise = simulateStepProgress();

    try {
      const [response] = await Promise.all([
        api.post('/documents/upload', formData, {
          headers: { 'Content-Type': 'multipart/form-data' },
        }),
        progressPromise
      ]);

      setCurrentStep(5);
      setProgressPercent(100);
      setSuccessDoc(response.data.document);
      if (onUploadSuccess) onUploadSuccess(response.data.document);
    } catch (err) {
      console.error('Upload error:', err);
      const detail = extractErrorMessage(err, 'Document processing failed. Please ensure the PDF is valid.');
      setErrorMsg(detail);
      setCurrentStep(0);
    } finally {
      setIsProcessing(false);
    }
  };

  const resetState = () => {
    setFile(null);
    setIsProcessing(false);
    setCurrentStep(0);
    setProgressPercent(0);
    setErrorMsg(null);
    setSuccessDoc(null);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-xs animate-in fade-in duration-200">
      <div className="w-full max-w-lg bg-surface-container-lowest dark:bg-surface border border-outline-variant dark:border-outline-variant/30 rounded-2xl shadow-xl overflow-hidden flex flex-col">
        {/* Header */}
        <div className="px-6 py-4 border-b border-outline-variant/30 flex justify-between items-center bg-surface-container-low dark:bg-surface-container-low">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-primary/10 text-primary flex items-center justify-center">
              <UploadCloud className="w-4 h-4" />
            </div>
            <h3 className="font-headline-md text-lg font-semibold text-on-surface">
              Upload Technical Document
            </h3>
          </div>
          <button
            onClick={() => {
              resetState();
              onClose();
            }}
            disabled={isProcessing}
            className="text-secondary hover:text-on-surface p-1 rounded-lg transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-5">
          {errorMsg && (
            <div className="p-3.5 rounded-xl bg-error-container/40 border border-error/30 text-on-surface flex items-start gap-2.5 text-sm">
              <AlertCircle className="w-4 h-4 text-error shrink-0 mt-0.5" />
              <div>
                <p className="font-medium text-error">Upload Error</p>
                <p className="text-on-surface-variant text-xs mt-0.5">{errorMsg}</p>
              </div>
            </div>
          )}

          {!successDoc ? (
            <>
              {/* Dropzone */}
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setIsDragging(true);
                }}
                onDragLeave={() => setIsDragging(false)}
                onDrop={handleFileDrop}
                onClick={() => !isProcessing && fileInputRef.current?.click()}
                className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all flex flex-col items-center justify-center gap-3 ${
                  isDragging
                    ? 'border-primary bg-primary/5 scale-[0.99]'
                    : file
                    ? 'border-primary/50 bg-surface-container-low'
                    : 'border-outline-variant hover:border-primary/40 hover:bg-surface-container-low'
                }`}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf"
                  onChange={handleFileSelect}
                  className="hidden"
                />

                {file ? (
                  <div className="flex flex-col items-center gap-2">
                    <div className="w-12 h-12 rounded-xl bg-primary-container text-on-primary flex items-center justify-center shadow-sm">
                      <FileText className="w-6 h-6 text-white" />
                    </div>
                    <div>
                      <p className="font-body-md font-medium text-on-surface text-sm max-w-xs truncate">
                        {file.name}
                      </p>
                      <p className="font-technical-sm text-xs text-secondary mt-0.5">
                        {(file.size / (1024 * 1024)).toFixed(2)} MB • PDF Document
                      </p>
                    </div>
                    {!isProcessing && (
                      <span className="text-xs text-primary font-medium hover:underline mt-1">
                        Click or drop another file to change
                      </span>
                    )}
                  </div>
                ) : (
                  <>
                    <div className="w-12 h-12 rounded-xl bg-surface-container flex items-center justify-center text-outline">
                      <UploadCloud className="w-6 h-6 text-primary" />
                    </div>
                    <div>
                      <p className="font-body-md text-sm font-medium text-on-surface">
                        Drag & drop technical PDF here
                      </p>
                      <p className="font-technical-sm text-xs text-secondary mt-1">
                        PDF notes, research papers, specifications (up to 50MB)
                      </p>
                    </div>
                    <button
                      type="button"
                      className="mt-1 px-3.5 py-1.5 bg-surface border border-outline-variant/60 rounded-lg text-xs font-medium text-on-surface hover:bg-surface-container-high transition-colors"
                    >
                      Browse Local Files
                    </button>
                  </>
                )}
              </div>

              {/* Live Processing Pipeline Stepper */}
              {isProcessing && (
                <div className="space-y-3 p-4 rounded-xl bg-surface-container-low border border-outline-variant/30 animate-in fade-in duration-150">
                  <div className="flex justify-between items-center text-xs font-technical-sm">
                    <span className="font-medium text-on-surface flex items-center gap-1.5">
                      <Loader2 className="w-3.5 h-3.5 text-primary animate-spin" />
                      Processing Pipeline
                    </span>
                    <span className="text-primary font-semibold">{progressPercent}%</span>
                  </div>

                  <div className="w-full h-1.5 bg-surface-container-high rounded-full overflow-hidden">
                    <div
                      className="h-full bg-primary transition-all duration-300 rounded-full"
                      style={{ width: `${progressPercent}%` }}
                    />
                  </div>

                  <div className="space-y-1.5 pt-1">
                    {STAGES.map((s) => {
                      const isDone = currentStep > s.step;
                      const isCurrent = currentStep === s.step;
                      return (
                        <div key={s.key} className="flex items-center gap-2 text-xs">
                          {isDone ? (
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
                          ) : isCurrent ? (
                            <span className="w-3.5 h-3.5 rounded-full border-2 border-primary border-t-transparent animate-spin shrink-0" />
                          ) : (
                            <span className="w-3.5 h-3.5 rounded-full bg-outline-variant/50 shrink-0" />
                          )}
                          <span
                            className={
                              isDone
                                ? 'text-on-surface font-medium'
                                : isCurrent
                                ? 'text-primary font-semibold'
                                : 'text-on-surface-variant'
                            }
                          >
                            {s.label}
                          </span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </>
          ) : (
            /* Success State */
            <div className="p-6 text-center space-y-4">
              <div className="w-14 h-14 rounded-full bg-emerald-500/10 text-emerald-600 flex items-center justify-center mx-auto">
                <CheckCircle2 className="w-8 h-8" />
              </div>
              <div>
                <h4 className="font-headline-md text-base font-semibold text-on-surface">
                  Document Successfully Indexed
                </h4>
                <p className="font-body-sm text-xs text-on-surface-variant mt-1">
                  {successDoc.filename} is now vectorized into FAISS and ready for AI questions.
                </p>
              </div>

              <div className="grid grid-cols-2 gap-3 p-3 bg-surface-container-low rounded-xl text-left font-technical-sm text-xs">
                <div>
                  <span className="text-secondary block">Pages Extracted</span>
                  <span className="font-semibold text-on-surface text-sm">{successDoc.page_count} pages</span>
                </div>
                <div>
                  <span className="text-secondary block">Chunks Vectorized</span>
                  <span className="font-semibold text-primary text-sm">{successDoc.chunk_count} chunks</span>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Footer Actions */}
        <div className="px-6 py-4 border-t border-outline-variant/30 bg-surface-container-low/50 flex justify-end gap-3">
          {!successDoc ? (
            <>
              <button
                type="button"
                onClick={() => {
                  resetState();
                  onClose();
                }}
                disabled={isProcessing}
                className="px-4 py-2 rounded-lg font-body-sm text-sm font-medium text-secondary hover:text-on-surface hover:bg-surface-container transition-colors disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleUpload}
                disabled={!file || isProcessing}
                className="px-5 py-2 rounded-lg font-body-sm text-sm font-medium bg-primary text-on-primary hover:bg-primary/90 transition-colors flex items-center gap-2 shadow-sm disabled:opacity-50"
              >
                {isProcessing ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Processing...
                  </>
                ) : (
                  <>
                    <UploadCloud className="w-4 h-4" />
                    Upload & Index
                  </>
                )}
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={() => {
                resetState();
                onClose();
              }}
              className="px-5 py-2 rounded-lg font-body-sm text-sm font-medium bg-primary text-on-primary hover:bg-primary/90 transition-colors"
            >
              Done
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

export default UploadModal;
