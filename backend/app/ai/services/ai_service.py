import json
from typing import List, Optional
from ..providers.factory import ProviderFactory
from ..schemas.ai_schemas import (
    ResumeAnalysisResponse,
    JobAnalysisResponse,
    SkillMatchingResponse,
    SkillGapItem,
    CareerReadinessResponse,
    LearningRoadmapResponse,
    RoadmapStep,
    InterviewQuestionsResponse,
    InterviewQuestionItem,
    InterviewEvaluationResponse
)
from ..exceptions import MalformedResponseError

class AIService:
    """Unified High-Level AI Services for Skillora Cloud AI."""

    @staticmethod
    def analyze_resume(resume_text: str, provider_override: Optional[str] = None) -> ResumeAnalysisResponse:
        provider = ProviderFactory.get_provider(provider_override)

        system_prompt = (
            "You are Skillora, an expert Resume Understanding Engine. "
            "Analyze the candidate resume accurately and objectively. "
            "Return valid JSON matching the requested structure without markdown code fences."
        )

        prompt = f"""
Analyze the following candidate resume and extract the structured information in valid JSON format with these exact keys:
- candidate_profile (string)
- professional_summary (string)
- technical_skills (array of strings)
- soft_skills (array of strings)
- education (array of strings)
- work_experience (array of strings)
- internships (array of strings)
- projects (array of strings)
- certifications (array of strings)
- achievements (array of strings)
- missing_or_unclear_information (array of strings)
- evidence_based_observations (array of strings)

RESUME CONTENT:
{resume_text}
"""

        raw_response = provider.generate_text(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=0.1,
            response_format={"type": "json_object"}
        )

        try:
            cleaned = raw_response.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            data = json.loads(cleaned.strip())
        except Exception as e:
            raise MalformedResponseError(f"Failed to parse resume analysis JSON response: {e}. Raw: {raw_response}")

        return ResumeAnalysisResponse(
            candidate_profile=data.get("candidate_profile", "Not specified in resume."),
            professional_summary=data.get("professional_summary", "Not specified in resume."),
            technical_skills=data.get("technical_skills", []),
            soft_skills=data.get("soft_skills", []),
            education=data.get("education", []),
            work_experience=data.get("work_experience", []),
            internships=data.get("internships", []),
            projects=data.get("projects", []),
            certifications=data.get("certifications", []),
            achievements=data.get("achievements", []),
            missing_or_unclear_information=data.get("missing_or_unclear_information", []),
            evidence_based_observations=data.get("evidence_based_observations", []),
            raw_analysis_text=raw_response
        )

    @staticmethod
    def analyze_job_description(job_description: str, job_title: str, provider_override: Optional[str] = None) -> JobAnalysisResponse:
        provider = ProviderFactory.get_provider(provider_override)

        system_prompt = "You are Skillora Job Description Analyzer. Extract required skills and responsibilities in valid JSON."
        prompt = f"""
Analyze the following Job Description for job title '{job_title}'.
Return valid JSON with keys:
- job_title (string)
- company_summary (string or null)
- extracted_required_skills (array of strings)
- experience_level (string)
- key_responsibilities (array of strings)

JOB DESCRIPTION:
{job_description}
"""

        raw_response = provider.generate_text(prompt=prompt, system_prompt=system_prompt, temperature=0.1, response_format={"type": "json_object"})

        try:
            cleaned = raw_response.strip()
            if cleaned.startswith("```json"): cleaned = cleaned[7:]
            if cleaned.endswith("```"): cleaned = cleaned[:-3]
            data = json.loads(cleaned.strip())
        except Exception as e:
            raise MalformedResponseError(f"Failed to parse job analysis JSON: {e}")

        return JobAnalysisResponse(
            job_title=data.get("job_title", job_title),
            company_summary=data.get("company_summary"),
            extracted_required_skills=data.get("extracted_required_skills", []),
            experience_level=data.get("experience_level", "Not specified"),
            key_responsibilities=data.get("key_responsibilities", [])
        )

    @staticmethod
    def match_skills(candidate_skills: List[str], required_skills: List[str], provider_override: Optional[str] = None) -> SkillMatchingResponse:
        provider = ProviderFactory.get_provider(provider_override)

        system_prompt = "You are Skillora Skill Matching Engine. Compare candidate skills against required skills and return JSON."
        prompt = f"""
Compare candidate skills against required job skills.
Candidate Skills: {candidate_skills}
Required Skills: {required_skills}

Return valid JSON with keys:
- match_score (float 0 to 100)
- strengths (array of strings)
- weaknesses (array of strings)
- skill_gaps (array of objects with keys: skill_name, status ['matched', 'missing', 'partial'], priority ['high', 'medium', 'low'])
"""

        raw_response = provider.generate_text(prompt=prompt, system_prompt=system_prompt, temperature=0.1, response_format={"type": "json_object"})

        try:
            cleaned = raw_response.strip()
            if cleaned.startswith("```json"): cleaned = cleaned[7:]
            if cleaned.endswith("```"): cleaned = cleaned[:-3]
            data = json.loads(cleaned.strip())
        except Exception as e:
            raise MalformedResponseError(f"Failed to parse skill matching JSON: {e}")

        gaps = [
            SkillGapItem(
                skill_name=g.get("skill_name", "Unknown"),
                status=g.get("status", "missing"),
                priority=g.get("priority", "medium")
            ) for g in data.get("skill_gaps", [])
        ]

        return SkillMatchingResponse(
            match_score=float(data.get("match_score", 0.0)),
            strengths=data.get("strengths", []),
            weaknesses=data.get("weaknesses", []),
            skill_gaps=gaps
        )

    @staticmethod
    def evaluate_career_readiness(resume_text: str, job_description: str, job_title: str, provider_override: Optional[str] = None) -> CareerReadinessResponse:
        provider = ProviderFactory.get_provider(provider_override)

        system_prompt = "You are Skillora Career Readiness Evaluator. Evaluate candidate readiness for the job role in JSON."
        prompt = f"""
Evaluate candidate readiness for job role '{job_title}'.
JOB DESCRIPTION:
{job_description}

RESUME TEXT:
{resume_text}

Return valid JSON with keys:
- readiness_score (float 0 to 100)
- overall_assessment (string)
- strengths (array of strings)
- weaknesses (array of strings)
- suggestions (array of strings)
- skill_gaps (array of objects with keys: skill_name, status ['matched', 'missing', 'partial'], priority ['high', 'medium', 'low'])
"""

        raw_response = provider.generate_text(prompt=prompt, system_prompt=system_prompt, temperature=0.1, response_format={"type": "json_object"})

        try:
            cleaned = raw_response.strip()
            if cleaned.startswith("```json"): cleaned = cleaned[7:]
            if cleaned.endswith("```"): cleaned = cleaned[:-3]
            data = json.loads(cleaned.strip())
        except Exception as e:
            raise MalformedResponseError(f"Failed to parse career readiness JSON: {e}")

        gaps = [
            SkillGapItem(
                skill_name=g.get("skill_name", "Unknown"),
                status=g.get("status", "missing"),
                priority=g.get("priority", "medium")
            ) for g in data.get("skill_gaps", [])
        ]

        return CareerReadinessResponse(
            readiness_score=float(data.get("readiness_score", 0.0)),
            overall_assessment=data.get("overall_assessment", ""),
            strengths=data.get("strengths", []),
            weaknesses=data.get("weaknesses", []),
            suggestions=data.get("suggestions", []),
            skill_gaps=gaps
        )

    @staticmethod
    def generate_learning_roadmap(missing_skills: List[str], job_title: str, provider_override: Optional[str] = None) -> LearningRoadmapResponse:
        provider = ProviderFactory.get_provider(provider_override)

        system_prompt = "You are Skillora Learning Roadmap Generator. Generate actionable step-by-step learning resources in JSON."
        prompt = f"""
Generate a learning roadmap for job role '{job_title}' covering missing skills: {missing_skills}.
Return valid JSON with keys:
- job_title (string)
- roadmap_steps (array of objects with keys: skill_name, step_order [int], resource [string], status ['pending'])
"""

        raw_response = provider.generate_text(prompt=prompt, system_prompt=system_prompt, temperature=0.1, response_format={"type": "json_object"})

        try:
            cleaned = raw_response.strip()
            if cleaned.startswith("```json"): cleaned = cleaned[7:]
            if cleaned.endswith("```"): cleaned = cleaned[:-3]
            data = json.loads(cleaned.strip())
        except Exception as e:
            raise MalformedResponseError(f"Failed to parse learning roadmap JSON: {e}")

        steps = [
            RoadmapStep(
                skill_name=s.get("skill_name", "Skill"),
                step_order=int(s.get("step_order", i + 1)),
                resource=s.get("resource", "Online Documentation & Practice"),
                status=s.get("status", "pending")
            ) for i, s in enumerate(data.get("roadmap_steps", []))
        ]

        return LearningRoadmapResponse(
            job_title=data.get("job_title", job_title),
            roadmap_steps=steps
        )

    @staticmethod
    def generate_interview_questions(job_title: str, job_description: str, candidate_skills: List[str], num_questions: int = 5, provider_override: Optional[str] = None) -> InterviewQuestionsResponse:
        provider = ProviderFactory.get_provider(provider_override)

        system_prompt = "You are Skillora Interview Question Generator. Generate targeted interview questions in JSON."
        prompt = f"""
Generate {num_questions} interview questions for job title '{job_title}'.
Candidate Skills: {candidate_skills}
Job Description: {job_description}

Return valid JSON with key:
- questions (array of objects with keys: question_id [int], question [string], category ['Technical', 'Behavioral', 'Situational'], evaluation_criteria [array of strings])
"""

        raw_response = provider.generate_text(prompt=prompt, system_prompt=system_prompt, temperature=0.2, response_format={"type": "json_object"})

        try:
            cleaned = raw_response.strip()
            if cleaned.startswith("```json"): cleaned = cleaned[7:]
            if cleaned.endswith("```"): cleaned = cleaned[:-3]
            data = json.loads(cleaned.strip())
        except Exception as e:
            raise MalformedResponseError(f"Failed to parse interview questions JSON: {e}")

        questions = [
            InterviewQuestionItem(
                question_id=int(q.get("question_id", i + 1)),
                question=q.get("question", "Describe your experience."),
                category=q.get("category", "Technical"),
                evaluation_criteria=q.get("evaluation_criteria", ["Clarity", "Accuracy"])
            ) for i, q in enumerate(data.get("questions", []))
        ]

        return InterviewQuestionsResponse(questions=questions)

    @staticmethod
    def evaluate_interview_answer(question: str, candidate_answer: str, job_title: str, provider_override: Optional[str] = None) -> InterviewEvaluationResponse:
        provider = ProviderFactory.get_provider(provider_override)

        system_prompt = "You are Skillora Interview Evaluator. Evaluate candidate answers objectively in JSON."
        prompt = f"""
Evaluate candidate answer for job role '{job_title}'.
Question: {question}
Candidate Answer: {candidate_answer}

Return valid JSON with keys:
- score (float 0 to 100)
- feedback (string)
- strengths (array of strings)
- improvements (array of strings)
"""

        raw_response = provider.generate_text(prompt=prompt, system_prompt=system_prompt, temperature=0.1, response_format={"type": "json_object"})

        try:
            cleaned = raw_response.strip()
            if cleaned.startswith("```json"): cleaned = cleaned[7:]
            if cleaned.endswith("```"): cleaned = cleaned[:-3]
            data = json.loads(cleaned.strip())
        except Exception as e:
            raise MalformedResponseError(f"Failed to parse interview evaluation JSON: {e}")

        return InterviewEvaluationResponse(
            score=float(data.get("score", 0.0)),
            feedback=data.get("feedback", ""),
            strengths=data.get("strengths", []),
            improvements=data.get("improvements", [])
        )
