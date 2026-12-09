import React, { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Eye,
  FileText,
  Loader2,
  Trash2,
  Upload,
} from 'lucide-react';
import { useSkillora } from '../context/SkilloraContext';
import { formatFileSize, validateResumeFile } from '../utils/careerEngine';

export function AnalyzePage() {
  const {
    resumes,
    selectedResumeId,
    setSelectedResumeId,
    deleteResumeById,
    extractResumeText,
    jobs,
    selectedJobId,
    setSelectedJobId,
    jobDescription,
    setJobDescription,
    executeAnalysis,
    navigate,
  } = useSkillora();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [customRoleTitle, setCustomRoleTitle] = useState('');
  const [isDragging, setIsDragging] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [deletingResumeId, setDeletingResumeId] = useState<number | null>(null);
  const [previewText, setPreviewText] = useState<{ fileName: string; text: string } | null>(null);
  const [loadingPreviewId, setLoadingPreviewId] = useState<number | null>(null);

  const [resumeError, setResumeError] = useState<string | null>(null);
  const [resumeSuccess, setResumeSuccess] = useState<string | null>(null);
  const [jdError, setJdError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [analyzing, setAnalyzing] = useState(false);

  const selectedJob = jobs.find((j) => j.job_id === selectedJobId) ?? null;

  useEffect(() => {
    if (selectedJob && !jobDescription) {
      setJobDescription(selectedJob.job_description);
    }
  }, [selectedJob, jobDescription, setJobDescription]);

  const processSelectedFile = (file: File) => {
    setResumeError(null);
    setResumeSuccess(null);
    const check = validateResumeFile({
      name: file.name,
      size: file.size,
      type: file.type,
    });

    if (!check.valid || !check.extension) {
      setSelectedFile(null);
      setResumeError(check.error ?? 'Invalid file.');
      return;
    }

    setSelectedFile(file);
    setSelectedResumeId(null);
    setUploadProgress(0);
    setResumeSuccess(
      `Selected "${file.name}" (${formatFileSize(file.size)}). It will be processed temporarily for AI analysis and deleted automatically afterward.`
    );
    setSubmitError(null);
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      processSelectedFile(file);
    }
    e.target.value = '';
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) {
      processSelectedFile(file);
    }
  };

  const handleDeleteResume = async (resumeId: number, fileName: string) => {
    setResumeError(null);
    setResumeSuccess(null);
    try {
      setDeletingResumeId(resumeId);
      await deleteResumeById(resumeId);
      if (previewText?.fileName === fileName) {
        setPreviewText(null);
      }
      setResumeSuccess(`Deleted "${fileName}".`);
    } catch (err) {
      setResumeError(err instanceof Error ? err.message : 'Failed to delete resume.');
    } finally {
      setDeletingResumeId(null);
    }
  };

  const handlePreviewResume = async (resumeId: number) => {
    setResumeError(null);
    try {
      setLoadingPreviewId(resumeId);
      const data = await extractResumeText(resumeId);
      setPreviewText({ fileName: data.file_name, text: data.extracted_text });
    } catch (err) {
      setResumeError(err instanceof Error ? err.message : 'Could not extract text from resume.');
    } finally {
      setLoadingPreviewId(null);
    }
  };

  const handleJobSelect = (jobId: number) => {
    setSelectedJobId(jobId);
    setJdError(null);
    setSubmitError(null);
  };

  const handleRunAnalysis = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitError(null);

    let hasError = false;
    if (!selectedFile && !selectedResumeId) {
      setResumeError('Please select a PDF/DOCX resume file before running analysis.');
      hasError = true;
    } else {
      setResumeError(null);
    }

    if (jobDescription.trim().length < 40) {
      setJdError('Please select a job role or paste a job description (at least 40 characters).');
      hasError = true;
    } else {
      setJdError(null);
    }

    if (hasError || (!selectedFile && !selectedResumeId)) return;

    try {
      setAnalyzing(true);
      await executeAnalysis({
        resumeId: selectedResumeId,
        file: selectedFile,
        jobId: selectedJobId,
        customJobTitle: customRoleTitle.trim() || undefined,
        customJobDescription: jobDescription,
        onUploadProgress: (pct) => setUploadProgress(pct),
      });
      setSelectedFile(null);
      navigate('results');
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Unable to complete AI analysis.');
    } finally {
      setAnalyzing(false);
    }
  };

  const charCount = jobDescription.length;
  const isCustomModified = Boolean(
    selectedJob && jobDescription.trim() && jobDescription.trim() !== selectedJob.job_description.trim()
  );

  return (
    <div className="space-y-8">
      <div className="pb-6 border-b border-[#E4DDD0] dark:border-[#29241D]">
        <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
          AI Career Analysis Workflow
        </p>
        <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight mt-1 text-[#171512] dark:text-[#F7F4ED]">
          Evaluate your resume against a target role
        </h1>
        <p className="mt-1.5 text-sm text-[#5C5549] dark:text-[#B5AEA1] max-w-2xl">
          Upload a PDF or DOCX resume, select a target job role (or customize the job description),
          and run AI-powered readiness &amp; skill-gap analysis.
        </p>
      </div>

      <form onSubmit={handleRunAnalysis} noValidate className="space-y-8">
        {/* Step 1: Resume Upload & Saved Resumes */}
        <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 space-y-5">
          <div>
            <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
              01. Upload or Select Resume
            </h2>
            <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1] mt-0.5">
              Accepted formats: PDF (.pdf) or Word (.docx) · Maximum file size 2.5 MB
            </p>
          </div>

          <input
            ref={fileInputRef}
            id="resume-file-input"
            type="file"
            accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            onChange={handleFileChange}
            className="sr-only"
          />

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            className={`rounded-xl border-2 border-dashed p-6 sm:p-8 text-center transition-colors ${
              isDragging
                ? 'border-[#D99B0E] dark:border-[#F5B82E] bg-[#F5B82E]/10'
                : resumeError
                  ? 'border-[#DC2626]/70 bg-[#DC2626]/5'
                  : 'border-[#D8CFC0] dark:border-[#342E25] bg-[#FAF8F3] dark:bg-[#0C0B09]'
            }`}
          >
            {analyzing && selectedFile ? (
              <div className="flex flex-col items-center py-2 space-y-3 max-w-xs mx-auto">
                <Loader2 className="h-7 w-7 text-[#D99B0E] dark:text-[#F5B82E] animate-spin" />
                <p className="text-sm font-medium text-[#171512] dark:text-[#F7F4ED]">
                  Uploading &amp; analyzing {selectedFile.name}… {uploadProgress}%
                </p>
                <div className="w-full h-2 rounded-full bg-[#E4DDD0] dark:bg-[#29241D] overflow-hidden">
                  <div
                    className="h-full bg-[#D99B0E] dark:bg-[#F5B82E] transition-[width] duration-150"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              </div>
            ) : (
              <>
                <Upload
                  className="h-7 w-7 mx-auto text-[#8C5E00] dark:text-[#F5B82E]"
                  aria-hidden="true"
                />
                <p className="mt-3 text-sm font-semibold text-[#171512] dark:text-[#F7F4ED]">
                  {selectedFile
                    ? `Selected: ${selectedFile.name} (${formatFileSize(selectedFile.size)})`
                    : 'Drag and drop your resume here'}
                </p>
                <p className="mt-1 text-xs text-[#5C5549] dark:text-[#B5AEA1]">
                  Supports PDF and DOCX files up to 2.5 MB (processed temporarily, never stored permanently)
                </p>
                <button
                  type="button"
                  disabled={analyzing}
                  onClick={() => fileInputRef.current?.click()}
                  className="mt-4 inline-flex items-center justify-center gap-2 h-10 px-5 rounded-lg border border-[#D99B0E] dark:border-[#F5B82E] text-[#8C5E00] dark:text-[#F5B82E] hover:bg-[#F5B82E]/10 text-xs font-semibold transition-colors cursor-pointer disabled:opacity-50"
                >
                  <span>{selectedFile ? 'Change File' : 'Browse Files'}</span>
                </button>
              </>
            )}
          </div>

          {/* Saved Resumes List */}
          <div className="space-y-3">
            <p className="text-xs font-semibold text-[#787062] dark:text-[#8C8578]">
              Your Uploaded Resumes ({resumes.length})
            </p>
            {resumes.length === 0 ? (
              <p className="text-xs text-[#787062] dark:text-[#8C8578] py-2">
                No resumes uploaded yet. Upload a PDF or DOCX file above to get started.
              </p>
            ) : (
              <div className="divide-y divide-[#E4DDD0] dark:divide-[#29241D] rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#1B1813]">
                {resumes.map((item) => {
                  const isSelected = selectedResumeId === item.resume_id;
                  return (
                    <div
                      key={item.resume_id}
                      className={`p-3.5 sm:p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                        isSelected ? 'bg-[#F5B82E]/10' : ''
                      }`}
                    >
                      <button
                        type="button"
                        disabled={analyzing}
                        onClick={() => {
                          setSelectedResumeId(item.resume_id);
                          setSelectedFile(null);
                          setResumeError(null);
                        }}
                        className="flex items-start gap-3 min-w-0 text-left flex-1 cursor-pointer"
                      >
                        <div
                          className={`h-9 w-9 rounded-lg inline-flex items-center justify-center shrink-0 ${
                            isSelected
                              ? 'bg-[#F5B82E] text-[#0C0B09]'
                              : 'bg-[#E4DDD0]/70 dark:bg-[#29241D] text-[#8C5E00] dark:text-[#F5B82E]'
                          }`}
                        >
                          <FileText className="h-4 w-4" aria-hidden="true" />
                        </div>
                        <div className="min-w-0">
                          <p className="text-sm font-semibold text-[#171512] dark:text-[#F7F4ED] truncate">
                            {item.file_name}
                            {isSelected && (
                              <span className="ml-2 text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
                                · Selected
                              </span>
                            )}
                          </p>
                          <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1] mt-0.5 font-mono tabular-nums">
                            {(item.file_type || 'pdf').toUpperCase()}
                            {item.uploaded_at
                              ? ` · Uploaded ${new Date(item.uploaded_at).toLocaleDateString()}`
                              : ''}
                          </p>
                        </div>
                      </button>

                      <div className="flex items-center gap-2 shrink-0">
                        <button
                          type="button"
                          disabled={loadingPreviewId === item.resume_id || analyzing}
                          onClick={() => void handlePreviewResume(item.resume_id)}
                          className="inline-flex items-center gap-1.5 h-8 px-2.5 rounded-md border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] text-xs font-medium hover:border-[#D99B0E] dark:hover:border-[#F5B82E] cursor-pointer disabled:opacity-50"
                        >
                          {loadingPreviewId === item.resume_id ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                          ) : (
                            <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                          )}
                          <span>Preview Text</span>
                        </button>
                        <button
                          type="button"
                          disabled={deletingResumeId === item.resume_id || analyzing}
                          onClick={() => void handleDeleteResume(item.resume_id, item.file_name)}
                          aria-label={`Delete ${item.file_name}`}
                          className="inline-flex items-center gap-1.5 h-8 px-2.5 rounded-md border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] text-xs font-medium text-[#DC2626] dark:text-[#F87171] hover:border-[#DC2626] cursor-pointer disabled:opacity-50"
                        >
                          {deletingResumeId === item.resume_id ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                          ) : (
                            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                          )}
                          <span>Delete</span>
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {previewText && (
            <div className="rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#0C0B09] p-4 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-semibold text-[#171512] dark:text-[#F7F4ED]">
                  Extracted Text · {previewText.fileName}
                </p>
                <button
                  type="button"
                  onClick={() => setPreviewText(null)}
                  className="text-xs text-[#787062] hover:text-[#171512] dark:hover:text-[#F7F4ED] cursor-pointer"
                >
                  Close
                </button>
              </div>
              <pre className="max-h-48 overflow-y-auto whitespace-pre-wrap text-xs leading-relaxed text-[#5C5549] dark:text-[#B5AEA1] font-sans">
                {previewText.text}
              </pre>
            </div>
          )}

          {resumeError && (
            <p
              role="alert"
              className="flex items-center gap-2 text-xs font-medium text-[#DC2626] dark:text-[#F87171]"
            >
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{resumeError}</span>
            </p>
          )}
          {resumeSuccess && !resumeError && (
            <p
              role="status"
              className="flex items-center gap-2 text-xs font-medium text-[#15803D] dark:text-[#4ADE80]"
            >
              <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{resumeSuccess}</span>
            </p>
          )}
        </section>

        {/* Step 2: Target Role Selection from Backend Catalog */}
        <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 space-y-4">
          <div>
            <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
              02. Select Target Job Role
            </h2>
            <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1] mt-0.5">
              Choose from Skillora&apos;s catalog roles or your previously saved custom jobs.
            </p>
          </div>

          {jobs.length === 0 ? (
            <p className="text-xs text-[#787062]">Loading available job roles…</p>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
              {jobs.map((job) => {
                const active = selectedJobId === job.job_id;
                return (
                  <button
                    key={job.job_id}
                    type="button"
                    disabled={analyzing}
                    aria-pressed={active}
                    onClick={() => handleJobSelect(job.job_id)}
                    className={`px-3.5 py-3 rounded-lg border text-left text-xs sm:text-sm font-medium transition-colors cursor-pointer truncate disabled:opacity-50 ${
                      active
                        ? 'bg-[#F5B82E] border-[#F5B82E] text-[#0C0B09] font-semibold'
                        : 'bg-[#FAF8F3] dark:bg-[#0C0B09] border-[#E4DDD0] dark:border-[#29241D] text-[#171512] dark:text-[#F7F4ED] hover:border-[#D99B0E] dark:hover:border-[#F5B82E]/60'
                    }`}
                  >
                    {job.job_title}
                  </button>
                );
              })}
            </div>
          )}
        </section>

        {/* Step 3: Job Description */}
        <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <label
                htmlFor="job-description-textarea"
                className="block font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]"
              >
                03. Review or Customize Job Description
              </label>
              <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1] mt-0.5">
                Editing this text automatically saves a custom job posting for AI matching.
              </p>
            </div>
            <div className="flex items-center gap-3">
              {selectedJob && isCustomModified && (
                <button
                  type="button"
                  disabled={analyzing}
                  onClick={() => {
                    setJobDescription(selectedJob.job_description);
                    setCustomRoleTitle('');
                    setJdError(null);
                  }}
                  className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 cursor-pointer disabled:opacity-50"
                >
                  Reset to {selectedJob.job_title} JD
                </button>
              )}
              {charCount > 0 && (
                <button
                  type="button"
                  disabled={analyzing}
                  onClick={() => {
                    setJobDescription('');
                    setJdError(null);
                  }}
                  className="text-xs font-medium text-[#787062] hover:text-[#171512] dark:hover:text-[#F7F4ED] cursor-pointer disabled:opacity-50"
                >
                  Clear
                </button>
              )}
            </div>
          </div>

          {isCustomModified && (
            <div>
              <label htmlFor="custom-role-title" className="block text-xs font-semibold mb-1.5">
                Custom Job Title (optional)
              </label>
              <input
                id="custom-role-title"
                type="text"
                disabled={analyzing}
                value={customRoleTitle}
                onChange={(e) => setCustomRoleTitle(e.target.value)}
                placeholder={selectedJob?.job_title || 'e.g. Junior Python Backend Engineer'}
                className="w-full sm:max-w-md h-10 px-3 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#0C0B09] text-sm text-[#171512] dark:text-[#F7F4ED]"
              />
            </div>
          )}

          <textarea
            id="job-description-textarea"
            rows={7}
            disabled={analyzing}
            value={jobDescription}
            onChange={(e) => {
              setJobDescription(e.target.value);
              if (e.target.value.trim().length >= 40) setJdError(null);
            }}
            placeholder="Select a target role above or paste a job description here…"
            className={`w-full rounded-lg border p-4 text-sm leading-relaxed bg-[#FAF8F3] dark:bg-[#0C0B09] text-[#171512] dark:text-[#F7F4ED] placeholder:text-[#787062] focus:outline-none focus:ring-2 transition-colors resize-y ${
              jdError
                ? 'border-[#DC2626] focus:ring-[#DC2626]/30'
                : 'border-[#E4DDD0] dark:border-[#29241D] focus:border-[#D99B0E] dark:focus:border-[#F5B82E] focus:ring-[#F5B82E]/25'
            }`}
          />

          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <div>
              {jdError ? (
                <p
                  role="alert"
                  className="flex items-center gap-1.5 font-medium text-[#DC2626] dark:text-[#F87171]"
                >
                  <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>{jdError}</span>
                </p>
              ) : charCount === 0 ? (
                <span className="text-[#787062] dark:text-[#8C8578]">
                  Select a target role above or paste a job description.
                </span>
              ) : (
                <span className="text-[#15803D] dark:text-[#4ADE80]">
                  {isCustomModified
                    ? 'Custom job description ready — will be saved to your job roles.'
                    : 'Job description ready for AI analysis.'}
                </span>
              )}
            </div>
            <span className="font-mono tabular-nums text-[#787062] dark:text-[#8C8578]">
              {charCount.toLocaleString()} characters
            </span>
          </div>
        </section>

        {submitError && (
          <div
            role="alert"
            className="rounded-lg border border-[#DC2626]/50 bg-[#DC2626]/10 px-4 py-3 flex items-center gap-2.5 text-sm text-[#DC2626] dark:text-[#F87171]"
          >
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{submitError}</span>
          </div>
        )}

        {/* Submit Bar */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <button
            type="button"
            disabled={analyzing}
            onClick={() => navigate('dashboard')}
            className="h-11 px-5 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] text-sm font-medium text-[#5C5549] dark:text-[#B5AEA1] hover:text-[#171512] dark:hover:text-[#F7F4ED] cursor-pointer disabled:opacity-50"
          >
            Return to Dashboard
          </button>

          <button
            type="submit"
            disabled={analyzing}
            className="inline-flex items-center justify-center gap-2 h-12 px-7 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold transition-colors cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed"
          >
            {analyzing ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Analyzing Resume with AI…</span>
              </>
            ) : (
              <>
                <span>Start AI Readiness Analysis</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
