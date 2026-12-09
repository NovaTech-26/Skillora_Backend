import test from 'node:test';
import assert from 'node:assert/strict';
import { ApiError, apiRequest, configureApiAuth, requestWithLimitedRetry } from './apiClient';
import {
  createEmptyUserProfile,
  mapBackendActivity,
  mapBackendAnalysisToResult,
  mapBackendProfileToUserProfile,
  mapBackendRoadmapStep,
} from './backendMappers';

test('apiRequest attaches bearer token, handles 422 validation and 401 unauthorized callback', async () => {
  const originalFetch = globalThis.fetch;
  let unauthorizedCalled = 0;

  configureApiAuth({
    getToken: () => 'jwt-test-token',
    onUnauthorized: () => {
      unauthorizedCalled += 1;
    },
  });

  try {
    // 1. Authorized JSON GET
    globalThis.fetch = (async (_url: RequestInfo | URL, init?: RequestInit) => {
      const headers = init?.headers as Record<string, string>;
      assert.equal(headers.Authorization, 'Bearer jwt-test-token');
      return new Response(JSON.stringify({ status: 'ok' }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      });
    }) as typeof fetch;

    const ok = await apiRequest<{ status: string }>('/api/health');
    assert.equal(ok.status, 'ok');

    // 2. 422 Validation Error parsing
    globalThis.fetch = (async () =>
      new Response(
        JSON.stringify({ detail: [{ loc: ['body', 'email'], msg: 'value is not a valid email' }] }),
        { status: 422, headers: { 'content-type': 'application/json' } }
      )) as typeof fetch;

    await assert.rejects(
      () => apiRequest('/api/auth/register', { method: 'POST', body: {}, skipAuth: true }),
      (err: unknown) => err instanceof ApiError && err.status === 422 && err.message.includes('email')
    );

    // 3. 401 triggers unauthorized callback (expired token)
    globalThis.fetch = (async () =>
      new Response(JSON.stringify({ detail: 'Could not validate credentials' }), {
        status: 401,
        headers: { 'content-type': 'application/json' },
      })) as typeof fetch;

    await assert.rejects(
      () => apiRequest('/api/profile'),
      (err: unknown) => err instanceof ApiError && err.status === 401
    );
    assert.equal(unauthorizedCalled, 1);

    // 4. Network failure handling
    globalThis.fetch = (async () => {
      throw new TypeError('Failed to fetch');
    }) as typeof fetch;

    await assert.rejects(
      () => apiRequest('/api/jobs'),
      (err: unknown) => err instanceof ApiError && err.isNetworkError === true
    );
  } finally {
    globalThis.fetch = originalFetch;
    configureApiAuth({ getToken: () => null });
  }
});

test('backendMappers convert backend DTOs cleanly without dummy values', () => {
  const empty = createEmptyUserProfile();
  assert.equal(empty.fullName, '');
  assert.equal(empty.skills.length, 0);

  const profile = mapBackendProfileToUserProfile(
    { user_id: 7, email: 'stu@uni.edu', full_name: 'Maya Sen' },
    {
      Profile_id: 1,
      user_id: 7,
      college: 'NIT Trichy',
      degree: 'B.Tech',
      branch: 'CSE',
      graduation_year: 2027,
      skills: 'Python, FastAPI, React',
    },
    { targetRole: 'Backend Developer' }
  );
  assert.equal(profile.fullName, 'Maya Sen');
  assert.equal(profile.branch, 'CSE');
  assert.deepEqual(profile.skills, ['Python', 'FastAPI', 'React']);
  assert.equal(profile.targetRole, 'Backend Developer');

  const analysis = mapBackendAnalysisToResult(
    {
      analysis_id: 12,
      resume_id: 3,
      job_id: 2,
      resume_file_name: 'maya_cv.pdf',
      job_title: 'Backend Developer',
      match_score: 78.5,
      skill_match_score: 75,
      technical_skill_score: 80,
      experience_score: 70,
      qualification_score: 85,
      components: [
        { name: 'Technical Skills', score: 80, weight: 0.4, explanation: 'Good fit', details: [] },
      ],
      strengths: 'Python\nFastAPI',
      weaknesses: 'Missing PostgreSQL',
      suggestions: 'Practice SQL indexing',
      skill_gaps: [
        { skill_name: 'Python', status: 'matched', priority: 'high', category: 'technical' },
        { skill_name: 'PostgreSQL', status: 'missing', priority: 'high', category: 'technical' },
      ],
      analyzed_at: '2026-12-05T10:00:00Z',
    },
    88
  );
  assert.equal(analysis.overallReadinessScore, 79);
  assert.equal(analysis.matchedSkills.length, 1);
  assert.equal(analysis.missingSkills.length, 1);
  assert.equal(analysis.source, 'api');

  const step = mapBackendRoadmapStep(
    {
      roadmap_id: 5,
      user_id: 7,
      job_id: 2,
      skill_name: 'PostgreSQL',
      resource: 'https://www.postgresql.org/docs/',
      learning_objective: 'Master indexes',
      estimated_duration_hours: 4,
      resources: [{ title: 'Postgres Docs', url: 'https://www.postgresql.org/docs/' }],
      prerequisites: ['SQL'],
      step_order: 1,
      status: 'completed',
    },
    'Backend Developer'
  );
  assert.equal(step.status, 'completed');
  assert.equal(step.resources?.[0]?.url, 'https://www.postgresql.org/docs/');

  const act = mapBackendActivity({
    progress_id: 9,
    user_id: 7,
    activity_type: 'readiness_scored',
    description: 'Career readiness score',
    progress_value: 78.5,
    recorded_at: '2026-12-05T10:00:00Z',
  });
  assert.equal(act.type, 'analysis');
  assert.ok(act.detail.includes('79%'));
});

test('apiRequest enforces timeoutMs and requestWithLimitedRetry retries only transient errors once', async () => {
  const originalFetch = globalThis.fetch;
  try {
    globalThis.fetch = ((_url: RequestInfo | URL, init?: RequestInit) =>
      new Promise<Response>((_resolve, reject) => {
        init?.signal?.addEventListener('abort', () => {
          reject(new DOMException('The operation was aborted.', 'AbortError'));
        });
      })) as typeof fetch;

    await assert.rejects(
      () => apiRequest('/api/roadmap/generate/1/1', { method: 'POST', timeoutMs: 25, skipAuth: true }),
      (err: unknown) => err instanceof ApiError && err.status === 504 && err.isTimeout === true
    );

    let attempts = 0;
    const recovered = await requestWithLimitedRetry(
      async () => {
        attempts += 1;
        if (attempts === 1) {
          throw new ApiError(504, 'Timeout', undefined, true, true);
        }
        return 'ok';
      },
      { maxRetries: 1, retryDelayMs: 5 }
    );
    assert.equal(recovered, 'ok');
    assert.equal(attempts, 2);

    let badReqAttempts = 0;
    await assert.rejects(
      () =>
        requestWithLimitedRetry(
          async () => {
            badReqAttempts += 1;
            throw new ApiError(422, 'Validation error');
          },
          { maxRetries: 1, retryDelayMs: 5 }
        ),
      (err: unknown) => err instanceof ApiError && err.status === 422
    );
    assert.equal(badReqAttempts, 1);
  } finally {
    globalThis.fetch = originalFetch;
  }
});
