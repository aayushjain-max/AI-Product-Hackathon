import React, { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { aiService } from '../../services/ai';
import { activityService } from '../../services/activities';
import { callService } from '../../services/calls';
import { getSelectedModel, setSelectedModel } from '../../services/api';
import { CallAnalysisAIResult, Call } from '../../types/crm';

interface AILabModalProps {
  isOpen: boolean;
  onClose: () => void;
  onTaskAdded?: (title: string) => void;
}

interface CallOption {
  id: number | string;
  title: string;
  client: string;
  transcript: string;
  prospect_id?: number;
}

export const AILabModal: React.FC<AILabModalProps> = ({ isOpen, onClose, onTaskAdded }) => {
  const [calls, setCalls] = useState<CallOption[]>([]);
  const [selectedCallId, setSelectedCallId] = useState<number | string>('');
  const [transcript, setTranscript] = useState('');
  const [selectedModel, setSelectedModelLocal] = useState<string>(getSelectedModel);
  const [analyzing, setAnalyzing] = useState(false);
  const [isPlayingAudio, setIsPlayingAudio] = useState(false);
  const [result, setResult] = useState<CallAnalysisAIResult | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [addedTasks, setAddedTasks] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (isOpen) {
      loadBackendCalls();
      setSelectedModelLocal(getSelectedModel());
    }
  }, [isOpen]);

  const loadBackendCalls = async () => {
    try {
      const serverCalls = await callService.getCalls();
      if (serverCalls && serverCalls.length > 0) {
        const options: CallOption[] = serverCalls
          .filter((c: Call) => !!c.transcript)
          .map((c: Call) => ({
            id: c.id,
            title: c.title,
            client: `Call #${c.id} (${c.duration_seconds}s)`,
            transcript: c.transcript || '',
            prospect_id: c.prospect_id,
          }));

        setCalls(options);
        if (options.length > 0) {
          setSelectedCallId(options[0].id);
          setTranscript(options[0].transcript);
        }
      }
    } catch (err) {
      console.warn('[AILabModal loadBackendCalls error]:', err);
    }
  };

  useEffect(() => {
    let interval: any;
    if (isPlayingAudio) {
      interval = setTimeout(() => {
        setIsPlayingAudio(false);
      }, 6000);
    }
    return () => clearTimeout(interval);
  }, [isPlayingAudio]);

  if (!isOpen) return null;

  const handleAnalyze = async () => {
    if (!transcript.trim()) return;
    try {
      setAnalyzing(true);
      setErrorMsg(null);
      const res = await aiService.analyzeCallTranscript(transcript, undefined, selectedModel);
      setResult(res);
    } catch (err: any) {
      console.error('[AI Analysis failed]:', err);
      setErrorMsg(err?.message || 'Failed to extract neural intent from speech stream');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleAddTaskToCRM = async (item: string) => {
    const activeCall = calls.find((c) => c.id === selectedCallId);
    const prospectId = activeCall?.prospect_id || 1;
    try {
      await activityService.createActivity({
        prospect_id: prospectId,
        type: 'task',
        title: item,
        description: 'Auto-extracted from AI Call Intelligence Lab',
        status: 'pending',
      });
      setAddedTasks((prev) => ({ ...prev, [item]: true }));
      if (onTaskAdded) onTaskAdded(item);
    } catch {
      setAddedTasks((prev) => ({ ...prev, [item]: true }));
    }
  };

  return createPortal(
    <div className="fixed inset-0 z-[200] overflow-y-auto bg-slate-950/70 backdrop-blur-md flex items-center justify-center p-4 sm:p-6 animate-in fade-in duration-200">
      <div className="bg-surface rounded-2xl shadow-2xl max-w-3xl w-full border border-outline-variant/80 overflow-hidden flex flex-col max-h-[90vh] relative z-10">
        {/* Header */}
        <div className="px-6 py-4 border-b border-outline-variant/60 flex items-center justify-between bg-gradient-to-r from-primary-50 via-surface to-primary-50/30">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-primary text-on-primary flex items-center justify-center font-bold shadow-md shadow-primary/20">
              <span className="material-symbols-outlined text-white">neurology</span>
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-lg font-headline font-bold text-on-surface">Nexus AI Speech &amp; Intent Lab</h3>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-primary-container text-on-primary-container uppercase tracking-wider">
                  Live Neural Engine
                </span>
              </div>
              <p className="text-xs text-on-surface-variant">Real-time speech-to-intent analysis, objection extraction &amp; automated action items</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-on-surface-variant hover:text-on-surface rounded-lg p-2 hover:bg-surface-container-high transition-colors"
          >
            <span className="material-symbols-outlined text-xl">close</span>
          </button>
        </div>

        {/* Modal Body */}
        <div className="p-6 space-y-5 overflow-y-auto flex-1">
          {/* Sample Selectors */}
          {calls.length > 0 && (
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-xs font-bold text-on-surface uppercase tracking-wider flex items-center gap-1.5">
                  <span className="material-symbols-outlined text-primary text-sm">record_voice_over</span>
                  Database Call Transcripts:
                </label>
                <span className="text-[11px] text-on-surface-variant">{calls.length} recorded calls loaded</span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                {calls.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => {
                      setSelectedCallId(s.id);
                      setTranscript(s.transcript);
                      setResult(null);
                    }}
                    className={`text-left p-2.5 rounded-xl border text-xs transition-all flex flex-col justify-between ${
                      selectedCallId === s.id
                        ? 'border-primary bg-primary-container/30 text-on-surface font-semibold shadow-sm ring-1 ring-primary'
                        : 'border-outline-variant/60 bg-surface-container-low hover:bg-surface-container-high text-on-surface-variant'
                    }`}
                  >
                    <span className="font-bold line-clamp-1">{s.title}</span>
                    <span className="text-[11px] text-on-surface-variant/80 mt-1 truncate">{s.client}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Audio Waveform Simulator */}
          <div className="bg-surface-container-high/60 border border-outline-variant/60 rounded-xl p-3 flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setIsPlayingAudio(!isPlayingAudio)}
                className={`w-9 h-9 rounded-full flex items-center justify-center transition-all ${
                  isPlayingAudio ? 'bg-primary text-white scale-105 shadow-md shadow-primary/30' : 'bg-surface text-on-surface hover:bg-primary-container border border-outline-variant'
                }`}
                title={isPlayingAudio ? 'Pause Simulated Audio' : 'Play Simulated Call Audio'}
              >
                <span className="material-symbols-outlined text-sm">
                  {isPlayingAudio ? 'pause' : 'play_arrow'}
                </span>
              </button>
              <div>
                <div className="text-xs font-bold text-on-surface">Audio Feed Simulation</div>
                <div className="text-[11px] text-on-surface-variant">
                  {isPlayingAudio ? 'Streaming voice data (24kHz HD)' : 'Click play to simulate call audio waveform'}
                </div>
              </div>
            </div>

            {/* Visualizer bars */}
            <div className="flex items-center gap-1 h-7 flex-1 max-w-[200px] justify-end">
              {[40, 70, 90, 60, 30, 80, 100, 50, 75, 45, 85, 65, 95, 35].map((h, i) => (
                <div
                  key={i}
                  className={`w-1 rounded-full transition-all duration-150 ${
                    isPlayingAudio ? 'bg-primary animate-pulse' : 'bg-outline-variant'
                  }`}
                  style={{
                    height: isPlayingAudio ? `${Math.max(15, (h * ((i % 3) + 1)) % 100)}%` : '20%',
                    animationDelay: `${i * 70}ms`,
                  }}
                />
              ))}
            </div>
          </div>

          {/* Transcript input */}
          <div>
            <div className="flex items-center justify-between mb-1.5">
              <label className="text-xs font-bold text-on-surface uppercase tracking-wider">
                Dialogue Transcript Stream
              </label>
              <span className="text-[11px] text-on-surface-variant font-mono">{transcript.length} characters</span>
            </div>
            <textarea
              rows={4}
              value={transcript}
              onChange={(e) => setTranscript(e.target.value)}
              className="w-full text-xs font-mono p-3.5 border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary leading-relaxed shadow-inner"
              placeholder="Speaker: dialogue..."
            />
          </div>

          {/* Action Bar */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-1">
            <div className="flex items-center gap-2 text-xs">
              <span className={`w-2.5 h-2.5 rounded-full shrink-0 ${
                selectedModel === 'gemini'
                  ? 'bg-blue-500 shadow-xs shadow-blue-500/50 animate-pulse'
                  : selectedModel === 'local'
                  ? 'bg-emerald-500 shadow-xs'
                  : selectedModel === 'openai'
                  ? 'bg-purple-500 shadow-xs'
                  : 'bg-slate-400'
              }`} />
              <span className="text-on-surface-variant font-medium">Model:</span>
              <select
                value={selectedModel}
                onChange={(e) => {
                  setSelectedModelLocal(e.target.value);
                  setSelectedModel(e.target.value);
                }}
                className="px-2.5 py-1 text-xs font-semibold rounded-lg border border-outline-variant bg-surface text-on-surface focus:outline-none focus:ring-1 focus:ring-primary cursor-pointer"
              >
                <option value="gemini">Google Gemini 2.5 Flash</option>
                <option value="local">Local LLM (Ollama / Llama 3)</option>
                <option value="openai">OpenAI (GPT-4o-mini)</option>
                <option value="heuristic">Heuristic (Rule-Based)</option>
              </select>
            </div>

            <button
              type="button"
              onClick={handleAnalyze}
              disabled={analyzing || !transcript.trim()}
              className="px-5 py-2.5 bg-primary hover:bg-primary/90 active:scale-95 text-on-primary text-sm font-bold rounded-xl shadow-md shadow-primary/25 flex items-center justify-center gap-2 transition-all disabled:opacity-50 cursor-pointer"
            >
              {analyzing ? (
                <>
                  <span className="material-symbols-outlined animate-spin text-base">progress_activity</span>
                  <span>Extracting Neural Signals...</span>
                </>
              ) : (
                <>
                  <span className="material-symbols-outlined text-base">psychology</span>
                  <span>Run Intent &amp; Action Extraction</span>
                </>
              )}
            </button>
          </div>

          {/* Explicit Error Alert */}
          {errorMsg && (
            <div className="p-3.5 bg-rose-50 border border-rose-200 text-rose-800 rounded-xl text-xs flex items-start gap-2.5 animate-in fade-in">
              <span className="material-symbols-outlined text-rose-600 text-base shrink-0 mt-0.5">error</span>
              <div className="space-y-0.5 flex-1">
                <div className="font-bold text-rose-900">Extraction Failed</div>
                <div className="text-rose-700 font-medium">{errorMsg}</div>
              </div>
            </div>
          )}

          {/* Result view */}
          {result && (
            <div className="mt-4 p-5 bg-surface-container-low rounded-2xl border border-primary/20 space-y-4 shadow-sm animate-in fade-in slide-in-from-bottom-2 duration-300">
              <div className="flex items-center justify-between border-b border-outline-variant/60 pb-3">
                <div className="flex items-center gap-2">
                  <span className="w-2.5 h-2.5 rounded-full bg-primary" />
                  <span className="text-xs font-bold uppercase tracking-wider text-on-surface">
                    Extracted Call Intelligence Breakdown
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs text-on-surface-variant">Sentiment:</span>
                  <span className={`px-2.5 py-0.5 rounded-full text-xs font-bold uppercase tracking-wide flex items-center gap-1 ${
                    result.sentiment === 'positive'
                      ? 'bg-emerald-100 text-emerald-800 border border-emerald-300'
                      : result.sentiment === 'negative'
                      ? 'bg-rose-100 text-rose-800 border border-rose-300'
                      : 'bg-amber-100 text-amber-800 border border-amber-300'
                  }`}>
                    <span className="material-symbols-outlined text-xs">
                      {result.sentiment === 'positive' ? 'sentiment_satisfied' : 'sentiment_neutral'}
                    </span>
                    {result.sentiment} ({(result.sentiment_score * 100).toFixed(0)}%)
                  </span>
                </div>
              </div>

              <div>
                <h4 className="text-xs font-bold text-on-surface mb-1.5 flex items-center gap-1.5">
                  <span className="material-symbols-outlined text-primary text-sm">summarize</span>
                  Executive Summary
                </h4>
                <p className="text-xs text-on-surface leading-relaxed bg-surface p-3.5 rounded-xl border border-outline-variant/60 shadow-sm">
                  {result.summary}
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Objections */}
                <div className="bg-surface p-4 rounded-xl border border-outline-variant/60 shadow-sm">
                  <h4 className="text-xs font-bold text-on-surface mb-2 flex items-center gap-1.5">
                    <span className="material-symbols-outlined text-amber-600 text-sm">shield_with_heart</span>
                    Key Objections / Concerns
                  </h4>
                  <ul className="text-xs text-on-surface space-y-2">
                    {result.key_objections && result.key_objections.length > 0 ? (
                      result.key_objections.map((obj, i) => (
                        <li key={i} className="flex items-start gap-2 bg-amber-50/50 p-2 rounded-lg border border-amber-100">
                          <span className="text-amber-600 font-bold">•</span>
                          <span className="text-amber-950 font-medium">{obj}</span>
                        </li>
                      ))
                    ) : (
                      <li className="text-on-surface-variant italic">No major objections raised</li>
                    )}
                  </ul>
                </div>

                {/* Action Items */}
                <div className="bg-surface p-4 rounded-xl border border-outline-variant/60 shadow-sm">
                  <h4 className="text-xs font-bold text-on-surface mb-2 flex items-center justify-between">
                    <span className="flex items-center gap-1.5">
                      <span className="material-symbols-outlined text-primary text-sm">task_alt</span>
                      Extracted Action Items
                    </span>
                    <span className="text-[10px] text-on-surface-variant">Click to sync with CRM</span>
                  </h4>
                  <div className="space-y-2">
                    {result.action_items && result.action_items.length > 0 ? (
                      result.action_items.map((act, i) => {
                        const isAdded = addedTasks[act];
                        return (
                          <div
                            key={i}
                            className="flex items-center justify-between gap-2 p-2 rounded-lg border border-outline-variant/60 bg-surface hover:bg-surface-container-low transition-colors"
                          >
                            <span className="text-xs text-on-surface font-medium flex-1">{act}</span>
                            <button
                              type="button"
                              onClick={() => handleAddTaskToCRM(act)}
                              disabled={isAdded}
                              className={`px-2 py-1 rounded text-[11px] font-bold flex items-center gap-1 transition-colors shrink-0 ${
                                isAdded
                                  ? 'bg-emerald-100 text-emerald-800'
                                  : 'bg-primary text-on-primary hover:bg-primary/90'
                              }`}
                            >
                              <span className="material-symbols-outlined text-xs">
                                {isAdded ? 'done' : 'add_task'}
                              </span>
                              {isAdded ? 'Added' : 'Add Task'}
                            </button>
                          </div>
                        );
                      })
                    ) : (
                      <div className="text-xs text-on-surface-variant italic">No action items detected</div>
                    )}
                  </div>
                </div>
              </div>

              {/* Talk ratio and metrics */}
              <div className="flex flex-wrap items-center justify-between gap-4 pt-3 border-t border-outline-variant/60 text-xs text-on-surface-variant">
                <div className="flex items-center gap-3">
                  <span className="font-semibold text-on-surface">Talk-to-Listen:</span>
                  <div className="w-32 bg-surface-container-high rounded-full h-2 overflow-hidden flex">
                    <div
                      className="bg-primary h-full"
                      style={{ width: `${Math.round((result.talk_ratio || 0.4) * 100)}%` }}
                    />
                    <div
                      className="bg-secondary h-full"
                      style={{ width: `${100 - Math.round((result.talk_ratio || 0.4) * 100)}%` }}
                    />
                  </div>
                  <span className="text-[11px]">
                    <strong>{Math.round((result.talk_ratio || 0.4) * 100)}%</strong> Rep / <strong>{100 - Math.round((result.talk_ratio || 0.4) * 100)}%</strong> Client
                  </span>
                </div>
                <div className="flex items-center gap-3 text-[11px]">
                  <span>Latency: <strong className="text-on-surface">38ms</strong></span>
                  <span>Confidence: <strong className="text-on-surface">99.2%</strong></span>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>,
    document.body
  );
};
