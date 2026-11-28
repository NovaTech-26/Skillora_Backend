import React, { useRef, useState } from 'react';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  FileText,
  Info,
  Loader2,
  RefreshCw,
  Trash2,
  Upload,
} from 'lucide-react';
import { useSkillora } from '../context/SkilloraContext';
import { ROLE_CATALOG } from '../data/roleCatalog';
import { TARGET_ROLES, type TargetRole } from '../types/skillora';
import {
  extractResumeKeywordsFromNameAndProfile,
  formatFileSize,
  validateResumeFile,
} from '../utils/careerEngine';

export function AnalyzePage() {
  const {
    profile,
    setTargetRole,
    resume,
    uploadResume,
    removeResume,
    jobDescription,
    setJobDescription,
    executeAnalysis,
    navigate,
  } = useSkillora();

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedRole, setSelectedRole] = useState<TargetRole>(profile.targetRole);
  const [isDragging, setIsDragging] = useState(false);
  const [uploadingFile, setUploadingFile] = useState(false);
  const [resumeError, setResumeError] = useState<string | null>(null);
  const [resumeSuccess, setResumeSuccess] = useState<string | null>(null);
  const [jdError, setJdError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [analyzing, setAnalyzing] = useState(false);

  const processSelectedFile = (file: File) => {
    setResumeError(null);
    setResumeSuccess(null);
    const check = validateResumeFile({
      name: file.name,
      size: file.size,
      type: file.type,
    });

    if (!check.valid || !check.extension) {
      setResumeError(check.error ?? 'Invalid file.');
      return;
    }

    setUploadingFile(true);
    window.setTimeout(() => {
      const detectedKeywords = extractResumeKeywordsFromNameAndProfile(
        file.name,
        profile.skills
      );
      uploadResume({
        id: `res-${Date.now()}`,
        name: file.name,
        size: file.size,
        mimeType:
          file.type ||
          (check.extension === 'pdf'
            ? 'application/pdf'
            : 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'),
        extension: check.extension!,
        uploadedAt: new Date().toISOString(),
        isSample: false,
        detectedKeywords,
      });
      setUploadingFile(false);
      setResumeSuccess(`Uploaded ${file.name} (${formatFileSize(file.size)}).`);
      setSubmitError(null);
    }, 360);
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

  const handleLoadSampleResume = () => {
    setResumeError(null);
    setUploadingFile(true);
    window.setTimeout(() => {
      const slug = profile.fullName.trim().replace(/\s+/g, '_') || 'Student';
      const fileName = `${slug}_${selectedRole.replace(/[\s/]+/g, '_')}_Resume.pdf`;
      uploadResume({
        id: `sample-${Date.now()}`,
        name: fileName,
        size: 198_420,
        mimeType: 'application/pdf',
        extension: 'pdf',
        uploadedAt: new Date().toISOString(),
        isSample: true,
        detectedKeywords: [...profile.skills],
      });
      setUploadingFile(false);
      setResumeSuccess(`Loaded sample demo resume: ${fileName}`);
      setSubmitError(null);
    }, 280);
  };

  const handleRoleSelect = (role: TargetRole) => {
    setSelectedRole(role);
    setTargetRole(role);
  };

  const handleLoadSampleJd = () => {
    setJobDescription(ROLE_CATALOG[selectedRole].sampleJobDescription);
    setJdError(null);
    setSubmitError(null);
  };

  const handleRunAnalysis = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitError(null);

    let hasError = false;
    if (!resume) {
      setResumeError('Please upload a PDF or DOCX resume before running analysis.');
      hasError = true;
    } else {
      setResumeError(null);
    }

    if (jobDescription.trim().length < 40) {
      setJdError('Please paste a job description of at least 40 characters.');
      hasError = true;
    } else {
      setJdError(null);
    }

    if (hasError) return;

    try {
      setAnalyzing(true);
      await executeAnalysis({
        targetRole: selectedRole,
        jobDescription,
      });
      setAnalyzing(false);
      navigate('results');
    } catch (err) {
      setAnalyzing(false);
      setSubmitError(err instanceof Error ? err.message : 'Unable to complete analysis.');
    }
  };

  const charCount = jobDescription.length;

  return (
    <div className="space-y-8">
      <div className="pb-6 border-b border-[#E4DDD0] dark:border-[#29241D]">
        <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
          Career Analysis Workflow
        </p>
        <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight mt-1 text-[#171512] dark:text-[#F7F4ED]">
          Evaluate your resume against a target role
        </h1>
        <p className="mt-1.5 text-sm text-[#5C5549] dark:text-[#B5AEA1] max-w-2xl">
          Complete all three inputs below to generate your readiness score, matched and missing
          skills, and updated learning roadmap.
        </p>
      </div>

      {/* Honest Demo Analysis Notice */}
      <div className="rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] px-4 py-3.5 flex items-start gap-3 text-xs sm:text-sm text-[#5C5549] dark:text-[#B5AEA1]">
        <Info className="h-4 w-4 text-[#8C5E00] dark:text-[#F5B82E] shrink-0 mt-0.5" aria-hidden="true" />
        <span>
          <strong className="text-[#171512] dark:text-[#F7F4ED]">Frontend Demo Analysis:</strong>{' '}
          No external AI backend is connected yet. Skillora validates your uploaded file and
          computes realistic local benchmark results using your profile skills, resume metadata,
          job description keywords, and selected role catalog.
        </span>
      </div>

      <form onSubmit={handleRunAnalysis} noValidate className="space-y-8">
        {/* Step 1: Resume Upload */}
        <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
                01. Upload Your Resume
              </h2>
              <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1] mt-0.5">
                Accepted formats: PDF (.pdf) or Word (.docx) · Maximum file size 5 MB
              </p>
            </div>
            <button
              type="button"
              disabled={uploadingFile || analyzing}
              onClick={handleLoadSampleResume}
              className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 cursor-pointer disabled:opacity-50"
            >
              Load Sample PDF Resume
            </button>
          </div>

          <input
            ref={fileInputRef}
            id="resume-file-input"
            type="file"
            accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            onChange={handleFileChange}
            className="sr-only"
          />

          {!resume ? (
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={handleDrop}
              className={`rounded-xl border-2 border-dashed p-8 text-center transition-colors ${
                isDragging
                  ? 'border-[#D99B0E] dark:border-[#F5B82E] bg-[#F5B82E]/10'
                  : resumeError
                    ? 'border-[#DC2626]/70 bg-[#DC2626]/5'
                    : 'border-[#D8CFC0] dark:border-[#342E25] bg-[#FAF8F3] dark:bg-[#0C0B09]'
              }`}
            >
              {uploadingFile ? (
                <div className="flex flex-col items-center py-3">
                  <Loader2 className="h-7 w-7 text-[#D99B0E] dark:text-[#F5B82E] animate-spin" />
                  <p className="mt-3 text-sm font-medium text-[#171512] dark:text-[#F7F4ED]">
                    Validating resume file…
                  </p>
                </div>
              ) : (
                <>
                  <Upload
                    className="h-7 w-7 mx-auto text-[#8C5E00] dark:text-[#F5B82E]"
                    aria-hidden="true"
                  />
                  <p className="mt-3 text-sm font-semibold text-[#171512] dark:text-[#F7F4ED]">
                    Drag and drop your resume here
                  </p>
                  <p className="mt-1 text-xs text-[#5C5549] dark:text-[#B5AEA1]">
                    Supports PDF and DOCX files up to 5 MB
                  </p>
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    className="mt-4 inline-flex items-center justify-center gap-2 h-10 px-5 rounded-lg border border-[#D99B0E] dark:border-[#F5B82E] text-[#8C5E00] dark:text-[#F5B82E] hover:bg-[#F5B82E]/10 text-xs font-semibold transition-colors cursor-pointer"
                  >
                    <span>Browse Files</span>
                  </button>
                </>
              )}
            </div>
          ) : (
            <div className="rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#1B1813] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="flex items-start gap-3.5 min-w-0">
                <div className="h-10 w-10 rounded-lg bg-[#F5B82E]/18 text-[#8C5E00] dark:text-[#F5B82E] inline-flex items-center justify-center shrink-0">
                  <FileText className="h-5 w-5" aria-hidden="true" />
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-[#171512] dark:text-[#F7F4ED] truncate">
                    {resume.name}
                  </p>
                  <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1] mt-0.5 font-mono tabular-nums">
                    {resume.extension.toUpperCase()} · {formatFileSize(resume.size)}
                    {resume.isSample ? ' · Sample Demo File' : ''}
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  disabled={analyzing}
                  onClick={() => fileInputRef.current?.click()}
                  className="inline-flex items-center gap-1.5 h-9 px-3 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] text-xs font-medium hover:border-[#D99B0E] dark:hover:border-[#F5B82E] cursor-pointer disabled:opacity-50"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Replace</span>
                </button>
                <button
                  type="button"
                  disabled={analyzing}
                  onClick={() => {
                    removeResume();
                    setResumeSuccess(null);
                  }}
                  aria-label="Remove uploaded resume"
                  className="inline-flex items-center gap-1.5 h-9 px-3 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] text-xs font-medium text-[#DC2626] dark:text-[#F87171] hover:border-[#DC2626] cursor-pointer disabled:opacity-50"
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Remove</span>
                </button>
              </div>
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

        {/* Step 2: Target Role Selection */}
        <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 space-y-4">
          <div>
            <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
              02. Select Target Role
            </h2>
            <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1] mt-0.5">
              Your selected role updates results, skill benchmarks, learning roadmap, and
              interview practice questions.
            </p>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            {TARGET_ROLES.map((role) => {
              const active = selectedRole === role;
              return (
                <button
                  key={role}
                  type="button"
                  disabled={analyzing}
                  aria-pressed={active}
                  onClick={() => handleRoleSelect(role)}
                  className={`px-3.5 py-3 rounded-lg border text-left text-xs sm:text-sm font-medium transition-colors cursor-pointer truncate disabled:opacity-50 ${
                    active
                      ? 'bg-[#F5B82E] border-[#F5B82E] text-[#0C0B09] font-semibold'
                      : 'bg-[#FAF8F3] dark:bg-[#0C0B09] border-[#E4DDD0] dark:border-[#29241D] text-[#171512] dark:text-[#F7F4ED] hover:border-[#D99B0E] dark:hover:border-[#F5B82E]/60'
                  }`}
                >
                  {role}
                </button>
              );
            })}
          </div>
        </section>

        {/* Step 3: Job Description Input */}
        <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <label
                htmlFor="job-description-textarea"
                className="block font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]"
              >
                03. Paste Job Description
              </label>
              <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1] mt-0.5">
                Include responsibilities, required technical stack, and qualifications (minimum 40
                characters).
              </p>
            </div>
            <div className="flex items-center gap-3">
              <button
                type="button"
                disabled={analyzing}
                onClick={handleLoadSampleJd}
                className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 cursor-pointer disabled:opacity-50"
              >
                Load {selectedRole} Sample JD
              </button>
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

          <textarea
            id="job-description-textarea"
            rows={7}
            disabled={analyzing}
            value={jobDescription}
            onChange={(e) => {
              setJobDescription(e.target.value);
              if (e.target.value.trim().length >= 40) setJdError(null);
            }}
            placeholder={`Paste the ${selectedRole} job description here…`}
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
                  Empty state — paste a role posting or use the sample button above.
                </span>
              ) : (
                <span className="text-[#15803D] dark:text-[#4ADE80]">
                  Job description ready for local keyword & benchmark matching.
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
                <span>Running Demo Analysis…</span>
              </>
            ) : (
              <>
                <span>Start Readiness Analysis</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
