import type {
  BackendJobRole,
  BackendProfile,
  BackendProgressActivity,
  BackendResumeAnalysis,
  BackendRoadmapStep,
  BackendSkillGapItem,
  BackendUser,
} from '../types/api';
import type {
  ActivityItem,
  AnalysisResult,
  CategoryScore,
  ExperienceLevel,
  RoadmapStep,
  SkillEvaluation,
  TargetRole,
  UserProfile,
} from '../types/skillora';
import { TARGET_ROLES } from '../types/skillora';
import type { UserUiPreferences } from './skilloraApi';

export function createEmptyUserProfile(): UserProfile {
  return {
    fullName: '',
    email: '',
    college: '',
    degree: '',
    branch: '',
    graduationYear: '',
    skills: [],
    experienceLevel: 'Student / Fresher',
    careerInterest: '',
    targetRole: 'Frontend Developer',
  };
}

export function parseSkillsString(raw?: string | null): string[] {
  if (!raw || !raw.trim()) return [];
  return Array.from(
    new Set(
      raw
        .split(/[\n,]+/)
        .map((s) => s.trim())
        .filter(Boolean)
    )
  );
}

export function mapBackendProfileToUserProfile(
  user: BackendUser,
  bp: BackendProfile,
  prefs: UserUiPreferences
): UserProfile {
  const validRole = TARGET_ROLES.includes(prefs.targetRole as TargetRole)
    ? (prefs.targetRole as TargetRole)
    : 'Frontend Developer';
  const validExperience = (prefs.experienceLevel as ExperienceLevel) || 'Student / Fresher';

  return {
    userId: user.user_id,
    fullName: user.full_name,
    email: user.email,
    college: bp.college ?? '',
    degree: bp.degree ?? '',
    branch: bp.branch ?? '',
    graduationYear: bp.graduation_year ? String(bp.graduation_year) : '',
    skills: parseSkillsString(bp.skills),
    experienceLevel: validExperience,
    careerInterest: prefs.careerInterest ?? '',
    targetRole: validRole,
  };
}

function splitLines(raw?: string | null): string[] {
  if (!raw) return [];
  return raw
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean);
}

function mapPriority(priority?: string | null): 'High' | 'Medium' | 'Foundational' {
  if (priority === 'high') return 'High';
  if (priority === 'medium') return 'Medium';
  return 'Foundational';
}

function mapSkillGapItem(item: BackendSkillGapItem): SkillEvaluation {
  const status = item.status;
  const currentProficiency = status === 'matched' ? 100 : status === 'partial' ? 55 : 0;
  const category = item.category
    ? item.category.charAt(0).toUpperCase() + item.category.slice(1)
    : 'Technical';

  return {
    name: item.skill_name,
    category,
    status,
    currentProficiency,
    targetProficiency: 100,
    priority: mapPriority(item.priority),
    recommendation:
      item.explanation ||
      (status === 'matched'
        ? `Evidence found in your resume for ${item.skill_name}.`
        : status === 'partial'
          ? `Related experience detected for ${item.skill_name}; make project impact explicit.`
          : `Add hands-on projects or coursework demonstrating ${item.skill_name}.`),
    evidence: item.evidence ?? null,
    explanation: item.explanation ?? null,
  };
}

export function mapBackendAnalysisToResult(
  a: BackendResumeAnalysis,
  profileScore: number,
  job?: BackendJobRole | null
): AnalysisResult {
  const mappedGaps = (a.skill_gaps || []).map(mapSkillGapItem);
  const matchedSkills = mappedGaps.filter((s) => s.status === 'matched');
  const partiallyMatchedSkills = mappedGaps.filter((s) => s.status === 'partial');
  const missingSkills = mappedGaps.filter((s) => s.status === 'missing');

  // Build category breakdown from real skill_gaps when categories exist, else from score components
  const byCat = new Map<string, SkillEvaluation[]>();
  for (const skill of mappedGaps) {
    const list = byCat.get(skill.category) ?? [];
    list.push(skill);
    byCat.set(skill.category, list);
  }

  let categoryBreakdown: CategoryScore[] = Array.from(byCat.entries()).map(([category, items]) => {
    const matchedCount = items.filter((i) => i.status === 'matched').length;
    const partialCount = items.filter((i) => i.status === 'partial').length;
    const score =
      items.length > 0
        ? Math.round(((matchedCount + partialCount * 0.5) / items.length) * 100)
        : 0;
    return { category, score, matchedCount, totalCount: items.length };
  });

  if (categoryBreakdown.length === 0 && a.components && a.components.length > 0) {
    categoryBreakdown = a.components.map((c) => ({
      category: c.name,
      score: Math.round(c.score),
      matchedCount: Math.round(c.score),
      totalCount: 100,
    }));
  }

  const overallScore = Math.round(a.match_score ?? 0);
  const jdMatchScore = Math.round(
    a.skill_match_score ??
      (mappedGaps.length > 0
        ? (matchedSkills.length / mappedGaps.length) * 100
        : a.match_score ?? 0)
  );
  const skillReadinessScore = Math.round(a.technical_skill_score ?? jdMatchScore);
  const resumeReadinessScore = Math.round(
    a.experience_score ?? a.qualification_score ?? overallScore
  );

  const areasToImprove = splitLines(a.weaknesses);
  const recommendedNextSteps = splitLines(a.suggestions);
  const strengthsList = splitLines(a.strengths);

  const jdText = job?.job_description ?? '';

  return {
    id: String(a.analysis_id),
    analysisId: a.analysis_id,
    resumeId: a.resume_id,
    jobId: a.job_id,
    createdAt: a.analyzed_at || new Date().toISOString(),
    source: 'api',
    targetRole: a.job_title || job?.job_title || 'Target Role',
    resumeName: a.resume_file_name || `Resume #${a.resume_id}`,
    jobDescriptionLength: jdText.length,
    jobDescriptionPreview: jdText ? jdText.slice(0, 180) : '',
    overallReadinessScore: overallScore,
    resumeJobMatchScore: jdMatchScore,
    skillReadinessScore,
    resumeReadinessScore,
    profileReadinessScore: profileScore,
    roleSummary:
      strengthsList.length > 0
        ? `Key strengths aligned with ${a.job_title || 'target role'}: ${strengthsList.slice(0, 4).join(', ')}.`
        : `AI-powered analysis for ${a.job_title || 'target role'} saved in your Skillora account.`,
    matchedSkills,
    partiallyMatchedSkills,
    missingSkills,
    categoryBreakdown,
    areasToImprove,
    recommendedNextSteps,
    strengthsList,
    components: a.components || [],
    disclaimer: a.disclaimer ?? null,
    evaluationMethod: a.evaluation_method ?? null,
  };
}

export function mapBackendRoadmapStep(
  step: BackendRoadmapStep,
  jobTitle?: string
): RoadmapStep {
  const order = step.step_order ?? 1;
  const level = order <= 1 ? 'Beginner' : order === 2 ? 'Intermediate' : 'Advanced';
  const primaryResource =
    step.resources?.[0]?.title || step.resource || 'Complete skill milestone and review docs';

  return {
    id: String(step.roadmap_id),
    roadmapId: step.roadmap_id,
    jobId: step.job_id,
    order,
    title: `${step.skill_name} — Step ${order}`,
    skill: step.skill_name,
    category: jobTitle || 'Skill Gap Focus',
    level,
    milestone: jobTitle ? `${jobTitle} Roadmap` : 'Personalized Learning Plan',
    estimatedHours: step.estimated_duration_hours ?? 4,
    description:
      step.learning_objective ||
      `Build practical proficiency in ${step.skill_name} through guided documentation and hands-on practice.`,
    deliverable: primaryResource,
    gapOrigin: 'Missing Skill',
    status: step.status,
    resourceUrl: step.resource ?? step.resources?.[0]?.url ?? null,
    resources: step.resources ?? [],
    prerequisites: step.prerequisites ?? [],
  };
}

export function mapBackendActivity(act: BackendProgressActivity): ActivityItem {
  const rawType = act.activity_type.toLowerCase();
  let type: ActivityItem['type'] = 'profile';
  if (rawType.includes('resume')) type = 'resume';
  else if (rawType.includes('analysis') || rawType.includes('match') || rawType.includes('readiness'))
    type = 'analysis';
  else if (rawType.includes('roadmap')) type = 'roadmap';
  else if (rawType.includes('interview')) type = 'interview';

  const title = act.activity_type
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');

  const scoreSuffix =
    act.progress_value !== null && act.progress_value !== undefined
      ? ` (${Math.round(act.progress_value)}%)`
      : '';

  return {
    id: String(act.progress_id),
    type,
    title,
    detail: `${act.description || title}${scoreSuffix}`,
    timestamp: act.recorded_at || new Date().toISOString(),
  };
}
