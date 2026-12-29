/**
 * Centralized REST API client for communicating with the laptop WardrobeOS backend.
 *
 * The backend base URL is always injected dynamically (never hardcoded to localhost)
 * so physical mobile devices can connect over local Wi-Fi (e.g. http://192.168.1.42:8000).
 */

import type {
  AvailabilityStatus,
  Brand,
  Category,
  ClothingImage,
  ClothingItem,
  ClothingItemCreatePayload,
  ClothingItemPatchPayload,
  ClothingItemSummary,
  ClothingListQuery,
  DashboardSummary,
  AIJob,
  ApplyClothingAnalysisResponse,
  ClothingAnalysisResult,
  OutfitSuggestionRequest,
  OutfitSuggestionResult,
  OutfitFeedback,
  SavedOutfit,
  HealthResponse,
  ImageType,
  Occasion,
  PaginatedResponse,
  Season,
} from "../types/api";
import { normalizeBaseUrl } from "../utils/format";

const API_V1 = "/api/v1";
const DEFAULT_TIMEOUT_MS = 10_000;

export type ApiErrorCode =
  | "SERVER_NOT_CONFIGURED"
  | "TIMEOUT"
  | "REQUEST_CANCELED"
  | "CLEARTEXT_BLOCKED"
  | "NETWORK_UNREACHABLE"
  | "MULTIPART_ENCODING_ERROR"
  | "VALIDATION_ERROR"
  | "NOT_FOUND"
  | "SERVER_ERROR"
  | "MALFORMED_RESPONSE"
  | "HTTP_ERROR"
  | "API_ERROR";

export class ApiClientError extends Error {
  readonly code: string;
  readonly status?: number;
  readonly isNetworkError: boolean;
  readonly url?: string;
  readonly rawDetail?: string;

  constructor(
    message: string,
    options: {
      code?: string;
      status?: number;
      isNetworkError?: boolean;
      url?: string;
      rawDetail?: string;
    } = {}
  ) {
    super(message);
    this.name = "ApiClientError";
    this.code = options.code ?? "API_ERROR";
    this.status = options.status;
    this.isNetworkError = options.isNetworkError ?? false;
    this.url = options.url;
    this.rawDetail = options.rawDetail;
  }
}

interface ErrorEnvelopeShape {
  error?: {
    code?: string;
    message?: string;
    details?: unknown;
  };
  detail?: string;
}

function isCanceledMessage(detail: string): boolean {
  const lower = detail.toLowerCase();
  return (
    lower.includes("fetch request has been canceled") ||
    lower.includes("operation was aborted") ||
    lower.includes("request canceled") ||
    lower.includes("aborterror")
  );
}

function logApiEvent(
  level: "info" | "warn",
  event: string,
  meta: Record<string, string | number | boolean | undefined>
): void {
  const payload = { event, ...meta };
  if (level === "warn") {
    console.warn(`[WardrobeAPI] ${event}`, payload);
  } else {
    console.log(`[WardrobeAPI] ${event}`, payload);
  }
}

function isCleartextBlockedMessage(detail: string): boolean {
  const lower = detail.toLowerCase();
  return (
    lower.includes("cleartext") ||
    lower.includes("http traffic") ||
    lower.includes("network security policy")
  );
}

function formatValidationDetails(details: unknown): string {
  if (!Array.isArray(details) || details.length === 0) {
    return "";
  }
  const items = details
    .map((entry) => {
      if (entry && typeof entry === "object") {
        const rec = entry as { field?: string; message?: string };
        if (rec.field && rec.message) {
          return `${rec.field}: ${rec.message}`;
        }
        return rec.message ?? "";
      }
      return String(entry);
    })
    .filter(Boolean);
  return items.length > 0 ? ` (${items.join("; ")})` : "";
}

function buildQueryString(params: Record<string, string | number | undefined>): string {
  const pairs: string[] = [];
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") {
      pairs.push(`${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`);
    }
  }
  return pairs.length > 0 ? `?${pairs.join("&")}` : "";
}

export class WardrobeApiClient {
  private readonly baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = normalizeBaseUrl(baseUrl);
  }

  private assertConfigured(): string {
    if (!this.baseUrl) {
      throw new ApiClientError(
        "No backend server URL configured. Open Settings and enter your laptop's Wi-Fi IP address (e.g. http://192.168.1.42:8000).",
        { code: "SERVER_NOT_CONFIGURED", isNetworkError: true }
      );
    }
    return this.baseUrl;
  }

  private async request<T>(
    path: string,
    init: RequestInit = {},
    timeoutMs: number = DEFAULT_TIMEOUT_MS
  ): Promise<T> {
    const base = this.assertConfigured();
    const normalizedPath = path.startsWith("/") ? path : `/${path}`;
    const url = `${base}${API_V1}${normalizedPath}`;
    const method = (init.method ?? "GET").toUpperCase();
    const startMs = Date.now();

    // Fresh AbortController per request (never reused across calls).
    // Track didTimeout explicitly because Expo SDK 58's WinterCG fetch wraps aborts as
    // `Error: fetch failed: Fetch request has been canceled` rather than `AbortError`.
    const controller = new AbortController();
    let didTimeout = false;
    const timeoutId = setTimeout(() => {
      didTimeout = true;
      logApiEvent("warn", "request_timeout_abort", {
        method,
        url,
        timeoutMs,
      });
      controller.abort();
    }, timeoutMs);

    logApiEvent("info", "request_start", { method, url, timeoutMs });

    try {
      const response = await fetch(url, {
        ...init,
        signal: controller.signal,
        headers: {
          Accept: "application/json",
          ...(init.body && !(init.body instanceof FormData)
            ? { "Content-Type": "application/json" }
            : {}),
          ...(init.headers ?? {}),
        },
      });

      const durationMs = Date.now() - startMs;
      logApiEvent("info", "request_response", {
        method,
        url,
        status: response.status,
        durationMs,
      });

      if (response.status === 204) {
        return undefined as T;
      }

      const rawText = await response.text();
      let parsed: unknown = null;
      let parseFailed = false;
      if (rawText) {
        try {
          parsed = JSON.parse(rawText) as unknown;
        } catch {
          parseFailed = true;
          parsed = null;
        }
      }

      if (!response.ok) {
        const envelope = (parsed ?? {}) as ErrorEnvelopeShape;
        const baseMessage =
          envelope.error?.message ||
          envelope.detail ||
          (parseFailed
            ? `Server returned non-JSON HTTP ${response.status} response.`
            : `Request failed with HTTP ${response.status}.`);

        if (response.status === 400 || response.status === 422) {
          const extra = formatValidationDetails(envelope.error?.details);
          throw new ApiClientError(`${baseMessage}${extra}`, {
            code: envelope.error?.code ?? "VALIDATION_ERROR",
            status: response.status,
            isNetworkError: false,
            url,
          });
        }
        if (response.status === 404) {
          throw new ApiClientError(baseMessage, {
            code: envelope.error?.code ?? "NOT_FOUND",
            status: response.status,
            isNetworkError: false,
            url,
          });
        }
        if (response.status >= 500) {
          throw new ApiClientError(
            `Server error (${response.status}): ${baseMessage}`,
            {
              code: envelope.error?.code ?? "SERVER_ERROR",
              status: response.status,
              isNetworkError: false,
              url,
            }
          );
        }
        throw new ApiClientError(baseMessage, {
          code: envelope.error?.code ?? "HTTP_ERROR",
          status: response.status,
          isNetworkError: false,
          url,
        });
      }

      if (parseFailed) {
        throw new ApiClientError(
          `Received malformed (non-JSON) response from ${url}.`,
          {
            code: "MALFORMED_RESPONSE",
            status: response.status,
            isNetworkError: false,
            url,
            rawDetail: rawText.slice(0, 160),
          }
        );
      }

      return parsed as T;
    } catch (error) {
      const durationMs = Date.now() - startMs;
      if (error instanceof ApiClientError) {
        logApiEvent("warn", "request_http_error", {
          method,
          url,
          code: error.code,
          status: error.status,
          durationMs,
        });
        throw error;
      }
      const rawDetail =
        error instanceof Error ? `${error.name}: ${error.message}` : String(error);

      if (didTimeout || (error instanceof Error && error.name === "AbortError")) {
        logApiEvent("warn", "request_timeout", {
          method,
          url,
          durationMs,
          timeoutMs,
          rawDetail,
        });
        throw new ApiClientError(
          `Request timed out after ${Math.round(timeoutMs / 1000)}s calling ${url}.`,
          { code: "TIMEOUT", isNetworkError: true, url, rawDetail }
        );
      }

      if (isCanceledMessage(rawDetail)) {
        logApiEvent("warn", "request_canceled", {
          method,
          url,
          durationMs,
          rawDetail,
        });
        throw new ApiClientError(
          `Request to ${url} was canceled before completing.`,
          { code: "REQUEST_CANCELED", isNetworkError: true, url, rawDetail }
        );
      }

      if (isCleartextBlockedMessage(rawDetail)) {
        logApiEvent("warn", "request_cleartext_blocked", {
          method,
          url,
          durationMs,
          rawDetail,
        });
        throw new ApiClientError(
          `Android blocked plain HTTP traffic to ${url}. Use a development build with cleartext enabled for local LAN or Expo Go.`,
          { code: "CLEARTEXT_BLOCKED", isNetworkError: true, url, rawDetail }
        );
      }

      logApiEvent("warn", "request_network_error", {
        method,
        url,
        durationMs,
        rawDetail,
      });
      throw new ApiClientError(
        `Network error calling ${url}. Detail: ${rawDetail}`,
        { code: "NETWORK_UNREACHABLE", isNetworkError: true, url, rawDetail }
      );
    } finally {
      clearTimeout(timeoutId);
    }
  }

  // --- Health ---

  async checkHealth(): Promise<HealthResponse> {
    return this.request<HealthResponse>("/health", {}, 6_000);
  }

  // --- Dashboard ---

  async getDashboardSummary(recentLimit: number = 6): Promise<DashboardSummary> {
    return this.request<DashboardSummary>(
      `/dashboard/summary${buildQueryString({ recent_limit: recentLimit })}`
    );
  }

  // --- Categories ---

  async listCategories(): Promise<Category[]> {
    return this.request<Category[]>("/categories");
  }

  async getCategory(categoryId: string): Promise<Category> {
    return this.request<Category>(`/categories/${encodeURIComponent(categoryId)}`);
  }

  // --- Brands ---

  async listBrands(q?: string): Promise<Brand[]> {
    return this.request<Brand[]>(`/brands${buildQueryString({ q })}`);
  }

  async createBrand(name: string): Promise<Brand> {
    return this.request<Brand>("/brands", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
  }

  // --- Seasons & Occasions ---

  async listSeasons(): Promise<Season[]> {
    return this.request<Season[]>("/seasons");
  }

  async listOccasions(): Promise<Occasion[]> {
    return this.request<Occasion[]>("/occasions");
  }

  // --- Clothing Items ---

  async listClothing(
    query: ClothingListQuery = {}
  ): Promise<PaginatedResponse<ClothingItemSummary>> {
    const qs = buildQueryString({
      q: query.q,
      category_id: query.category_id,
      subcategory_id: query.subcategory_id,
      brand_id: query.brand_id,
      color: query.color,
      season_id: query.season_id,
      occasion_id: query.occasion_id,
      availability_status: query.availability_status,
      sort_by: query.sort_by,
      sort_order: query.sort_order,
      page: query.page,
      page_size: query.page_size,
    });
    return this.request<PaginatedResponse<ClothingItemSummary>>(`/clothing${qs}`);
  }

  async getClothingItem(itemId: string): Promise<ClothingItem> {
    return this.request<ClothingItem>(`/clothing/${encodeURIComponent(itemId)}`);
  }

  async createClothingItem(payload: ClothingItemCreatePayload): Promise<ClothingItem> {
    return this.request<ClothingItem>("/clothing", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async patchClothingItem(
    itemId: string,
    payload: ClothingItemPatchPayload
  ): Promise<ClothingItem> {
    return this.request<ClothingItem>(`/clothing/${encodeURIComponent(itemId)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  async updateClothingItem(
    itemId: string,
    payload: ClothingItemCreatePayload
  ): Promise<ClothingItem> {
    return this.request<ClothingItem>(`/clothing/${encodeURIComponent(itemId)}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  async updateClothingAvailability(
    itemId: string,
    availabilityStatus: AvailabilityStatus
  ): Promise<ClothingItem> {
    return this.patchClothingItem(itemId, {
      availability_status: availabilityStatus,
    });
  }

  async deleteClothingItem(itemId: string): Promise<void> {
    await this.request<void>(`/clothing/${encodeURIComponent(itemId)}`, {
      method: "DELETE",
    });
  }

  // --- AI workflows ---

  async createClothingAnalysisJob(asset: {
    uri: string;
    fileName?: string | null;
    mimeType?: string | null;
  }): Promise<AIJob<ClothingAnalysisResult>> {
    const normalized = this.normalizeImageAsset(asset);
    const formData = new FormData();
    formData.append("file", normalized as unknown as Blob);
    formData.append("original_filename", normalized.name);
    return this.uploadMultipart<AIJob<ClothingAnalysisResult>>(
      "POST",
      "/ai/clothing-analysis",
      formData,
      30_000
    );
  }

  async createOutfitSuggestionJob(
    payload: OutfitSuggestionRequest
  ): Promise<AIJob<OutfitSuggestionResult>> {
    return this.request<AIJob<OutfitSuggestionResult>>("/ai/outfit-suggestions", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async saveOutfit(outfit: OutfitSuggestion & { occasion?: string | null }): Promise<SavedOutfit> {
    return this.request<SavedOutfit>("/outfits", {
      method: "POST",
      body: JSON.stringify(outfit),
    });
  }

  async listSavedOutfits(): Promise<SavedOutfit[]> {
    return this.request<SavedOutfit[]>("/outfits");
  }

  async submitOutfitFeedback(
    outfitId: string,
    payload: { rating: number; note?: string; signals?: Record<string, boolean> }
  ): Promise<OutfitFeedback> {
    return this.request<OutfitFeedback>(
      `/outfits/${encodeURIComponent(outfitId)}/feedback`,
      { method: "POST", body: JSON.stringify(payload) }
    );
  }

  async getAIJob<T = Record<string, unknown>>(jobId: string): Promise<AIJob<T>> {
    return this.request<AIJob<T>>(`/ai/jobs/${encodeURIComponent(jobId)}`);
  }

  async waitForAIJob<T = Record<string, unknown>>(
    jobId: string,
    onStatus?: (job: AIJob<T>) => void,
    timeoutMs: number = 180_000
  ): Promise<AIJob<T>> {
    const startedAt = Date.now();
    while (Date.now() - startedAt < timeoutMs) {
      const job = await this.getAIJob<T>(jobId);
      onStatus?.(job);
      if (job.status === "succeeded" || job.status === "failed" || job.status === "cancelled") {
        return job;
      }
      await new Promise((resolve) => setTimeout(resolve, 2_000));
    }
    throw new ApiClientError("AI processing took too long. Check the job again later.", {
      code: "TIMEOUT",
      isNetworkError: false,
    });
  }

  async applyClothingAnalysis(
    jobId: string,
    overrides: Record<string, unknown> = {}
  ): Promise<ApplyClothingAnalysisResponse> {
    const formData = new FormData();
    formData.append("overrides_json", JSON.stringify(overrides));
    return this.uploadMultipart<ApplyClothingAnalysisResponse>(
      "POST",
      `/ai/clothing-analysis/${encodeURIComponent(jobId)}/apply`,
      formData,
      30_000
    );
  }

  // --- Images ---

  private normalizeImageAsset(asset: {
    uri: string;
    fileName?: string | null;
    mimeType?: string | null;
  }): { uri: string; name: string; type: string } {
    const uriExtMatch = /\.([a-z0-9]+)(?:\?.*)?$/i.exec(asset.uri);
    const rawMime = (asset.mimeType || "").toLowerCase();
    let type = "image/jpeg";
    let ext = ".jpg";

    if (rawMime === "image/png" || uriExtMatch?.[1]?.toLowerCase() === "png") {
      type = "image/png";
      ext = ".png";
    } else if (rawMime === "image/webp" || uriExtMatch?.[1]?.toLowerCase() === "webp") {
      type = "image/webp";
      ext = ".webp";
    } else if (rawMime === "image/jpeg" || rawMime === "image/jpg") {
      type = "image/jpeg";
      ext = ".jpg";
    }

    const rawName = asset.fileName?.trim();
    const name = rawName
      ? /\.(jpg|jpeg|png|webp)$/i.test(rawName)
        ? rawName
        : `${rawName}${ext}`
      : `photo_${Date.now()}${ext}`;

    return { uri: asset.uri, name, type };
  }

  /**
   * Perform a multipart/form-data upload using React Native's XMLHttpRequest.
   *
   * Expo SDK 58's global WinterCG `fetch` (`expo/src/winter/fetch/convertFormData.ts`)
   * throws `Error: Unsupported FormDataPart implementation` for `{ uri, name, type }`
   * React Native file parts. XMLHttpRequest routes directly through Android OkHttp /
   * iOS NSURLSession and natively streams `file://` URIs with an automatic boundary.
   */
  private uploadMultipart<T>(
    method: "POST" | "PUT",
    path: string,
    formData: FormData,
    timeoutMs: number = 30_000,
    onProgress?: (percent: number) => void
  ): Promise<T> {
    const base = this.assertConfigured();
    const normalizedPath = path.startsWith("/") ? path : `/${path}`;
    const url = `${base}${API_V1}${normalizedPath}`;
    const startMs = Date.now();

    logApiEvent("info", "upload_start", { method, url, timeoutMs });

    return new Promise<T>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open(method, url);
      xhr.timeout = timeoutMs;
      // Do NOT set Content-Type manually so XMLHttpRequest generates the multipart boundary.
      xhr.setRequestHeader("Accept", "application/json");

      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && event.total > 0) {
          const percent = Math.round((event.loaded / event.total) * 100);
          logApiEvent("info", "upload_progress", { method, url, percent });
          onProgress?.(percent);
        }
      };

      xhr.onload = () => {
        const durationMs = Date.now() - startMs;
        logApiEvent("info", "upload_response", {
          method,
          url,
          status: xhr.status,
          durationMs,
        });
        const rawText = typeof xhr.responseText === "string" ? xhr.responseText : "";
        let parsed: unknown = null;
        let parseFailed = false;

        if (rawText) {
          try {
            parsed = JSON.parse(rawText) as unknown;
          } catch {
            parseFailed = true;
            parsed = null;
          }
        }

        if (xhr.status >= 200 && xhr.status < 300) {
          if (parseFailed) {
            reject(
              new ApiClientError(
                `Received malformed (non-JSON) response from ${url}.`,
                {
                  code: "MALFORMED_RESPONSE",
                  status: xhr.status,
                  isNetworkError: false,
                  url,
                  rawDetail: rawText.slice(0, 160),
                }
              )
            );
            return;
          }
          resolve(parsed as T);
          return;
        }

        const envelope = (parsed ?? {}) as ErrorEnvelopeShape;
        const baseMessage =
          envelope.error?.message ||
          envelope.detail ||
          (parseFailed
            ? `Server returned non-JSON HTTP ${xhr.status} response.`
            : `Upload failed with HTTP ${xhr.status}.`);

        if (xhr.status === 400 || xhr.status === 422) {
          const extra = formatValidationDetails(envelope.error?.details);
          reject(
            new ApiClientError(`${baseMessage}${extra}`, {
              code: envelope.error?.code ?? "VALIDATION_ERROR",
              status: xhr.status,
              isNetworkError: false,
              url,
            })
          );
          return;
        }

        reject(
          new ApiClientError(baseMessage, {
            code:
              envelope.error?.code ??
              (xhr.status === 404
                ? "NOT_FOUND"
                : xhr.status >= 500
                  ? "SERVER_ERROR"
                  : "HTTP_ERROR"),
            status: xhr.status,
            isNetworkError: false,
            url,
          })
        );
      };

      xhr.ontimeout = () => {
        const durationMs = Date.now() - startMs;
        logApiEvent("warn", "upload_timeout", { method, url, durationMs, timeoutMs });
        reject(
          new ApiClientError(
            `Image upload timed out after ${Math.round(timeoutMs / 1000)}s calling ${url}.`,
            { code: "TIMEOUT", isNetworkError: true, url }
          )
        );
      };

      xhr.onabort = () => {
        const durationMs = Date.now() - startMs;
        logApiEvent("warn", "upload_canceled", { method, url, durationMs });
        reject(
          new ApiClientError(`Image upload to ${url} was canceled.`, {
            code: "REQUEST_CANCELED",
            isNetworkError: true,
            url,
          })
        );
      };

      xhr.onerror = () => {
        const durationMs = Date.now() - startMs;
        logApiEvent("warn", "upload_network_error", { method, url, durationMs });
        reject(
          new ApiClientError(
            `Network error uploading image to ${url}. Confirm the laptop backend is running and reachable on Wi-Fi.`,
            { code: "NETWORK_UNREACHABLE", isNetworkError: true, url }
          )
        );
      };

      try {
        xhr.send(formData);
      } catch (err) {
        const rawDetail =
          err instanceof Error ? `${err.name}: ${err.message}` : String(err);
        reject(
          new ApiClientError(
            `Failed to encode multipart image upload: ${rawDetail}`,
            {
              code: "MULTIPART_ENCODING_ERROR",
              isNetworkError: false,
              url,
              rawDetail,
            }
          )
        );
      }
    });
  }

  async uploadClothingImage(
    itemId: string,
    asset: { uri: string; fileName?: string | null; mimeType?: string | null },
    options: {
      imageType?: ImageType;
      isPrimary?: boolean;
      onProgress?: (percent: number) => void;
    } = {}
  ): Promise<ClothingImage> {
    const formData = new FormData();
    const file = this.normalizeImageAsset(asset);

    formData.append("file", file as unknown as Blob);
    formData.append("image_type", options.imageType ?? "FRONT");
    if (options.isPrimary !== undefined) {
      formData.append("is_primary", String(options.isPrimary));
    }

    return this.uploadMultipart<ClothingImage>(
      "POST",
      `/clothing/${encodeURIComponent(itemId)}/images`,
      formData,
      30_000,
      options.onProgress
    );
  }

  async updateClothingImage(
    itemId: string,
    imageId: string,
    payload: { image_type?: ImageType; is_primary?: boolean }
  ): Promise<ClothingImage> {
    return this.request<ClothingImage>(
      `/clothing/${encodeURIComponent(itemId)}/images/${encodeURIComponent(imageId)}`,
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      }
    );
  }

  async replaceClothingImage(
    itemId: string,
    imageId: string,
    asset: { uri: string; fileName?: string | null; mimeType?: string | null },
    options: { imageType?: ImageType; isPrimary?: boolean } = {}
  ): Promise<ClothingImage> {
    const formData = new FormData();
    const file = this.normalizeImageAsset(asset);

    formData.append("file", file as unknown as Blob);
    if (options.imageType !== undefined) {
      formData.append("image_type", options.imageType);
    }
    if (options.isPrimary !== undefined) {
      formData.append("is_primary", String(options.isPrimary));
    }

    return this.uploadMultipart<ClothingImage>(
      "PUT",
      `/clothing/${encodeURIComponent(itemId)}/images/${encodeURIComponent(imageId)}`,
      formData
    );
  }

  async deleteClothingImage(itemId: string, imageId: string): Promise<void> {
    await this.request<void>(
      `/clothing/${encodeURIComponent(itemId)}/images/${encodeURIComponent(imageId)}`,
      { method: "DELETE" }
    );
  }
}
