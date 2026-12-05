import { TOKEN_STORAGE_KEY, UNAUTHORIZED_EVENT } from './constants';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '');

export class ApiError extends Error {
  readonly status: number;
  readonly details?: unknown;

  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
  }

  get isNetworkError() {
    return this.status === 0;
  }
}

interface ApiRequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown;
  auth?: boolean;
}

export function getToken() {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string) {
  localStorage.setItem(TOKEN_STORAGE_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_STORAGE_KEY);
}

function fallbackMessage(status: number) {
  if (status === 401) {
    return 'Sua sessão expirou. Entre novamente para continuar.';
  }
  if (status === 403) {
    return 'Você não tem permissão para realizar esta ação.';
  }
  if (status === 404) {
    return 'O recurso solicitado não foi encontrado.';
  }
  if (status === 409) {
    return 'A operação entrou em conflito com o estado atual. Tente novamente.';
  }
  if (status >= 500) {
    return 'O serviço está temporariamente indisponível. Tente novamente em instantes.';
  }
  return 'Não foi possível concluir a operação.';
}

function extractError(payload: unknown): string | null {
  if (!payload || typeof payload !== 'object') {
    return null;
  }

  const data = payload as { detail?: unknown; message?: unknown };
  const detail = data.detail ?? data.message;

  if (typeof detail === 'string' && detail.trim()) {
    return detail;
  }

  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (item && typeof item === 'object' && 'msg' in item) {
          const message = (item as { msg?: unknown }).msg;
          return typeof message === 'string' ? message : null;
        }
        return null;
      })
      .filter((message): message is string => Boolean(message));

    if (messages.length > 0) {
      return messages.join(' ');
    }
  }

  return null;
}

function notifyUnauthorized() {
  clearToken();
  window.dispatchEvent(new CustomEvent(UNAUTHORIZED_EVENT));
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const { body, auth = true, headers, ...rest } = options;
  const token = getToken();
  const requestHeaders = new Headers(headers);
  const includesToken = Boolean(auth && token);

  if (body !== undefined) {
    requestHeaders.set('Content-Type', 'application/json');
  }
  if (includesToken && token) {
    requestHeaders.set('Authorization', `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...rest,
      headers: requestHeaders,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(
      'Não foi possível conectar à API do JogaFácil. Verifique sua conexão e tente novamente.',
      0,
    );
  }

  const rawBody = await response.text();
  let payload: unknown = null;

  if (rawBody) {
    try {
      payload = JSON.parse(rawBody);
    } catch {
      payload = rawBody;
    }
  }

  if (!response.ok) {
    const textPayload =
      typeof payload === 'string' &&
      payload.trim() &&
      !payload.trim().startsWith('<')
        ? payload.trim()
        : null;
    const message =
      extractError(payload) ?? textPayload ?? fallbackMessage(response.status);

    if (response.status === 401 && includesToken) {
      notifyUnauthorized();
    }

    throw new ApiError(message, response.status, payload);
  }

  if (response.status === 204 || !rawBody) {
    return undefined as T;
  }

  const contentType = response.headers.get('content-type') ?? '';
  if (!contentType.includes('application/json')) {
    throw new ApiError(
      'A API respondeu em um formato inesperado. Verifique se o serviço está disponível e tente novamente.',
      0,
    );
  }

  return payload as T;
}

export function getErrorMessage(error: unknown) {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof Error && error.message) {
    return error.message;
  }
  return 'Algo deu errado. Tente novamente.';
}

export function isNetworkError(error: unknown) {
  return error instanceof ApiError && error.isNetworkError;
}
