import type {
  BackendInterviewEvaluation,
  BackendInterviewPracticeItem,
  BackendInterviewQuestionsResponse,
  BackendJobRole,
  BackendJobRoleCreate,
  BackendProfile,
  BackendProfileUpdate,
  BackendProgressActivity,
  BackendProgressSummary,
  BackendResume,
  BackendResumeAnalysis,
  BackendResumeText,
  BackendRoadmapStep,
  BackendSkillGapItem,
  BackendToken,
  BackendUser,
} from '../types/api';
import type { AuthSession, ThemeMode } from '../types/skillora';
import {
  AI_REQUEST_TIMEOUT_MS,
  apiRequest,
  requestWithLimitedRetry,
  uploadFormDataWithProgress,
} from './apiClient';

const STORAGE_KEYS = {
  theme: 'skillora_theme',
  auth: 'skillora_auth_session',
  uiPrefsPrefix: 'skillora_ui_prefs_',
} as const;

export interface UserUiPreferences {
  targetRole?: string;
  experienceLevel?: string;
  careerInterest?: string;
  selectedResumeId?: number | null;
  selectedJobId?: number | null;
}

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
    // Ignore storage quota errors in private browsing modes
  }
}

function safeRemove(key: string): void {
  try {
    window.localStorage.removeItem(key);
  } catch {
    // Ignore
  }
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
      safeRemove(STORAGE_KEYS.auth);
      return;
    }
    safeWrite(STORAGE_KEYS.auth, session);
  },
  getUserPrefs(userId: number): UserUiPreferences {
    return safeRead<UserUiPreferences>(`${STORAGE_KEYS.uiPrefsPrefix}${userId}`, {});
  },
  setUserPrefs(userId: number, prefs: UserUiPreferences): void {
    safeWrite(`${STORAGE_KEYS.uiPrefsPrefix}${userId}`, prefs);
  },
};

export const skilloraApi = {
  health(): Promise<{ status: string }> {
    return apiRequest<{ status: string }>('/api/health', { skipAuth: true });
  },

  // Auth
  register(payload: {
    email: string;
    full_name: string;
    password: string;
  }): Promise<BackendUser> {
    return apiRequest<BackendUser>('/api/auth/register', {
      method: 'POST',
      body: payload,
      skipAuth: true,
    });
  },

  login(payload: { email: string; password: string }): Promise<BackendToken> {
    return apiRequest<BackendToken>('/api/auth/login', {
      method: 'POST',
      body: payload,
      skipAuth: true,
    });
  },

  getMe(): Promise<BackendUser> {
    return apiRequest<BackendUser>('/api/auth/me');
  },

  logout(): Promise<{ message: string }> {
    return apiRequest<{ message: string }>('/api/auth/logout', { method: 'POST' });
  },

  // Profile
  getProfile(): Promise<BackendProfile> {
    return apiRequest<BackendProfile>('/api/profile');
  },

  updateProfile(payload: BackendProfileUpdate): Promise<BackendProfile> {
    return apiRequest<BackendProfile>('/api/profile', {
      method: 'PUT',
      body: payload,
    });
  },

  // Resumes
  uploadResume(file: File, onProgress?: (percent: number) => void): Promise<BackendResume> {
    const formData = new FormData();
    formData.append('file', file);
    return uploadFormDataWithProgress<BackendResume>('/api/resumes/upload', formData, onProgress);
  },

  listResumes(): Promise<BackendResume[]> {
    return apiRequest<BackendResume[]>('/api/resumes');
  },

  getResumeText(resumeId: number): Promise<BackendResumeText> {
    return apiRequest<BackendResumeText>(`/api/resumes/${resumeId}/text`);
  },

  deleteResume(resumeId: number): Promise<void> {
    return apiRequest<void>(`/api/resumes/${resumeId}`, { method: 'DELETE' });
  },

  // Jobs
  listJobs(query?: string): Promise<BackendJobRole[]> {
    const suffix = query && query.trim() ? `?q=${encodeURIComponent(query.trim())}` : '';
    return apiRequest<BackendJobRole[]>(`/api/jobs${suffix}`);
  },

  createJob(payload: BackendJobRoleCreate): Promise<BackendJobRole> {
    return apiRequest<BackendJobRole>('/api/jobs', {
      method: 'POST',
      body: payload,
    });
  },

  // AI Analysis & Skill Gaps
  runReadinessAnalysis(resumeId: number, jobId: number): Promise<BackendResumeAnalysis> {
    return apiRequest<BackendResumeAnalysis>(`/api/analysis/readiness/${resumeId}/${jobId}`, {
      method: 'POST',
      timeoutMs: AI_REQUEST_TIMEOUT_MS,
    });
  },

  runReadinessAnalysisWithUpload(params: {
    file: File;
    jobId: number;
    resumeId?: number | null;
    onProgress?: (percent: number) => void;
  }): Promise<BackendResumeAnalysis> {
    const formData = new FormData();
    formData.append('file', params.file);
    formData.append('job_id', String(params.jobId));
    if (params.resumeId !== undefined && params.resumeId !== null) {
      formData.append('resume_id', String(params.resumeId));
    }
    return uploadFormDataWithProgress<BackendResumeAnalysis>(
      '/api/analysis/readiness-upload',
      formData,
      params.onProgress,
      AI_REQUEST_TIMEOUT_MS
    );
  },

  getAnalysisHistory(params?: {
    resumeId?: number;
    jobId?: number;
  }): Promise<BackendResumeAnalysis[]> {
    const search = new URLSearchParams();
    if (params?.resumeId !== undefined) search.set('resume_id', String(params.resumeId));
    if (params?.jobId !== undefined) search.set('job_id', String(params.jobId));
    const qs = search.toString();
    return apiRequest<BackendResumeAnalysis[]>(`/api/analysis/history${qs ? `?${qs}` : ''}`);
  },

  getAnalysisDetail(analysisId: number): Promise<BackendResumeAnalysis> {
    return apiRequest<BackendResumeAnalysis>(`/api/analysis/${analysisId}`);
  },

  getSkillGaps(params?: {
    analysisId?: number;
    jobId?: number;
    status?: 'matched' | 'partial' | 'missing';
  }): Promise<BackendSkillGapItem[]> {
    const search = new URLSearchParams();
    if (params?.analysisId !== undefined) search.set('analysis_id', String(params.analysisId));
    if (params?.jobId !== undefined) search.set('job_id', String(params.jobId));
    if (params?.status) search.set('status', params.status);
    const qs = search.toString();
    return apiRequest<BackendSkillGapItem[]>(`/api/skill-gaps${qs ? `?${qs}` : ''}`);
  },

  // Learning Roadmap (single bounded retry on transient timeout/5xx; backend replaces transactionally)
  generateRoadmap(resumeId: number, jobId: number): Promise<BackendRoadmapStep[]> {
    return requestWithLimitedRetry(
      () =>
        apiRequest<BackendRoadmapStep[]>(`/api/roadmap/generate/${resumeId}/${jobId}`, {
          method: 'POST',
          timeoutMs: AI_REQUEST_TIMEOUT_MS,
        }),
      { maxRetries: 1, retryDelayMs: 800 }
    );
  },

  getRoadmap(jobId?: number): Promise<BackendRoadmapStep[]> {
    const qs = jobId !== undefined ? `?job_id=${jobId}` : '';
    return apiRequest<BackendRoadmapStep[]>(`/api/roadmap${qs}`);
  },

  updateRoadmapStep(
    roadmapId: number,
    status: 'pending' | 'in_progress' | 'completed'
  ): Promise<BackendRoadmapStep> {
    return apiRequest<BackendRoadmapStep>(`/api/roadmap/step/${roadmapId}`, {
      method: 'PUT',
      body: { status },
    });
  },

  // Interview Practice
  generateInterviewQuestions(payload: {
    job_id: number;
    resume_id?: number;
    num_questions?: number;
    categories?: string[];
  }): Promise<BackendInterviewQuestionsResponse> {
    return apiRequest<BackendInterviewQuestionsResponse>('/api/interview/questions', {
      method: 'POST',
      body: payload,
      timeoutMs: AI_REQUEST_TIMEOUT_MS,
    });
  },

  submitInterviewAnswer(payload: {
    interview_id?: number | null;
    job_id?: number | null;
    question: string;
    answer: string;
    job_title?: string;
    category?: string;
    expected_points?: string[];
  }): Promise<BackendInterviewEvaluation> {
    return apiRequest<BackendInterviewEvaluation>('/api/interview/answer', {
      method: 'POST',
      body: payload,
      timeoutMs: AI_REQUEST_TIMEOUT_MS,
    });
  },

  getInterviewHistory(params?: {
    jobId?: number;
    answeredOnly?: boolean;
  }): Promise<BackendInterviewPracticeItem[]> {
    const search = new URLSearchParams();
    if (params?.jobId !== undefined) search.set('job_id', String(params.jobId));
    if (params?.answeredOnly) search.set('answered_only', 'true');
    const qs = search.toString();
    return apiRequest<BackendInterviewPracticeItem[]>(
      `/api/interview/history${qs ? `?${qs}` : ''}`
    );
  },

  // Student Progress
  getProgressSummary(): Promise<BackendProgressSummary> {
    return apiRequest<BackendProgressSummary>('/api/progress/summary');
  },

  getProgressFeed(): Promise<BackendProgressActivity[]> {
    return apiRequest<BackendProgressActivity[]>('/api/progress');
  },
};
