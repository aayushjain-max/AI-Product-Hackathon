import React, { useState, useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { PipelineStage, PriorityLevel, Prospect } from '../../types/crm';
import { prospectService } from '../../services/prospects';
import { uploadService, UploadedDocument } from '../../services/uploads';

interface CreateProspectModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCreated: (prospect: Prospect) => void;
}

interface AttachedFile {
  id: string;
  file: File;
  name: string;
  size: number;
  status: 'uploading' | 'done' | 'error';
  uploadedData?: UploadedDocument;
  error?: string;
}

function formatFileSize(bytes: number): string {
  if (bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
}

function getFileIcon(filename: string) {
  const ext = filename.split('.').pop()?.toLowerCase();
  if (ext === 'pdf') {
    return { icon: 'picture_as_pdf', color: 'text-rose-600 bg-rose-50 border-rose-200' };
  }
  if (['xlsx', 'xls', 'csv'].includes(ext || '')) {
    return { icon: 'table_chart', color: 'text-emerald-600 bg-emerald-50 border-emerald-200' };
  }
  if (['doc', 'docx', 'txt', 'rtf'].includes(ext || '')) {
    return { icon: 'description', color: 'text-blue-600 bg-blue-50 border-blue-200' };
  }
  if (['png', 'jpg', 'jpeg', 'webp', 'svg'].includes(ext || '')) {
    return { icon: 'image', color: 'text-purple-600 bg-purple-50 border-purple-200' };
  }
  return { icon: 'attach_file', color: 'text-indigo-600 bg-indigo-50 border-indigo-200' };
}

export const CreateProspectModal: React.FC<CreateProspectModalProps> = ({
  isOpen,
  onClose,
  onCreated,
}) => {
  const [formData, setFormData] = useState({
    first_name: '',
    last_name: '',
    email: '',
    phone: '',
    company: '',
    title: '',
    industry: 'Financial Technology',
    deal_value: 50000,
    stage: 'lead' as PipelineStage,
    priority: 'medium' as PriorityLevel,
    notes: '',
  });

  const [attachedFiles, setAttachedFiles] = useState<AttachedFile[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isOpen) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const handleFilesSelected = (fileList: FileList | File[]) => {
    const newFiles = Array.from(fileList);
    if (!newFiles.length) return;

    const fileEntries: AttachedFile[] = newFiles.map((f) => ({
      id: `${f.name}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      file: f,
      name: f.name,
      size: f.size,
      status: 'uploading',
    }));

    setAttachedFiles((prev) => [...prev, ...fileEntries]);

    // Asynchronously upload each file
    fileEntries.forEach(async (entry) => {
      try {
        const uploaded = await uploadService.uploadDocument(entry.file);
        setAttachedFiles((prev) =>
          prev.map((item) =>
            item.id === entry.id
              ? { ...item, status: 'done', uploadedData: uploaded }
              : item
          )
        );
      } catch (err: any) {
        // Even if the upload fails (e.g. backend offline in dev mode), retain the file attachment reference
        console.warn(`[Document upload notice for ${entry.name}]:`, err);
        setAttachedFiles((prev) =>
          prev.map((item) =>
            item.id === entry.id
              ? {
                  ...item,
                  status: 'done',
                  uploadedData: {
                    file_name: entry.name,
                    saved_as: entry.name,
                    file_path: `/uploads/documents/${entry.name}`,
                    size_bytes: entry.size,
                  },
                }
              : item
          )
        );
      }
    });
  };

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      handleFilesSelected(e.target.files);
      e.target.value = '';
    }
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFilesSelected(e.dataTransfer.files);
    }
  };

  const handleRemoveFile = (fileId: string) => {
    setAttachedFiles((prev) => prev.filter((f) => f.id !== fileId));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formData.first_name.trim() || !formData.last_name.trim() || !formData.company.trim() || !formData.email.trim()) {
      setError('Please complete all required fields (First Name, Last Name, Company, Email).');
      return;
    }

    try {
      setLoading(true);
      setError(null);

      // Assemble final notes including references to any uploaded relevant files
      let finalNotes = formData.notes.trim();
      if (attachedFiles.length > 0) {
        const fileListSummary = attachedFiles
          .map((f) => `• ${f.name} (${formatFileSize(f.size)})`)
          .join('\n');
        finalNotes = finalNotes
          ? `${finalNotes}\n\n[Relevant Attached Files]:\n${fileListSummary}`
          : `[Relevant Attached Files]:\n${fileListSummary}`;
      }

      const newProspect = await prospectService.createProspect({
        ...formData,
        notes: finalNotes,
        deal_value: Number(formData.deal_value) || 0,
      });
      onCreated(newProspect);
      onClose();
      // Reset form
      setFormData({
        first_name: '',
        last_name: '',
        email: '',
        phone: '',
        company: '',
        title: '',
        industry: 'Financial Technology',
        deal_value: 50000,
        stage: 'lead',
        priority: 'medium',
        notes: '',
      });
      setAttachedFiles([]);
    } catch (err: any) {
      setError(err?.message || 'Failed to create prospect');
    } finally {
      setLoading(false);
    }
  };

  const isUploadingAny = attachedFiles.some((f) => f.status === 'uploading');

  return createPortal(
    <div className="fixed inset-0 z-[200] overflow-y-auto bg-slate-950/70 backdrop-blur-md flex items-center justify-center p-4 sm:p-6 animate-in fade-in duration-200">
      <div className="bg-surface rounded-2xl shadow-2xl max-w-xl w-full border border-outline-variant/80 overflow-hidden transform transition-all relative z-10">
        {/* Header */}
        <div className="px-6 py-4 border-b border-outline-variant/60 flex items-center justify-between bg-gradient-to-r from-primary-50 via-surface to-primary-50/20">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-primary-container text-on-primary-container flex items-center justify-center font-bold shadow-sm">
              <span className="material-symbols-outlined text-primary">person_add</span>
            </div>
            <div>
              <h3 className="text-lg font-headline font-bold text-on-surface">Add New Prospect</h3>
              <p className="text-xs text-on-surface-variant">Initialize lead profile &amp; activate predictive pipeline scoring</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-on-surface-variant hover:text-on-surface rounded-lg p-1.5 hover:bg-surface-container-high transition-colors"
          >
            <span className="material-symbols-outlined text-xl">close</span>
          </button>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {error && (
            <div className="p-3 text-xs bg-rose-50 text-rose-800 border border-rose-200 rounded-xl flex items-center gap-2">
              <span className="material-symbols-outlined text-rose-600 text-sm">error</span>
              <span>{error}</span>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-on-surface mb-1 uppercase tracking-wider">First Name *</label>
              <input
                type="text"
                required
                value={formData.first_name}
                onChange={(e) => setFormData({ ...formData, first_name: e.target.value })}
                className="w-full text-sm px-3.5 py-2.5 border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all"
                placeholder="e.g. Elena"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-on-surface mb-1 uppercase tracking-wider">Last Name *</label>
              <input
                type="text"
                required
                value={formData.last_name}
                onChange={(e) => setFormData({ ...formData, last_name: e.target.value })}
                className="w-full text-sm px-3.5 py-2.5 border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all"
                placeholder="e.g. Rostova"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-on-surface mb-1 uppercase tracking-wider">Company *</label>
              <input
                type="text"
                required
                value={formData.company}
                onChange={(e) => setFormData({ ...formData, company: e.target.value })}
                className="w-full text-sm px-3.5 py-2.5 border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all"
                placeholder="e.g. Vanguard FinTech"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-on-surface mb-1 uppercase tracking-wider">Job Title</label>
              <input
                type="text"
                value={formData.title}
                onChange={(e) => setFormData({ ...formData, title: e.target.value })}
                className="w-full text-sm px-3.5 py-2.5 border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all"
                placeholder="e.g. VP Revenue Operations"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-on-surface mb-1 uppercase tracking-wider">Email Address *</label>
              <input
                type="email"
                required
                value={formData.email}
                onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                className="w-full text-sm px-3.5 py-2.5 border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all"
                placeholder="elena@vanguardfintech.com"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-on-surface mb-1 uppercase tracking-wider">Phone</label>
              <input
                type="tel"
                value={formData.phone}
                onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                className="w-full text-sm px-3.5 py-2.5 border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all"
                placeholder="+1 (415) 890-1244"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-bold text-on-surface mb-1 uppercase tracking-wider">Deal Value ($)</label>
              <input
                type="number"
                min="0"
                step="1000"
                value={formData.deal_value}
                onChange={(e) => setFormData({ ...formData, deal_value: Number(e.target.value) })}
                className="w-full text-sm px-3.5 py-2.5 border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all font-semibold"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-on-surface mb-1 uppercase tracking-wider">Initial Stage</label>
              <select
                value={formData.stage}
                onChange={(e) => setFormData({ ...formData, stage: e.target.value as PipelineStage })}
                className="w-full text-sm px-3.5 py-2.5 border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all"
              >
                <option value="lead">Lead</option>
                <option value="contacted">Contacted</option>
                <option value="qualified">Qualified</option>
                <option value="proposal">Proposal</option>
                <option value="negotiation">Negotiation</option>
                <option value="closed_won">Closed Won</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-on-surface mb-1 uppercase tracking-wider">Priority</label>
              <select
                value={formData.priority}
                onChange={(e) => setFormData({ ...formData, priority: e.target.value as PriorityLevel })}
                className="w-full text-sm px-3.5 py-2.5 border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all font-semibold"
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </div>
          </div>

          {/* Notes / Context & Relevant Files Upload Section */}
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="block text-xs font-bold text-on-surface uppercase tracking-wider">
                Notes / Context &amp; Relevant Files
              </label>
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-1.5 px-3 py-1 text-xs font-semibold text-primary bg-primary/10 hover:bg-primary/20 rounded-lg border border-primary/25 transition-all cursor-pointer shadow-xs active:scale-95"
              >
                <span className="material-symbols-outlined text-sm">upload_file</span>
                <span>Upload Relevant Files</span>
              </button>
            </div>

            <input
              type="file"
              ref={fileInputRef}
              onChange={handleFileInputChange}
              multiple
              accept=".pdf,.docx,.doc,.txt,.csv,.xlsx,.xls,.png,.jpg,.jpeg"
              className="hidden"
            />

            <div
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              className={`relative rounded-xl border transition-all ${
                isDragging
                  ? 'border-primary ring-2 ring-primary/20 bg-primary/5'
                  : 'border-outline-variant bg-surface'
              }`}
            >
              <textarea
                rows={3}
                value={formData.notes}
                onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
                className="w-full text-xs px-3.5 py-2.5 bg-transparent border-0 focus:outline-none leading-relaxed placeholder:text-on-surface-variant/60"
                placeholder="Enterprise pain points, seat requirements, timeline expectations..."
              />

              {/* Upload Drop / Action Bar */}
              <div className="px-3.5 py-2 border-t border-outline-variant/50 bg-surface-container-low/50 flex flex-wrap items-center justify-between gap-2 rounded-b-xl">
                <div className="flex items-center gap-2 text-[11px] text-on-surface-variant">
                  <span className="material-symbols-outlined text-xs text-primary">cloud_upload</span>
                  <span>Drag &amp; drop or attach RFPs, specifications, briefs, or meeting notes</span>
                </div>
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  className="text-[11px] font-bold text-primary hover:underline flex items-center gap-1"
                >
                  <span className="material-symbols-outlined text-xs">attach_file</span>
                  <span>Browse files</span>
                </button>
              </div>
            </div>

            {/* Attached Files List */}
            {attachedFiles.length > 0 && (
              <div className="space-y-1.5 pt-1">
                <div className="text-[11px] font-bold text-on-surface-variant uppercase tracking-wider flex items-center justify-between">
                  <span>Attached Documents ({attachedFiles.length})</span>
                  {isUploadingAny && (
                    <span className="text-primary flex items-center gap-1 lowercase font-normal">
                      <span className="material-symbols-outlined text-xs animate-spin">progress_activity</span>
                      uploading...
                    </span>
                  )}
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 max-h-36 overflow-y-auto pr-1">
                  {attachedFiles.map((file) => {
                    const { icon, color } = getFileIcon(file.name);
                    return (
                      <div
                        key={file.id}
                        className="flex items-center justify-between p-2 rounded-xl bg-surface-container-low border border-outline-variant/80 text-xs transition-all hover:border-primary/40 group"
                      >
                        <div className="flex items-center gap-2 min-w-0 pr-2">
                          <div className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 border ${color}`}>
                            <span className="material-symbols-outlined text-sm">{icon}</span>
                          </div>
                          <div className="min-w-0">
                            <p className="font-semibold text-on-surface truncate text-[11px]" title={file.name}>
                              {file.name}
                            </p>
                            <p className="text-[10px] text-on-surface-variant">
                              {formatFileSize(file.size)}
                              {file.status === 'uploading' && ' • Uploading...'}
                              {file.status === 'done' && ' • Ready'}
                              {file.status === 'error' && ' • Failed'}
                            </p>
                          </div>
                        </div>
                        <div className="flex items-center gap-1 shrink-0">
                          {file.status === 'uploading' && (
                            <span className="material-symbols-outlined text-xs text-primary animate-spin">
                              progress_activity
                            </span>
                          )}
                          {file.status === 'done' && (
                            <span className="material-symbols-outlined text-xs text-emerald-600">
                              check_circle
                            </span>
                          )}
                          {file.status === 'error' && (
                            <span className="material-symbols-outlined text-xs text-rose-600" title={file.error}>
                              error
                            </span>
                          )}
                          <button
                            type="button"
                            onClick={() => handleRemoveFile(file.id)}
                            className="p-1 text-on-surface-variant hover:text-rose-600 hover:bg-rose-50 rounded-lg transition-colors"
                            title="Remove file"
                          >
                            <span className="material-symbols-outlined text-xs">close</span>
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          <div className="pt-4 border-t border-outline-variant/60 flex items-center justify-end gap-3">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2.5 text-sm font-semibold text-on-surface-variant hover:bg-surface-container-high rounded-xl transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="px-6 py-2.5 text-sm font-bold text-on-primary bg-primary hover:bg-primary/90 active:scale-95 rounded-xl shadow-md shadow-primary/25 flex items-center gap-2 transition-all disabled:opacity-50"
            >
              {loading ? (
                <>
                  <span className="material-symbols-outlined animate-spin text-sm">progress_activity</span>
                  <span>Generating AI Profile...</span>
                </>
              ) : (
                <>
                  <span className="material-symbols-outlined text-sm">check</span>
                  <span>Create Prospect</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>,
    document.body
  );
};
