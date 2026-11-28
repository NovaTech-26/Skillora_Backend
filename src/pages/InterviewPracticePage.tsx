import { useEffect, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  HelpCircle,
  Info,
  RotateCcw,
} from 'lucide-react';
import { RadialScoreGauge } from '../components/RadialScoreGauge';
import { useSkillora } from '../context/SkilloraContext';
import { ROLE_CATALOG } from '../data/roleCatalog';
import { TARGET_ROLES, type TargetRole } from '../types/skillora';

export function InterviewPracticePage() {
  const {
    profile,
    setTargetRole,
    interviewAnswers,
    setInterviewAnswer,
    interviewEvaluation,
    finishInterview,
    restartInterview,
    navigate,
  } = useSkillora();

  const questions = ROLE_CATALOG[profile.targetRole].interviewQuestions;
  const [currentIndex, setCurrentIndex] = useState(0);
  const [showGuidance, setShowGuidance] = useState(false);

  // Reset question index safely if role changes
  useEffect(() => {
    setCurrentIndex(0);
    setShowGuidance(false);
  }, [profile.targetRole]);

  const currentQuestion = questions[currentIndex] ?? questions[0];
  const currentAnswer = interviewAnswers[currentQuestion.id] ?? '';
  const wordCount = currentAnswer.trim()
    ? currentAnswer.trim().split(/\s+/).filter(Boolean).length
    : 0;
  const answeredCount = questions.filter((q) => (interviewAnswers[q.id] ?? '').trim().length > 0).length;

  const isFinishedForCurrentRole =
    interviewEvaluation && interviewEvaluation.role === profile.targetRole;

  const handleRestart = () => {
    restartInterview();
    setCurrentIndex(0);
    setShowGuidance(false);
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 pb-6 border-b border-[#E4DDD0] dark:border-[#29241D]">
        <div>
          <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
            Role-Based Mock Interview
          </p>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight mt-1 text-[#171512] dark:text-[#F7F4ED]">
            Interview Practice · {profile.targetRole}
          </h1>
          <p className="mt-1.5 text-sm text-[#5C5549] dark:text-[#B5AEA1] max-w-2xl">
            Draft structured responses to curated {profile.targetRole} questions. Your answers are
            retained automatically as you move between prompts.
          </p>
        </div>

        <div className="flex items-center gap-3 shrink-0">
          <label
            htmlFor="interview-role-select"
            className="text-xs font-semibold text-[#5C5549] dark:text-[#B5AEA1]"
          >
            Target Role:
          </label>
          <select
            id="interview-role-select"
            value={profile.targetRole}
            onChange={(e) => setTargetRole(e.target.value as TargetRole)}
            className="h-10 px-3 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] text-sm font-medium text-[#171512] dark:text-[#F7F4ED]"
          >
            {TARGET_ROLES.map((role) => (
              <option key={role} value={role}>
                {role}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Honest Local Demo Disclosure */}
      <div className="rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] px-4 py-3 flex items-start gap-2.5 text-xs text-[#5C5549] dark:text-[#B5AEA1]">
        <Info className="h-4 w-4 text-[#8C5E00] dark:text-[#F5B82E] shrink-0 mt-0.5" aria-hidden="true" />
        <span>
          <strong className="text-[#171512] dark:text-[#F7F4ED]">Local Demo Rubric Feedback:</strong>{' '}
          Feedback is computed locally by checking answer depth and key role concept coverage—not by a live AI interviewer backend.
        </span>
      </div>

      {isFinishedForCurrentRole ? (
        /* Completed Demo Feedback View */
        <div className="space-y-6">
          <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
            <div className="lg:col-span-4 flex justify-center">
              <RadialScoreGauge
                score={interviewEvaluation.overallScore}
                label="Demo Rubric Score"
                sublabel={`${interviewEvaluation.answeredCount} / ${interviewEvaluation.totalQuestions} answered`}
                size={172}
              />
            </div>

            <div className="lg:col-span-8 space-y-5">
              <div>
                <p className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
                  Session Complete · Local Rubric Review
                </p>
                <h2 className="font-display text-xl font-bold mt-1 text-[#171512] dark:text-[#F7F4ED]">
                  {interviewEvaluation.summary}
                </h2>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-5 pt-4 border-t border-[#E4DDD0] dark:border-[#29241D]">
                <div>
                  <h3 className="text-xs font-semibold text-[#15803D] dark:text-[#4ADE80] mb-2">
                    Strengths Observed
                  </h3>
                  <ul className="space-y-1.5 text-xs sm:text-sm text-[#5C5549] dark:text-[#B5AEA1]">
                    {interviewEvaluation.strengths.map((s) => (
                      <li key={s}>• {s}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h3 className="text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] mb-2">
                    Focus Areas for Next Round
                  </h3>
                  <ul className="space-y-1.5 text-xs sm:text-sm text-[#5C5549] dark:text-[#B5AEA1]">
                    {interviewEvaluation.improvements.map((imp) => (
                      <li key={imp}>• {imp}</li>
                    ))}
                  </ul>
                </div>
              </div>

              <div className="flex flex-wrap gap-3 pt-2">
                <button
                  type="button"
                  onClick={handleRestart}
                  className="inline-flex items-center gap-2 h-11 px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold cursor-pointer"
                >
                  <RotateCcw className="h-4 w-4" aria-hidden="true" />
                  <span>Restart Interview</span>
                </button>
                <button
                  type="button"
                  onClick={() => navigate('dashboard')}
                  className="inline-flex items-center gap-2 h-11 px-5 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] hover:border-[#D99B0E] dark:hover:border-[#F5B82E] text-sm font-medium cursor-pointer"
                >
                  <span>Return to Dashboard</span>
                </button>
              </div>
            </div>
          </section>

          {/* Per-Question Breakdown */}
          <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 space-y-5">
            <h2 className="font-display text-lg font-bold text-[#171512] dark:text-[#F7F4ED]">
              Question-by-Question Demo Feedback
            </h2>
            <div className="divide-y divide-[#E4DDD0] dark:divide-[#29241D]">
              {interviewEvaluation.questionFeedback.map((item, idx) => (
                <article key={item.questionId} className="py-5 first:pt-1 last:pb-1 space-y-2">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <h3 className="text-sm font-semibold text-[#171512] dark:text-[#F7F4ED]">
                      Q{idx + 1}. {item.prompt}
                    </h3>
                    <span className="font-mono tabular-nums text-xs font-bold text-[#8C5E00] dark:text-[#F5B82E] shrink-0">
                      {item.score}% · {item.wordCount} words
                    </span>
                  </div>
                  <p className="text-xs sm:text-sm text-[#5C5549] dark:text-[#B5AEA1]">
                    {item.note}
                  </p>
                  <p className="text-xs text-[#787062] dark:text-[#8C8578]">
                    Concepts covered:{' '}
                    {item.matchedConcepts.length > 0 ? item.matchedConcepts.join(', ') : 'None yet'}
                    {' · '}
                    Suggested terms:{' '}
                    {item.missingConcepts.slice(0, 4).join(', ') || 'All key terms covered'}
                  </p>
                </article>
              ))}
            </div>
          </section>
        </div>
      ) : (
        /* Active Question Interface */
        <section className="rounded-xl border border-[#E4DDD0] dark:border-[#29241D] bg-[#FFFFFF] dark:bg-[#14120F] p-6 sm:p-8 space-y-6">
          {/* Question Counter & Progress Strip */}
          <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-[#E4DDD0] dark:border-[#29241D]">
            <div className="flex items-center gap-3 text-xs">
              <span className="font-mono tabular-nums font-semibold text-[#8C5E00] dark:text-[#F5B82E]">
                Question {currentIndex + 1} of {questions.length}
              </span>
              <span aria-hidden="true" className="text-[#787062]">
                ·
              </span>
              <span className="text-[#5C5549] dark:text-[#B5AEA1]">
                {currentQuestion.category}
              </span>
              <span aria-hidden="true" className="text-[#787062]">
                ·
              </span>
              <span className="text-[#5C5549] dark:text-[#B5AEA1]">
                {currentQuestion.difficulty}
              </span>
            </div>

            <div className="flex items-center gap-1.5" aria-label="Jump to question">
              {questions.map((q, idx) => {
                const isAnswered = (interviewAnswers[q.id] ?? '').trim().length > 0;
                const isCurrent = idx === currentIndex;
                return (
                  <button
                    key={q.id}
                    type="button"
                    onClick={() => {
                      setCurrentIndex(idx);
                      setShowGuidance(false);
                    }}
                    aria-label={`Go to question ${idx + 1}${isAnswered ? ' (answered)' : ''}`}
                    className={`h-8 w-8 rounded-md font-mono tabular-nums text-xs font-semibold transition-colors cursor-pointer ${
                      isCurrent
                        ? 'bg-[#F5B82E] text-[#0C0B09]'
                        : isAnswered
                          ? 'bg-[#F5B82E]/20 text-[#8C5E00] dark:text-[#F5B82E]'
                          : 'border border-[#E4DDD0] dark:border-[#29241D] text-[#787062] hover:text-[#171512] dark:hover:text-[#F7F4ED]'
                    }`}
                  >
                    {idx + 1}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Prompt */}
          <div className="space-y-3">
            <h2 className="font-display text-lg sm:text-xl font-bold leading-snug text-[#171512] dark:text-[#F7F4ED]">
              {currentQuestion.prompt}
            </h2>

            <div>
              <button
                type="button"
                onClick={() => setShowGuidance((prev) => !prev)}
                aria-expanded={showGuidance}
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#8C5E00] dark:text-[#F5B82E] hover:underline underline-offset-4 cursor-pointer"
              >
                <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{showGuidance ? 'Hide interviewer tip' : 'Show interviewer tip'}</span>
              </button>
              {showGuidance && (
                <p className="mt-2 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#1B1813] p-3.5 text-xs sm:text-sm text-[#5C5549] dark:text-[#B5AEA1]">
                  {currentQuestion.guidanceTip}
                </p>
              )}
            </div>
          </div>

          {/* Answer Textarea */}
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs">
              <label
                htmlFor="interview-answer-input"
                className="font-semibold text-[#171512] dark:text-[#F7F4ED]"
              >
                Your Answer
              </label>
              <span className="font-mono tabular-nums text-[#787062] dark:text-[#8C8578]">
                {wordCount} words · {answeredCount}/{questions.length} prompts drafted
              </span>
            </div>

            <textarea
              id="interview-answer-input"
              rows={7}
              value={currentAnswer}
              onChange={(e) => setInterviewAnswer(currentQuestion.id, e.target.value)}
              placeholder="Write your structured response here. Explain your reasoning, trade-offs, and a concrete example…"
              className="w-full rounded-lg border border-[#E4DDD0] dark:border-[#29241D] bg-[#FAF8F3] dark:bg-[#0C0B09] p-4 text-sm leading-relaxed text-[#171512] dark:text-[#F7F4ED] placeholder:text-[#787062] focus:outline-none focus:border-[#D99B0E] dark:focus:border-[#F5B82E] focus:ring-2 focus:ring-[#F5B82E]/25 resize-y"
            />
          </div>

          {/* Navigation Controls */}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
            <div className="flex items-center gap-2.5">
              <button
                type="button"
                disabled={currentIndex === 0}
                onClick={() => {
                  setCurrentIndex((i) => Math.max(0, i - 1));
                  setShowGuidance(false);
                }}
                className="inline-flex items-center gap-1.5 h-10 px-4 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] text-sm font-medium hover:border-[#D99B0E] dark:hover:border-[#F5B82E] disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
              >
                <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                <span>Previous</span>
              </button>

              {currentIndex < questions.length - 1 && (
                <button
                  type="button"
                  onClick={() => {
                    setCurrentIndex((i) => Math.min(questions.length - 1, i + 1));
                    setShowGuidance(false);
                  }}
                  className="inline-flex items-center gap-1.5 h-10 px-4 rounded-lg border border-[#E4DDD0] dark:border-[#29241D] text-sm font-medium hover:border-[#D99B0E] dark:hover:border-[#F5B82E] cursor-pointer"
                >
                  <span>Next</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </button>
              )}
            </div>

            <div className="flex items-center gap-2.5">
              {answeredCount > 0 && (
                <button
                  type="button"
                  onClick={handleRestart}
                  className="inline-flex items-center gap-1.5 h-10 px-4 rounded-lg text-xs font-medium text-[#787062] hover:text-[#171512] dark:hover:text-[#F7F4ED] cursor-pointer"
                >
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Reset Drafts</span>
                </button>
              )}
              <button
                type="button"
                onClick={() => finishInterview()}
                className="inline-flex items-center gap-2 h-11 px-5 rounded-lg bg-[#F5B82E] hover:bg-[#E5A71D] text-[#0C0B09] text-sm font-semibold transition-colors cursor-pointer"
              >
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                <span>Finish Interview</span>
              </button>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
