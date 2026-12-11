import { ENV } from "./env";
import { useSession } from "../store/session";
import type {
  AutoBriefRequest,
  AutoBriefResponse,
  BriefRequest,
  BriefResponse,
  CampaignsResponse,
  GenerateCreativesRequest,
  GenerateCreativesResponse,
  GenerateSocialPostsRequest,
  GenerateSocialPostsResponse,
  GeoLocationResult,
  LaunchMetaRequest,
  LaunchMetaResponse,
  Me,
  MetaCityMatch,
  OnboardingRequest,
  OnboardingResponse,
  ResearchCompetitorsResponse,
  SocialPost,
  UploadReferenceResponse,
} from "../types/api";

export class HttpError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = useSession.getState().token;
  const isForm = init.body instanceof FormData;
  let res: Response;
  try {
    res = await fetch(`${ENV.API_URL}${path}`, {
      ...init,
      headers: {
        ...(isForm ? {} : { "Content-Type": "application/json" }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...init.headers,
      },
    });
  } catch {
    throw new HttpError(0, "No se pudo conectar con el API de AdQuantum.");
  }
  if (res.status === 401) useSession.getState().logout();
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail =
      typeof body?.detail === "string"
        ? body.detail
        : typeof body?.detail?.message === "string"
          ? body.detail.message
          : JSON.stringify(body?.detail ?? res.statusText);
    throw new HttpError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

const post = <T>(path: string, body: unknown) => apiFetch<T>(path, { method: "POST", body: JSON.stringify(body) });
const patch = <T>(path: string, body: unknown) => apiFetch<T>(path, { method: "PATCH", body: JSON.stringify(body) });
const del = <T>(path: string) => apiFetch<T>(path, { method: "DELETE" });

export const api = {
  googleLoginUrl: () => `${ENV.API_URL}/auth/google`,
  health: () => apiFetch<{ status: string; version: string }>("/"),
  healthDetails: () =>
    apiFetch<{
      status: string;
      version: string;
      environment?: string;
      vector_db?: { backend: string; collection: string; local_patterns_loaded?: number };
    }>("/health"),
  me: () => apiFetch<Me>("/auth/me"),
  onboarding: (b: OnboardingRequest) => post<OnboardingResponse>("/api/clients/onboarding", b),
  autoGenerateBrief: (b: AutoBriefRequest) => post<AutoBriefResponse>("/api/brief/auto-generate", b),
  processBrief: (b: BriefRequest) => post<BriefResponse>("/api/brief/process", b),
  researchCompetitors: (b: { query: string; niche?: string; country?: string; min_days_active?: number }) =>
    post<ResearchCompetitorsResponse>("/api/intelligence/research", b),
  searchMetaCities: (q: string, country = "MX") =>
    apiFetch<{ cities: MetaCityMatch[] }>(`/api/meta/cities?q=${encodeURIComponent(q)}&country=${encodeURIComponent(country)}`),
  searchGeoLocations: (q: string, country?: string) =>
    apiFetch<{ locations: GeoLocationResult[] }>(
      `/api/geo/search?q=${encodeURIComponent(q)}${country ? `&country=${encodeURIComponent(country)}` : ""}`,
    ),
  uploadReference: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiFetch<UploadReferenceResponse>("/api/creatives/upload-reference", { method: "POST", body: fd });
  },
  generateCreatives: (b: GenerateCreativesRequest) => post<GenerateCreativesResponse>("/api/creatives/generate", b),
  launchMeta: (b: LaunchMetaRequest) => post<LaunchMetaResponse>("/api/campaigns/meta/launch", b),
  campaigns: () => apiFetch<CampaignsResponse>("/api/campaigns"),
  syncCampaign: (id: string) => post<{ campaign_id: string }>(`/api/campaigns/${id}/sync`, {}),
  toggleCampaignStatus: (id: string, status: "ACTIVE" | "PAUSED", sync_remote = true) =>
    patch<{ campaign_id: string; status: string }>(`/api/campaigns/${id}/status`, { status, sync_remote }),
  proposeSwap: (id: string) => post<{ proposal_id: string; status: string }>(`/api/campaigns/${id}/swap/propose`, {}),
  generateSocialPosts: (b: GenerateSocialPostsRequest) => post<GenerateSocialPostsResponse>("/api/social/generate", b),
  listSocialPosts: () => apiFetch<{ posts: SocialPost[]; total: number }>("/api/social/posts"),
  saveSocialPost: (b: Partial<SocialPost> & { topic: string; caption: string }) => post<SocialPost>("/api/social/posts", b),
  publishSocialPost: (id: string, b: { page_id?: string; scheduled_for?: string; include_hashtags?: boolean }) =>
    post<SocialPost>(`/api/social/posts/${id}/publish`, b),
  deleteSocialPost: (id: string) => del<{ deleted: boolean; id: string }>(`/api/social/posts/${id}`),
};

export const queryKeys = {
  me: ["me"] as const,
  campaigns: ["campaigns"] as const,
  socialPosts: ["socialPosts"] as const,
  health: ["health"] as const,
  healthDetails: ["healthDetails"] as const,
};

export const errMsg = (e: unknown) => (e instanceof Error ? e.message : "Error inesperado.");
