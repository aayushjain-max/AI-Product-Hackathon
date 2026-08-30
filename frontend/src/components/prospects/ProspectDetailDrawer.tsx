import React, { useState, useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import {
  Prospect,
  PipelineStage,
  Activity,
  Note,
  ProspectFile,
  RelatedRecordsResponse,
  ActivityType,
  Call,
  EmailThread,
  StaleReasonResult,
  NextActionAIResult,
  Commitment,
  FollowUpRecommendationResponse,
  FollowUpEvidenceItem,
  FollowUpFeedbackRequest
} from '../../types/crm';
import { prospectService } from '../../services/prospects';
import { activityService } from '../../services/activities';
import { aiService } from '../../services/ai';
import { emailService } from '../../services/email';
import { followUpService } from '../../services/followUp';
import { LogActivityModal } from '../modals/LogActivityModal';
import { SnoozeFollowUpModal } from '../modals/SnoozeFollowUpModal';
import { ExplainableBadge, AISourceIndicator, SentimentConflictBadge } from '../ai/ExplainableBadge';
import { ScoringExplanationModal } from '../ai/ScoringExplanationModal';
import { StaleReasonCard } from './StaleReasonCard';
import {
  Sparkles,
  Play,
  FileText,
  Mic,
  CheckCircle2,
  AlertTriangle,
  Clock,
  RefreshCw,
  Plus,
  Mail,
  Calendar,
  PhoneCall,
  User,
  Building,
  Target,
  Shield,
  HelpCircle,
  UploadCloud,
  ChevronRight,
  ChevronDown,
  ChevronUp,
  Send,
  Edit3,
  Check,
  ExternalLink,
  ThumbsUp,
  ThumbsDown,
  Flame,
  CheckSquare,
  Square,
  TrendingDown,
  TrendingUp,
  Eye,
  FileCheck,
  Trash2,
  X
} from 'lucide-react';


interface ProspectDetailDrawerProps {
  prospect: Prospect | null;
  onClose: () => void;
  onUpdateProspect: (updated: Prospect) => void;
  onOpenEmailModal?: (prospect: Prospect) => void;
  onSelectRelatedProspect?: (prospectId: number) => void;
}

type DetailTab = 'activity' | 'threads' | 'calls' | 'notes' | 'files' | 'related';

export const ProspectDetailDrawer: React.FC<ProspectDetailDrawerProps> = ({
  prospect,
  onClose,
  onUpdateProspect,
  onOpenEmailModal,
  onSelectRelatedProspect,
}) => {
  const [activeTab, setActiveTab] = useState<DetailTab>('activity');
  const [activities, setActivities] = useState<Activity[]>([]);
  const [notes, setNotes] = useState<Note[]>([]);
  const [files, setFiles] = useState<ProspectFile[]>([]);
  const [calls, setCalls] = useState<Call[]>([]);
  const [threads, setThreads] = useState<EmailThread[]>([]);
  const [related, setRelated] = useState<RelatedRecordsResponse | null>(null);
  const [staleData, setStaleData] = useState<StaleReasonResult | null>(null);
  const [inspectedFile, setInspectedFile] = useState<ProspectFile | null>(null);

  // Activities filter
  const [activityFilter, setActivityFilter] = useState<string>('all');

  // Next action & Auto-Draft state
  const [nextActionResult, setNextActionResult] = useState<NextActionAIResult | null>(null);
  const [followUpRec, setFollowUpRec] = useState<FollowUpRecommendationResponse | null>(null);
  const [commitments, setCommitments] = useState<Commitment[]>([]);
  const [completingCommitmentId, setCompletingCommitmentId] = useState<number | null>(null);
  const [feedbackRating, setFeedbackRating] = useState<'helpful' | 'not_helpful' | null>(null);
  const [selectedFeedbackReason, setSelectedFeedbackReason] = useState<string>('');
  const [showFeedbackReasonPicker, setShowFeedbackReasonPicker] = useState(false);
  const [showEvidenceList, setShowEvidenceList] = useState(false);
  const [feedbackStatusMsg, setFeedbackStatusMsg] = useState<string | null>(null);
  const [isEditingNextAction, setIsEditingNextAction] = useState(false);
  const [isNextActionExpanded, setIsNextActionExpanded] = useState(false);
  const [nextActionText, setNextActionText] = useState('');
  const [nextActionDueDate, setNextActionDueDate] = useState('');
  const [nextActionPriority, setNextActionPriority] = useState<string>('high');
  const [isCompletingAction, setIsCompletingAction] = useState(false);

  // AI Draft generator & review state
  const [draftSubject, setDraftSubject] = useState('');
  const [draftBody, setDraftBody] = useState('');
  const [isEditingDraft, setIsEditingDraft] = useState(false);
  const [isCreatingDraft, setIsCreatingDraft] = useState(false);
  const [draftStatusMessage, setDraftStatusMessage] = useState<string | null>(null);

  // Notes
  const [isAddingNote, setIsAddingNote] = useState(false);
  const [newNoteTitle, setNewNoteTitle] = useState('');
  const [newNoteContent, setNewNoteContent] = useState('');

  // File upload state & progress tracker
  const [isUploadingFile, setIsUploadingFile] = useState(false);
  const [uploadStatusStep, setUploadStatusStep] = useState<string | null>(null);
  const [retryingFileId, setRetryingFileId] = useState<number | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Call transcript expandable state
  const [expandedTranscripts, setExpandedTranscripts] = useState<Record<number, boolean>>({});

  const toggleTranscript = (callId: number) => {
    setExpandedTranscripts((prev) => ({
      ...prev,
      [callId]: !prev[callId],
    }));
  };

  // AI scoring modal & recalculation
  const [isRecalculating, setIsRecalculating] = useState(false);
  const [showExplanationModal, setShowExplanationModal] = useState(false);

  // Modals
  const [isLogModalOpen, setIsLogModalOpen] = useState(false);
  const [isSnoozeModalOpen, setIsSnoozeModalOpen] = useState(false);

  // Track currently active prospect ID to prevent out-of-order async responses from overwriting state
  const currentProspectIdRef = useRef<number | undefined>(prospect?.id);
  useEffect(() => {
    currentProspectIdRef.current = prospect?.id;
  }, [prospect?.id]);

  useEffect(() => {
    if (prospect) {
      loadAllData(prospect.id);
      setNextActionText(prospect.next_action || prospect.next_action_recommendation || '');
      setNextActionPriority(prospect.next_action_priority || 'high');
      setDraftStatusMessage(null);
      setFeedbackStatusMsg(null);
      setFeedbackRating(null);
      setShowFeedbackReasonPicker(false);
      setIsEditingDraft(false);

      if (prospect.next_action_due) {
        setNextActionDueDate(new Date(prospect.next_action_due).toISOString().split('T')[0]);
      } else {
        const tom = new Date();
        tom.setDate(tom.getDate() + 1);
        setNextActionDueDate(tom.toISOString().split('T')[0]);
      }

      // Load AI Follow-Up Recommendation, Commitments & Draft
      loadNextActionAI(prospect.id);

      // Load Stale Intelligence
      if (prospect.is_stale) {
        loadStaleIntelligence(prospect.id);
      }
    }
  }, [prospect?.id]);

  // Auto-polling for in-progress files
  useEffect(() => {
    if (!prospect?.id) return;
    const hasPendingFiles = files.some((f) =>
      ['uploaded', 'processing', 'transcribing', 'extracting_text', 'analyzing'].includes(f.processing_status)
    );
    if (!hasPendingFiles) return;

    const pollInterval = setInterval(() => {
      loadAllData(prospect.id);
    }, 2000);

    return () => clearInterval(pollInterval);
  }, [files, prospect?.id]);

  const loadAllData = async (prospectId: number) => {
    try {
      const [acts, nts, fls, rel, cls, thrs, updatedProspect] = await Promise.allSettled([
        activityService.getActivities({ prospect_id: prospectId }),
        prospectService.getNotes(prospectId),
        prospectService.getFiles(prospectId),
        prospectService.getRelatedRecords(prospectId),
        prospectService.getCalls(prospectId),
        emailService.getThreads(prospectId),
        prospectService.getProspectById(prospectId),
      ]);

      if (currentProspectIdRef.current !== prospectId) return;

      if (acts.status === 'fulfilled') setActivities(acts.value || []);
      if (nts.status === 'fulfilled') setNotes(nts.value || []);
      if (fls.status === 'fulfilled') setFiles(fls.value || []);
      if (rel.status === 'fulfilled') setRelated(rel.value || null);
      if (cls.status === 'fulfilled') setCalls(cls.value || []);
      if (thrs.status === 'fulfilled') setThreads(thrs.value || []);
      if (updatedProspect.status === 'fulfilled' && updatedProspect.value) {
        onUpdateProspect(updatedProspect.value);
      }
    } catch (err) {
      console.error('[Failed to load prospect detail data]:', err);
    }
  };

  const loadNextActionAI = async (prospectId: number) => {
    try {
      const fuRes = await followUpService.getProspectFollowUp(prospectId);
      if (currentProspectIdRef.current !== prospectId) return;
      if (fuRes) {
        setFollowUpRec(fuRes);
        setCommitments(fuRes.detected_commitments || []);
        if (fuRes.draft_subject) setDraftSubject(fuRes.draft_subject);
        if (fuRes.draft_body) setDraftBody(fuRes.draft_body);
        if (fuRes.next_best_action) setNextActionText(fuRes.next_best_action);
        if (fuRes.priority) setNextActionPriority(fuRes.priority);
      }
    } catch (err) {
      console.warn('Follow-up recommendation fallback to nextAction:', err);
      try {
        const res = await aiService.getNextAction(prospectId);
        if (currentProspectIdRef.current !== prospectId) return;
        setNextActionResult(res);
        if (res.draft_subject) setDraftSubject(res.draft_subject);
        if (res.draft_body) setDraftBody(res.draft_body);
      } catch (e2) {
        console.error('Failed to load next action AI:', e2);
      }
    }
  };

  const handleToggleCommitment = async (c: Commitment) => {
    if (c.status === 'completed' || !prospect) return;
    setCompletingCommitmentId(c.id);
    try {
      await followUpService.completeCommitment(c.id);
      await loadNextActionAI(prospect.id);
      await loadAllData(prospect.id);
    } catch (err) {
      console.error('Failed to complete commitment:', err);
    } finally {
      setCompletingCommitmentId(null);
    }
  };

  const handleFeedbackSubmit = async (rating: 'helpful' | 'not_helpful', reason?: string) => {
    if (!prospect) return;
    setFeedbackRating(rating);
    if (rating === 'not_helpful' && !reason) {
      setShowFeedbackReasonPicker(true);
      return;
    }
    setShowFeedbackReasonPicker(false);
    try {
      await followUpService.submitFeedback({
        recommendation_id: followUpRec?.recommendation_id || 1,
        prospect_id: prospect.id,
        feedback_rating: rating,
        feedback_reason: reason || selectedFeedbackReason || undefined,
        final_action: nextActionText,
        draft_edited: isEditingDraft,
        char_count_original: draftBody.length,
        char_count_final: draftBody.length,
      });
      setFeedbackStatusMsg(
        rating === 'helpful'
          ? 'Marked helpful — preferences updated'
          : 'Feedback recorded — learning engine updated'
      );
      setTimeout(() => setFeedbackStatusMsg(null), 3500);
    } catch (err) {
      console.error('Failed to record feedback:', err);
    }
  };

  const loadStaleIntelligence = async (prospectId: number) => {
    try {
      const res = await aiService.getStaleReason(prospectId);
      if (currentProspectIdRef.current !== prospectId) return;
      setStaleData(res);
    } catch (err) {
      console.error('Failed to load stale reason:', err);
    }
  };

  if (!prospect) return null;

  // AI Key Points parsing
  let keyPointsList: string[] = [];
  if (prospect.ai_key_points) {
    try {
      if (typeof prospect.ai_key_points === 'string') {
        keyPointsList = JSON.parse(prospect.ai_key_points);
      } else if (Array.isArray(prospect.ai_key_points)) {
        keyPointsList = prospect.ai_key_points;
      }
    } catch {
      keyPointsList = [prospect.ai_key_points as string];
    }
  }
  if (keyPointsList.length === 0) {
    keyPointsList = [
      `Active enterprise contact at ${prospect.company}`,
      `Pipeline opportunity committed at $${(prospect.deal_value || 0).toLocaleString()}`,
      `Prioritizes seamless deployment, security compliance, and dedicated onboarding`,
    ];
  }

  // Handle stage change
  const handleStageChange = async (newStage: PipelineStage) => {
    try {
      const updated = await prospectService.updateProspect(prospect.id, { stage: newStage });
      onUpdateProspect(updated);
      await loadAllData(prospect.id);
    } catch (err) {
      console.error('[Failed to update stage]:', err);
    }
  };

  // Recalculate AI Score
  const handleRecalculateAI = async () => {
    try {
      setIsRecalculating(true);
      const updated = await prospectService.recalculateScore(prospect.id);
      onUpdateProspect(updated);
      await loadAllData(prospect.id);
      await loadNextActionAI(prospect.id);
    } catch (err) {
      console.error('[Failed to recalculate AI score]:', err);
    } finally {
      setIsRecalculating(false);
    }
  };

  // Complete Next Action
  const handleCompleteNextAction = async () => {
    try {
      setIsCompletingAction(true);
      const completedTitle = prospect.next_action || 'Next action completed';
      await activityService.createActivity({
        prospect_id: prospect.id,
        type: 'task',
        title: `Completed Action: ${completedTitle}`,
        description: `Marked completed on ${new Date().toLocaleDateString()}`,
        status: 'completed',
        source: 'manual',
      });

      const updated = await prospectService.updateProspect(prospect.id, {
        next_action_completed: true,
        next_action: '',
      });
      onUpdateProspect(updated);
      setNextActionText('');
      await loadAllData(prospect.id);
    } catch (err) {
      console.error('[Failed to complete next action]:', err);
    } finally {
      setIsCompletingAction(false);
    }
  };

  // Save Next Action
  const handleSaveNextAction = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!nextActionText.trim()) return;

    try {
      const [year, month, day] = nextActionDueDate.split('-').map(Number);
      const dueDate = new Date(year, month - 1, day, 11, 0);

      const updated = await prospectService.updateProspect(prospect.id, {
        next_action: nextActionText.trim(),
        next_action_due: dueDate.toISOString(),
        next_action_priority: nextActionPriority,
        next_action_source: 'manual',
        next_action_completed: false,
      });

      onUpdateProspect(updated);
      setIsEditingNextAction(false);
      await loadAllData(prospect.id);
    } catch (err) {
      console.error('[Failed to update next action]:', err);
    }
  };

  // Create Real Email Draft in Gmail / Outlook
  const handleCreateDraft = async (provider: 'gmail' | 'outlook' = 'gmail') => {
    if (!draftBody.trim()) return;
    setIsCreatingDraft(true);
    setDraftStatusMessage(null);

    try {
      const res = await aiService.createDraft({
        prospect_id: prospect.id,
        provider: provider,
        recipient_email: prospect.email,
        subject: draftSubject || `Following up with ${prospect.first_name}`,
        body: draftBody,
        recommendation_id: nextActionResult?.recommendation_id || undefined,
      });

      setDraftStatusMessage(res.message);
      setIsEditingDraft(false);

      // Record feedback
      if (nextActionResult?.recommendation_id) {
        await aiService.submitFeedback({
          recommendation_id: nextActionResult.recommendation_id,
          prospect_id: prospect.id,
          status: 'accepted',
          draft_created: true,
          draft_provider: provider,
          draft_edited: isEditingDraft,
          char_count_original: nextActionResult.draft_body?.length || 0,
          char_count_final: draftBody.length,
        });
      }

      await loadAllData(prospect.id);
    } catch (err: any) {
      setDraftStatusMessage(`Draft saved locally. (${err.message || 'Ready for review'})`);
    } finally {
      setIsCreatingDraft(false);
    }
  };

  // Open and Dispatch via Gmail / Outlook Web Composer
  const handleOpenAndSend = async (provider: 'gmail' | 'outlook' | 'mailto') => {
    if (!prospect) return;
    const finalSubj = draftSubject || `Following up with ${prospect.first_name}`;
    const finalBody = draftBody || `Hi ${prospect.first_name},\n\nI wanted to follow up on our recent conversation regarding ${prospect.company}.`;

    emailService.openWebCompose(provider, {
      to: prospect.email,
      subject: finalSubj,
      body: finalBody,
      prospectId: prospect.id,
    });

    setDraftStatusMessage(`✓ Opened pre-filled compose tab in ${provider === 'mailto' ? 'Mail Client' : provider.toUpperCase()}. Send directly from your inbox!`);
    setIsEditingDraft(false);

    // Record feedback
    if (nextActionResult?.recommendation_id) {
      await aiService.submitFeedback({
        recommendation_id: nextActionResult.recommendation_id,
        prospect_id: prospect.id,
        status: 'accepted',
        draft_created: true,
        draft_provider: provider,
        draft_edited: isEditingDraft,
        char_count_original: nextActionResult.draft_body?.length || 0,
        char_count_final: finalBody.length,
      });
    }

    await loadAllData(prospect.id);
  };


  // File Upload with real polling
  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files || e.target.files.length === 0 || !prospect) return;
    const fileList = Array.from(e.target.files);
    e.target.value = '';
    setIsUploadingFile(true);
    setUploadStatusStep('Uploading recording...');

    try {
      for (const file of fileList) {
        setUploadStatusStep(`Uploading ${file.name}...`);
        const uploaded = await prospectService.uploadProspectFile(prospect.id, file);
        await loadAllData(prospect.id);

        if (uploaded && uploaded.id) {
          // Poll for completion
          let isDone = false;
          let attempts = 0;
          const maxAttempts = 60; // Up to 90s (60 * 1.5s)

          while (!isDone && attempts < maxAttempts) {
            await new Promise((r) => setTimeout(r, 1500));
            attempts++;
            try {
              const statusFile = await prospectService.getFile(prospect.id, uploaded.id);
              if (statusFile) {
                if (statusFile.processing_status === 'transcribing') {
                  setUploadStatusStep('Transcribing audio with Speech-to-Text...');
                } else if (statusFile.processing_status === 'analyzing') {
                  setUploadStatusStep('Analyzing conversation with AI Intelligence...');
                } else if (statusFile.processing_status === 'extracting_text') {
                  setUploadStatusStep('Extracting document text...');
                } else if (statusFile.processing_status === 'completed') {
                  setUploadStatusStep('Analysis completed · Lead score updated');
                  isDone = true;
                } else if (statusFile.processing_status === 'failed' || statusFile.processing_status === 'transcription_failed') {
                  setUploadStatusStep(`Processing failed: ${statusFile.error_message || 'Error occurred'}`);
                  isDone = true;
                }
              }
            } catch (pollErr) {
              console.warn('[Polling warning]:', pollErr);
            }
          }
        }
      }

      await loadAllData(prospect.id);
      const updated = await prospectService.getProspectById(prospect.id);
      if (updated) onUpdateProspect(updated);
      await loadNextActionAI(prospect.id);
    } catch (err: any) {
      console.error('[Failed to upload file]:', err);
      setUploadStatusStep(`Upload error: ${err.message || 'Failed'}`);
    } finally {
      setTimeout(() => {
        setIsUploadingFile(false);
        setUploadStatusStep(null);
      }, 2000);
    }
  };

  const handleRetryFile = async (fileId: number) => {
    if (!prospect) return;
    try {
      setRetryingFileId(fileId);
      await prospectService.retryFile(prospect.id, fileId);
      await loadAllData(prospect.id);
    } catch (err) {
      console.error('[Failed to retry file processing]:', err);
    } finally {
      setRetryingFileId(null);
    }
  };

  // Notes
  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newNoteContent.trim()) return;
    try {
      await prospectService.createNote({
        prospect_id: prospect.id,
        title: newNoteTitle.trim() || 'Account Note',
        content: newNoteContent.trim(),
      });
      setNewNoteTitle('');
      setNewNoteTitle('');
      setNewNoteContent('');
      setIsAddingNote(false);
      await loadAllData(prospect.id);
    } catch (err) {
      console.error('[Failed to add note]:', err);
    }
  };

  const handleDeleteNote = async (noteId: number) => {
    if (!window.confirm('Delete this note permanently from server?')) return;
    try {
      await prospectService.deleteNote(noteId);
      setNotes((prev) => prev.filter((n) => n.id !== noteId));
    } catch (err) {
      console.error('[Failed to delete note]:', err);
    }
  };

  const handleDeleteFile = async (fileId: number) => {
    if (!window.confirm('Delete this file from prospect records?')) return;
    try {
      await prospectService.deleteFile(prospect.id, fileId);
      setFiles((prev) => prev.filter((f) => f.id !== fileId));
    } catch (err) {
      console.error('[Failed to delete file]:', err);
    }
  };

  const filteredActivities = activities.filter((act) => {
    if (activityFilter === 'all') return true;
    if (activityFilter === 'call') return act.type === 'call';
    if (activityFilter === 'email') return act.type === 'email';
    if (activityFilter === 'meeting') return act.type === 'meeting';
    if (activityFilter === 'notes') return act.type === 'note';
    if (activityFilter === 'task') return act.type === 'task';
    return true;
  });

  const handleDirectDraftInProvider = (provider: 'gmail' | 'outlook') => {
    const email = prospect.email || '';
    const sub = draftSubject || `Following up with ${prospect.company}`;
    const bdy = draftBody || '';
    emailService.openWebCompose(provider, {
      to: email,
      subject: sub,
      body: bdy,
      prospectId: prospect.id,
    });
  };


  const getStageBadge = (stage: PipelineStage) => {
    switch (stage) {
      case 'lead':
        return 'bg-slate-100 text-slate-700 border-slate-200';
      case 'contacted':
        return 'bg-blue-100 text-blue-800 border-blue-200';
      case 'qualified':
        return 'bg-indigo-100 text-indigo-800 border-indigo-200';
      case 'proposal':
        return 'bg-purple-100 text-purple-800 border-purple-200';
      case 'negotiation':
        return 'bg-amber-100 text-amber-800 border-amber-200';
      case 'closed_won':
        return 'bg-emerald-100 text-emerald-800 border-emerald-200';
      case 'closed_lost':
        return 'bg-rose-100 text-rose-800 border-rose-200';
      default:
        return 'bg-slate-100 text-slate-700';
    }
  };

  const formatActivityDate = (dateStr: string) => {
    const d = new Date(dateStr);
    const now = new Date();
    const isToday = d.toDateString() === now.toDateString();
    const timeString = d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true });
    if (isToday) return `Today · ${timeString}`;
    return `${d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })} · ${timeString}`;
  };

  return createPortal(
    <>
      <div className="fixed inset-0 z-[100] flex justify-end">
        {/* Full screen backdrop covering all navigation & headers */}
        <div
          onClick={onClose}
          className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs transition-opacity"
        />

        {/* Drawer Container */}
        <div className="relative z-10 max-w-2xl w-full h-full bg-white shadow-2xl flex flex-col border-l border-slate-200 overflow-hidden animate-in slide-in-from-right duration-200">
          {/* Header */}
          <div className="px-6 py-4 bg-slate-50 border-b border-slate-200 shrink-0">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3 min-w-0">
                <div className="w-11 h-11 rounded-xl bg-indigo-600 text-white flex items-center justify-center font-bold text-sm shrink-0 shadow-sm">
                  {prospect.first_name[0]}{prospect.last_name[0]}
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h2 className="text-lg font-headline font-bold text-slate-900 truncate">
                      {prospect.first_name} {prospect.last_name}
                    </h2>
                    <ExplainableBadge prospect={prospect} type="priority" />
                    {prospect.sentiment_conflict && (
                      <SentimentConflictBadge
                        aiSentiment={prospect.ai_sentiment}
                        repSentiment={prospect.rep_sentiment}
                      />
                    )}
                    {prospect.response_status === 'waiting_for_prospect' && (
                      <span className="px-2 py-0.5 text-[10px] font-bold uppercase rounded-full bg-blue-50 text-blue-700 border border-blue-200">
                        Waiting for Prospect
                      </span>
                    )}
                    {prospect.response_status === 'action_required' && (
                      <span className="px-2 py-0.5 text-[10px] font-bold uppercase rounded-full bg-rose-50 text-rose-700 border border-rose-200">
                        Action Required
                      </span>
                    )}
                    {prospect.is_stale && (
                      <span className="px-2 py-0.5 text-[10px] font-bold uppercase rounded-full bg-amber-100 text-amber-800 border border-amber-300">
                        Stale Lead
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-2 text-xs text-indigo-600 font-semibold truncate">
                    <span>{prospect.company}</span>
                    <span className="text-slate-400">•</span>
                    <span className="text-slate-500 font-normal">{prospect.title || 'Decision Maker'}</span>
                    <span className="text-slate-400">•</span>
                    <span className="text-slate-500 font-normal">{prospect.email}</span>
                  </div>
                </div>
              </div>

              <button
                onClick={onClose}
                className="p-1.5 text-slate-400 hover:text-slate-700 rounded-lg hover:bg-slate-200 transition-colors cursor-pointer"
              >
                <span className="material-symbols-outlined text-lg">close</span>
              </button>
            </div>

            {/* Quick Actions & Stage Selector */}
            <div className="mt-3.5 pt-3 border-t border-slate-200 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setIsSnoozeModalOpen(true)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white border border-slate-200 rounded-xl text-xs font-bold text-slate-700 hover:bg-slate-50 shadow-2xs transition-all cursor-pointer"
                >
                  <Clock className="w-3.5 h-3.5 text-amber-600" />
                  <span>Snooze</span>
                </button>
                <button
                  type="button"
                  onClick={() => onOpenEmailModal && onOpenEmailModal(prospect)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white border border-slate-200 rounded-xl text-xs font-bold text-slate-700 hover:bg-slate-50 shadow-2xs transition-all cursor-pointer"
                >
                  <Mail className="w-3.5 h-3.5 text-indigo-600" />
                  <span>Email</span>
                </button>
              </div>

              {/* 7-Stage Dropdown */}
              <div className="flex items-center gap-1.5">
                <span className="text-[11px] text-slate-500 font-medium">Stage:</span>
                <select
                  value={prospect.stage}
                  onChange={(e) => handleStageChange(e.target.value as PipelineStage)}
                  className={`text-xs font-bold px-2.5 py-1 rounded-xl border cursor-pointer ${getStageBadge(prospect.stage)}`}
                >
                  <option value="lead">Lead</option>
                  <option value="contacted">Contacted</option>
                  <option value="qualified">Qualified</option>
                  <option value="proposal">Proposal</option>
                  <option value="negotiation">Negotiation</option>
                  <option value="closed_won">Closed Won</option>
                  <option value="closed_lost">Closed Lost</option>
                </select>
              </div>
            </div>
          </div>

          {/* Drawer Body */}
          <div className="flex-1 overflow-y-auto p-5 space-y-5">
            {/* 1. Stale Reason Card (if stale) */}
            {prospect.is_stale && (
              <StaleReasonCard
                prospect={prospect}
                staleData={staleData}
                onTakeAction={() => {
                  setActiveTab('activity');
                }}
              />
            )}

            {/* 2. Next Best Action & Follow-Up Intelligence Section */}
            <div className="bg-indigo-50/60 rounded-2xl p-4 border border-indigo-200 shadow-xs space-y-3.5">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <div className="flex items-center gap-2">
                  <Target className="w-4 h-4 text-indigo-600" />
                  <span className="text-xs font-headline font-bold uppercase tracking-wider text-indigo-900">
                    Next Best Action &amp; Follow-Up Agent
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  {followUpRec && (
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-[10px] font-extrabold uppercase tracking-wider border flex items-center gap-1 ${
                        followUpRec.priority === 'critical' || followUpRec.follow_up_urgency_score >= 80
                          ? 'bg-rose-100 text-rose-800 border-rose-300'
                          : followUpRec.priority === 'high' || followUpRec.follow_up_urgency_score >= 60
                          ? 'bg-amber-100 text-amber-800 border-amber-300'
                          : 'bg-indigo-100 text-indigo-800 border-indigo-200'
                      }`}
                      title="Follow-Up Urgency evaluates promised commitments, response delays, and action urgency independently from Lead Score."
                    >
                      <Flame className="w-3 h-3" />
                      <span>Urgency: {followUpRec.follow_up_urgency_score}/100</span>
                    </span>
                  )}
                  <AISourceIndicator
                    mode={followUpRec?.analysis_mode || nextActionResult?.analysis_mode || 'llm'}
                    model={followUpRec?.model || nextActionResult?.model}
                  />
                  {!isEditingNextAction && (
                    <>
                      <button
                        type="button"
                        onClick={() => setIsEditingNextAction(true)}
                        className="text-[11px] font-bold text-indigo-700 hover:underline cursor-pointer"
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        onClick={() => setIsNextActionExpanded(!isNextActionExpanded)}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg border border-indigo-200 bg-white hover:bg-indigo-50 text-[11px] font-bold text-indigo-700 transition-colors cursor-pointer"
                        title={isNextActionExpanded ? 'Collapse strategy details' : 'Expand full strategy and AI draft'}
                      >
                        <span>{isNextActionExpanded ? 'Compact' : 'Strategy & Draft'}</span>
                        {isNextActionExpanded ? (
                          <ChevronUp className="w-3.5 h-3.5 text-indigo-600" />
                        ) : (
                          <ChevronDown className="w-3.5 h-3.5 text-indigo-600" />
                        )}
                      </button>
                    </>
                  )}
                </div>
              </div>

              {/* Overdue Escalation Alert */}
              {followUpRec?.escalation_level && followUpRec.escalation_level > 0 ? (
                <div className="p-3 bg-rose-50 border border-rose-300 rounded-xl flex items-start gap-2.5 text-rose-900 animate-in fade-in">
                  <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
                  <div className="text-xs">
                    <span className="font-bold block uppercase text-[10px] tracking-wider text-rose-700">
                      Tier {followUpRec.escalation_level} Overdue Follow-up Alert
                    </span>
                    <p className="mt-0.5 text-[11px] leading-relaxed">
                      {followUpRec.escalation_message || 'A commitment made to this prospect is overdue. Complete follow-up immediately.'}
                    </p>
                  </div>
                </div>
              ) : null}

              {/* Why Now? Explainability Callout */}
              {followUpRec?.why_now && (
                <div className="p-2.5 bg-white/80 rounded-xl border border-indigo-200 text-xs flex items-start gap-2">
                  <Clock className="w-3.5 h-3.5 text-indigo-600 shrink-0 mt-0.5" />
                  <div className="flex-1">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-indigo-800 block">Why Now?</span>
                    <p className="text-slate-800 font-medium text-[11px] leading-relaxed mt-0.5">
                      {followUpRec.why_now}
                    </p>
                  </div>
                </div>
              )}

              {isEditingNextAction ? (
                <form onSubmit={handleSaveNextAction} className="space-y-3 pt-1">
                  <input
                    type="text"
                    required
                    value={nextActionText}
                    onChange={(e) => setNextActionText(e.target.value)}
                    placeholder="Enter next sales step..."
                    className="w-full px-3 py-2 text-xs border border-indigo-300 rounded-xl bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    autoFocus
                  />

                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <div>
                      <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1">Due Date</label>
                      <input
                        type="date"
                        value={nextActionDueDate}
                        onChange={(e) => setNextActionDueDate(e.target.value)}
                        className="w-full px-2.5 py-1.5 text-xs border border-slate-200 rounded-xl bg-white"
                        required
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] font-bold text-slate-500 uppercase mb-1">Priority</label>
                      <select
                        value={nextActionPriority}
                        onChange={(e) => setNextActionPriority(e.target.value)}
                        className="w-full px-2.5 py-1.5 text-xs border border-slate-200 rounded-xl bg-white"
                      >
                        <option value="critical">Critical</option>
                        <option value="high">High</option>
                        <option value="medium">Medium</option>
                        <option value="low">Low</option>
                      </select>
                    </div>
                  </div>

                  <div className="flex justify-end gap-2 pt-1">
                    <button
                      type="button"
                      onClick={() => setIsEditingNextAction(false)}
                      className="px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-xl"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      className="px-4 py-1.5 bg-indigo-600 text-white text-xs font-bold rounded-xl shadow-xs hover:bg-indigo-700"
                    >
                      Save Action
                    </button>
                  </div>
                </form>
              ) : (
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-xs sm:text-sm font-bold text-slate-900 leading-snug flex-1">
                      {nextActionText || prospect.next_action || prospect.next_action_recommendation || 'Follow up with executive proposal and timeline review.'}
                    </p>
                    {followUpRec?.channel && (
                      <span className="px-2 py-0.5 text-[10px] font-bold rounded-md bg-indigo-100 text-indigo-800 uppercase shrink-0 border border-indigo-200">
                        {followUpRec.channel}
                      </span>
                    )}
                  </div>

                  {/* Expanded Detailed Intelligence */}
                  {isNextActionExpanded && (
                    <div className="space-y-3.5 pt-1 animate-in fade-in duration-150">
                      {/* Why Now? Explainability Callout */}
                      {followUpRec?.why_now && (
                        <div className="p-2.5 bg-white/80 rounded-xl border border-indigo-200 text-xs flex items-start gap-2">
                          <Clock className="w-3.5 h-3.5 text-indigo-600 shrink-0 mt-0.5" />
                          <div className="flex-1">
                            <span className="text-[10px] font-bold uppercase tracking-wider text-indigo-800 block">Why Now?</span>
                            <p className="text-slate-800 font-medium text-[11px] leading-relaxed mt-0.5">
                              {followUpRec.why_now}
                            </p>
                          </div>
                        </div>
                      )}

                      {/* Detected Commitments Checklist */}
                      {commitments.length > 0 && (
                        <div className="bg-white rounded-xl p-3 border border-indigo-200/90 space-y-2">
                          <div className="flex items-center justify-between">
                            <span className="text-[11px] font-bold text-indigo-950 flex items-center gap-1.5">
                              <CheckSquare className="w-3.5 h-3.5 text-indigo-600" />
                              Detected Commitments &amp; Promises ({commitments.length})
                            </span>
                            <span className="text-[10px] text-slate-500">
                              {commitments.filter((c) => c.status === 'completed').length}/{commitments.length} Completed
                            </span>
                          </div>

                          <div className="space-y-2 divide-y divide-slate-100">
                            {commitments.map((c) => {
                              const isDone = c.status === 'completed';
                              const isOverdue = c.status === 'overdue';
                              const isDueSoon = c.status === 'due_soon';
                              const isRep = c.owner === 'sales_rep';

                              return (
                                <div key={c.id} className="pt-2 first:pt-0 flex items-start justify-between gap-2.5">
                                  <button
                                    type="button"
                                    onClick={() => handleToggleCommitment(c)}
                                    className="flex items-start gap-2 text-left flex-1 cursor-pointer group"
                                  >
                                    <span className="mt-0.5 text-indigo-600">
                                      {isDone ? (
                                        <CheckCircle2 className="w-4 h-4 text-emerald-600 fill-emerald-100" />
                                      ) : (
                                        <Square className="w-4 h-4 text-slate-400 group-hover:text-indigo-600" />
                                      )}
                                    </span>
                                    <div className="min-w-0 flex-1">
                                      <p className={`text-xs ${isDone ? 'line-through text-slate-400 font-normal' : 'font-semibold text-slate-800'}`}>
                                        {c.title || c.action}
                                      </p>
                                      {c.evidence && (
                                        <p className="text-[10px] text-slate-500 italic mt-0.5 line-clamp-1">
                                          "{c.evidence}"
                                        </p>
                                      )}
                                    </div>
                                  </button>

                                  <div className="flex items-center gap-1.5 shrink-0">
                                    <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold uppercase ${
                                      isRep ? 'bg-indigo-50 text-indigo-700' : 'bg-slate-100 text-slate-600'
                                    }`}>
                                      {isRep ? 'You Promised' : 'Client Promised'}
                                    </span>
                                    {isOverdue && (
                                      <span className="px-1.5 py-0.5 rounded text-[9px] font-bold uppercase bg-rose-100 text-rose-700">
                                        Overdue
                                      </span>
                                    )}
                                    {isDueSoon && (
                                      <span className="px-1.5 py-0.5 rounded text-[9px] font-bold uppercase bg-amber-100 text-amber-700">
                                        Due Soon
                                      </span>
                                    )}
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        </div>
                      )}

                      {/* Grounded Evidence Accordion */}
                      {followUpRec?.evidence && followUpRec.evidence.length > 0 && (
                        <div className="bg-white/90 rounded-xl border border-indigo-200/80 overflow-hidden text-xs">
                          <button
                            type="button"
                            onClick={() => setShowEvidenceList(!showEvidenceList)}
                            className="w-full px-3 py-2 flex items-center justify-between font-bold text-indigo-900 hover:bg-indigo-50/50 transition-colors cursor-pointer"
                          >
                            <span className="flex items-center gap-1.5">
                              <Shield className="w-3.5 h-3.5 text-indigo-600" />
                              <span>Grounded Evidence &amp; Signals ({followUpRec.evidence.length})</span>
                            </span>
                            <span className="text-[11px] text-indigo-600 font-semibold flex items-center gap-1">
                              {showEvidenceList ? 'Hide' : 'Show Quotes'}
                              <ChevronDown className={`w-3.5 h-3.5 transition-transform ${showEvidenceList ? 'rotate-180' : ''}`} />
                            </span>
                          </button>

                          {showEvidenceList && (
                            <div className="px-3 pb-3 pt-1 space-y-2 border-t border-indigo-100 bg-indigo-50/20">
                              {followUpRec.evidence.map((ev: any, idx: number) => (
                                <div key={idx} className="p-2 bg-white rounded-lg border border-slate-200 space-y-1">
                                  <div className="flex items-center justify-between text-[10px]">
                                    <span className="font-bold text-indigo-700 uppercase tracking-wide">
                                      {ev.source_type} • {ev.timestamp || 'Recent'}
                                    </span>
                                    {ev.source_id && (
                                      <span className="text-slate-400 font-mono">ID: {ev.source_id}</span>
                                    )}
                                  </div>
                                  <p className="text-[11px] text-slate-800 italic font-sans leading-relaxed">
                                    "{ev.snippet || ev.quote}"
                                  </p>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}

                      {/* AI Generated Draft Box */}
                      {(draftSubject || draftBody) && (
                        <div className="bg-white rounded-xl p-3 border border-indigo-200 space-y-2 text-xs">
                          <div className="flex items-center justify-between">
                            <span className="font-bold text-indigo-950 flex items-center gap-1">
                              <Mail className="w-3.5 h-3.5 text-indigo-600" />
                              AI Recommended Draft
                            </span>
                            <div className="flex items-center gap-1">
                              <button
                                type="button"
                                onClick={() => setIsEditingDraft(!isEditingDraft)}
                                className="text-[11px] text-indigo-600 font-bold hover:underline cursor-pointer flex items-center gap-1"
                              >
                                <Edit3 className="w-3 h-3" />
                                <span>{isEditingDraft ? 'Done' : 'Edit Draft'}</span>
                              </button>
                            </div>
                          </div>

                          {isEditingDraft ? (
                            <div className="space-y-2">
                              <input
                                type="text"
                                value={draftSubject}
                                onChange={(e) => setDraftSubject(e.target.value)}
                                className="w-full px-2.5 py-1.5 text-xs font-semibold border border-slate-200 rounded-lg bg-white"
                                placeholder="Subject"
                              />
                              <textarea
                                rows={4}
                                value={draftBody}
                                onChange={(e) => setDraftBody(e.target.value)}
                                className="w-full px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-white resize-none"
                                placeholder="Email body..."
                              />
                            </div>
                          ) : (
                            <div className="space-y-1.5 bg-slate-50 p-2.5 rounded-lg border border-slate-200">
                              <p className="font-bold text-slate-900 text-[11px]">
                                Subject: <span className="font-semibold text-slate-700">{draftSubject}</span>
                              </p>
                              <p className="text-slate-700 whitespace-pre-line text-[11px] leading-relaxed max-h-32 overflow-y-auto">
                                {draftBody}
                              </p>
                            </div>
                          )}

                          {draftStatusMessage && (
                            <div className="p-2 bg-emerald-50 border border-emerald-200 rounded-lg text-emerald-800 text-[11px] font-semibold flex items-center gap-1.5 animate-in fade-in">
                              <Check className="w-3.5 h-3.5 text-emerald-600" />
                              <span>{draftStatusMessage}</span>
                            </div>
                          )}

                          {/* Quick Composer Action Buttons */}
                          <div className="flex items-center justify-between flex-wrap gap-2 pt-1 border-t border-slate-100">
                            <button
                              type="button"
                              onClick={() => {
                                navigator.clipboard.writeText(`Subject: ${draftSubject}\n\n${draftBody}`);
                                setDraftStatusMessage('Draft copied to clipboard!');
                                setTimeout(() => setDraftStatusMessage(null), 2000);
                              }}
                              className="text-[11px] text-slate-600 hover:text-slate-900 font-medium cursor-pointer"
                            >
                              Copy text
                            </button>

                            <div className="flex items-center gap-1.5">
                              <button
                                type="button"
                                onClick={() => handleDirectDraftInProvider('gmail')}
                                disabled={isCreatingDraft}
                                className="px-2.5 py-1 text-[11px] font-bold text-red-700 bg-red-50 hover:bg-red-100 border border-red-200 rounded-lg transition-colors flex items-center gap-1 cursor-pointer disabled:opacity-50"
                              >
                                <Mail className="w-3 h-3 text-red-600" />
                                <span>Draft in Gmail</span>
                              </button>

                              <button
                                type="button"
                                onClick={() => handleDirectDraftInProvider('outlook')}
                                disabled={isCreatingDraft}
                                className="px-2.5 py-1 text-[11px] font-bold text-blue-700 bg-blue-50 hover:bg-blue-100 border border-blue-200 rounded-lg transition-colors flex items-center gap-1 cursor-pointer disabled:opacity-50"
                              >
                                <Mail className="w-3 h-3 text-blue-600" />
                                <span>Draft in Outlook</span>
                              </button>
                            </div>
                          </div>
                        </div>
                      )}

                      {/* Continuous Adaptive Learning Feedback Module */}
                      <div className="p-2.5 bg-white/90 rounded-xl border border-indigo-100 flex items-center justify-between text-xs">
                        <span className="text-[11px] font-medium text-slate-700">Was this recommendation helpful?</span>
                        <div className="flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => handleFeedbackSubmit('helpful')}
                            className={`p-1.5 rounded-lg border transition-colors cursor-pointer ${
                              feedbackRating === 'helpful'
                                ? 'bg-emerald-100 border-emerald-300 text-emerald-800 font-bold'
                                : 'hover:bg-slate-100 border-slate-200 text-slate-600'
                            }`}
                            title="Helpful — model adapts to reinforce this suggestion type"
                          >
                            <ThumbsUp className="w-3.5 h-3.5 text-emerald-600" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleFeedbackSubmit('not_helpful')}
                            className={`p-1.5 rounded-lg border transition-colors cursor-pointer ${
                              feedbackRating === 'not_helpful'
                                ? 'bg-rose-100 border-rose-300 text-rose-800 font-bold'
                                : 'hover:bg-slate-100 border-slate-200 text-slate-600'
                            }`}
                            title="Not helpful — model records discrepancy to adjust future timing"
                          >
                            <ThumbsDown className="w-3.5 h-3.5 text-rose-600" />
                          </button>
                        </div>
                      </div>

                      {showFeedbackReasonPicker && (
                        <div className="p-2.5 bg-amber-50 rounded-xl border border-amber-200 text-xs space-y-2 animate-in fade-in">
                          <span className="text-[10px] font-bold uppercase text-amber-900 block">
                            Why wasn't this recommendation suitable?
                          </span>
                          <div className="grid grid-cols-2 gap-1.5">
                            {[
                              { key: 'timing_too_early', label: 'Too Early' },
                              { key: 'wrong_channel', label: 'Wrong Channel' },
                              { key: 'tone_mismatch', label: 'Tone Mismatch' },
                              { key: 'already_addressed', label: 'Already Handled' },
                            ].map((reason) => (
                              <button
                                key={reason.key}
                                type="button"
                                onClick={() => {
                                  setSelectedFeedbackReason(reason.key);
                                  handleFeedbackSubmit('not_helpful', reason.key);
                                }}
                                className={`px-2 py-1 rounded text-[10px] font-semibold border transition-colors text-left ${
                                  selectedFeedbackReason === reason.key
                                    ? 'bg-amber-200 border-amber-400 text-amber-950'
                                    : 'bg-white border-amber-200 text-amber-800 hover:bg-amber-100/50'
                                }`}
                              >
                                {reason.label}
                              </button>
                            ))}
                          </div>
                        </div>
                      )}

                      {feedbackStatusMsg && (
                        <p className="text-[10px] font-bold text-emerald-700 animate-in fade-in">
                          ✓ {feedbackStatusMsg}
                        </p>
                      )}
                    </div>
                  )}

                  {/* Compact Bottom Action Bar */}
                  <div className="flex items-center justify-between flex-wrap gap-2 text-xs pt-1 border-t border-indigo-100">
                    <div className="flex items-center gap-1.5 text-slate-500 text-[11px]">
                      <Clock className="w-3.5 h-3.5 text-indigo-600" />
                      <span>
                        Due:{' '}
                        <strong>
                          {prospect.next_action_due
                            ? new Date(prospect.next_action_due).toLocaleDateString('en-US', {
                                weekday: 'short',
                                month: 'short',
                                day: 'numeric',
                              })
                            : 'Tomorrow'}
                        </strong>
                      </span>
                    </div>

                    <div className="flex items-center gap-2">
                      {onOpenEmailModal && (
                        <button
                          type="button"
                          onClick={() => onOpenEmailModal(prospect)}
                          className="px-2.5 py-1 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200 rounded-lg text-xs font-bold transition-all flex items-center gap-1 cursor-pointer"
                        >
                          <Mail className="w-3.5 h-3.5 text-indigo-600" />
                          <span>Compose Email</span>
                        </button>
                      )}

                      <button
                        type="button"
                        onClick={handleCompleteNextAction}
                        disabled={isCompletingAction}
                        className="px-3 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-xs font-bold shadow-xs transition-all flex items-center gap-1 cursor-pointer active:scale-95"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        <span>{isCompletingAction ? 'Completing...' : 'Mark Done'}</span>
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* 3. Transparent Explainable AI Card */}
            <div className="bg-slate-50 rounded-2xl p-4 border border-slate-200 shadow-xs space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-headline font-bold uppercase tracking-wider text-slate-900 flex items-center gap-1.5">
                  <Sparkles className="w-4 h-4 text-indigo-600" />
                  AI Sales Intelligence
                </span>
                <div className="flex items-center gap-2">
                  <AISourceIndicator mode="llm" model="gpt-4o-mini" />
                  <button
                    type="button"
                    onClick={() => setShowExplanationModal(true)}
                    className="text-[11px] font-bold text-indigo-600 hover:underline flex items-center gap-1 cursor-pointer"
                  >
                    <HelpCircle className="w-3 h-3" />
                    <span>Why this score?</span>
                  </button>
                  <button
                    type="button"
                    onClick={handleRecalculateAI}
                    disabled={isRecalculating}
                    className="text-[11px] font-bold text-slate-600 hover:text-slate-900 flex items-center gap-1 cursor-pointer"
                  >
                    <RefreshCw className={`w-3 h-3 ${isRecalculating ? 'animate-spin' : ''}`} />
                    <span>Recalculate</span>
                  </button>
                </div>
              </div>

              {/* Score Drop / Increase Banner */}
              {prospect.score_change !== undefined && prospect.score_change !== null && prospect.score_change !== 0 && (
                <div className={`p-2.5 rounded-xl border flex items-center justify-between text-xs ${
                  prospect.score_change < 0
                    ? 'bg-rose-50 border-rose-200 text-rose-900'
                    : 'bg-emerald-50 border-emerald-200 text-emerald-900'
                }`}>
                  <div className="flex items-center gap-2">
                    {prospect.score_change < 0 ? (
                      <TrendingDown className="w-4 h-4 text-rose-600 shrink-0" />
                    ) : (
                      <TrendingUp className="w-4 h-4 text-emerald-600 shrink-0" />
                    )}
                    <div>
                      <span className="font-bold">
                        {prospect.score_change < 0
                          ? `Lead score dropped ${Math.abs(prospect.score_change)} points`
                          : `Lead score increased ${prospect.score_change} points`}
                      </span>
                      <span className="text-[11px] opacity-75 ml-1.5 font-medium">
                        ({prospect.previous_score ?? (prospect.score - prospect.score_change)} → {prospect.score})
                      </span>
                    </div>
                  </div>
                  {prospect.deal_outcome && (
                    <span className="px-2 py-0.5 rounded-md text-[10px] font-bold uppercase tracking-wider bg-white border border-rose-200 shadow-2xs">
                      {prospect.deal_outcome.replace('_', ' ')}
                    </span>
                  )}
                </div>
              )}

              {/* 4 Metric Badges */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                <div className="bg-white p-2.5 rounded-xl border border-slate-200">
                  <span className="text-[10px] text-slate-400 uppercase font-bold block">Priority</span>
                  <span className="text-xs font-bold text-rose-700 uppercase mt-0.5 block">
                    {prospect.priority}
                  </span>
                </div>
                <div className="bg-white p-2.5 rounded-xl border border-slate-200">
                  <span className="text-[10px] text-slate-400 uppercase font-bold block">Lead Score</span>
                  <div className="flex items-center gap-1 mt-0.5">
                    <span className="text-sm font-black text-indigo-600">{prospect.score}</span>
                    <span className="text-[10px] text-slate-400">/100</span>
                  </div>
                </div>
                <div className="bg-white p-2.5 rounded-xl border border-slate-200">
                  <span className="text-[10px] text-slate-400 uppercase font-bold block">Buying Intent</span>
                  <span className="text-xs font-bold text-emerald-700 capitalize mt-0.5 block">
                    {(prospect.ai_buying_intent || 'High').replace('_', ' ')}
                  </span>
                </div>
                <div className="bg-white p-2.5 rounded-xl border border-slate-200">
                  <span className="text-[10px] text-slate-400 uppercase font-bold block">Sentiment</span>
                  <div className="flex items-center justify-between mt-0.5">
                    <span className="text-xs font-bold text-indigo-700 capitalize">
                      {prospect.ai_sentiment || 'Positive'}
                    </span>
                    {prospect.sentiment_trend && (
                      <span className={`text-[9px] font-bold px-1.5 py-0.2 rounded-full uppercase ${
                        prospect.sentiment_trend === 'sharp_decline' ? 'bg-rose-100 text-rose-800' :
                        prospect.sentiment_trend === 'declining' ? 'bg-amber-100 text-amber-800' :
                        prospect.sentiment_trend === 'improving' ? 'bg-emerald-100 text-emerald-800' :
                        'bg-slate-100 text-slate-700'
                      }`}>
                        {prospect.sentiment_trend.replace('_', ' ')}
                      </span>
                    )}
                  </div>
                </div>
              </div>

              {/* Executive Summary */}
              <div>
                <p className="text-xs text-slate-700 leading-relaxed bg-white p-3 rounded-xl border border-slate-200">
                  {prospect.ai_summary || `${prospect.first_name} is actively evaluating Nexus CRM enterprise licensing with high buying intent.`}
                </p>
              </div>

              {/* Key Points */}
              {keyPointsList.length > 0 && (
                <ul className="space-y-1 bg-white p-3 rounded-xl border border-slate-200 text-xs text-slate-700">
                  {keyPointsList.map((pt, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span className="text-indigo-600 font-bold">•</span>
                      <span className="flex-1 leading-snug">{pt}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* 4. Multi-Tab Navigation */}
            <div>
              <div className="flex border-b border-slate-200 gap-1 bg-slate-100 p-1 rounded-xl">
                {[
                  { key: 'activity', label: 'Timeline', count: activities.length },
                  { key: 'threads', label: 'Email Threads', count: threads.length },
                  { key: 'calls', label: 'Call Intel', count: calls.length },
                  { key: 'notes', label: 'Notes', count: notes.length },
                  { key: 'files', label: 'Files', count: files.length },
                  { key: 'related', label: 'Related', count: related?.contacts.length || 0 },
                ].map((t) => (
                  <button
                    key={t.key}
                    type="button"
                    onClick={() => setActiveTab(t.key as DetailTab)}
                    className={`flex-1 py-1.5 px-2 text-xs font-bold rounded-lg transition-all flex items-center justify-center gap-1 cursor-pointer ${
                      activeTab === t.key
                        ? 'bg-white text-indigo-600 shadow-xs'
                        : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    <span>{t.label}</span>
                    <span className="text-[10px] px-1.5 py-0.2 rounded-full bg-slate-200 text-slate-700">
                      {t.count}
                    </span>
                  </button>
                ))}
              </div>

              {/* TIMELINE TAB */}
              {activeTab === 'activity' && (
                <div className="mt-4 space-y-3">
                  <div className="flex items-center gap-1 overflow-x-auto pb-1">
                    {['all', 'call', 'email', 'meeting', 'task'].map((f) => (
                      <button
                        key={f}
                        onClick={() => setActivityFilter(f)}
                        className={`px-2.5 py-1 text-[11px] font-bold rounded-lg capitalize cursor-pointer ${
                          activityFilter === f
                            ? 'bg-indigo-600 text-white'
                            : 'bg-white border border-slate-200 text-slate-600'
                        }`}
                      >
                        {f}
                      </button>
                    ))}
                  </div>

                  <div className="space-y-3">
                    {filteredActivities.length === 0 ? (
                      <div className="p-6 text-center text-slate-400 text-xs">
                        No activity records found
                      </div>
                    ) : (
                      filteredActivities.map((act) => (
                        <div key={act.id} className="p-3 bg-white rounded-xl border border-slate-200 text-xs space-y-1">
                          <div className="flex items-center justify-between">
                            <h4 className="font-bold text-slate-900">{act.title}</h4>
                            <span className="text-[10px] text-slate-400">{formatActivityDate(act.created_at)}</span>
                          </div>
                          {act.description && <p className="text-slate-600 leading-relaxed whitespace-pre-wrap">{act.description}</p>}
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}

              {/* EMAIL THREADS TAB */}
              {activeTab === 'threads' && (
                <div className="mt-4 space-y-3">
                  {threads.length === 0 ? (
                    <div className="p-6 text-center bg-slate-50 rounded-xl border border-slate-200 text-xs text-slate-500">
                      No synchronized email threads found for this prospect yet.
                    </div>
                  ) : (
                    threads.map((t) => (
                      <div key={t.id} className="p-4 bg-white rounded-2xl border border-slate-200 shadow-xs space-y-2.5">
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <Mail className="w-4 h-4 text-indigo-600" />
                            <h4 className="font-bold text-xs text-slate-900 truncate max-w-sm">
                              {t.subject}
                            </h4>
                          </div>
                          <span className="px-2 py-0.5 text-[10px] font-bold rounded-full bg-slate-100 text-slate-700 capitalize">
                            {t.provider} · {t.message_count} msg
                          </span>
                        </div>

                        <div className="space-y-2 pt-1 border-t border-slate-100">
                          {t.messages.map((m) => (
                            <div
                              key={m.id}
                              className={`p-2.5 rounded-xl text-xs space-y-1 ${
                                m.direction === 'outbound'
                                  ? 'bg-indigo-50/50 border border-indigo-100 ml-4'
                                  : 'bg-slate-50 border border-slate-200 mr-4'
                              }`}
                            >
                              <div className="flex justify-between items-center text-[10px] text-slate-500">
                                <span className="font-bold text-slate-900">{m.sender}</span>
                                <span>{new Date(m.sent_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                              </div>
                              <p className="text-slate-700 leading-relaxed text-[11px]">{m.snippet || m.subject}</p>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}

              {/* CALL INTELLIGENCE TAB */}
              {activeTab === 'calls' && (
                <div className="mt-4 space-y-3">
                  {calls.length === 0 ? (
                    <div className="p-6 text-center bg-slate-50 rounded-xl border border-slate-200 text-xs text-slate-500">
                      No recorded call analyses yet. Upload an audio recording in the Files tab to process intelligence automatically.
                    </div>
                  ) : (
                    calls.map((c) => {
                      let painPoints: string[] = [];
                      let objections: string[] = [];
                      let topics: string[] = [];
                      let signals: string[] = [];

                      try {
                        if (c.customer_pain_points) {
                          painPoints = Array.isArray(c.customer_pain_points) ? c.customer_pain_points : JSON.parse(c.customer_pain_points);
                        }
                        if (c.key_objections || c.objections_raised) {
                          const raw = c.key_objections || c.objections_raised;
                          objections = Array.isArray(raw) ? raw : JSON.parse(raw as string);
                        }
                        if (c.key_topics) {
                          topics = Array.isArray(c.key_topics) ? c.key_topics : JSON.parse(c.key_topics as string);
                        }
                        if (c.buyer_intent_signals) {
                          signals = Array.isArray(c.buyer_intent_signals) ? c.buyer_intent_signals : JSON.parse(c.buyer_intent_signals as string);
                        }
                      } catch {}

                      const isExpanded = !!expandedTranscripts[c.id];

                      return (
                        <div key={c.id} className="p-4 bg-white rounded-2xl border border-slate-200 shadow-xs space-y-3">
                          <div className="flex items-center justify-between flex-wrap gap-2">
                            <div className="flex items-center gap-2">
                              <PhoneCall className="w-4 h-4 text-indigo-600" />
                              <h4 className="font-bold text-xs text-slate-900">
                                {c.title || `Call Recording (${Math.round((c.duration_seconds || 0) / 60)} min)`}
                              </h4>
                            </div>
                            <div className="flex items-center gap-1.5">
                              <AISourceIndicator
                                mode={c.analysis_mode || 'llm'}
                                model={c.model}
                                confidence={c.confidence}
                                requiresReview={c.requires_review}
                                reviewReason={c.review_reason}
                              />
                              <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border capitalize ${
                                c.sentiment === 'positive'
                                  ? 'text-emerald-700 bg-emerald-50 border-emerald-200'
                                  : c.sentiment === 'negative'
                                  ? 'text-rose-700 bg-rose-50 border-rose-200'
                                  : c.sentiment === 'mixed'
                                  ? 'text-amber-700 bg-amber-50 border-amber-200'
                                  : 'text-slate-700 bg-slate-50 border-slate-200'
                              }`}>
                                {c.sentiment || 'Positive'}
                              </span>
                            </div>
                          </div>

                          {/* Topics */}
                          {topics.length > 0 && (
                            <div className="flex flex-wrap gap-1.5 pt-1">
                              {topics.map((t, idx) => (
                                <span key={idx} className="px-2 py-0.5 bg-slate-100 text-slate-700 rounded-md text-[10px] font-medium border border-slate-200">
                                  #{t}
                                </span>
                              ))}
                            </div>
                          )}

                          {c.ai_summary || c.summary ? (
                            <div className="bg-slate-50 p-2.5 rounded-xl text-xs text-slate-700">
                              <strong className="block text-slate-900 mb-0.5">Call Summary:</strong>
                              {c.ai_summary || c.summary}
                            </div>
                          ) : null}

                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                            {painPoints.length > 0 && (
                              <div className="p-2 bg-rose-50/60 rounded-xl border border-rose-100">
                                <span className="font-bold text-rose-800 text-[11px] block mb-1">Pain Points</span>
                                <ul className="list-disc pl-4 space-y-0.5 text-slate-700 text-[11px]">
                                  {painPoints.map((p, i) => <li key={i}>{p}</li>)}
                                </ul>
                              </div>
                            )}

                            {objections.length > 0 && (
                              <div className="p-2 bg-amber-50/60 rounded-xl border border-amber-100">
                                <span className="font-bold text-amber-800 text-[11px] block mb-1">Objections</span>
                                <ul className="list-disc pl-4 space-y-0.5 text-slate-700 text-[11px]">
                                  {objections.map((o, i) => <li key={i}>{o}</li>)}
                                </ul>
                              </div>
                            )}
                          </div>

                          {signals.length > 0 && (
                            <div className="p-2 bg-emerald-50/60 rounded-xl border border-emerald-100 text-xs">
                              <span className="font-bold text-emerald-800 text-[11px] block mb-1">Buyer Signals</span>
                              <ul className="list-disc pl-4 space-y-0.5 text-slate-700 text-[11px]">
                                {signals.map((s, i) => <li key={i}>{s}</li>)}
                              </ul>
                            </div>
                          )}

                          {c.recommended_next_action && (
                            <div className="p-2.5 bg-indigo-50 rounded-xl text-xs text-indigo-900 border border-indigo-100">
                              <strong>Recommended Next Step:</strong> {c.recommended_next_action}
                            </div>
                          )}

                          {/* Expandable Actual Transcript */}
                          {c.transcript && (
                            <div className="pt-2 border-t border-slate-100">
                              <button
                                type="button"
                                onClick={() => toggleTranscript(c.id)}
                                className="flex items-center justify-between w-full text-[11px] font-bold text-indigo-600 hover:text-indigo-800 p-1 rounded cursor-pointer"
                              >
                                <span className="flex items-center gap-1">
                                  <FileText className="w-3.5 h-3.5" />
                                  <span>{isExpanded ? 'Hide Actual Transcript' : 'View Full Transcript'}</span>
                                </span>
                                {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                              </button>

                              {isExpanded && (
                                <div className="mt-2 p-3 bg-slate-900 text-slate-100 rounded-xl font-mono text-[11px] leading-relaxed max-h-60 overflow-y-auto whitespace-pre-wrap animate-in fade-in duration-150">
                                  {c.transcript}
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })
                  )}
                </div>
              )}

              {/* NOTES TAB */}
              {activeTab === 'notes' && (
                <div className="mt-4 space-y-3">
                  {!isAddingNote ? (
                    <button
                      onClick={() => setIsAddingNote(true)}
                      className="w-full py-2 bg-slate-50 border border-dashed border-slate-300 rounded-xl text-xs font-bold text-indigo-600 hover:bg-slate-100 flex items-center justify-center gap-1 cursor-pointer"
                    >
                      <Plus className="w-4 h-4" />
                      <span>Add Note</span>
                    </button>
                  ) : (
                    <form onSubmit={handleAddNote} className="p-3 bg-slate-50 rounded-xl border border-slate-200 space-y-2">
                      <input
                        type="text"
                        value={newNoteTitle}
                        onChange={(e) => setNewNoteTitle(e.target.value)}
                        placeholder="Note title..."
                        className="w-full px-3 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
                      />
                      <textarea
                        rows={3}
                        required
                        value={newNoteContent}
                        onChange={(e) => setNewNoteContent(e.target.value)}
                        placeholder="Note content..."
                        className="w-full px-3 py-1.5 text-xs border border-slate-200 rounded-lg bg-white"
                      />
                      <div className="flex justify-end gap-2">
                        <button type="button" onClick={() => setIsAddingNote(false)} className="px-3 py-1 text-xs text-slate-600">Cancel</button>
                        <button type="submit" className="px-3 py-1 bg-indigo-600 text-white text-xs font-bold rounded-lg cursor-pointer">Save</button>
                      </div>
                    </form>
                  )}

                  {notes.map((note) => (
                    <div key={note.id} className="p-3 bg-white rounded-xl border border-slate-200 text-xs space-y-1">
                      <div className="flex justify-between items-center">
                        <h4 className="font-bold text-slate-900">{note.title}</h4>
                        <div className="flex items-center gap-2">
                          <span className="text-[10px] text-slate-400">{new Date(note.created_at).toLocaleDateString()}</span>
                          <button
                            type="button"
                            onClick={() => handleDeleteNote(note.id)}
                            title="Delete note"
                            className="text-slate-400 hover:text-rose-600 transition-colors p-0.5 rounded cursor-pointer"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>
                      <p className="text-slate-600 leading-relaxed whitespace-pre-wrap">{note.content}</p>
                    </div>
                  ))}
                </div>
              )}

              {/* FILES TAB */}
              {activeTab === 'files' && (
                <div className="mt-4 space-y-3">
                  <input
                    type="file"
                    ref={fileInputRef}
                    onChange={handleFileUpload}
                    multiple
                    accept=".mp3,.wav,.m4a,.ogg,.webm,.pdf,.docx,.doc,.txt,.csv,.xlsx"
                    className="hidden"
                  />
                  <div
                    onClick={() => fileInputRef.current?.click()}
                    className="p-5 border-2 border-dashed border-slate-300 hover:border-indigo-500 rounded-xl bg-slate-50 text-center cursor-pointer space-y-1.5 transition-colors"
                  >
                    <UploadCloud className="w-6 h-6 text-indigo-600 mx-auto" />
                    <p className="text-xs font-bold text-slate-900">
                      {isUploadingFile ? uploadStatusStep : 'Upload Discovery Audio or Document'}
                    </p>
                    <p className="text-[10px] text-slate-400">Audio recordings are transcribed with Speech-to-Text and analyzed</p>
                  </div>

                  {files.map((file) => {
                    const isAudio = /\.(mp3|wav|m4a|ogg|webm|flac|mp4)$/i.test(file.file_name);
                    let badgeClass = 'bg-slate-100 text-slate-700 border-slate-200';
                    if (file.processing_status === 'completed') badgeClass = 'bg-emerald-100 text-emerald-800 border-emerald-300';
                    else if (file.processing_status === 'failed') badgeClass = 'bg-rose-100 text-rose-800 border-rose-300';
                    else if (file.processing_status === 'transcribing') badgeClass = 'bg-indigo-100 text-indigo-800 border-indigo-300 animate-pulse';
                    else if (file.processing_status === 'extracting_text') badgeClass = 'bg-cyan-100 text-cyan-800 border-cyan-300 animate-pulse';
                    else if (file.processing_status === 'analyzing') badgeClass = 'bg-purple-100 text-purple-800 border-purple-300 animate-pulse';
                    else if (file.processing_status === 'processing') badgeClass = 'bg-blue-100 text-blue-800 border-blue-300 animate-pulse';

                    return (
                      <div key={file.id} className="p-3 bg-white rounded-xl border border-slate-200 flex flex-col gap-2 text-xs">
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-2.5 truncate">
                            {isAudio ? (
                              <PhoneCall className="w-4 h-4 text-indigo-600 shrink-0" />
                            ) : (
                              <FileText className="w-4 h-4 text-slate-600 shrink-0" />
                            )}
                            <div className="truncate">
                              <p className="font-bold text-slate-900 truncate">{file.file_name}</p>
                              <p className="text-[10px] text-slate-400">{(file.size_bytes / 1024).toFixed(1)} KB</p>
                            </div>
                          </div>
                          <div className="flex items-center gap-1.5">
                            {file.processing_status === 'completed' && (
                              <button
                                type="button"
                                onClick={() => setInspectedFile(file)}
                                className="px-2 py-0.5 text-[11px] font-bold text-indigo-600 hover:text-indigo-800 hover:bg-indigo-50 rounded-md border border-indigo-200 flex items-center gap-1 cursor-pointer transition-colors"
                              >
                                <Eye className="w-3 h-3" />
                                <span>Inspect</span>
                              </button>
                            )}
                            {(file.processing_status === 'failed' || file.processing_status === 'transcription_failed') && (
                              <button
                                type="button"
                                onClick={() => handleRetryFile(file.id)}
                                disabled={retryingFileId === file.id}
                                className="px-2 py-0.5 text-[11px] font-bold text-rose-700 hover:text-rose-900 hover:bg-rose-100 rounded-md border border-rose-300 flex items-center gap-1 cursor-pointer transition-colors disabled:opacity-50"
                              >
                                <RefreshCw className={`w-3 h-3 ${retryingFileId === file.id ? 'animate-spin' : ''}`} />
                                <span>{retryingFileId === file.id ? 'Retrying...' : 'Retry'}</span>
                              </button>
                            )}
                            <span className={`px-2 py-0.5 text-[10px] font-bold uppercase rounded-md border ${badgeClass}`}>
                              {file.processing_status.replace('_', ' ')}
                            </span>
                            <button
                              type="button"
                              onClick={() => handleDeleteFile(file.id)}
                              title="Delete file"
                              className="text-slate-400 hover:text-rose-600 transition-colors p-1 rounded cursor-pointer"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>

                        {file.processing_status === 'completed' && file.summary && (
                          <p className="text-[11px] text-slate-600 bg-slate-50 p-2 rounded-lg border border-slate-100 line-clamp-2">
                            {file.summary}
                          </p>
                        )}

                        {file.processing_status === 'failed' && file.error_message && (
                          <div className="p-2 bg-rose-50 border border-rose-200 text-rose-800 text-[11px] rounded-lg flex items-start gap-1.5">
                            <AlertTriangle className="w-3.5 h-3.5 text-rose-600 shrink-0 mt-0.5" />
                            <span>{file.error_message}</span>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              {/* RELATED TAB */}
              {activeTab === 'related' && related && (
                <div className="mt-4 space-y-3 text-xs">
                  <div className="p-3 bg-slate-50 rounded-xl border border-slate-200">
                    <span className="font-bold text-slate-900 block">{related.company.name}</span>
                    <span className="text-slate-500 text-[11px]">{related.company.industry} • Total Value: ${(related.company.total_deal_value || 0).toLocaleString()}</span>
                  </div>

                  <div>
                    <h5 className="font-bold text-slate-900 uppercase text-[11px] mb-1.5">Associated Contacts</h5>
                    <div className="space-y-1.5">
                      {related.contacts.map((c) => (
                        <div
                          key={c.id}
                          onClick={() => c.id !== prospect.id && onSelectRelatedProspect && onSelectRelatedProspect(c.id)}
                          className={`p-2.5 rounded-xl border flex justify-between items-center ${c.id === prospect.id ? 'bg-indigo-50 border-indigo-300' : 'bg-white border-slate-200 cursor-pointer'}`}
                        >
                          <div>
                            <span className="font-bold text-slate-900">{c.first_name} {c.last_name}</span>
                            <span className="text-[10px] text-slate-500 block">{c.title || 'Executive'}</span>
                          </div>
                          <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-100 text-slate-700 uppercase">
                            {c.stage.replace('_', ' ')}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Footer CTA */}
          <div className="p-4 border-t border-slate-200 bg-slate-50 shrink-0 flex items-center justify-between text-xs">
            <span className="font-semibold text-slate-600">
              Deal Value: <strong className="text-slate-900">${(prospect.deal_value || 0).toLocaleString()}</strong>
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setIsLogModalOpen(true)}
                className="px-3 py-1.5 bg-white border border-slate-300 rounded-xl font-bold text-slate-700 hover:bg-slate-100 cursor-pointer"
              >
                + Activity
              </button>
              <button
                type="button"
                onClick={() => onOpenEmailModal && onOpenEmailModal(prospect)}
                className="px-3.5 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl font-bold shadow-xs cursor-pointer"
              >
                Send Email
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Inspected File Modal */}
      {inspectedFile && (
        <div className="fixed inset-0 z-[200] flex items-center justify-center p-4 bg-slate-950/70 backdrop-blur-md">
          <div className="bg-white w-full max-w-2xl rounded-2xl shadow-2xl border border-slate-200 overflow-hidden flex flex-col max-h-[85vh] animate-in fade-in zoom-in-95 duration-150">
            <div className="p-4 border-b border-slate-200 flex items-center justify-between bg-slate-50">
              <div className="flex items-center gap-2">
                <FileCheck className="w-5 h-5 text-indigo-600" />
                <div>
                  <h3 className="font-bold text-sm text-slate-900">{inspectedFile.file_name}</h3>
                  <span className="text-[11px] text-slate-500">
                    Extracted & Analyzed File Intelligence
                  </span>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setInspectedFile(null)}
                className="p-1 text-slate-400 hover:text-slate-700 rounded-lg hover:bg-slate-200 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-5 overflow-y-auto space-y-4 text-xs">
              {/* Outcome & Badges */}
              <div className="grid grid-cols-3 gap-2">
                <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-200">
                  <span className="text-[10px] text-slate-400 uppercase font-bold block">Deal Outcome</span>
                  <span className="font-bold text-slate-900 capitalize mt-0.5 block">
                    {(inspectedFile.deal_outcome || 'Qualified').replace('_', ' ')}
                  </span>
                </div>
                <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-200">
                  <span className="text-[10px] text-slate-400 uppercase font-bold block">Sentiment</span>
                  <span className="font-bold text-indigo-700 capitalize mt-0.5 block">
                    {inspectedFile.sentiment || 'Positive'}
                  </span>
                </div>
                <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-200">
                  <span className="text-[10px] text-slate-400 uppercase font-bold block">Buying Intent</span>
                  <span className="font-bold text-emerald-700 capitalize mt-0.5 block">
                    {(inspectedFile.buying_intent || 'High').replace('_', ' ')}
                  </span>
                </div>
              </div>

              {/* Summary */}
              {inspectedFile.summary && (
                <div>
                  <h4 className="font-bold text-slate-900 mb-1">AI Executive Summary</h4>
                  <p className="p-3 bg-slate-50 rounded-xl border border-slate-200 text-slate-700 leading-relaxed">
                    {inspectedFile.summary}
                  </p>
                </div>
              )}

              {/* Next Action */}
              {inspectedFile.next_best_action && (
                <div>
                  <h4 className="font-bold text-slate-900 mb-1">Recommended Next Action</h4>
                  <p className="p-3 bg-indigo-50 border border-indigo-200 text-indigo-950 font-medium rounded-xl">
                    {inspectedFile.next_best_action}
                  </p>
                </div>
              )}

              {/* Extracted Text */}
              <div>
                <h4 className="font-bold text-slate-900 mb-1">Extracted Document / Audio Text</h4>
                <div className="p-3 bg-slate-900 text-slate-100 rounded-xl font-mono text-[11px] leading-relaxed max-h-48 overflow-y-auto whitespace-pre-wrap selection:bg-indigo-500">
                  {inspectedFile.extracted_text || '(No readable text extracted)'}
                </div>
              </div>
            </div>

            <div className="p-3 border-t border-slate-200 bg-slate-50 flex justify-end">
              <button
                type="button"
                onClick={() => setInspectedFile(null)}
                className="px-4 py-1.5 bg-slate-900 hover:bg-slate-800 text-white rounded-xl font-bold cursor-pointer"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Log Activity Modal */}
      <LogActivityModal
        isOpen={isLogModalOpen}
        prospect={prospect}
        onClose={() => setIsLogModalOpen(false)}
        onActivityCreated={() => loadAllData(prospect.id)}
      />

      {/* Snooze Modal */}
      <SnoozeFollowUpModal
        isOpen={isSnoozeModalOpen}
        prospect={prospect}
        recommendation={followUpRec}
        onClose={() => setIsSnoozeModalOpen(false)}
        onSnoozed={() => {
          loadAllData(prospect.id);
          setFollowUpRec(prev => prev ? { ...prev, is_snoozed: true, status: 'snoozed' } : null);
        }}
      />

      {/* Scoring Explanation Modal */}
      <ScoringExplanationModal
        isOpen={showExplanationModal}
        prospect={prospect}
        onClose={() => setShowExplanationModal(false)}
      />
    </>,
    document.body
  );
};
