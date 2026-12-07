import os
import sys
import json
from unittest.mock import patch, MagicMock

# Ensure we can import AI-ML modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from .services.ai_service import AIService
from .services.resume_extractor import extract_resume_information
from .services.job_analyzer import analyze_job_description
from .services.skill_matcher import match_resume_to_job
from .services.career_scorer import calculate_career_readiness
from .services.roadmap_generator import generate_learning_roadmap
from .services.interview_service import generate_interview_questions, evaluate_interview_answer
from .schemas.day6_schemas import (
    LearningRoadmapRequest,
    InterviewQuestionsRequest,
    InterviewEvaluationRequest,
)
from .config import ai_settings

def run_integration_demo():
    print("=== Skillora Cloud AI Integration Demo (Mocked Test Mode) ===")
    print("Default Provider: Google Gemini (gemini-2.5-flash)")

    # Mock resume extraction response
    mock_extraction_response = {
        "technical_skills": [
            {"skill_name": "Python", "evidence": "Python (5 years)", "category": "technical"},
            {"skill_name": "FastAPI", "evidence": "FastAPI (3 years)", "category": "technical"},
            {"skill_name": "PostgreSQL", "evidence": "PostgreSQL (4 years)", "category": "technical"},
            {"skill_name": "Docker", "evidence": "Docker (3 years)", "category": "tool"},
            {"skill_name": "Kubernetes", "evidence": "Kubernetes (2 years)", "category": "tool"},
        ],
        "soft_skills": [
            {"skill_name": "Problem solving", "evidence": "Reduced latency by 40%", "category": "soft"},
            {"skill_name": "Team leadership", "evidence": "Led team of 5 engineers", "category": "soft"},
        ],
        "tools_technologies": [
            {"skill_name": "Git", "evidence": "Git", "category": "tool"},
            {"skill_name": "VS Code", "evidence": "VS Code", "category": "tool"},
        ],
        "education": [
            {
                "degree": "B.Tech in Computer Science",
                "institution": "Indian Institute of Technology (IIT) Delhi",
                "graduation_year": 2018,
                "details": "Relevant coursework: Data Structures, Algorithms"
            }
        ],
        "work_experience": [
            {
                "title": "Senior Software Engineer",
                "company": "TechCorp Inc.",
                "start_date": "2021-01",
                "end_date": "Present",
                "is_internship": False,
                "description": "Led team of 5 engineers building microservices platform. Reduced API latency by 40%.",
                "technologies": ["Python", "FastAPI", "PostgreSQL", "Docker", "Kubernetes", "AWS"]
            },
            {
                "title": "Software Engineer",
                "company": "StartupXYZ",
                "start_date": "2018-06",
                "end_date": "2020-12",
                "is_internship": False,
                "description": "Built RESTful APIs for e-commerce platform.",
                "technologies": ["Python", "Django", "PostgreSQL", "Redis", "Docker"]
            }
        ],
        "internships": [
            {
                "title": "Software Engineering Intern",
                "company": "Google",
                "start_date": "2017-06",
                "end_date": "2017-08",
                "is_internship": True,
                "description": "Built automated code review bot using Python.",
                "technologies": ["Python", "Go", "Bazel"]
            }
        ],
        "projects": [
            {
                "name": "Skillora Career Platform",
                "description": "AI-powered career readiness platform",
                "technologies": ["Python", "FastAPI", "React", "PostgreSQL", "Gemini API"],
                "role": "Creator",
                "link": "github.com/johndoe/skillora"
            }
        ],
        "certifications": [
            {
                "name": "AWS Certified Solutions Architect - Associate",
                "issuer": "Amazon Web Services",
                "date_obtained": "2022",
                "credential_id": "AWS-CSAA-12345678"
            }
        ],
        "missing_information": ["Phone number", "LinkedIn profile"],
        "extraction_notes": "All major sections extracted successfully."
    }

    # Mock skill matching response
    mock_skill_match_response = {
        "match_score": 66.7,
        "strengths": ["Python", "FastAPI"],
        "weaknesses": ["Docker", "Kubernetes"],
        "skill_gaps": [
            {"skill_name": "Docker", "status": "missing", "priority": "high"},
            {"skill_name": "Kubernetes", "status": "missing", "priority": "medium"}
        ]
    }

    # Mock resume analysis response (Day 1)
    mock_resume_response = {
        "candidate_profile": "AI Software Engineer with Python and FastAPI experience.",
        "professional_summary": "Motivated developer building scalable career platforms.",
        "technical_skills": ["Python", "FastAPI", "SQLAlchemy", "SQLite"],
        "soft_skills": ["Problem Solving", "Teamwork"],
        "education": ["B.Tech in Computer Science"],
        "work_experience": ["Software Engineer at TechCorp"],
        "internships": [],
        "projects": ["Skillora Career Readiness Platform"],
        "certifications": ["AWS Certified Developer"],
        "achievements": ["Reduced latency by 40%"],
        "missing_or_unclear_information": [],
        "evidence_based_observations": ["Demonstrated proficiency in Python and FastAPI."]
    }

    resume_text = """John Doe
Software Engineer
Email: john.doe@example.com

SUMMARY
Experienced Python developer with 5 years building scalable web applications using FastAPI, Django, and PostgreSQL.
Strong background in cloud infrastructure (AWS, Docker, Kubernetes) and CI/CD pipelines.

TECHNICAL SKILLS
Python (5 years), FastAPI (3 years), PostgreSQL (4 years), Docker (3 years), Kubernetes (2 years),
AWS (EC2, S3, Lambda), Redis, SQLAlchemy, Git, CI/CD (GitHub Actions), REST APIs, GraphQL

EDUCATION
B.Tech in Computer Science, Indian Institute of Technology (IIT) Delhi, 2018

WORK EXPERIENCE
Senior Software Engineer, TechCorp Inc. (Jan 2021 - Present)
- Led team of 5 engineers building microservices platform
- Reduced API latency by 40% through caching and query optimization
- Technologies: Python, FastAPI, PostgreSQL, Docker, Kubernetes, AWS

Software Engineer, StartupXYZ (Jun 2018 - Dec 2020)
- Built RESTful APIs for e-commerce platform
- Technologies: Python, Django, PostgreSQL, Redis, Docker

INTERNSHIPS
Software Engineering Intern, Google (Summer 2017)
- Built automated code review bot using Python
- Technologies: Python, Go, Bazel

PROJECTS
Skillora Career Platform (2023-Present)
- AI-powered career readiness platform
- Tech: Python, FastAPI, React, PostgreSQL, Gemini API
- GitHub: github.com/johndoe/skillora

CERTIFICATIONS
AWS Certified Solutions Architect - Associate (2022)
Credential ID: AWS-CSAA-12345678
"""

    # Mock ai_settings to have a dummy API key for testing
    with patch.object(ai_settings, 'gemini_api_key', 'test_gemini_key'):
        with patch.object(ai_settings, 'groq_api_key', 'test_groq_key'):
            with patch.object(ai_settings, 'openrouter_api_key', 'test_openrouter_key'):

                # Mock Gemini provider (default)
                with patch("ai.providers.gemini_provider.genai.Client") as mock_genai_client:
                    mock_client = MagicMock()
                    mock_response = MagicMock()
                    mock_response.text = json.dumps(mock_resume_response)
                    mock_client.models.generate_content.return_value = mock_response
                    mock_genai_client.return_value = mock_client

                    print("\n[1] Testing Day 1: Resume Analysis (Default: Gemini)...")
                    analysis = AIService.analyze_resume(resume_text)  # Uses default provider (Gemini)
                    print(f"-> Candidate Profile: {analysis.candidate_profile}")
                    print(f"-> Technical Skills: {analysis.technical_skills}")

                    print("\n[2] Testing Day 1: Skill Matching (Default: Gemini)...")
                    mock_client.models.generate_content.return_value.text = json.dumps(mock_skill_match_response)
                    match_result = AIService.match_skills(
                        candidate_skills=["Python", "FastAPI"],
                        required_skills=["Python", "FastAPI", "Docker", "Kubernetes"]
                    )
                    print(f"-> Match Score: {match_result.match_score}%")
                    print(f"-> Strengths: {match_result.strengths}")

                # Mock Groq provider (explicit override)
                print("\n[3] Testing Day 1 with Explicit Groq Override...")
                with patch("ai.providers.groq_provider.Groq") as mock_groq:
                    mock_groq_client = MagicMock()
                    mock_groq_resp = MagicMock()
                    mock_groq_choice = MagicMock()
                    mock_groq_choice.message.content = json.dumps(mock_resume_response)
                    mock_groq_resp.choices = [mock_groq_choice]
                    mock_groq_client.chat.completions.create.return_value = mock_groq_resp
                    mock_groq.return_value = mock_groq_client

                    analysis_groq = AIService.analyze_resume(resume_text, provider_override="groq")
                    print(f"-> Candidate Profile (Groq): {analysis_groq.candidate_profile}")

                # Mock OpenRouter provider (explicit override)
                print("\n[4] Testing Day 1 with Explicit OpenRouter Override...")
                with patch("ai.providers.openrouter_provider.httpx.Client") as mock_httpx:
                    mock_httpx_client = MagicMock()
                    mock_httpx_resp = MagicMock()
                    mock_httpx_resp.status_code = 200
                    mock_httpx_resp.json.return_value = {"choices": [{"message": {"content": json.dumps(mock_resume_response)}}]}
                    mock_httpx_client.post.return_value = mock_httpx_resp
                    mock_httpx.return_value.__enter__.return_value = mock_httpx_client

                    analysis_or = AIService.analyze_resume(resume_text, provider_override="openrouter")
                    print(f"-> Candidate Profile (OpenRouter): {analysis_or.candidate_profile}")

                # ===== DAY 2: Resume Extraction =====
                print("\n[5] Testing Day 2: Resume Extraction (Default: Gemini)...")
                with patch("ai.providers.gemini_provider.genai.Client") as mock_genai_client:
                    mock_client = MagicMock()
                    mock_response = MagicMock()
                    mock_response.text = json.dumps(mock_extraction_response)
                    mock_client.models.generate_content.return_value = mock_response
                    mock_genai_client.return_value = mock_client

                    extraction = extract_resume_information(resume_text)
                    print(f"-> Technical Skills: {len(extraction.technical_skills)} extracted")
                    for s in extraction.technical_skills[:3]:
                        print(f"    - {s.skill_name} (evidence: {s.evidence})")
                    print(f"-> Soft Skills: {len(extraction.soft_skills)} extracted")
                    print(f"-> Education: {len(extraction.education)} entries")
                    print(f"-> Work Experience: {len(extraction.work_experience)} entries")
                    for exp in extraction.work_experience:
                        print(f"    - {exp.title} at {exp.company} (internship: {exp.is_internship})")
                    print(f"-> Internships: {len(extraction.internships)} entries")
                    print(f"-> Projects: {len(extraction.projects)} entries")
                    print(f"-> Certifications: {len(extraction.certifications)} entries")
                    print(f"-> Missing Info: {extraction.missing_information}")

                # Test with explicit provider overrides for Day 2
                print("\n[6] Testing Day 2: Resume Extraction with Groq Override...")
                with patch("ai.providers.groq_provider.Groq") as mock_groq:
                    mock_groq_client = MagicMock()
                    mock_groq_resp = MagicMock()
                    mock_groq_choice = MagicMock()
                    mock_groq_choice.message.content = json.dumps(mock_extraction_response)
                    mock_groq_resp.choices = [mock_groq_choice]
                    mock_groq_client.chat.completions.create.return_value = mock_groq_resp
                    mock_groq.return_value = mock_groq_client

                    extraction_groq = extract_resume_information(resume_text, provider_override="groq")
                    print(f"-> Technical Skills (Groq): {len(extraction_groq.technical_skills)} extracted")

                print("\n[7] Testing Day 2: Resume Extraction with OpenRouter Override...")
                with patch("ai.providers.openrouter_provider.httpx.Client") as mock_httpx:
                    mock_httpx_client = MagicMock()
                    mock_httpx_resp = MagicMock()
                    mock_httpx_resp.status_code = 200
                    mock_httpx_resp.json.return_value = {"choices": [{"message": {"content": json.dumps(mock_extraction_response)}}]}
                    mock_httpx_client.post.return_value = mock_httpx_resp
                    mock_httpx.return_value.__enter__.return_value = mock_httpx_client

                    extraction_or = extract_resume_information(resume_text, provider_override="openrouter")
                    print(f"-> Technical Skills (OpenRouter): {len(extraction_or.technical_skills)} extracted")

                # ===== DAY 3: Job Description Analysis =====
                print("\n[8] Testing Day 3: Job Description Analysis (Default: Gemini)...")

                # Mock job description analysis response
                mock_job_analysis_response = {
                    "job_title": "Senior Software Engineer - Backend",
                    "required_technical_skills": [
                        {"skill_name": "Python", "evidence": "Expert proficiency in Python (FastAPI, Django)", "is_required": True, "category": "technical"},
                        {"skill_name": "FastAPI", "evidence": "Expert proficiency in Python (FastAPI, Django)", "is_required": True, "category": "technical"},
                        {"skill_name": "PostgreSQL", "evidence": "Expert proficiency in Python (FastAPI, Django) and PostgreSQL", "is_required": True, "category": "technical"},
                        {"skill_name": "Docker", "evidence": "Strong experience with Docker and Kubernetes", "is_required": True, "category": "tool"},
                        {"skill_name": "Kubernetes", "evidence": "Strong experience with Docker and Kubernetes", "is_required": True, "category": "tool"},
                    ],
                    "preferred_technical_skills": [
                        {"skill_name": "GraphQL", "evidence": "Experience with GraphQL and gRPC", "is_required": False, "category": "technical"},
                        {"skill_name": "Redis", "evidence": "Familiarity with Redis, Elasticsearch", "is_required": False, "category": "technical"},
                    ],
                    "soft_skills": [
                        {"skill_name": "Problem solving", "evidence": "Excellent problem-solving and communication skills", "is_required": True, "category": "soft"},
                        {"skill_name": "Communication", "evidence": "Excellent problem-solving and communication skills", "is_required": True, "category": "soft"},
                    ],
                    "education_requirements": [
                        {
                            "degree": "Bachelor's degree in Computer Science or related field",
                            "is_required": True,
                            "field_of_study": "Computer Science",
                            "evidence": "Bachelor's degree in Computer Science or related field"
                        },
                        {
                            "degree": "Master's degree in Computer Science",
                            "is_required": False,
                            "field_of_study": "Computer Science",
                            "evidence": "Master's degree in Computer Science"
                        }
                    ],
                    "experience_requirements": [
                        {
                            "years_required": 5,
                            "years_preferred": None,
                            "is_required": True,
                            "description": "5+ years of professional software development experience",
                            "evidence": "5+ years of professional software development experience"
                        }
                    ],
                    "responsibilities": [
                        {
                            "description": "Design and develop scalable backend services using Python/FastAPI",
                            "evidence": "Design and develop scalable backend services using Python/FastAPI",
                            "category": "technical"
                        },
                        {
                            "description": "Mentor and conduct code reviews for junior team members",
                            "evidence": "Mentor and conduct code reviews for junior team members",
                            "category": "leadership"
                        }
                    ],
                    "tools_technologies": [
                        {"skill_name": "Python", "evidence": "Languages: Python, SQL, TypeScript", "is_required": True, "category": "technical"},
                        {"skill_name": "Docker", "evidence": "Infrastructure: Docker, Kubernetes, AWS", "is_required": True, "category": "tool"},
                        {"skill_name": "AWS", "evidence": "Infrastructure: Docker, Kubernetes, AWS", "is_required": True, "category": "tool"},
                    ],
                    "important_qualifications": [
                        {
                            "name": "AWS Certified Solutions Architect",
                            "is_required": False,
                            "evidence": "AWS Certified Solutions Architect"
                        }
                    ],
                    "missing_information": ["Salary range", "Remote work policy"],
                    "analysis_notes": "Comprehensive job description with clear required and preferred sections."
                }

                job_description_text = """Senior Software Engineer - Backend
TechCorp Inc.

ABOUT THE ROLE
We are looking for a Senior Software Engineer to join our backend team building scalable microservices
for our AI-powered career platform. You will design and implement high-performance APIs, optimize
database performance, and mentor junior engineers.

REQUIRED QUALIFICATIONS
- Bachelor's degree in Computer Science or related field
- 5+ years of professional software development experience
- Expert proficiency in Python (FastAPI, Django) and PostgreSQL
- Strong experience with Docker and Kubernetes
- Proven track record of building RESTful APIs and microservices architecture
- Experience with AWS (EC2, S3, Lambda, RDS)
- Excellent problem-solving and communication skills

PREFERRED QUALIFICATIONS
- Master's degree in Computer Science
- Experience with GraphQL and gRPC
- Familiarity with Redis, Elasticsearch, and message queues (Kafka/RabbitMQ)
- Experience with CI/CD pipelines (GitHub Actions, GitLab CI)
- Previous experience in EdTech or HR Tech domain
- AWS Certified Solutions Architect

RESPONSIBILITIES
- Design and develop scalable backend services using Python/FastAPI
- Optimize database queries and improve API performance
- Implement automated testing and deployment pipelines
- Mentor and conduct code reviews for junior team members
- Collaborate with frontend and ML teams to integrate AI features
- Participate in on-call rotation for production systems

TOOLS & TECHNOLOGIES
- Languages: Python, SQL, TypeScript
- Frameworks: FastAPI, Django, SQLAlchemy
- Infrastructure: Docker, Kubernetes, AWS, Terraform
- Databases: PostgreSQL, Redis
- Monitoring: Prometheus, Grafana, Datadog
- Version Control: Git, GitHub"""

                with patch("ai.providers.gemini_provider.genai.Client") as mock_genai_client:
                    mock_client = MagicMock()
                    mock_response = MagicMock()
                    mock_response.text = json.dumps(mock_job_analysis_response)
                    mock_client.models.generate_content.return_value = mock_response
                    mock_genai_client.return_value = mock_client

                    job_analysis = analyze_job_description(job_description_text)
                    print(f"-> Job Title: {job_analysis.job_title}")
                    print(f"-> Required Technical Skills: {len(job_analysis.required_technical_skills)} extracted")
                    for s in job_analysis.required_technical_skills[:3]:
                        print(f"    - {s.skill_name} (required: {s.is_required}, evidence: {s.evidence[:50]}...)")
                    print(f"-> Preferred Technical Skills: {len(job_analysis.preferred_technical_skills)} extracted")
                    for s in job_analysis.preferred_technical_skills:
                        print(f"    - {s.skill_name} (required: {s.is_required})")
                    print(f"-> Soft Skills: {len(job_analysis.soft_skills)} extracted")
                    print(f"-> Education Requirements: {len(job_analysis.education_requirements)} entries")
                    for edu in job_analysis.education_requirements:
                        print(f"    - {edu.degree} (required: {edu.is_required})")
                    print(f"-> Experience Requirements: {len(job_analysis.experience_requirements)} entries")
                    for exp in job_analysis.experience_requirements:
                        print(f"    - {exp.years_required} years required")
                    print(f"-> Responsibilities: {len(job_analysis.responsibilities)} entries")
                    print(f"-> Tools & Technologies: {len(job_analysis.tools_technologies)} extracted")
                    print(f"-> Important Qualifications: {len(job_analysis.important_qualifications)} entries")
                    print(f"-> Missing Info: {job_analysis.missing_information}")

                # Test with explicit provider overrides for Day 3
                print("\n[9] Testing Day 3: Job Analysis with Groq Override...")
                with patch("ai.providers.groq_provider.Groq") as mock_groq:
                    mock_groq_client = MagicMock()
                    mock_groq_resp = MagicMock()
                    mock_groq_choice = MagicMock()
                    mock_groq_choice.message.content = json.dumps(mock_job_analysis_response)
                    mock_groq_resp.choices = [mock_groq_choice]
                    mock_groq_client.chat.completions.create.return_value = mock_groq_resp
                    mock_groq.return_value = mock_groq_client

                    job_analysis_groq = analyze_job_description(job_description_text, provider_override="groq")
                    print(f"-> Job Title (Groq): {job_analysis_groq.job_title}")
                    print(f"-> Required Skills (Groq): {len(job_analysis_groq.required_technical_skills)} extracted")

                print("\n[10] Testing Day 3: Job Analysis with OpenRouter Override...")
                with patch("ai.providers.openrouter_provider.httpx.Client") as mock_httpx:
                    mock_httpx_client = MagicMock()
                    mock_httpx_resp = MagicMock()
                    mock_httpx_resp.status_code = 200
                    mock_httpx_resp.json.return_value = {"choices": [{"message": {"content": json.dumps(mock_job_analysis_response)}}]}
                    mock_httpx_client.post.return_value = mock_httpx_resp
                    mock_httpx.return_value.__enter__.return_value = mock_httpx_client

                    job_analysis_or = analyze_job_description(job_description_text, provider_override="openrouter")
                    print(f"-> Job Title (OpenRouter): {job_analysis_or.job_title}")
                    print(f"-> Required Skills (OpenRouter): {len(job_analysis_or.required_technical_skills)} extracted")

                # ===== DAY 4: Resume and Job Skill Matching =====
                print("\n[11] Testing Day 4: Resume-to-Job Skill Matching (Deterministic)...")

                # Use the extraction (Day 2 output) and job_analysis (Day 3 output)
                # to demonstrate the skill matching engine
                match_result = match_resume_to_job(extraction, job_analysis)

                print(f"-> Match Score: {match_result.match_score}%")
                print(f"-> Total Job Skills Evaluated: {match_result.summary.total_job_skills}")
                print(f"-> Matched: {match_result.summary.matched_skills}")
                print(f"-> Partially Matched: {match_result.summary.partially_matched_skills}")
                print(f"-> Missing: {match_result.summary.missing_skills}")
                print(f"-> Required Matched: {match_result.summary.required_skills_matched}")
                print(f"-> Required Missing: {match_result.summary.required_skills_missing}")
                print(f"-> Preferred Matched: {match_result.summary.preferred_skills_matched}")
                print(f"-> Preferred Missing: {match_result.summary.preferred_skills_missing}")

                print("\n-> Skill Evaluations:")
                for eval_item in match_result.skill_evaluations:
                    status_marker = {
                        "matched": "✓",
                        "partial": "~",
                        "missing": "✗"
                    }.get(eval_item.status, "?")
                    print(f"    {status_marker} {eval_item.skill_name} [{eval_item.status}] "
                          f"(priority: {eval_item.priority}, required: {eval_item.is_required})")
                    if eval_item.evidence:
                        print(f"       Evidence: {eval_item.evidence}")

                print("\n-> Strengths:")
                for s in match_result.strengths:
                    print(f"    + {s}")

                print("\n-> Weaknesses:")
                for w in match_result.weaknesses:
                    print(f"    - {w}")

                print("\n-> Recommendations:")
                for r in match_result.recommendations:
                    print(f"    * {r}")

                # ===== DAY 5: Explainable Career Readiness Scoring =====
                print("\n[12] Testing Day 5: Explainable Career Readiness Scoring (Deterministic)...")
                career_score = calculate_career_readiness(extraction, job_analysis, match_result)

                print(f"-> Overall Readiness Score: {career_score.overall_score}/100")
                print(f"-> Technical Skill Score: {career_score.technical_skill_score}/100 (Weight: 40%)")
                print(f"-> Experience Score: {career_score.experience_score}/100 (Weight: 30%)")
                print(f"-> Qualification Score: {career_score.qualification_score}/100 (Weight: 20%)")

                print("\n-> Component Breakdown:")
                for comp in career_score.components:
                    print(f"    - {comp.name}: {comp.score}/100 (weight: {comp.weight})")
                    print(f"      Explanation: {comp.explanation}")
                    for detail in comp.details[:2]:
                        print(f"        * {detail}")

                print("\n-> Strengths:")
                for s in career_score.strengths[:5]:
                    print(f"    + {s}")

                print("\n-> Weaknesses:")
                for w in career_score.weaknesses[:5]:
                    print(f"    - {w}")

                print("\n-> Improvement Suggestions:")
                for sugg in career_score.improvement_suggestions[:5]:
                    print(f"    * {sugg}")

                print(f"\n-> Disclaimer: {career_score.disclaimer}")

                # ===== DAY 6: Learning Roadmap & Interview Practice =====
                print("\n[13] Testing Day 6: Learning Roadmap Generation...")
                with patch("ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
                    mock_provider = MagicMock()
                    mock_provider.generate_text.return_value = json.dumps({
                        "roadmap_steps": [
                            {
                                "skill_name": "Kubernetes",
                                "step_order": 1,
                                "learning_objective": "Understand Kubernetes architecture and core concepts",
                                "estimated_duration_hours": 6.0,
                                "resources": [
                                    {
                                        "title": "Kubernetes Official Documentation",
                                        "url": "https://kubernetes.io/docs/home/",
                                        "resource_type": "documentation",
                                        "is_free": True
                                    }
                                ],
                                "status": "pending",
                                "prerequisites": ["Docker fundamentals"]
                            }
                        ]
                    })
                    mock_factory.return_value = mock_provider
                    roadmap_result = generate_learning_roadmap(
                        LearningRoadmapRequest(
                            missing_skills=["Kubernetes", "GraphQL"],
                            partially_matched_skills=["Docker"],
                            job_title="Senior Backend Engineer",
                            current_skill_level="intermediate",
                            provider_override="gemini"
                        )
                    )

                print(f"-> Job Title: {roadmap_result.job_title}")
                print(f"-> Total Skills: {roadmap_result.total_skills}")
                print(f"-> Total Steps: {roadmap_result.total_steps}")
                print(f"-> Estimated Hours: {roadmap_result.estimated_total_hours}")
                print(f"-> Generated At: {roadmap_result.generated_at}")
                print(f"-> Disclaimer: {roadmap_result.disclaimer[:60]}...")
                for i, step in enumerate(roadmap_result.roadmap_steps[:2]):
                    print(f"  Step {step.step_order} ({step.skill_name}): {step.learning_objective[:50]}...")
                    print(f"    Duration: {step.estimated_duration_hours}h, Resources: {len(step.resources)}")

                print("\n[14] Testing Day 6: Interview Question Generation...")
                with patch("ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
                    mock_provider = MagicMock()
                    mock_provider.generate_text.return_value = json.dumps({
                        "questions": [
                            {
                                "question_id": 1,
                                "question": "Describe how you would design a scalable rate limiter for a high-traffic API.",
                                "category": "Technical",
                                "difficulty": "Hard",
                                "expected_answer_points": ["Token bucket algorithm", "Redis implementation", "Distributed systems considerations"],
                                "skill_tags": ["System Design", "Redis"],
                                "follow_up_hints": ["How would you handle multi-region deployment?"]
                            }
                        ]
                    })
                    mock_factory.return_value = mock_provider
                    interview_result = generate_interview_questions(
                        InterviewQuestionsRequest(
                            job_title="Senior Backend Engineer",
                            job_description="We are looking for a Senior Backend Engineer with 5+ years experience in Python, FastAPI, PostgreSQL, Docker, and Kubernetes. Experience with GraphQL and Redis is a plus.",
                            candidate_skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
                            missing_skills=["Kubernetes", "GraphQL", "Redis"],
                            num_questions=3,
                            categories=["Technical", "Behavioral", "Situational"],
                            provider_override="gemini"
                        )
                    )

                print(f"-> Job Title: {interview_result.job_title}")
                print(f"-> Total Questions: {interview_result.total_questions}")
                print(f"-> Categories Covered: {interview_result.categories_covered}")
                for q in interview_result.questions[:2]:
                    print(f"  Q{q.question_id}: {q.question[:60]}...")
                    print(f"    Difficulty: {q.difficulty}, Category: {q.category}")

                print("\n[15] Testing Day 6: Interview Answer Evaluation...")
                with patch("ai.providers.factory.ProviderFactory.get_provider") as mock_factory:
                    mock_provider = MagicMock()
                    mock_provider.generate_text.return_value = json.dumps({
                        "score": 82.5,
                        "feedback": "Strong foundational answer. Clear explanation of token bucket with Redis integration.",
                        "strengths": ["Clear explanation of token bucket", "Mentioned Redis integration"],
                        "missing_concepts": ["Lua scripts for atomic operations", "Sliding window log"],
                        "improvement_suggestions": [
                            "Study Redis Lua scripting for atomic operations",
                            "Compare token bucket vs sliding window algorithms"
                        ]
                    })
                    mock_factory.return_value = mock_provider
                    eval_result = evaluate_interview_answer(
                        InterviewEvaluationRequest(
                            question="Describe how you would design a scalable rate limiter for a high-traffic API.",
                            candidate_answer="I would use a token bucket algorithm with Redis. Each client gets a key in Redis with their token count and last refill timestamp. When a request comes in, we check if there are tokens available and decrement. To avoid race conditions, we can use Redis transactions.",
                            job_title="Senior Backend Engineer",
                            expected_answer_points=[
                                "Token bucket or sliding window algorithm",
                                "Distributed Redis implementation with Lua scripts",
                                "Handling race conditions",
                                "Monitoring and alerting"
                            ],
                            category="Technical",
                            provider_override="gemini"
                        )
                    )

                print(f"-> Score: {eval_result.score}/100")
                print(f"-> Feedback length: {len(eval_result.feedback)} chars")
                print(f"-> Strengths: {len(eval_result.strengths)} items")
                print(f"-> Missing Concepts: {len(eval_result.missing_concepts)} items")
                print(f"-> Improvement Suggestions: {len(eval_result.improvement_suggestions)} items")
                print(f"-> Disclaimer: {eval_result.disclaimer[:60]}...")

                print("\n=== Integration Demo Completed Successfully! ===")
                print("Note: All tests used mocked API responses. Configure real API keys in .env for live testing.")


if __name__ == "__main__":
    run_integration_demo()
