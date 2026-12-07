import type { BackendRoadmapResource, BackendScoreComponent } from './api';

export type ThemeMode = 'dark' | 'light';

export type TargetRole =
  | 'Frontend Developer'
  | 'Backend Developer'
  | 'Full Stack Developer'
  | 'Software Engineer'
  | 'Data Analyst'
  | 'UI/UX Designer'
  | 'Data Scientist'
  | 'Product Designer';

export const TARGET_ROLES: TargetRole[] = [
  'Frontend Developer',
  'Backend Developer',
  'Full Stack Developer',
  'Software Engineer',
  'Data Analyst',
  'UI/UX Designer',
  'Data Scientist',
  'Product Designer',
];

export type ExperienceLevel =
  | 'Student / Fresher'
  | 'Internship Experience'
  | 'Junior (0–2 years)'
  | 'Mid-Level (2–5 years)';

export type AppView =
  | 'landing'
  | 'auth'
  | 'onboarding'
  | 'dashboard'
  | 'analyze'
  | 'results'
  | 'readiness'
  | 'skills'
  | 'roadmap'
  | 'interview'
  | 'profile';

export interface AuthSession {
  isAuthenticated: boolean;
  mode: 'api' | 'demo-local';
  accessToken: string;
  userId: number;
  userName: string;
  email: string;
  signedInAt: string;
}

export interface UserProfile {
  userId?: number;
  fullName: string;
  email: string;
  college: string;
  degree: string;
  branch?: string;
  graduationYear: string;
  skills: string[];
  experienceLevel: ExperienceLevel;
  careerInterest: string;
  targetRole: TargetRole;
  updatedAt?: string;
}

export interface ResumeFileMeta {
  id: string;
  resumeId?: number;
  name: string;
  size: number;
  mimeType: string;
  extension: 'pdf' | 'docx';
  uploadedAt: string;
  isSample?: boolean;
  detectedKeywords: string[];
}

export type SkillMatchStatus = 'matched' | 'partial' | 'missing';

export interface SkillEvaluation {
  name: string;
  category: string;
  status: SkillMatchStatus;
  currentProficiency: number; // 0-100
  targetProficiency: number; // 0-100
  priority: 'High' | 'Medium' | 'Foundational';
  recommendation: string;
  evidence?: string | null;
  explanation?: string | null;
}

export interface CategoryScore {
  category: string;
  score: number;
  matchedCount: number;
  totalCount: number;
}

export interface AnalysisResult {
  id: string;
  analysisId?: number;
  resumeId?: number;
  jobId?: number;
  createdAt: string;
  source: 'api' | 'demo-local';
  targetRole: string;
  resumeName: string;
  jobDescriptionLength: number;
  jobDescriptionPreview: string;
  overallReadinessScore: number;
  resumeJobMatchScore: number;
  skillReadinessScore: number;
  resumeReadinessScore: number;
  profileReadinessScore: number;
  roleSummary: string;
  matchedSkills: SkillEvaluation[];
  partiallyMatchedSkills: SkillEvaluation[];
  missingSkills: SkillEvaluation[];
  categoryBreakdown: CategoryScore[];
  areasToImprove: string[];
  recommendedNextSteps: string[];
  strengthsList?: string[];
  components?: BackendScoreComponent[];
  disclaimer?: string | null;
  evaluationMethod?: string | null;
}

export type DifficultyLevel = 'Beginner' | 'Intermediate' | 'Advanced';

export interface RoadmapStep {
  id: string;
  roadmapId?: number;
  jobId?: number | null;
  order: number;
  title: string;
  skill: string;
  category: string;
  level: DifficultyLevel;
  milestone: string;
  estimatedHours: number;
  description: string;
  deliverable: string;
  gapOrigin: 'Missing Skill' | 'Partial Match' | 'Role Milestone';
  status?: 'pending' | 'in_progress' | 'completed';
  resourceUrl?: string | null;
  resources?: BackendRoadmapResource[];
  prerequisites?: string[];
}

export interface InterviewQuestion {
  id: string;
  role: TargetRole;
  category: string;
  difficulty: DifficultyLevel;
  prompt: string;
  keyConcepts: string[];
  guidanceTip: string;
}

export interface QuestionFeedbackItem {
  questionId: string;
  prompt: string;
  answerLength: number;
  wordCount: number;
  matchedConcepts: string[];
  missingConcepts: string[];
  score: number;
  note: string;
}

export interface InterviewEvaluation {
  completedAt: string;
  role: TargetRole;
  source: 'api' | 'demo-local';
  overallScore: number;
  answeredCount: number;
  totalQuestions: number;
  summary: string;
  strengths: string[];
  improvements: string[];
  questionFeedback: QuestionFeedbackItem[];
}

export interface ActivityItem {
  id: string;
  type: 'profile' | 'resume' | 'analysis' | 'roadmap' | 'interview' | 'auth';
  title: string;
  detail: string;
  timestamp: string;
}

export interface ValidationErrors {
  [field: string]: string | undefined;
}
