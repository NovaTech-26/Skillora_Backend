import type {
  ActivityItem,
  AnalysisResult,
  AuthSession,
  InterviewEvaluation,
  ResumeFileMeta,
  TargetRole,
  ThemeMode,
  UserProfile,
} from '../types/skillora';
import { runLocalDemoAnalysis } from '../utils/careerEngine';

/**
 * Frontend API-ready persistence & service layer.
 * Currently backed by localStorage demo persistence; swap these async methods
 * for real fetch() calls once a backend API is provisioned.
 */

const STORAGE_KEYS = {
  theme: 'skillora_theme',
  auth: 'skillora_demo_auth',
  profile: 'skillora_demo_profile',
  resume: 'skillora_demo_resume',
  jobDescription: 'skillora_demo_jd',
  analyses: 'skillora_demo_analyses',
  completedSteps: 'skillora_demo_roadmap_completed',
  interviewAnswers: 'skillora_demo_interview_answers',
  interviewEvaluation: 'skillora_demo_interview_eval',
  activities: 'skillora_demo_activities',
} as const;

function safeRead<T>(key: string, fallback: T): T {
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

function safeWrite<T>(key: string, value: T): void {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore quota errors in private browsing modes
  }
}

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export const skilloraStorage = {
  getTheme(): ThemeMode {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEYS.theme);
      return saved === 'light' ? 'light' : 'dark';
    } catch {
      return 'dark';
    }
  },
  setTheme(theme: ThemeMode): void {
    try {
      window.localStorage.setItem(STORAGE_KEYS.theme, theme);
    } catch {
      // ignore
    }
  },
  getAuth(): AuthSession | null {
    return safeRead<AuthSession | null>(STORAGE_KEYS.auth, null);
  },
  setAuth(session: AuthSession | null): void {
    if (!session) {
      try {
        window.localStorage.removeItem(STORAGE_KEYS.auth);
      } catch {
        // ignore
      }
      return;
    }
    safeWrite(STORAGE_KEYS.auth, session);
  },
  getProfile(fallback: UserProfile): UserProfile {
    return safeRead<UserProfile>(STORAGE_KEYS.profile, fallback);
  },
  setProfile(profile: UserProfile): void {
    safeWrite(STORAGE_KEYS.profile, profile);
  },
  getResume(): ResumeFileMeta | null {
    return safeRead<ResumeFileMeta | null>(STORAGE_KEYS.resume, null);
  },
  setResume(resume: ResumeFileMeta | null): void {
    if (!resume) {
      try {
        window.localStorage.removeItem(STORAGE_KEYS.resume);
      } catch {
        // ignore
      }
      return;
    }
    safeWrite(STORAGE_KEYS.resume, resume);
  },
  getJobDescription(): string {
    return safeRead<string>(STORAGE_KEYS.jobDescription, '');
  },
  setJobDescription(jd: string): void {
    safeWrite(STORAGE_KEYS.jobDescription, jd);
  },
  getAnalyses(): AnalysisResult[] {
    return safeRead<AnalysisResult[]>(STORAGE_KEYS.analyses, []);
  },
  setAnalyses(list: AnalysisResult[]): void {
    safeWrite(STORAGE_KEYS.analyses, list);
  },
  getCompletedRoadmapSteps(): string[] {
    return safeRead<string[]>(STORAGE_KEYS.completedSteps, []);
  },
  setCompletedRoadmapSteps(stepIds: string[]): void {
    safeWrite(STORAGE_KEYS.completedSteps, stepIds);
  },
  getInterviewAnswers(): Record<string, string> {
    return safeRead<Record<string, string>>(STORAGE_KEYS.interviewAnswers, {});
  },
  setInterviewAnswers(answers: Record<string, string>): void {
    safeWrite(STORAGE_KEYS.interviewAnswers, answers);
  },
  getInterviewEvaluation(): InterviewEvaluation | null {
    return safeRead<InterviewEvaluation | null>(STORAGE_KEYS.interviewEvaluation, null);
  },
  setInterviewEvaluation(evaluation: InterviewEvaluation | null): void {
    if (!evaluation) {
      try {
        window.localStorage.removeItem(STORAGE_KEYS.interviewEvaluation);
      } catch {
        // ignore
      }
      return;
    }
    safeWrite(STORAGE_KEYS.interviewEvaluation, evaluation);
  },
  getActivities(fallback: ActivityItem[]): ActivityItem[] {
    return safeRead<ActivityItem[]>(STORAGE_KEYS.activities, fallback);
  },
  setActivities(activities: ActivityItem[]): void {
    safeWrite(STORAGE_KEYS.activities, activities);
  },
};

export const skilloraApi = {
  async demoSignIn(email: string, userName?: string): Promise<AuthSession> {
    await delay(320);
    const derivedName =
      userName?.trim() ||
      email
        .split('@')[0]
        .replace(/[._-]+/g, ' ')
        .replace(/\b\w/g, (c) => c.toUpperCase());
    const session: AuthSession = {
      isAuthenticated: true,
      mode: 'demo-local',
      userName: derivedName,
      email: email.trim(),
      signedInAt: new Date().toISOString(),
    };
    skilloraStorage.setAuth(session);
    return session;
  },

  async saveUserProfile(profile: UserProfile): Promise<UserProfile> {
    await delay(260);
    const updated: UserProfile = {
      ...profile,
      updatedAt: new Date().toISOString(),
    };
    skilloraStorage.setProfile(updated);
    return updated;
  },

  async runCareerAnalysis(params: {
    profile: UserProfile;
    resume: ResumeFileMeta;
    jobDescription: string;
    targetRole: TargetRole;
  }): Promise<AnalysisResult> {
    await delay(750);
    return runLocalDemoAnalysis(params);
  },
};
