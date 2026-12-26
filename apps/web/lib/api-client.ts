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

export interface ProfileOut {
  user_id: string;
  display_name: string;
  locale: string;
  timezone: string;
  account_status: "active" | "suspended" | "deleting" | "deleted";
  onboarded_at: string | null;
}

export interface WorkspaceOut {
  id: string;
  name: string;
  status: "active" | "suspended" | "deleting" | "deleted";
}

export interface PreferencesOut {
  preferred_language: string;
  theme: "light" | "dark" | "system";
  learning_level: "high_school" | "university" | "graduate" | "self_paced";
  response_style: "concise" | "balanced" | "detailed" | "socratic";
  daily_goal_minutes: number;
  notifications: Record<string, unknown>;
  accessibility: Record<string, unknown>;
}

export interface MeResponse {
  profile: ProfileOut;
  workspace: WorkspaceOut;
  preferences: PreferencesOut;
  is_admin: boolean;
  admin_role: "support" | "admin" | "super_admin" | null;
}

export interface SubjectOut {
  id: string;
  workspace_id: string;
  name: string;
  description: string | null;
  color_key: "indigo" | "violet" | "emerald" | "amber" | "rose" | "sky";
  icon_key: "book" | "flask" | "calculator" | "globe" | "code" | "brain";
  document_count: number;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface SubjectListResponse {
  items: SubjectOut[];
  total: number;
  limit: number;
  offset: number;
}

export type DocumentStatus =
  | "draft"
  | "uploading"
  | "queued"
  | "validating"
  | "extracting"
  | "chunking"
  | "embedding"
  | "verifying"
  | "ready"
  | "failed"
  | "deleting"
  | "deleted";

export interface DocumentOut {
  id: string;
  workspace_id: string;
  subject_id: string | null;
  title: string;
  source_kind: string;
  status: DocumentStatus;
  active_revision_id: string | null;
  page_count: number | null;
  file_bytes: number | null;
  failed_reason_code: string | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentListResponse {
  items: DocumentOut[];
  total: number;
  limit: number;
  offset: number;
}

export interface DashboardResponse {
  workspace_id: string;
  subject_count: number;
  active_document_count: number;
  ready_document_count: number;
  processing_document_count: number;
  failed_document_count: number;
  recent_subjects: SubjectOut[];
  recent_documents: {
    id: string;
    subject_id: string | null;
    title: string;
    status: DocumentStatus;
    updated_at: string;
  }[];
}

export interface UploadSessionOut {
  upload_id: string;
  document_id: string | null;
  storage_bucket: string;
  storage_key: string;
  signed_upload_url: string;
  expires_at: string;
  status: string;
}

export interface CompleteUploadResponse {
  document_id: string;
  revision_id: string;
  job_id: string;
  status: DocumentStatus;
  duplicate_of_document_id: string | null;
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

  getBaseUrl(): string {
    return this.baseUrl;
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

      if (response.status === 204) {
        return undefined as T;
      }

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

  // Phase 2 — Account & Onboarding
  getMe(accessToken: string): Promise<MeResponse> {
    return this.request<MeResponse>("/api/v1/me", { accessToken });
  }

  updateMe(
    accessToken: string,
    payload: { display_name?: string; locale?: string; timezone?: string }
  ): Promise<ProfileOut> {
    return this.request<ProfileOut>("/api/v1/me", {
      method: "PUT",
      accessToken,
      body: payload,
    });
  }

  updatePreferences(
    accessToken: string,
    payload: Partial<PreferencesOut>
  ): Promise<PreferencesOut> {
    return this.request<PreferencesOut>("/api/v1/me/preferences", {
      method: "PATCH",
      accessToken,
      body: payload,
    });
  }

  submitOnboarding(
    accessToken: string,
    payload: {
      display_name?: string;
      timezone?: string;
      preferred_language?: string;
      learning_level?: PreferencesOut["learning_level"];
      response_style?: PreferencesOut["response_style"];
      daily_goal_minutes?: number;
    }
  ): Promise<MeResponse> {
    return this.request<MeResponse>("/api/v1/onboarding", {
      method: "POST",
      accessToken,
      body: payload,
    });
  }

  requestPasswordReset(email: string): Promise<{ message: string }> {
    return this.request<{ message: string }>("/api/v1/auth/password-reset-request", {
      method: "POST",
      body: { email },
    });
  }

  // Phase 3 — Dashboard & Subjects
  getDashboard(accessToken: string, workspaceId: string): Promise<DashboardResponse> {
    return this.request<DashboardResponse>(`/api/v1/workspaces/${workspaceId}/dashboard`, {
      accessToken,
    });
  }

  listSubjects(
    accessToken: string,
    workspaceId: string,
    params?: { search?: string; include_archived?: boolean; sort_by?: string }
  ): Promise<SubjectListResponse> {
    const query = new URLSearchParams();
    if (params?.search) query.set("search", params.search);
    if (params?.include_archived) query.set("include_archived", "true");
    if (params?.sort_by) query.set("sort_by", params.sort_by);
    const qs = query.toString();
    return this.request<SubjectListResponse>(
      `/api/v1/workspaces/${workspaceId}/subjects${qs ? `?${qs}` : ""}`,
      { accessToken }
    );
  }

  createSubject(
    accessToken: string,
    workspaceId: string,
    payload: {
      name: string;
      description?: string;
      color_key?: SubjectOut["color_key"];
      icon_key?: SubjectOut["icon_key"];
    }
  ): Promise<SubjectOut> {
    return this.request<SubjectOut>(`/api/v1/workspaces/${workspaceId}/subjects`, {
      method: "POST",
      accessToken,
      body: payload,
    });
  }

  getSubject(accessToken: string, workspaceId: string, subjectId: string): Promise<SubjectOut> {
    return this.request<SubjectOut>(`/api/v1/workspaces/${workspaceId}/subjects/${subjectId}`, {
      accessToken,
    });
  }

  updateSubject(
    accessToken: string,
    workspaceId: string,
    subjectId: string,
    payload: { name?: string; description?: string; archived?: boolean }
  ): Promise<SubjectOut> {
    return this.request<SubjectOut>(`/api/v1/workspaces/${workspaceId}/subjects/${subjectId}`, {
      method: "PATCH",
      accessToken,
      body: payload,
    });
  }

  deleteSubject(accessToken: string, workspaceId: string, subjectId: string): Promise<void> {
    return this.request<void>(`/api/v1/workspaces/${workspaceId}/subjects/${subjectId}`, {
      method: "DELETE",
      accessToken,
    });
  }

  // Phase 4 — Uploads & Document Library
  createUploadSession(
    accessToken: string,
    workspaceId: string,
    payload: {
      filename: string;
      file_bytes: number;
      mime_type: string;
      subject_id?: string | null;
    },
    idempotencyKey?: string
  ): Promise<UploadSessionOut> {
    return this.request<UploadSessionOut>(`/api/v1/workspaces/${workspaceId}/uploads`, {
      method: "POST",
      accessToken,
      idempotencyKey,
      body: payload,
    });
  }

  completeUpload(accessToken: string, uploadId: string): Promise<CompleteUploadResponse> {
    return this.request<CompleteUploadResponse>(`/api/v1/uploads/${uploadId}/complete`, {
      method: "POST",
      // Completion still waits for private storage, extraction and embedding.
      timeoutMs: 120_000,
      accessToken,
    });
  }

  listDocuments(
    accessToken: string,
    workspaceId: string,
    params?: { subject_id?: string; status?: string; search?: string }
  ): Promise<DocumentListResponse> {
    const query = new URLSearchParams();
    if (params?.subject_id) query.set("subject_id", params.subject_id);
    if (params?.status) query.set("status", params.status);
    if (params?.search) query.set("search", params.search);
    const qs = query.toString();
    return this.request<DocumentListResponse>(
      `/api/v1/workspaces/${workspaceId}/documents${qs ? `?${qs}` : ""}`,
      { accessToken }
    );
  }

  deleteDocument(accessToken: string, documentId: string): Promise<void> {
    return this.request<void>(`/api/v1/documents/${documentId}`, {
      method: "DELETE",
      accessToken,
    });
  }

  getDocumentSourceUrl(
    accessToken: string,
    documentId: string
  ): Promise<{ document_id: string; signed_url: string; expires_in_seconds: number }> {
    return this.request(`/api/v1/documents/${documentId}/source-url`, { accessToken });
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
