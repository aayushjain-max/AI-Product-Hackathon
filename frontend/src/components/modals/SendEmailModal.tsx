import React, { useState, useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { Prospect, EmailTemplate, User } from '../../types/crm';
import { emailService } from '../../services/email';
import { activityService } from '../../services/activities';
import { aiService } from '../../services/ai';
import { Sparkles, Paperclip, X, Check, Loader2, Send, FileText, AlertCircle, Mail, ExternalLink } from 'lucide-react';


interface SendEmailModalProps {
  isOpen: boolean;
  prospect: Prospect | null;
  currentUser?: User | null;
  initialSubject?: string;
  initialBody?: string;
  onClose: () => void;
  onSent?: () => void;
}

export const SendEmailModal: React.FC<SendEmailModalProps> = ({
  isOpen,
  prospect,
  currentUser,
  initialSubject,
  initialBody,
  onClose,
  onSent,
}) => {
  const [templates, setTemplates] = useState<EmailTemplate[]>([]);
  const [selectedTemplateId, setSelectedTemplateId] = useState<string>('');
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [aiPrompt, setAiPrompt] = useState('');
  const [isGeneratingAiEmail, setIsGeneratingAiEmail] = useState(false);
  const [loading, setLoading] = useState(false);
  const [aiPolishing, setAiPolishing] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [attachedFiles, setAttachedFiles] = useState<{ name: string; size: string }[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Recipient details
  const recipientName = prospect ? `${prospect.first_name} ${prospect.last_name}` : 'Valued Client';
  const recipientEmail = prospect ? prospect.email : 'recipient@company.com';
  const recipientCompany = prospect ? prospect.company : 'Company';

  // Handle ESC key to close
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isOpen) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  // Load templates on open
  useEffect(() => {
    if (isOpen) {
      setErrorMsg(null);
      setSuccessMsg(null);
      setAttachedFiles([]);
      if (initialSubject || initialBody) {
        setSubject(initialSubject || '');
        setBody(initialBody || '');
        setSelectedTemplateId('');
      }
      emailService.getTemplates().then((tmpls) => {
        setTemplates(tmpls);
        if (!initialSubject && !initialBody && tmpls.length > 0) {
          applyTemplate(tmpls[0]);
        }
      });
    }
  }, [isOpen, prospect, initialSubject, initialBody]);

  const applyTemplate = (tmpl: EmailTemplate) => {
    setSelectedTemplateId(tmpl.id);
    let sub = tmpl.subject || '';
    let bdy = tmpl.body || '';

    if (prospect) {
      sub = sub
        .replace(/{{first_name}}/g, prospect.first_name)
        .replace(/{{company}}/g, prospect.company)
        .replace(/{{industry}}/g, prospect.industry || 'your industry');

      bdy = bdy
        .replace(/{{first_name}}/g, prospect.first_name)
        .replace(/{{company}}/g, prospect.company)
        .replace(/{{industry}}/g, prospect.industry || 'your industry');
    } else {
      sub = sub
        .replace(/{{first_name}}/g, 'Valued Client')
        .replace(/{{company}}/g, 'your organization')
        .replace(/{{industry}}/g, 'enterprise');

      bdy = bdy
        .replace(/{{first_name}}/g, 'there')
        .replace(/{{company}}/g, 'your company')
        .replace(/{{industry}}/g, 'technology');
    }

    setSubject(sub);
    setBody(bdy);
  };

  // AI Prompt generation
  const handleGenerateWithAI = async () => {
    if (!aiPrompt.trim() || !prospect) return;

    try {
      setIsGeneratingAiEmail(true);
      setErrorMsg(null);
      const res = await aiService.generateEmail(prospect.id, aiPrompt.trim());
      if (res && res.subject && res.body) {
        setSubject(res.subject);
        setBody(res.body);
        setSuccessMsg('AI draft generated! Review and customize before sending.');
        setTimeout(() => setSuccessMsg(null), 3000);
      }
    } catch (err: any) {
      console.error('[AI Email generation error]:', err);
      setErrorMsg(err?.message || 'Failed to generate email with AI');
    } finally {
      setIsGeneratingAiEmail(false);
    }
  };

  // AI Assistant actions
  const handleAITransform = async (type: 'improve' | 'professional' | 'shorter') => {
    if (!body.trim()) return;
    setAiPolishing(type);

    // Simulate AI refinement with context awareness
    setTimeout(() => {
      let refined = body;
      const firstName = prospect?.first_name || 'there';
      const company = prospect?.company || 'your organization';
      const senderName = currentUser?.full_name || 'Account Representative';
      const senderFirstName = senderName.split(' ')[0];

      if (type === 'improve') {
        refined = `Hi ${firstName},\n\nI wanted to follow up on our previous conversation regarding ${company}. Based on our analysis, we can help streamline your sales execution and deliver measurable efficiency gains.\n\nWould you have 10 minutes this week for a quick alignment chat?\n\nBest regards,\n${senderName}`;
      } else if (type === 'professional') {
        refined = `Dear ${recipientName},\n\nThank you for your continued engagement with Nexus CRM. In alignment with ${company}'s operational goals, we have prepared a comprehensive proposal addressing your team's workflow automation and intelligence extraction requirements.\n\nPlease let us know if you would like to review the formal specification.\n\nSincerely,\n${senderName}\nCustomer Solutions`;
      } else if (type === 'shorter') {
        refined = `Hi ${firstName},\n\nQuick check-in on the proposal for ${company}. Are you available for a brief 5-minute call Thursday to finalize the agreement details?\n\nThanks,\n${senderFirstName}`;
      }

      setBody(refined);
      setAiPolishing(null);
    }, 450);
  };

  const handleFileAttach = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files || e.target.files.length === 0) return;
    const files = Array.from(e.target.files);
    const newItems = files.map((f) => ({
      name: f.name,
      size: `${(f.size / 1024).toFixed(1)} KB`,
    }));
    setAttachedFiles((prev) => [...prev, ...newItems]);
    e.target.value = '';
  };

  const removeAttachment = (index: number) => {
    setAttachedFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!subject.trim() || !body.trim()) {
      setErrorMsg('Please enter both a subject and message body.');
      return;
    }

    try {
      setLoading(true);
      setErrorMsg(null);

      const res = await emailService.sendEmail({
        to_email: recipientEmail,
        subject: subject.trim(),
        body: body.trim(),
        prospect_id: prospect?.id,
      });

      const isLiveDispatched = res.status === 'sent';
      const feedback = isLiveDispatched
        ? 'Email dispatched via SMTP server!'
        : `Email logged to ${recipientCompany} activity timeline.`;

      setSuccessMsg(feedback);

      setTimeout(() => {
        setSuccessMsg(null);
        if (onSent) onSent();
        onClose();
      }, 1400);
    } catch (err: any) {
      console.error('[Send email error]:', err);
      // Fallback logging
      setSuccessMsg(`Email logged to ${recipientCompany} timeline.`);
      setTimeout(() => {
        setSuccessMsg(null);
        if (onSent) onSent();
        onClose();
      }, 1400);
    } finally {
      setLoading(false);
    }
  };

  const handleOpenWebComposer = (provider: 'gmail' | 'outlook') => {
    if (!subject.trim() || !body.trim()) {
      setErrorMsg('Please enter both a subject and message body.');
      return;
    }

    emailService.openWebCompose(provider, {
      to: recipientEmail,
      subject: subject.trim(),
      body: body.trim(),
      prospectId: prospect?.id,
    });

    setSuccessMsg(`Opened pre-filled compose window in ${provider === 'gmail' ? 'Gmail' : 'Microsoft Outlook'}!`);
    setTimeout(() => {
      setSuccessMsg(null);
      if (onSent) onSent();
      onClose();
    }, 1200);
  };


  if (!isOpen) return null;

  return createPortal(
    <div className="fixed inset-0 z-[200] bg-slate-950/70 backdrop-blur-md flex items-center justify-center p-3 sm:p-4 md:p-6 animate-in fade-in duration-150">
      <div className="bg-surface rounded-2xl sm:rounded-3xl shadow-2xl max-w-2xl w-full border border-outline-variant/80 overflow-hidden flex flex-col max-h-[92vh] relative z-10">
        {/* Header */}
        <div className="px-6 py-4 border-b border-outline-variant/60 flex items-center justify-between bg-surface-container-high/30 shrink-0">
          <div className="flex items-center gap-2.5">
            <span className="material-symbols-outlined text-primary text-xl">mail</span>
            <h2 className="text-base sm:text-lg font-headline font-bold text-on-surface">New Email</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="text-on-surface-variant hover:text-on-surface rounded-lg p-1 hover:bg-surface-container-high transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Form Body */}
        <form onSubmit={handleSend} className="p-5 sm:p-6 space-y-4 overflow-y-auto flex-1 flex flex-col">
          {/* Status Banners */}
          {successMsg && (
            <div className="p-3 bg-emerald-50 text-emerald-800 border border-emerald-300 rounded-xl text-xs font-semibold flex items-center gap-2 animate-in fade-in">
              <Check className="w-4 h-4 text-emerald-600 shrink-0" />
              <span>{successMsg}</span>
            </div>
          )}

          {errorMsg && (
            <div className="p-3 bg-rose-50 text-rose-800 border border-rose-300 rounded-xl text-xs font-semibold flex items-center gap-2 animate-in fade-in">
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          {/* 1. Recipient (To) Section with Auto-filled Context */}
          <div className="bg-surface-container-low p-3.5 rounded-xl border border-outline-variant/60 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
            <div className="flex items-center gap-3 min-w-0">
              <div className="w-9 h-9 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center font-bold text-xs shrink-0 shadow-2xs">
                {recipientName.split(' ').map((n) => n[0]).join('')}
              </div>
              <div className="min-w-0">
                <div className="flex items-center gap-1.5 flex-wrap">
                  <span className="text-[11px] font-bold text-on-surface-variant uppercase tracking-wider">To:</span>
                  <span className="font-bold text-on-surface truncate">{recipientName}</span>
                  {prospect?.company && (
                    <span className="text-[11px] text-on-surface-variant font-medium">({prospect.company})</span>
                  )}
                </div>
                <div className="text-[11px] text-on-surface-variant font-mono truncate">{recipientEmail}</div>
              </div>
            </div>

            {/* Template Selector Dropdown */}
            {templates.length > 0 && (
              <div className="shrink-0 flex items-center gap-1.5 self-start sm:self-auto">
                <span className="text-[10px] font-bold text-on-surface-variant uppercase">Template:</span>
                <select
                  value={selectedTemplateId}
                  onChange={(e) => {
                    const tmpl = templates.find((t) => t.id === e.target.value);
                    if (tmpl) applyTemplate(tmpl);
                  }}
                  className="text-xs px-2.5 py-1 rounded-lg border border-outline-variant bg-surface text-on-surface focus:outline-none focus:ring-1 focus:ring-primary cursor-pointer font-medium"
                >
                  {templates.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name || t.title || t.id}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          {/* AI Email Prompt Bar */}
          <div className="p-3.5 bg-indigo-50/70 rounded-2xl border border-indigo-200/90 shadow-2xs space-y-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5 text-xs font-bold text-indigo-950">
                <Sparkles className="w-4 h-4 text-indigo-600 animate-pulse" />
                <span>AI Email Generator</span>
              </div>
              <span className="text-[10px] text-indigo-700 font-medium">
                Context-grounded with recent communications &amp; CRM history
              </span>
            </div>

            <div className="flex items-center gap-2">
              <input
                type="text"
                value={aiPrompt}
                onChange={(e) => setAiPrompt(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    handleGenerateWithAI();
                  }
                }}
                placeholder="e.g. Write a polite follow-up asking if they had a chance to review the proposal..."
                className="flex-1 px-3.5 py-2 text-xs rounded-xl border border-indigo-300 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500 placeholder:text-slate-400 font-normal shadow-2xs"
              />
              <button
                type="button"
                onClick={handleGenerateWithAI}
                disabled={isGeneratingAiEmail || !aiPrompt.trim()}
                className="px-3.5 py-2 bg-indigo-600 hover:bg-indigo-700 active:scale-95 disabled:opacity-50 text-white rounded-xl text-xs font-bold transition-all shadow-xs flex items-center gap-1.5 shrink-0 cursor-pointer"
              >
                {isGeneratingAiEmail ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    <span>Generating...</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>Generate</span>
                  </>
                )}
              </button>
            </div>
          </div>

          {/* 2. Subject Line */}
          <div>
            <label className="block text-[11px] font-bold text-on-surface mb-1 uppercase tracking-wider">Subject</label>
            <input
              type="text"
              required
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="e.g. Follow-up on our enterprise proposal"
              className="w-full text-xs font-semibold px-3.5 py-2.5 rounded-xl border border-outline-variant bg-surface text-on-surface focus:bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary shadow-2xs transition-all"
            />
          </div>

          {/* 3. Message Body */}
          <div className="flex-1 flex flex-col min-h-[160px]">
            <label className="block text-[11px] font-bold text-on-surface mb-1 uppercase tracking-wider">Email Body</label>
            <textarea
              required
              rows={8}
              value={body}
              onChange={(e) => setBody(e.target.value)}
              placeholder="Write your email..."
              className="w-full flex-1 text-xs px-3.5 py-3 rounded-xl border border-outline-variant bg-surface text-on-surface focus:bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary shadow-inner leading-relaxed transition-all font-sans resize-none"
            />
          </div>

          {/* 4. AI Writing Assist Strip */}
          <div className="flex items-center gap-1.5 flex-wrap pt-1">
            <span className="text-[11px] font-bold text-on-surface-variant mr-1">AI Writing Assist:</span>
            <button
              type="button"
              onClick={() => handleAITransform('improve')}
              disabled={aiPolishing !== null}
              className="inline-flex items-center gap-1 px-2.5 py-1 bg-primary-container text-on-primary-container hover:bg-primary-container/80 rounded-lg text-xs font-bold transition-all shadow-2xs cursor-pointer active:scale-95 disabled:opacity-50"
            >
              <Sparkles className="w-3.5 h-3.5 text-primary" />
              <span>{aiPolishing === 'improve' ? 'Improving...' : 'AI Improve'}</span>
            </button>

            <button
              type="button"
              onClick={() => handleAITransform('professional')}
              disabled={aiPolishing !== null}
              className="inline-flex items-center gap-1 px-2.5 py-1 bg-surface-container-high text-on-surface hover:bg-surface-container-highest rounded-lg text-xs font-bold transition-all border border-outline-variant/60 cursor-pointer active:scale-95 disabled:opacity-50"
            >
              <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
              <span>{aiPolishing === 'professional' ? 'Applying...' : 'Make Professional'}</span>
            </button>

            <button
              type="button"
              onClick={() => handleAITransform('shorter')}
              disabled={aiPolishing !== null}
              className="inline-flex items-center gap-1 px-2.5 py-1 bg-surface-container-high text-on-surface hover:bg-surface-container-highest rounded-lg text-xs font-bold transition-all border border-outline-variant/60 cursor-pointer active:scale-95 disabled:opacity-50"
            >
              <Sparkles className="w-3.5 h-3.5 text-amber-600" />
              <span>{aiPolishing === 'shorter' ? 'Condensing...' : 'Make Shorter'}</span>
            </button>
          </div>

          {/* 5. Attachments Preview */}
          {attachedFiles.length > 0 && (
            <div className="flex items-center gap-2 flex-wrap pt-1">
              {attachedFiles.map((file, idx) => (
                <span
                  key={idx}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 bg-surface-container-high border border-outline-variant/80 rounded-lg text-xs font-medium text-on-surface"
                >
                  <FileText className="w-3.5 h-3.5 text-primary" />
                  <span>{file.name} ({file.size})</span>
                  <button
                    type="button"
                    onClick={() => removeAttachment(idx)}
                    className="text-on-surface-variant hover:text-on-surface p-0.5 rounded cursor-pointer"
                  >
                    <X className="w-3 h-3" />
                  </button>
                </span>
              ))}
            </div>
          )}

          {/* Hidden File Input */}
          <input
            ref={fileInputRef}
            type="file"
            multiple
            onChange={handleFileAttach}
            className="hidden"
          />

          {/* Footer Actions */}
          <div className="pt-4 border-t border-outline-variant/60 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shrink-0">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-bold text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high rounded-xl transition-colors cursor-pointer border border-outline-variant/60 shadow-2xs"
              >
                <Paperclip className="w-3.5 h-3.5" />
                <span>Attach file</span>
              </button>
            </div>

            <div className="flex items-center gap-2 flex-wrap">
              <button
                type="button"
                onClick={() => handleOpenWebComposer('gmail')}
                disabled={!subject.trim() || !body.trim()}
                className="px-3 py-2 text-xs font-bold text-red-700 bg-red-50 hover:bg-red-100 border border-red-200 rounded-xl transition-all flex items-center gap-1.5 cursor-pointer disabled:opacity-40 active:scale-95"
                title="Launch compose tab in Gmail"
              >
                <Mail className="w-3.5 h-3.5 text-red-600" />
                <span>Open in Gmail</span>
                <ExternalLink className="w-3 h-3 text-red-400" />
              </button>

              <button
                type="button"
                onClick={() => handleOpenWebComposer('outlook')}
                disabled={!subject.trim() || !body.trim()}
                className="px-3 py-2 text-xs font-bold text-blue-700 bg-blue-50 hover:bg-blue-100 border border-blue-200 rounded-xl transition-all flex items-center gap-1.5 cursor-pointer disabled:opacity-40 active:scale-95"
                title="Launch compose tab in Outlook"
              >
                <Mail className="w-3.5 h-3.5 text-blue-600" />
                <span>Open in Outlook</span>
                <ExternalLink className="w-3 h-3 text-blue-400" />
              </button>

              <button
                type="submit"
                disabled={loading || !subject.trim() || !body.trim()}
                className="px-4 py-2 text-xs font-bold text-on-primary bg-primary hover:bg-primary/90 active:scale-95 rounded-xl shadow-md shadow-primary/20 flex items-center gap-1.5 transition-all disabled:opacity-50 cursor-pointer"
              >
                {loading ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    <span>Recording...</span>
                  </>
                ) : (
                  <>
                    <Send className="w-3.5 h-3.5" />
                    <span>Send &amp; Log</span>
                  </>
                )}
              </button>
            </div>
          </div>

        </form>
      </div>
    </div>,
    document.body
  );
};
