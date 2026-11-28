import { ROLE_CATALOG } from '../data/roleCatalog';
import type {
  AnalysisResult,
  CategoryScore,
  InterviewEvaluation,
  InterviewQuestion,
  QuestionFeedbackItem,
  ResumeFileMeta,
  RoadmapStep,
  SkillEvaluation,
  TargetRole,
  UserProfile,
  ValidationErrors,
} from '../types/skillora';

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
export const MAX_RESUME_BYTES = 5 * 1024 * 1024; // 5 MB

export function calculateProfileCompletion(profile: UserProfile): number {
  const checks = [
    profile.fullName.trim().length >= 2,
    EMAIL_REGEX.test(profile.email.trim()),
    profile.college.trim().length >= 2,
    profile.degree.trim().length >= 2,
    /^\d{4}$/.test(profile.graduationYear.trim()),
    profile.skills.length >= 3,
    Boolean(profile.experienceLevel),
    profile.careerInterest.trim().length >= 10,
    Boolean(profile.targetRole),
  ];

  const completed = checks.filter(Boolean).length;
  return Math.round((completed / checks.length) * 100);
}

export function validateSignUpInput(input: {
  fullName: string;
  email: string;
  password: string;
  confirmPassword: string;
}): ValidationErrors {
  const errors: ValidationErrors = {};

  if (input.fullName.trim().length < 2) {
    errors.fullName = 'Please enter your full name (at least 2 characters).';
  }
  if (!EMAIL_REGEX.test(input.email.trim())) {
    errors.email = 'Please enter a valid email address.';
  }
  if (input.password.length < 8) {
    errors.password = 'Password must be at least 8 characters long.';
  }
  if (input.confirmPassword !== input.password) {
    errors.confirmPassword = 'Passwords do not match.';
  }

  return errors;
}

export function validateSignInInput(input: {
  email: string;
  password: string;
}): ValidationErrors {
  const errors: ValidationErrors = {};

  if (!EMAIL_REGEX.test(input.email.trim())) {
    errors.email = 'Please enter a valid email address.';
  }
  if (input.password.trim().length < 6) {
    errors.password = 'Please enter your password (minimum 6 characters).';
  }

  return errors;
}

export function validateProfileInput(profile: UserProfile): ValidationErrors {
  const errors: ValidationErrors = {};

  if (profile.fullName.trim().length < 2) {
    errors.fullName = 'Full name is required.';
  }
  if (!EMAIL_REGEX.test(profile.email.trim())) {
    errors.email = 'Enter a valid email address.';
  }
  if (profile.college.trim().length < 2) {
    errors.college = 'College or university name is required.';
  }
  if (profile.degree.trim().length < 2) {
    errors.degree = 'Degree or program is required.';
  }
  if (!/^(19|20)\d{2}$/.test(profile.graduationYear.trim())) {
    errors.graduationYear = 'Enter a 4-digit graduation year (e.g. 2026).';
  }
  if (profile.skills.length === 0) {
    errors.skills = 'Add at least one technical or domain skill.';
  }
  if (profile.careerInterest.trim().length < 10) {
    errors.careerInterest = 'Describe your career interest in at least 10 characters.';
  }

  return errors;
}

export function validateResumeFile(file: {
  name: string;
  size: number;
  type?: string;
}): { valid: boolean; extension?: 'pdf' | 'docx'; error?: string } {
  const lower = file.name.toLowerCase();
  const isPdf = lower.endsWith('.pdf');
  const isDocx = lower.endsWith('.docx');

  if (!isPdf && !isDocx) {
    return {
      valid: false,
      error: 'Unsupported file format. Please upload a PDF (.pdf) or Word (.docx) resume.',
    };
  }

  if (file.size <= 0) {
    return {
      valid: false,
      error: 'The selected file appears to be empty.',
    };
  }

  if (file.size > MAX_RESUME_BYTES) {
    return {
      valid: false,
      error: 'File exceeds the 5 MB size limit. Please upload a smaller resume file.',
    };
  }

  return {
    valid: true,
    extension: isPdf ? 'pdf' : 'docx',
  };
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function extractResumeKeywordsFromNameAndProfile(
  fileName: string,
  profileSkills: string[]
): string[] {
  const combined = `${fileName.toLowerCase()} ${profileSkills.join(' ').toLowerCase()}`;
  const found = new Set<string>();
  for (const skill of profileSkills) {
    found.add(skill.trim());
  }
  const commonHints = ['react', 'typescript', 'javascript', 'node', 'python', 'sql', 'figma', 'git', 'css'];
  for (const hint of commonHints) {
    if (combined.includes(hint)) {
      found.add(hint.toUpperCase() === 'SQL' || hint.toUpperCase() === 'CSS' ? hint.toUpperCase() : hint[0].toUpperCase() + hint.slice(1));
    }
  }
  return Array.from(found);
}

export function runLocalDemoAnalysis(params: {
  profile: UserProfile;
  resume: ResumeFileMeta;
  jobDescription: string;
  targetRole: TargetRole;
}): AnalysisResult {
  const { profile, resume, jobDescription, targetRole } = params;
  const catalog = ROLE_CATALOG[targetRole];
  const jdLower = jobDescription.toLowerCase();
  const userSkillTokens = new Set(
    [...profile.skills, ...resume.detectedKeywords]
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean)
  );
  const userSkillsJoined = Array.from(userSkillTokens).join(' ');

  const matchedSkills: SkillEvaluation[] = [];
  const partiallyMatchedSkills: SkillEvaluation[] = [];
  const missingSkills: SkillEvaluation[] = [];

  for (const spec of catalog.skills) {
    const exactOrAliasMatch = spec.aliases.some(
      (alias) =>
        userSkillTokens.has(alias) ||
        userSkillsJoined.includes(alias)
    );
    const mentionedInJd = spec.aliases.some((alias) => jdLower.includes(alias));
    const relatedWordOverlap = spec.name
      .toLowerCase()
      .split(/[\s&/()]+/)
      .filter((w) => w.length > 3)
      .some((word) => userSkillsJoined.includes(word));

    if (exactOrAliasMatch) {
      const proficiency = Math.min(95, Math.max(72, spec.targetProficiency - 4 + (mentionedInJd ? 5 : 0)));
      matchedSkills.push({
        name: spec.name,
        category: spec.category,
        status: 'matched',
        currentProficiency: proficiency,
        targetProficiency: spec.targetProficiency,
        priority: spec.priority,
        recommendation: spec.recommendation,
      });
    } else if (relatedWordOverlap || (!mentionedInJd && spec.priority === 'Foundational')) {
      const proficiency = Math.max(38, Math.round(spec.targetProficiency * 0.58));
      partiallyMatchedSkills.push({
        name: spec.name,
        category: spec.category,
        status: 'partial',
        currentProficiency: proficiency,
        targetProficiency: spec.targetProficiency,
        priority: spec.priority,
        recommendation: spec.recommendation,
      });
    } else {
      const proficiency = Math.max(12, Math.round(spec.targetProficiency * 0.2));
      missingSkills.push({
        name: spec.name,
        category: spec.category,
        status: 'missing',
        currentProficiency: proficiency,
        targetProficiency: spec.targetProficiency,
        priority: mentionedInJd ? 'High' : spec.priority,
        recommendation: spec.recommendation,
      });
    }
  }

  const totalSpecs = catalog.skills.length || 1;
  const weightedMatches = matchedSkills.length + partiallyMatchedSkills.length * 0.55;
  const skillReadinessScore = Math.min(98, Math.max(22, Math.round((weightedMatches / totalSpecs) * 100)));

  const profileReadinessScore = calculateProfileCompletion(profile);
  const jdDepthBonus = jobDescription.trim().length >= 200 ? 12 : 6;
  const resumeReadinessScore = Math.min(
    96,
    Math.max(45, 58 + Math.min(26, resume.detectedKeywords.length * 4) + jdDepthBonus)
  );

  // Resume/Job match reflects overlap against JD mentioned skills
  const jdMatchedWeight = catalog.skills.reduce((acc, spec) => {
    const inJd = spec.aliases.some((alias) => jdLower.includes(alias));
    if (!inJd) return acc;
    const isMatched = matchedSkills.some((m) => m.name === spec.name);
    const isPartial = partiallyMatchedSkills.some((p) => p.name === spec.name);
    return acc + (isMatched ? 1 : isPartial ? 0.5 : 0);
  }, 0);
  const jdTotalReferenced = catalog.skills.filter((spec) =>
    spec.aliases.some((alias) => jdLower.includes(alias))
  ).length;

  const resumeJobMatchScore =
    jdTotalReferenced > 0
      ? Math.min(96, Math.max(28, Math.round((jdMatchedWeight / jdTotalReferenced) * 100)))
      : Math.round(skillReadinessScore * 0.92);

  const overallReadinessScore = Math.round(
    skillReadinessScore * 0.5 +
      resumeReadinessScore * 0.25 +
      profileReadinessScore * 0.25
  );

  // Category breakdown
  const allEvaluations = [...matchedSkills, ...partiallyMatchedSkills, ...missingSkills];
  const categoryMap = new Map<string, SkillEvaluation[]>();
  for (const item of allEvaluations) {
    const arr = categoryMap.get(item.category) ?? [];
    arr.push(item);
    categoryMap.set(item.category, arr);
  }

  const categoryBreakdown: CategoryScore[] = Array.from(categoryMap.entries()).map(
    ([category, items]) => {
      const avgRatio =
        items.reduce((sum, s) => sum + Math.min(1, s.currentProficiency / s.targetProficiency), 0) /
        items.length;
      return {
        category,
        score: Math.round(avgRatio * 100),
        matchedCount: items.filter((i) => i.status === 'matched').length,
        totalCount: items.length,
      };
    }
  );

  const areasToImprove: string[] = [];
  if (missingSkills.length > 0) {
    areasToImprove.push(
      `Close high-priority missing skills: ${missingSkills
        .slice(0, 3)
        .map((s) => s.name)
        .join(', ')}.`
    );
  }
  if (partiallyMatchedSkills.length > 0) {
    areasToImprove.push(
      `Deepen practical project depth in partially matched areas: ${partiallyMatchedSkills
        .slice(0, 2)
        .map((s) => s.name)
        .join(', ')}.`
    );
  }
  if (profileReadinessScore < 90) {
    areasToImprove.push(
      'Complete remaining profile details and add concrete skills to raise profile readiness.'
    );
  }
  if (resumeJobMatchScore < 75) {
    areasToImprove.push(
      `Tailor your resume bullet points to explicitly reflect ${targetRole} terminology from the job description.`
    );
  }
  if (areasToImprove.length === 0) {
    areasToImprove.push(
      'Quantify project outcomes on your resume and rehearse system trade-offs in interview practice.'
    );
  }

  const recommendedNextSteps: string[] = [
    `Review the ${missingSkills.length + partiallyMatchedSkills.length} gap items in Skill Analysis.`,
    `Follow the tailored ${targetRole} Learning Roadmap and mark milestones as you build.`,
    `Complete the 5-question ${targetRole} Interview Practice set to strengthen verbal clarity.`,
  ];

  const trimmedJd = jobDescription.trim();
  return {
    id: `analysis-${Date.now()}`,
    createdAt: new Date().toISOString(),
    source: 'demo-local',
    targetRole,
    resumeName: resume.name,
    jobDescriptionLength: trimmedJd.length,
    jobDescriptionPreview:
      trimmedJd.length > 180 ? `${trimmedJd.slice(0, 180).trim()}…` : trimmedJd,
    overallReadinessScore,
    resumeJobMatchScore,
    skillReadinessScore,
    resumeReadinessScore,
    profileReadinessScore,
    roleSummary: catalog.summaryTemplate,
    matchedSkills,
    partiallyMatchedSkills,
    missingSkills,
    categoryBreakdown,
    areasToImprove,
    recommendedNextSteps,
  };
}

export function generateLearningRoadmap(
  targetRole: TargetRole,
  analysis: AnalysisResult | null
): RoadmapStep[] {
  const catalog = ROLE_CATALOG[targetRole];
  const missingNames = new Set(analysis?.missingSkills.map((s) => s.name) ?? []);
  const partialNames = new Set(analysis?.partiallyMatchedSkills.map((s) => s.name) ?? []);

  // Sort: Missing high priority first, then partial, then core reinforcement
  const prioritized = [...catalog.skills].sort((a, b) => {
    const rank = (name: string) => (missingNames.has(name) ? 0 : partialNames.has(name) ? 1 : 2);
    const diff = rank(a.name) - rank(b.name);
    if (diff !== 0) return diff;
    const levelOrder = { Beginner: 0, Intermediate: 1, Advanced: 2 };
    return levelOrder[a.level] - levelOrder[b.level];
  });

  const milestones = [
    'Milestone 1 · Core Foundations',
    'Milestone 2 · Applied Project Depth',
    'Milestone 3 · Interview & Production Polish',
  ];

  return prioritized.map((spec, index) => {
    const milestoneIndex = Math.min(2, Math.floor((index / Math.max(1, prioritized.length)) * 3));
    const gapOrigin: RoadmapStep['gapOrigin'] = missingNames.has(spec.name)
      ? 'Missing Skill'
      : partialNames.has(spec.name)
        ? 'Partial Match'
        : 'Role Milestone';

    return {
      id: `${targetRole.toLowerCase().replace(/[^a-z0-9]+/g, '-')}-${spec.name
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')}`,
      order: index + 1,
      title: `Strengthen ${spec.name}`,
      skill: spec.name,
      category: spec.category,
      level: spec.level,
      milestone: milestones[milestoneIndex],
      estimatedHours: spec.estimatedHours,
      description: spec.recommendation,
      deliverable: spec.deliverable,
      gapOrigin,
    };
  });
}

export function evaluateDemoInterview(
  role: TargetRole,
  questions: InterviewQuestion[],
  answers: Record<string, string>
): InterviewEvaluation {
  const questionFeedback: QuestionFeedbackItem[] = questions.map((q) => {
    const rawAnswer = (answers[q.id] ?? '').trim();
    const lowerAnswer = rawAnswer.toLowerCase();
    const words = rawAnswer ? rawAnswer.split(/\s+/).filter(Boolean) : [];
    const wordCount = words.length;

    const matchedConcepts = q.keyConcepts.filter((c) => lowerAnswer.includes(c.toLowerCase()));
    const missingConcepts = q.keyConcepts.filter((c) => !lowerAnswer.includes(c.toLowerCase()));

    let score = 0;
    if (wordCount > 0) {
      const lengthScore = Math.min(45, Math.round((wordCount / 35) * 45));
      const conceptScore = Math.min(
        55,
        Math.round((matchedConcepts.length / Math.max(1, Math.min(4, q.keyConcepts.length))) * 55)
      );
      score = Math.min(98, Math.max(20, lengthScore + conceptScore));
    }

    let note = '';
    if (wordCount === 0) {
      note = 'No response recorded. Draft a structured answer covering trade-offs and a concrete example.';
    } else if (wordCount < 15) {
      note = `Brief response (${wordCount} words). Expand with concrete implementation details and concepts like ${missingConcepts
        .slice(0, 2)
        .join(', ')}.`;
    } else if (matchedConcepts.length >= 2) {
      note = `Solid structure touching key concepts (${matchedConcepts
        .slice(0, 3)
        .join(', ')}). Consider adding a real project example for stronger impact.`;
    } else {
      note = `Good explanation length, though adding role-specific concepts such as ${missingConcepts
        .slice(0, 3)
        .join(', ')} will sharpen technical depth.`;
    }

    return {
      questionId: q.id,
      prompt: q.prompt,
      answerLength: rawAnswer.length,
      wordCount,
      matchedConcepts,
      missingConcepts,
      score,
      note,
    };
  });

  const answeredCount = questionFeedback.filter((f) => f.wordCount > 0).length;
  const overallScore =
    questions.length > 0
      ? Math.round(
          questionFeedback.reduce((sum, item) => sum + item.score, 0) / questions.length
        )
      : 0;

  const strengths: string[] = [];
  const improvements: string[] = [];

  if (answeredCount === questions.length) {
    strengths.push('Completed every question in the practice round without skipping prompts.');
  } else if (answeredCount > 0) {
    strengths.push(`Attempted ${answeredCount} of ${questions.length} role-focused prompts.`);
    improvements.push(`Answer the remaining ${questions.length - answeredCount} unanswered question(s) for full coverage.`);
  }

  const strongAnswers = questionFeedback.filter((f) => f.score >= 70);
  if (strongAnswers.length > 0) {
    strengths.push(`Demonstrated solid concept coverage on ${strongAnswers.length} question(s).`);
  }

  const shortAnswers = questionFeedback.filter((f) => f.wordCount > 0 && f.wordCount < 20);
  if (shortAnswers.length > 0) {
    improvements.push('Use a structured format (Context → Decision → Trade-off → Result) to deepen shorter answers.');
  }

  const lowConceptAnswers = questionFeedback.filter((f) => f.matchedConcepts.length < 2);
  if (lowConceptAnswers.length > 0) {
    improvements.push('Weave specific technical terminology and measurable outcomes into your explanations.');
  }

  if (strengths.length === 0) {
    strengths.push('Started structured interview preparation tailored to your target role.');
  }
  if (improvements.length === 0) {
    improvements.push('Practice explaining these answers aloud under a 2-minute timer.');
  }

  const summary =
    answeredCount === 0
      ? 'No answers were submitted. Try answering at least 3 prompts to receive local demo rubric feedback.'
      : overallScore >= 75
        ? `Strong demo practice session for ${role}. Your written responses cover core terminology and clear structure.`
        : overallScore >= 50
          ? `Solid baseline for ${role}. Expanding on concrete trade-offs and missing concepts will elevate your readiness.`
          : `Early practice baseline for ${role}. Review the missing concept hints below and retry the set to build fluency.`;

  return {
    completedAt: new Date().toISOString(),
    role,
    source: 'demo-local',
    overallScore,
    answeredCount,
    totalQuestions: questions.length,
    summary,
    strengths,
    improvements,
    questionFeedback,
  };
}
