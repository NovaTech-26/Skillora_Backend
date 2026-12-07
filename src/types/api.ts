/** Backend REST API DTO interfaces matching FastAPI schemas in backend/app/schemas.py */

export interface BackendUser {
  user_id: number;
  email: string;
  full_name: string;
  phone?: string | null;
}

export interface BackendToken {
  access_token: string;
  token_type: string;
}

export interface BackendProfile {
  Profile_id: number;
  user_id: number;
  college?: string | null;
  degree?: string | null;
  branch?: string | null;
  graduation_year?: number | null;
  skills?: string | null;
}

export interface BackendProfileUpdate {
  college?: string | null;
  degree?: string | null;
  branch?: string | null;
  graduation_year?: number | null;
  skills?: string | null;
}

export interface BackendResume {
  resume_id: number;
  user_id: number;
  file_name: string;
  file_type?: string | null;
  uploaded_at?: string | null;
}

export interface BackendResumeText {
  resume_id: number;
  file_name: string;
  file_type?: string | null;
  extracted_text: string;
  character_count: number;
}

export interface BackendJobRole {
  job_id: number;
  user_id?: number | null;
  job_title: string;
  company?: string | null;
  job_description: string;
  required_skills?: string | null;
  required_skills_list: string[];
  is_catalog: boolean;
  created_at?: string | null;
}

export interface BackendJobRoleCreate {
  job_title: string;
  company?: string | null;
  job_description: string;
  required_skills?: string | null;
}

export interface BackendSkillGapItem {
  gap_id?: number | null;
  skill_name: string;
  status: 'matched' | 'missing' | 'partial';
  priority?: 'high' | 'medium' | 'low' | null;
  evidence?: string | null;
  explanation?: string | null;
  is_required?: boolean | null;
  category?: string | null;
}

export interface BackendScoreComponent {
  name: string;
  score: number;
  weight: number;
  explanation: string;
  details: string[];
}

export interface BackendResumeAnalysis {
  analysis_id: number;
  resume_id: number;
  job_id: number;
  resume_file_name?: string | null;
  job_title?: string | null;
  match_score?: number | null;
  skill_match_score?: number | null;
  technical_skill_score?: number | null;
  qualification_score?: number | null;
  experience_score?: number | null;
  components: BackendScoreComponent[];
  strengths?: string | null;
  weaknesses?: string | null;
  suggestions?: string | null;
  skill_gaps: BackendSkillGapItem[];
  analyzed_at?: string | null;
  disclaimer?: string | null;
  evaluation_method?: string | null;
}

export interface BackendRoadmapResource {
  title: string;
  url?: string | null;
  resource_type?: string;
  is_free?: boolean;
}

export interface BackendRoadmapStep {
  roadmap_id: number;
  user_id: number;
  job_id?: number | null;
  skill_name: string;
  resource?: string | null;
  learning_objective?: string | null;
  estimated_duration_hours?: number | null;
  resources: BackendRoadmapResource[];
  prerequisites: string[];
  step_order?: number | null;
  status: 'pending' | 'in_progress' | 'completed';
  created_at?: string | null;
}

export interface BackendInterviewQuestion {
  interview_id?: number | null;
  question: string;
  category: string;
  difficulty: string;
  expected_points: string[];
  skill_tags: string[];
  follow_up_hints: string[];
}

export interface BackendInterviewQuestionsResponse {
  questions: BackendInterviewQuestion[];
  job_id?: number | null;
  job_title: string;
  total_questions: number;
  categories_covered: string[];
  disclaimer?: string | null;
}

export interface BackendInterviewRubricBreakdown {
  technical_accuracy: number;
  concept_coverage: number;
  depth_and_tradeoffs: number;
  clarity_and_structure: number;
}

export interface BackendInterviewConceptAssessment {
  concept: string;
  status: 'covered' | 'partial' | 'missing';
  evidence: string;
}

export interface BackendInterviewEvaluation {
  interview_id?: number | null;
  score: number;
  feedback: string;
  strengths: string[];
  missing_concepts: string[];
  improvements: string[];
  improvement_suggestions: string[];
  rubric_breakdown?: BackendInterviewRubricBreakdown | null;
  concept_assessments?: BackendInterviewConceptAssessment[];
  disclaimer?: string | null;
}

export interface BackendInterviewPracticeItem {
  interview_id: number;
  user_id: number;
  job_id?: number | null;
  job_title?: string | null;
  question: string;
  answer?: string | null;
  feedback?: string | null;
  strengths: string[];
  missing_concepts: string[];
  improvement_suggestions: string[];
  rubric_breakdown?: BackendInterviewRubricBreakdown | null;
  concept_assessments?: BackendInterviewConceptAssessment[];
  score?: number | null;
  created_at?: string | null;
}

export interface BackendProgressActivity {
  progress_id: number;
  user_id: number;
  activity_type: string;
  description?: string | null;
  progress_value?: number | null;
  recorded_at?: string | null;
}

export interface BackendProgressSummary {
  user_id: number;
  resumes_count: number;
  analyses_count: number;
  latest_readiness_score?: number | null;
  average_readiness_score?: number | null;
  skills_matched_count: number;
  skills_partial_count: number;
  skills_missing_count: number;
  roadmap_total_steps: number;
  roadmap_completed_steps: number;
  roadmap_in_progress_steps: number;
  roadmap_pending_steps: number;
  roadmap_completion_percentage: number;
  interview_questions_total: number;
  interview_questions_answered: number;
  average_interview_score?: number | null;
  latest_interview_score?: number | null;
  recent_activities: BackendProgressActivity[];
}
