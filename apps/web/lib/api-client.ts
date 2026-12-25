export interface ApiFieldError {
  field: string;
  message: string;
}

export interface ApiErrorPayload {
  code: string;
  message: string;
  request_id: string;
  field_errors?: ApiFieldError[];
}

export class ApiClientError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly requestId: string;
  public readonly fieldErrors?: ApiFieldError[];

  constructor(status: number, payload: ApiErrorPayload) {
    super(payload.message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = payload.code;
    this.requestId = payload.request_id;
    this.fieldErrors = payload.field_errors;
  }
}

export interface HealthResponse {
  status: "ok";
  service: string;
  environment: string;
}

export interface DependencyCheck {
  status: "ok" | "not_configured" | "unavailable";
  detail?: string | null;
}

export interface ReadinessResponse {
  status: "ready" | "degraded" | "not_ready";
  service: string;
  environment: string;
  checks: Record<string, DependencyCheck>;
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  headers?: Record<string, string>;
  accessToken?: string;
  idempotencyKey?: string;
  timeoutMs?: number;
  signal?: AbortSignal;
}

export class ApiClient {
  private readonly baseUrl: string;
  private readonly defaultTimeoutMs: number;

  constructor(baseUrl?: string, defaultTimeoutMs = 15_000) {
    const resolved =
      baseUrl ??
      process.env.NEXT_PUBLIC_API_BASE_URL ??
      "http://localhost:8000";
    this.baseUrl = resolved.replace(/\/+$/, "");
    this.defaultTimeoutMs = defaultTimeoutMs;
  }

  async request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const {
      method = "GET",
      body,
      headers = {},
      accessToken,
      idempotencyKey,
      timeoutMs = this.defaultTimeoutMs,
      signal: externalSignal,
    } = options;

    const controller = new AbortController();
    let timedOut = false;

    const onExternalAbort = (): void => {
      controller.abort(externalSignal?.reason);
    };

    if (externalSignal) {
      if (externalSignal.aborted) {
        controller.abort(externalSignal.reason);
      } else {
        externalSignal.addEventListener("abort", onExternalAbort, { once: true });
      }
    }

    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort(new Error("Request timed out"));
    }, timeoutMs);

    const requestHeaders: Record<string, string> = {
      Accept: "application/json",
      ...headers,
    };

    if (body !== undefined) {
      requestHeaders["Content-Type"] = "application/json";
    }
    if (accessToken) {
      requestHeaders.Authorization = `Bearer ${accessToken}`;
    }
    if (idempotencyKey) {
      requestHeaders["Idempotency-Key"] = idempotencyKey;
    }

    const url = `${this.baseUrl}${path.startsWith("/") ? path : `/${path}`}`;

    try {
      const response = await fetch(url, {
        method,
        headers: requestHeaders,
        body: body !== undefined ? JSON.stringify(body) : undefined,
        signal: controller.signal,
      });

      const contentType = response.headers.get("content-type") ?? "";
      const isJson = contentType.includes("application/json");
      const parsed: unknown = isJson ? await response.json() : null;

      if (!response.ok) {
        const fallbackPayload: ApiErrorPayload = {
          code: "HTTP_ERROR",
          message: `Request failed with status ${response.status}`,
          request_id: response.headers.get("x-request-id") ?? "unknown",
        };
        const errorPayload = isApiErrorPayload(parsed) ? parsed : fallbackPayload;
        throw new ApiClientError(response.status, errorPayload);
      }

      return parsed as T;
    } catch (error: unknown) {
      if (error instanceof ApiClientError) {
        throw error;
      }
      if (timedOut) {
        throw new ApiClientError(408, {
          code: "REQUEST_TIMEOUT",
          message: `Request timed out after ${timeoutMs}ms.`,
          request_id: "client-timeout",
        });
      }
      if (controller.signal.aborted) {
        throw new ApiClientError(499, {
          code: "REQUEST_ABORTED",
          message: "Request was aborted.",
          request_id: "client-abort",
        });
      }
      throw new ApiClientError(0, {
        code: "NETWORK_ERROR",
        message: "Unable to reach the StudyNest API.",
        request_id: "client-network",
      });
    } finally {
      clearTimeout(timer);
      if (externalSignal) {
        externalSignal.removeEventListener("abort", onExternalAbort);
      }
    }
  }

  getHealth(options?: Pick<RequestOptions, "timeoutMs" | "signal">): Promise<HealthResponse> {
    return this.request<HealthResponse>("/healthz", options);
  }

  getReadiness(
    options?: Pick<RequestOptions, "timeoutMs" | "signal">
  ): Promise<ReadinessResponse> {
    return this.request<ReadinessResponse>("/readyz", options);
  }
}

function isApiErrorPayload(value: unknown): value is ApiErrorPayload {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const candidate = value as Record<string, unknown>;
  return (
    typeof candidate.code === "string" &&
    typeof candidate.message === "string" &&
    typeof candidate.request_id === "string"
  );
}

export const apiClient = new ApiClient();
