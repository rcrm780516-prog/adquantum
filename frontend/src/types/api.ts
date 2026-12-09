// Contrato con AdQuantum API v2 (main.py). Mantener sincronizado con el backend.

export type Platform = "META" | "GOOGLE_ADS";
export type CampaignStatus = "PAUSED" | "ACTIVE" | "ENDED";
export type CampaignHealth = "HEALTHY" | "WARNING" | "SWAP_TRIGGERED" | null;

export interface Me {
  id: string;
  name: string;
  email: string;
  picture: string | null;
  niche: string | null;
  business_name: string | null;
  city: string | null;
  created_at: string | null;
}

export interface OnboardingRequest {
  niche: string;
  business_name: string;
  city: string;
  country?: string;
  meta_ad_account_id?: string;
  google_ads_customer_id?: string;
}
export interface OnboardingResponse {
  message: string;
  client_id: string;
  accounts: { platform: Platform; account_id: string }[];
}

export interface BriefRequest {
  product_name: string;
  description: string;
  target_audience: string;
  budget_daily_usd: number;
  geo: string;
  brand_colors?: string;
  brand_style?: string;
  platform?: Platform;
}
export interface CampaignStrategy {
  automated_campaign_setup: {
    platform?: string;
    budget_daily?: number;
    target_geo?: string;
    bid_strategy?: string;
    optimization_goal?: string;
    funnel_stages?: string[];
  };
  generative_creatives: { format?: string; image_prompts?: string[]; ad_copies?: string[] };
  db_reference: string;
  ai_confidence_score: number;
  image_prompts: string[];
  ad_copies: string[];
}
export interface VectorMatch {
  pattern_id: string;
  format: string;
  visual_style: string;
  ctr_score: number;
  similarity: number;
}
export interface BriefResponse {
  client_id: string;
  strategy: CampaignStrategy;
  vector_db_matches: VectorMatch[];
}

export interface UploadReferenceResponse {
  filename: string;
  image_b64: string;
  size_kb: number;
}

export interface GenerateCreativesRequest {
  image_prompts: string[];
  reference_image_b64?: string;
}
export type CreativeResult =
  | { index: number; prompt: string; status: "success"; image_b64: string }
  | { index: number; prompt: string; status: "error"; error: string };
export interface GenerateCreativesResponse {
  generated: number;
  total: number;
  creatives: CreativeResult[];
}

export interface LaunchMetaRequest {
  name: string;
  budget_daily_usd: number;
  headline: string;
  body_text: string;
  destination_url: string;
  page_id: string;
  image_b64?: string;
  image_prompt_used?: string;
  ad_copy_used?: string;
  db_pattern_reference?: string;
  ai_confidence_score?: number;
}
export interface LaunchMetaResponse {
  status: "CREATED_PAUSED";
  campaign_id: string;
  ad_set_id: string;
  creative_id: string;
  adquantum_id: string;
}

export interface LaunchGoogleRequest {
  name: string;
  budget_daily_usd: number;
  keywords: string[];
  headlines: string[];
  descriptions: string[];
  final_url: string;
  ai_confidence_score?: number;
}
export interface LaunchGoogleResponse {
  platform: "GOOGLE_ADS";
  status: "CREATED_PAUSED";
  campaign_resource: string;
  customer_id: string;
  keywords_added: number;
  adquantum_id: string;
}

export interface CampaignRow {
  id: string;
  platform: Platform;
  name: string;
  status: CampaignStatus;
  budget_daily_usd: number | null;
  roas: number | null;
  ctr: number | null;
  spend_total_usd: number | null;
  leads: number | null;
  health: CampaignHealth;
  swap_count: number;
  created_at: string | null;
}
export interface CampaignsResponse {
  campaigns: CampaignRow[];
  total: number;
}
