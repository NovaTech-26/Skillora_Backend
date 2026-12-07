from sqlalchemy import Column, Integer, String, Text, ForeignKey, REAL, DateTime
from sqlalchemy.orm import relationship
from .database_base import Base
import datetime

class User(Base):
    __tablename__ = "Users"

    user_id = Column(Integer, primary_key=True, autoincrement=True)
    full_name = Column(Text, nullable=False)
    email = Column(Text, nullable=False, unique=True)
    password_hash = Column(Text, nullable=False)
    phone = Column(Text)
    created_at = Column(Text, default=lambda: datetime.datetime.now().isoformat())

    profile = relationship("StudentProfile", back_populates="user", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    resumes = relationship("Resume", back_populates="user", cascade="all, delete-orphan", passive_deletes=True)
    job_roles = relationship("JobRole", back_populates="user", passive_deletes=True)

class StudentProfile(Base):
    __tablename__ = "Students_profiles"

    Profile_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("Users.user_id", ondelete="CASCADE"), nullable=False)
    college = Column(Text)
    degree = Column(Text)
    branch = Column(Text)
    graduation_year = Column(Integer)
    skills = Column(Text)

    user = relationship("User", back_populates="profile")

class Resume(Base):
    __tablename__ = "Resumes"

    resume_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("Users.user_id", ondelete="CASCADE"), nullable=False)
    file_name = Column(Text, nullable=False)
    file_path = Column(Text, nullable=False)
    file_type = Column(Text)
    uploaded_at = Column(Text, default=lambda: datetime.datetime.now().isoformat())

    user = relationship("User", back_populates="resumes")
    analysis = relationship("ResumeAnalysis", back_populates="resume", cascade="all, delete-orphan", passive_deletes=True)

class JobRole(Base):
    __tablename__ = "Job_roles"

    job_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("Users.user_id", ondelete="SET NULL"))
    job_title = Column(Text, nullable=False)
    company = Column(Text)
    job_description = Column(Text, nullable=False)
    required_skills = Column(Text)
    created_at = Column(Text, default=lambda: datetime.datetime.now().isoformat())

    user = relationship("User", back_populates="job_roles")
    analyses = relationship("ResumeAnalysis", cascade="all, delete-orphan", passive_deletes=True)

class ResumeAnalysis(Base):
    __tablename__ = "Resume_analysis"

    analysis_id = Column(Integer, primary_key=True, autoincrement=True)
    resume_id = Column(Integer, ForeignKey("Resumes.resume_id", ondelete="CASCADE"), nullable=False)
    job_id = Column(Integer, ForeignKey("Job_roles.job_id", ondelete="CASCADE"), nullable=False)
    match_score = Column(REAL)
    strengths = Column(Text)
    weaknesses = Column(Text)
    suggestions = Column(Text)
    analyzed_at = Column(Text, default=lambda: datetime.datetime.now().isoformat())

    resume = relationship("Resume", back_populates="analysis")
    skill_gaps = relationship("SkillGap", back_populates="analysis", cascade="all, delete-orphan", passive_deletes=True)

class SkillGap(Base):
    __tablename__ = "Skill_gaps"

    gap_id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, ForeignKey("Resume_analysis.analysis_id", ondelete="CASCADE"), nullable=False)
    skill_name = Column(Text, nullable=False)
    status = Column(Text, nullable=False) # 'matched', 'missing', 'partial'
    priority = Column(Text) # 'high', 'medium', 'low'

    analysis = relationship("ResumeAnalysis", back_populates="skill_gaps")

class LearningRoadmap(Base):
    __tablename__ = "Learning_roadmaps"

    roadmap_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("Users.user_id", ondelete="CASCADE"), nullable=False)
    job_id = Column(Integer, ForeignKey("Job_roles.job_id", ondelete="SET NULL"))
    skill_name = Column(Text, nullable=False)
    resource = Column(Text)
    step_order = Column(Integer)
    status = Column(Text, default='pending') # 'pending', 'in_progress', 'completed'
    created_at = Column(Text, default=lambda: datetime.datetime.now().isoformat())

class InterviewPractice(Base):
    __tablename__ = "Interview_practice"

    interview_id = Column("practice_id", Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("Users.user_id", ondelete="CASCADE"), nullable=False)
    job_id = Column(Integer, ForeignKey("Job_roles.job_id", ondelete="SET NULL"))
    question = Column(Text, nullable=False)
    answer = Column(Text)
    feedback = Column(Text)
    score = Column(REAL)
    created_at = Column("practiced_at", Text, default=lambda: datetime.datetime.now().isoformat())

class StudentProgress(Base):
    __tablename__ = "Student_progress"

    progress_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("Users.user_id", ondelete="CASCADE"), nullable=False)
    # The legacy progress table tracks activities, not roadmap-step completion.
    activity_type = Column(Text, nullable=False)
    description = Column(Text)
    progress_value = Column(REAL)
    recorded_at = Column(Text, default=lambda: datetime.datetime.now().isoformat())