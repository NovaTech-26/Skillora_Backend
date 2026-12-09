/** Centralized HTTP API client for Skillora FastAPI backend. */

const rawBaseUrl =
  (typeof import.meta !== 'undefined' && import.meta.env?.VITE_API_BASE_URL) ||
  'http://127.0.0.1:8000';

export const API_BASE_URL = String(rawBaseUrl).replace(/\/+$/, '');

export const DEFAULT_REQUEST_TIMEOUT_MS = 30_000;
export const AI_REQUEST_TIMEOUT_MS = 100_000;

export class ApiError extends Error {
  status: number;
  details?: unknown;
  isNetworkError: boolean;
  isTimeout: boolean;

  constructor(
    status: number,
    message: string,
    details?: unknown,
    isNetworkError = false,
    isTimeout = false
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
    this.isNetworkError = isNetworkError;
    this.isTimeout = isTimeout;
  }
}

type TokenProvider = () => string | null;
type UnauthorizedHandler = () => void;

let tokenProvider: TokenProvider = () => null;
let unauthorizedHandler: UnauthorizedHandler | null = null;

export function configureApiAuth(options: {
  getToken: TokenProvider;
  onUnauthorized?: UnauthorizedHandler;
}): void {
  tokenProvider = options.getToken;
  unauthorizedHandler = options.onUnauthorized ?? null;
}

function extractErrorMessage(payload: unknown, status: number): string {
  if (payload && typeof payload === 'object') {
    const record = payload as Record<string, unknown>;
    const detail = record.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0];
      if (first && typeof first === 'object' && 'msg' in first) {
        const loc = Array.isArray((first as { loc?: unknown[] }).loc)
          ? (first as { loc: unknown[] }).loc.slice(1).join('.')
          : '';
        const msg = String((first as { msg: unknown }).msg);
        return loc ? `${loc}: ${msg}` : msg;
      }
      return detail.map((item) => String(item)).join('; ');
    }
    if (typeof record.message === 'string' && record.message.trim()) {
      return record.message;
    }
  }

  if (status === 401) return 'Your session has expired. Please sign in again.';
  if (status === 403) return 'You do not have permission to perform this action.';
  if (status === 404) return 'The requested resource could not be found.';
  if (status === 422) return 'Please check your input values and try again.';
  if (status === 429) return 'AI provider rate limit reached. Please wait a moment and try again.';
  if (status === 503) return 'Service temporarily unavailable. Please verify backend and AI configuration.';
  if (status === 504) return 'The AI request timed out. Please try again.';
  if (status >= 500) return 'Server error occurred while processing your request.';
  return `Request failed with status ${status}.`;
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE';
  body?: unknown;
  headers?: Record<string, string>;
  skipAuth?: boolean;
  signal?: AbortSignal;
  timeoutMs?: number;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const {
    method = 'GET',
    body,
    headers = {},
    skipAuth = false,
    signal,
    timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS,
  } = options;
  const url = `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;

  const requestHeaders: Record<string, string> = {
    Accept: 'application/json',
    ...headers,
  };

  if (!skipAuth) {
    const token = tokenProvider();
    if (token) {
      requestHeaders.Authorization = `Bearer ${token}`;
    }
  }

  let requestBody: BodyInit | undefined;
  if (body instanceof FormData) {
    requestBody = body;
  } else if (body !== undefined) {
    requestHeaders['Content-Type'] = 'application/json';
    requestBody = JSON.stringify(body);
  }

  const controller = new AbortController();
  let timedOut = false;
  const timeoutHandle =
    timeoutMs > 0
      ? globalThis.setTimeout(() => {
          timedOut = true;
          controller.abort();
        }, timeoutMs)
      : null;

  const forwardAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) {
      controller.abort();
    } else {
      signal.addEventListener('abort', forwardAbort, { once: true });
    }
  }

  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers: requestHeaders,
      body: requestBody,
      signal: controller.signal,
    });
  } catch (err) {
    if (timedOut) {
      throw new ApiError(
        504,
        'The request timed out while waiting for the server. Please try again.',
        err,
        true,
        true
      );
    }
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiError(0, 'Request was cancelled.', undefined, true);
    }
    throw new ApiError(
      0,
      `Unable to reach the Skillora backend at ${API_BASE_URL}. Please ensure the server is running.`,
      err,
      true
    );
  } finally {
    if (timeoutHandle !== null) {
      globalThis.clearTimeout(timeoutHandle);
    }
    if (signal) {
      signal.removeEventListener('abort', forwardAbort);
    }
  }

  if (response.status === 204) {
    return undefined as T;
  }

  let parsedPayload: unknown = null;
  const contentType = response.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    try {
      parsedPayload = await response.json();
    } catch {
      parsedPayload = null;
    }
  } else {
    const text = await response.text().catch(() => '');
    parsedPayload = text ? { detail: text } : null;
  }

  if (!response.ok) {
    if (response.status === 401 && !skipAuth && unauthorizedHandler) {
      unauthorizedHandler();
    }
    throw new ApiError(
      response.status,
      extractErrorMessage(parsedPayload, response.status),
      parsedPayload
    );
  }

  return parsedPayload as T;
}

export async function requestWithLimitedRetry<T>(
  operation: () => Promise<T>,
  options: { maxRetries?: number; retryDelayMs?: number } = {}
): Promise<T> {
  const maxRetries = options.maxRetries ?? 1;
  const retryDelayMs = options.retryDelayMs ?? 800;

  let lastError: unknown;
  for (let attempt = 0; attempt <= maxRetries; attempt += 1) {
    try {
      return await operation();
    } catch (err) {
      lastError = err;
      const isTransient =
        err instanceof ApiError &&
        (err.isTimeout ||
          err.status === 502 ||
          err.status === 503 ||
          err.status === 504 ||
          (err.isNetworkError && err.message !== 'Request was cancelled.'));

      if (!isTransient || attempt >= maxRetries) {
        throw err;
      }
      await new Promise((resolve) => globalThis.setTimeout(resolve, retryDelayMs));
    }
  }
  throw lastError;
}

export function uploadFormDataWithProgress<T>(
  path: string,
  formData: FormData,
  onProgress?: (percent: number) => void,
  timeoutMs = 60_000
): Promise<T> {
  const url = `${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`;
  const token = tokenProvider();

  if (typeof XMLHttpRequest === 'undefined') {
    return apiRequest<T>(path, { method: 'POST', body: formData, timeoutMs });
  }

  return new Promise<T>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', url, true);
    xhr.timeout = timeoutMs;
    xhr.setRequestHeader('Accept', 'application/json');
    if (token) {
      xhr.setRequestHeader('Authorization', `Bearer ${token}`);
    }

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        const pct = Math.min(100, Math.round((event.loaded / event.total) * 100));
        onProgress(pct);
      }
    };

    xhr.ontimeout = () => {
      reject(
        new ApiError(
          504,
          'Resume upload timed out. Please check your connection and try again.',
          undefined,
          true,
          true
        )
      );
    };

    xhr.onabort = () => {
      reject(new ApiError(0, 'Resume upload was cancelled.', undefined, true));
    };

    xhr.onerror = () => {
      reject(
        new ApiError(
          0,
          `Unable to reach the Skillora backend at ${API_BASE_URL}. Please ensure the server is running.`,
          undefined,
          true
        )
      );
    };

    xhr.onload = () => {
      let payload: unknown = null;
      try {
        payload = xhr.responseText ? JSON.parse(xhr.responseText) : null;
      } catch {
        payload = xhr.responseText ? { detail: xhr.responseText } : null;
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        onProgress?.(100);
        resolve(payload as T);
        return;
      }

      if (xhr.status === 401 && unauthorizedHandler) {
        unauthorizedHandler();
      }
      reject(new ApiError(xhr.status, extractErrorMessage(payload, xhr.status), payload));
    };

    xhr.send(formData);
  });
}
