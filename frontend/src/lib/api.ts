import { ENV } from "./env";
import { useSession } from "../store/session";
import type {
  BriefRequest, BriefResponse, CampaignsResponse, GenerateCreativesRequest, GenerateCreativesResponse,
  LaunchGoogleRequest, LaunchGoogleResponse, LaunchMetaRequest, LaunchMetaResponse, Me,
  OnboardingRequest, OnboardingResponse, UploadReferenceResponse,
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
    const detail = typeof body?.detail === "string" ? body.detail : JSON.stringify(body?.detail ?? res.statusText);
    throw new HttpError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

const post = <T>(path: string, body: unknown) => apiFetch<T>(path, { method: "POST", body: JSON.stringify(body) });

export const api = {
  googleLoginUrl: () => `${ENV.API_URL}/auth/google`,
  health: () => apiFetch<{ status: string; version: string }>("/"),
  me: () => apiFetch<Me>("/auth/me"),
  onboarding: (b: OnboardingRequest) => post<OnboardingResponse>("/api/clients/onboarding", b),
  processBrief: (b: BriefRequest) => post<BriefResponse>("/api/brief/process", b),
  uploadReference: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiFetch<UploadReferenceResponse>("/api/creatives/upload-reference", { method: "POST", body: fd });
  },
  generateCreatives: (b: GenerateCreativesRequest) => post<GenerateCreativesResponse>("/api/creatives/generate", b),
  launchMeta: (b: LaunchMetaRequest) => post<LaunchMetaResponse>("/api/campaigns/meta/launch", b),
  launchGoogle: (b: LaunchGoogleRequest) => post<LaunchGoogleResponse>("/api/campaigns/google/launch", b),
  campaigns: () => apiFetch<CampaignsResponse>("/api/campaigns"),
};

export const queryKeys = {
  me: ["me"] as const,
  campaigns: ["campaigns"] as const,
  health: ["health"] as const,
};

export const errMsg = (e: unknown) => (e instanceof Error ? e.message : "Error inesperado.");
