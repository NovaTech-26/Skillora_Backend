import test from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULT_DEMO_PROFILE, ROLE_CATALOG } from '../data/roleCatalog';
import {
  calculateProfileCompletion,
  evaluateDemoInterview,
  generateLearningRoadmap,
  runLocalDemoAnalysis,
  validateProfileInput,
  validateResumeFile,
  validateSignInInput,
  validateSignUpInput,
} from './careerEngine';

test('calculateProfileCompletion returns 100 for complete profile and lower for partial profile', () => {
  assert.equal(calculateProfileCompletion(DEFAULT_DEMO_PROFILE), 100);

  const partial = {
    ...DEFAULT_DEMO_PROFILE,
    college: '',
    degree: '',
    skills: ['HTML'],
    careerInterest: 'Web',
  };
  const score = calculateProfileCompletion(partial);
  assert.ok(score > 40 && score < 70, `Expected partial completion between 40 and 70, got ${score}`);
});

test('validateSignUpInput catches missing fields, bad email, short password, and mismatch', () => {
  const errors = validateSignUpInput({
    fullName: 'A',
    email: 'invalid-email',
    password: '123',
    confirmPassword: '456',
  });
  assert.ok(errors.fullName);
  assert.ok(errors.email);
  assert.ok(errors.password);
  assert.ok(errors.confirmPassword);

  const validErrors = validateSignUpInput({
    fullName: 'Priya Nair',
    email: 'priya@example.com',
    password: 'securepassword',
    confirmPassword: 'securepassword',
  });
  assert.equal(Object.keys(validErrors).length, 0);
});

test('validateSignInInput validates email and password', () => {
  const errors = validateSignInInput({ email: 'nope', password: '12' });
  assert.ok(errors.email);
  assert.ok(errors.password);

  const ok = validateSignInInput({ email: 'student@college.edu', password: 'password123' });
  assert.equal(Object.keys(ok).length, 0);
});

test('validateProfileInput flags invalid graduation year and empty skills', () => {
  const errors = validateProfileInput({
    ...DEFAULT_DEMO_PROFILE,
    graduationYear: '26',
    skills: [],
  });
  assert.ok(errors.graduationYear);
  assert.ok(errors.skills);
});

test('validateResumeFile accepts PDF and DOCX up to 2.5MB and rejects invalid types or oversized files', () => {
  const pdfOk = validateResumeFile({ name: 'resume.pdf', size: 240_000 });
  assert.equal(pdfOk.valid, true);
  assert.equal(pdfOk.extension, 'pdf');

  const exactLimitOk = validateResumeFile({ name: 'exact.pdf', size: 2_621_440 });
  assert.equal(exactLimitOk.valid, true);
  assert.equal(exactLimitOk.extension, 'pdf');

  const docxOk = validateResumeFile({ name: 'cv_final.DOCX', size: 120_000 });
  assert.equal(docxOk.valid, true);
  assert.equal(docxOk.extension, 'docx');

  const badExt = validateResumeFile({ name: 'photo.png', size: 50_000 });
  assert.equal(badExt.valid, false);

  const tooBig = validateResumeFile({ name: 'huge.pdf', size: 2_621_441 });
  assert.equal(tooBig.valid, false);
  assert.equal(tooBig.error, 'Maximum resume file size is 2.5 MB.');
});

test('runLocalDemoAnalysis classifies matched and missing skills deterministically', () => {
  const result = runLocalDemoAnalysis({
    profile: DEFAULT_DEMO_PROFILE,
    resume: {
      id: 'res-1',
      name: 'aarav_frontend_resume.pdf',
      size: 185_000,
      mimeType: 'application/pdf',
      extension: 'pdf',
      uploadedAt: new Date().toISOString(),
      detectedKeywords: ['React', 'JavaScript', 'CSS', 'Git'],
    },
    jobDescription: ROLE_CATALOG['Frontend Developer'].sampleJobDescription,
    targetRole: 'Frontend Developer',
  });

  assert.equal(result.source, 'demo-local');
  assert.equal(result.targetRole, 'Frontend Developer');
  assert.ok(result.overallReadinessScore >= 0 && result.overallReadinessScore <= 100);
  assert.ok(result.matchedSkills.some((s) => s.name === 'React'));
  assert.ok(result.missingSkills.some((s) => s.name === 'TypeScript'));
  assert.ok(result.categoryBreakdown.length >= 3);
});

test('generateLearningRoadmap prioritizes missing skills first', () => {
  const analysis = runLocalDemoAnalysis({
    profile: DEFAULT_DEMO_PROFILE,
    resume: {
      id: 'res-2',
      name: 'resume.pdf',
      size: 120_000,
      mimeType: 'application/pdf',
      extension: 'pdf',
      uploadedAt: new Date().toISOString(),
      detectedKeywords: ['React', 'Git'],
    },
    jobDescription: ROLE_CATALOG['Frontend Developer'].sampleJobDescription,
    targetRole: 'Frontend Developer',
  });

  const roadmap = generateLearningRoadmap('Frontend Developer', analysis);
  assert.ok(roadmap.length >= 6);
  assert.equal(roadmap[0].gapOrigin, 'Missing Skill');
});

test('evaluateDemoInterview scores substantive concept-rich answers higher than empty answers', () => {
  const questions = ROLE_CATALOG['Frontend Developer'].interviewQuestions;
  const evaluation = evaluateDemoInterview('Frontend Developer', questions, {
    [questions[0].id]:
      'I prefer state co-location close to the component that uses it, lifting props up only when siblings share a single source of truth, and using context carefully to avoid unnecessary re-render cascades across unrelated subtrees.',
    [questions[1].id]:
      'First I measure with React Profiler, then debounce input, apply memoization where needed, and use list virtualization so layout stays fast.',
  });

  assert.equal(evaluation.source, 'demo-local');
  assert.equal(evaluation.answeredCount, 2);
  assert.equal(evaluation.totalQuestions, 5);
  assert.ok(evaluation.questionFeedback[0].score > 65);
  assert.equal(evaluation.questionFeedback[2].score, 0);
});
