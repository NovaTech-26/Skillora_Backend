import { useState } from 'react';
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  HelpCircle,
  Loader2,
  RotateCcw,
  Send,
  Sparkles,
} from 'lucide-react';
import { RadialScoreGauge } from '../components/RadialScoreGauge';
import { useSkillora } from '../context/SkilloraContext';

export function InterviewPracticePage() {
  const {
    jobs,
    selectedJobId,
    setSelectedJobId,
    selectedResumeId,
    interviewQuestions,
    interviewJobTitle,
    interviewJobId,
    interviewAnswers,
    interviewEvaluations,
    interviewHistory,
    generateInterviewSession,
    setInterviewAnswer,
    submitInterviewQuestionAnswer,
    restartInterview,
    navigate,
  } = useSkillora();

  const [currentIndex, setCurrentIndex] = useState(0);
  const [numQuestions, setNumQuestions] = useState(3);
  const [showHints, setShowHints] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [evaluatingKey, setEvaluatingKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const activeJobId = selectedJobId ?? jobs[0]?.job_id ?? null;
  const activeJobTitle =
    jobs.find((j) => j.job_id === activeJobId)?.job_title ?? interviewJobTitle ?? 'Target Role';

  const handleGenerate = async () => {
    setError(null);
    if (!activeJobId) {
      setError('Please select a target job role first.');
      return;
    }
    try {
      setGenerating(true);
      await generateInterviewSession({
        jobId: activeJobId,
        resumeId: selectedResumeId ?? undefined,
        numQuestions,
      });
      setCurrentIndex(0);
      setShowHints(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to generate interview questions.');
    } finally {
      setGenerating(false);
    }
  };

  const currentQuestion = interviewQuestions[currentIndex] ?? null;
  const currentKey = currentQuestion
    ? String(currentQuestion.interview_id ?? `q-${currentIndex}`)
    : '';
  const currentAnswer = currentKey ? interviewAnswers[currentKey] ?? '' : '';
  const currentEvaluation = currentKey ? interviewEvaluations[currentKey] ?? null : null;

  const wordCount = currentAnswer.trim()
    ? currentAnswer.trim().split(/\s+/).filter(Boolean).length
    : 0;

  const handleSubmitAnswer = async () => {
    if (!currentQuestion || !currentKey) return;
    setError(null);
    if (!currentAnswer.trim()) {
      setError('Please write your answer before submitting for AI evaluation.');
      return;
    }
    try {
      setEvaluatingKey(currentKey);
      await submitInterviewQuestionAnswer({
        questionKey: currentKey,
        interviewId: currentQuestion.interview_id,
        jobId: interviewJobId ?? activeJobId,
        question: currentQuestion.question,
        answer: currentAnswer.trim(),
        jobTitle: interviewJobTitle || activeJobTitle,
        category: currentQuestion.category,
        expectedPoints: currentQuestion.expected_points,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to evaluate your answer.');
    } finally {
      setEvaluatingKey(null);
    }
  };

  const answeredHistory = interviewHistory.filter((item) => Boolean(item.answer));

  return (
    <div className="space-y-8">
      {/* Header & Session Generator */}
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 pb-6 border-b border-[#E4DDD0] dark:border-[#29241D]">
        <div>
          <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
            AI-Powered Mock Interview
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight mt-1 text-[#171512] dark:text-[#F7F4ED]">
            Interview Practice · {activeJobTitle}
          </h1>
          <p className="mt-1.5 text-sm text-[#5C5549] dark:text-[#B5AEA1] max-w-2xl">
            Generate targeted interview questions for your chosen role, submit written answers, and
            receive persistent AI evaluation scores and actionable feedback.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          {jobs.length > 0 && (
            <select
              aria-label="Target job role for interview"
              value={activeJobId ?? ''}
              disabled={generating}
              onChange={(e) => setSelectedJobId(Number(e.target.value))}
              className="h-10 px-3 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] text-xs font-medium text-[#171512] dark:text-[#F7F4ED]"
            >
              {jobs.map((job) => (
                <option key={job.job_id} value={job.job_id}>
                  {job.job_title}
                </option>
              ))}
            </select>
          )}

          <select
            aria-label="Number of interview questions"
            value={numQuestions}
            disabled={generating}
            onChange={(e) => setNumQuestions(Number(e.target.value))}
            className="h-10 px-3 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] text-xs font-medium text-[#171512] dark:text-[#F7F4ED]"
          >
            {[2, 3, 5].map((n) => (
              <option key={n} value={n}>
                {n} Questions
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={generating || !activeJobId}
            onClick={() => void handleGenerate()}
            className="inline-flex items-center gap-2 h-10 px-4 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-xs font-semibold transition-colors cursor-pointer disabled:opacity-60"
          >
            {generating ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Generating…</span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                <span>
                  {interviewQuestions.length > 0 ? 'New AI Questions' : 'Generate AI Questions'}
                </span>
              </>
            )}
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-[#DC2626]/40 bg-[#DC2626]/10 px-4 py-3 flex items-center gap-2.5 text-sm text-[#DC2626] dark:text-[#F87171]"
        >
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {/* Active Question Session */}
      {currentQuestion ? (
        <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 space-y-6">
          {/* Question Counter & Jump Strip */}
          <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-[#E4DDD0] dark:border-[#29241D]">
            <div className="flex flex-wrap items-center gap-2.5 text-xs">
              <span className="font-mono tabular-nums font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
                Question {currentIndex + 1} of {interviewQuestions.length}
              </span>
              <span aria-hidden="true" className="text-[#787062]">
                ·
              </span>
              <span className="text-[#5C5549] dark:text-[#B5AEA1]">{currentQuestion.category}</span>
              <span aria-hidden="true" className="text-[#787062]">
                ·
              </span>
              <span className="text-[#5C5549] dark:text-[#B5AEA1]">{currentQuestion.difficulty}</span>
            </div>

            <div className="flex items-center gap-1.5" aria-label="Jump to question">
              {interviewQuestions.map((q, idx) => {
                const key = String(q.interview_id ?? `q-${idx}`);
                const isEvaluated = Boolean(interviewEvaluations[key]);
                const isCurrent = idx === currentIndex;
                return (
                  <button
                    key={key}
                    type="button"
                    onClick={() => {
                      setCurrentIndex(idx);
                      setShowHints(false);
                      setError(null);
                    }}
                    aria-label={`Go to question ${idx + 1}${isEvaluated ? ' (evaluated)' : ''}`}
                    className={`h-8 w-8 rounded-md font-mono tabular-nums text-xs font-semibold transition-colors cursor-pointer ${
                      isCurrent
                        ? 'bg-[#F5B82E] text-[#0C0B09]'
                        : isEvaluated
                          ? 'bg-[#16A34A]/20 text-[#15803D] dark:text-[#4ADE80]'
                          : 'border border-[#E4DDD0] dark:border-[#29241D] text-[#787062] hover:text-[#171512] dark:hover:text-[#F7F4ED]'
                    }`}
                  >
                    {idx + 1}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Prompt & Follow-up Hints */}
          <div className="space-y-3">
            <h2 className="font-display text-lg sm:text-xl font-bold leading-snug text-[#171512] dark:text-[#F7F4ED]">
              {currentQuestion.question}
            </h2>

            {currentQuestion.skill_tags.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {currentQuestion.skill_tags.map((tag) => (
                  <span
                    key={tag}
                    className="px-2.5 py-0.5 rounded-md border border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#1B1813] text-[11px] font-medium text-[#5C5549] dark:text-[#B5AEA1]"
                  >
                    {tag}
                  </span>
                ))}
              </div>
            )}

            {(currentQuestion.follow_up_hints.length > 0 ||
              currentQuestion.expected_points.length > 0) && (
              <div>
                <button
                  type="button"
                  onClick={() => setShowHints((prev) => !prev)}
                  aria-expanded={showHints}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 cursor-pointer"
                >
                  <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{showHints ? 'Hide interviewer guidance' : 'Show interviewer guidance'}</span>
                </button>
                {showHints && (
                  <div className="mt-2 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#1B1813] p-3.5 text-xs sm:text-sm text-[#5C5549] dark:text-[#B5AEA1] space-y-1.5">
                    {currentQuestion.expected_points.length > 0 && (
                      <p>
                        <strong className="text-[#171512] dark:text-[#F7F4ED]">Key points:</strong>{' '}
                        {currentQuestion.expected_points.join(' · ')}
                      </p>
                    )}
                    {currentQuestion.follow_up_hints.length > 0 && (
                      <p>
                        <strong className="text-[#171512] dark:text-[#F7F4ED]">Follow-up hints:</strong>{' '}
                        {currentQuestion.follow_up_hints.join(' · ')}
                      </p>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Answer Input */}
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs">
              <label
                htmlFor="interview-answer-input"
                className="font-semibold text-[#171512] dark:text-[#F7F4ED]"
              >
                Your Answer
              </label>
              <span className="font-mono tabular-nums text-[#787062] dark:text-[#8C8578]">
                {wordCount} words
              </span>
            </div>

            <textarea
              id="interview-answer-input"
              rows={6}
              disabled={evaluatingKey === currentKey}
              value={currentAnswer}
              onChange={(e) => setInterviewAnswer(currentKey, e.target.value)}
              placeholder="Write your structured response here. Explain your reasoning, trade-offs, and a concrete example…"
              className="w-full rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#0C0B09] p-4 text-sm leading-relaxed text-[#171512] dark:text-[#F7F4ED] placeholder:text-[#787062] focus:outline-none focus:border-[#D99B0E] dark:focus:border-[#F5B82E] focus:ring-2 focus:ring-[#F5B82E]/25 resize-y"
            />
          </div>

          {/* Controls */}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <div className="flex items-center gap-2.5">
              <button
                type="button"
                disabled={currentIndex === 0}
                onClick={() => {
                  setCurrentIndex((i) => Math.max(0, i - 1));
                  setShowHints(false);
                }}
                className="inline-flex items-center gap-1.5 h-10 px-4 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] text-sm font-medium hover:border-[#D99B0E] dark:hover:border-[#F5B82E] disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
              >
                <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                <span>Previous</span>
              </button>

              {currentIndex < interviewQuestions.length - 1 && (
                <button
                  type="button"
                  onClick={() => {
                    setCurrentIndex((i) => Math.min(interviewQuestions.length - 1, i + 1));
                    setShowHints(false);
                  }}
                  className="inline-flex items-center gap-1.5 h-10 px-4 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] text-sm font-medium hover:border-[#D99B0E] dark:hover:border-[#F5B82E] cursor-pointer"
                >
                  <span>Next</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </button>
              )}
            </div>

            <div className="flex items-center gap-2.5">
              <button
                type="button"
                onClick={restartInterview}
                className="inline-flex items-center gap-1.5 h-10 px-3.5 rounded-lg text-xs font-medium text-[#787062] hover:text-[#171512] dark:hover:text-[#F7F4ED] cursor-pointer"
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Clear Session</span>
              </button>
              <button
                type="button"
                disabled={evaluatingKey === currentKey}
                onClick={() => void handleSubmitAnswer()}
                className="inline-flex items-center gap-2 h-11 px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold transition-colors cursor-pointer disabled:opacity-60"
              >
                {evaluatingKey === currentKey ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    <span>Evaluating with AI…</span>
                  </>
                ) : (
                  <>
                    <Send className="h-4 w-4" aria-hidden="true" />
                    <span>Submit Answer for AI Feedback</span>
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Live AI Evaluation Panel for Current Question */}
          {currentEvaluation && (
            <div className="pt-6 border-t border-[#E4DDD0] dark:border-[#29241D] grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
              <div className="lg:col-span-4 flex justify-center">
                <RadialScoreGauge
                  score={Math.round(currentEvaluation.score)}
                  label="AI Answer Score"
                  sublabel={interviewJobTitle || activeJobTitle}
                  size={152}
                />
              </div>
              <div className="lg:col-span-8 space-y-4">
                <div>
                  <p className="text-xs font-semibold text-[#15803D] dark:text-[#4ADE80] inline-flex items-center gap-1.5">
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                    <span>Saved to Interview History</span>
                  </p>
                  <p className="mt-1.5 text-sm leading-relaxed text-[#171512] dark:text-[#F7F4ED]">
                    {currentEvaluation.feedback}
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs sm:text-sm">
                  {currentEvaluation.strengths.length > 0 && (
                    <div>
                      <p className="text-xs font-semibold text-[#15803D] dark:text-[#4ADE80] mb-1.5">
                        Strengths
                      </p>
                      <ul className="space-y-1 text-[#5C5549] dark:text-[#B5AEA1]">
                        {currentEvaluation.strengths.map((s) => (
                          <li key={s}>• {s}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {currentEvaluation.improvement_suggestions.length > 0 && (
                    <div>
                      <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] mb-1.5">
                        Improvements
                      </p>
                      <ul className="space-y-1 text-[#5C5549] dark:text-[#B5AEA1]">
                        {currentEvaluation.improvement_suggestions.map((imp) => (
                          <li key={imp}>• {imp}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>

                {currentEvaluation.rubric_breakdown && (
                  <div className="rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#1B1813] p-4 space-y-2.5">
                    <p className="text-xs font-semibold text-[#171512] dark:text-[#F7F4ED]">
                      Structured Rubric Breakdown
                    </p>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      {[
                        {
                          label: 'Technical Accuracy (40%)',
                          value: currentEvaluation.rubric_breakdown.technical_accuracy,
                        },
                        {
                          label: 'Concept Coverage (35%)',
                          value: currentEvaluation.rubric_breakdown.concept_coverage,
                        },
                        {
                          label: 'Depth & Trade-offs (15%)',
                          value: currentEvaluation.rubric_breakdown.depth_and_tradeoffs,
                        },
                        {
                          label: 'Clarity & Structure (10%)',
                          value: currentEvaluation.rubric_breakdown.clarity_and_structure,
                        },
                      ].map((dim) => (
                        <div key={dim.label} className="space-y-1">
                          <div className="flex items-center justify-between text-xs">
                            <span className="text-[#5C5549] dark:text-[#B5AEA1]">{dim.label}</span>
                            <span className="font-mono tabular-nums font-semibold text-[#171512] dark:text-[#F7F4ED]">
                              {Math.round(dim.value)}%
                            </span>
                          </div>
                          <div className="h-1.5 rounded-full bg-[#E4DDD0] dark:bg-[#29241D] overflow-hidden">
                            <div
                              className="h-full bg-[#D99B0E] dark:bg-[#F5B82E]"
                              style={{ width: `${Math.min(100, Math.max(0, dim.value))}%` }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {currentEvaluation.concept_assessments &&
                  currentEvaluation.concept_assessments.length > 0 && (
                    <div className="space-y-1.5">
                      <p className="text-xs font-semibold text-[#787062] dark:text-[#8C8578]">
                        Expected Concept Coverage
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {currentEvaluation.concept_assessments.map((ca, idx) => (
                          <span
                            key={`${ca.concept}-${idx}`}
                            title={ca.evidence || undefined}
                            className={`px-2.5 py-0.5 rounded-md border text-[11px] font-medium ${
                              ca.status === 'covered'
                                ? 'border-[#16A34A]/40 bg-[#16A34A]/10 text-[#15803D] dark:text-[#4ADE80]'
                                : ca.status === 'partial'
                                  ? 'border-[#D99B0E]/40 bg-[#F5B82E]/10 text-[#8C5E00] dark:text-[#F5B82E]'
                                  : 'border-[#DC2626]/40 bg-[#DC2626]/10 text-[#DC2626] dark:text-[#F87171]'
                            }`}
                          >
                            {ca.concept} · {ca.status}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                {currentEvaluation.disclaimer && (
                  <p className="text-[11px] text-[#787062] dark:text-[#8C8578]">
                    {currentEvaluation.disclaimer}
                  </p>
                )}
              </div>
            </div>
          )}
        </section>
      ) : (
        <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-8 sm:p-10 text-center space-y-4">
          <h2 className="font-display text-xl font-bold text-[#171512] dark:text-[#F7F4ED]">
            Start an AI Interview Practice Session
          </h2>
          <p className="text-sm text-[#5C5549] dark:text-[#B5AEA1] max-w-lg mx-auto">
            Select a target job role above and click &ldquo;Generate AI Questions&rdquo; to begin
            practicing with live AI feedback and persistent scoring.
          </p>
          <button
            type="button"
            disabled={generating || !activeJobId}
            onClick={() => void handleGenerate()}
            className="inline-flex items-center gap-2 h-11 px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold cursor-pointer disabled:opacity-60"
          >
            {generating ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Generating AI Questions…</span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                <span>Generate AI Questions</span>
              </>
            )}
          </button>
        </section>
      )}

      {/* Persisted Interview History */}
      <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
              Previous Interview Practice Sessions ({answeredHistory.length})
            </h2>
            <p className="text-xs text-[#787062] dark:text-[#8C8578] mt-0.5">
              Retrieved from SQLite — preserved across refresh and sign-out.
            </p>
          </div>
          <button
            type="button"
            onClick={() => navigate('dashboard')}
            className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 cursor-pointer"
          >
            Back to Dashboard
          </button>
        </div>

        {answeredHistory.length === 0 ? (
          <p className="text-sm text-[#787062] dark:text-[#8C8578] py-3">
            No answered interview sessions saved yet. Submit an answer above to record your first evaluation.
          </p>
        ) : (
          <div className="divide-y divide-[#E4DDD0] dark:divide-[#29241D]">
            {answeredHistory.map((item) => (
              <article key={item.interview_id} className="py-4 first:pt-1 last:pb-1 space-y-2">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="text-sm font-semibold text-[#171512] dark:text-[#F7F4ED]">
                    {item.question}
                  </h3>
                  <span className="font-mono tabular-nums text-xs font-bold text-[#8C5E00] dark:text-[#F5B82E] shrink-0">
                    {item.score !== null && item.score !== undefined
                      ? `${Math.round(item.score)}%`
                      : 'Pending'}
                    {item.job_title ? ` · ${item.job_title}` : ''}
                  </span>
                </div>
                {item.answer && (
                  <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1]">
                    <strong>Your answer:</strong> {item.answer}
                  </p>
                )}
                {item.feedback && (
                  <p className="text-xs text-[#5C5549] dark:text-[#B5AEA1]">
                    <strong>AI feedback:</strong> {item.feedback}
                  </p>
                )}
                {item.rubric_breakdown && (
                  <p className="text-[11px] font-mono tabular-nums text-[#787062] dark:text-[#8C8578]">
                    Accuracy {Math.round(item.rubric_breakdown.technical_accuracy)}% · Coverage{' '}
                    {Math.round(item.rubric_breakdown.concept_coverage)}% · Depth{' '}
                    {Math.round(item.rubric_breakdown.depth_and_tradeoffs)}% · Clarity{' '}
                    {Math.round(item.rubric_breakdown.clarity_and_structure)}%
                  </p>
                )}
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
