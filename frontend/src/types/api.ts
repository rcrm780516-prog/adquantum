// Contrato con AdQuantum API v3.4 (main.py — 100% Meta Ads + Publicaciones IA).

export type Platform = "META";
export type CampaignStatus = "PAUSED" | "ACTIVE" | "ENDED";
export type CampaignHealth = "LEARNING" | "HEALTHY" | "WARNING" | "SWAP_TRIGGERED" | null;
export type ImageProvider = "auto" | "openai" | "gemini";

export interface AdAccountSummary {
  id: string;
  platform: string;
  account_id: string;
  account_name: string | null;
  currency: string;
  is_verified: boolean;
}

export interface Me {
  id: string;
  name: string;
  email: string;
  role?: string;
  picture: string | null;
  niche: string | null;
  business_name: string | null;
  city: string | null;
  country?: string | null;
  whatsapp_number?: string | null;
  meta_page_id?: string | null;
  meta_instagram_id?: string | null;
  ad_accounts?: AdAccountSummary[];
  created_at: string | null;
}

export interface OnboardingRequest {
  niche: string;
  business_name: string;
  city: string;
  country?: string;
  whatsapp_number?: string;
  meta_page_id?: string;
  meta_instagram_id?: string;
  meta_ad_account_id?: string;
  auto_verify_meta?: boolean;
}

export interface OnboardingResponse {
  message: string;
  client_id: string;
  niche?: string;
  accounts: { platform: string; account_id: string; currency?: string; is_verified?: boolean }[];
}

export interface BriefRequest {
  product_name: string;
  description: string;
  target_audience: string;
  budget_daily_usd: number;
  geo: string;
  niche?: string;
  country?: string;
  brand_colors?: string;
  brand_style?: string;
  include_ads_library?: boolean;
}

export interface AutoBriefRequest {
  prompt: string;
  budget_daily_usd?: number;
  geo?: string;
  niche?: string;
  country?: string;
  include_ads_library?: boolean;
}

export interface MetaTargetingPlan {
  age_min: number;
  age_max: number;
  genders: number[];
  suggested_interests: string[];
  placements: string[];
  geo_radius_km: number;
  city_key?: string | null;
  city_name?: string | null;
  country?: string;
  destination_recommendation?: string;
}

export interface AdCopyVariant {
  angle: string;
  framework: string;
  headline: string;
  primary_text: string;
  cta: string;
}

export interface ComplianceIssue {
  severity: string;
  code: string;
  message: string;
  suggestion?: string;
}

export interface ComplianceReport {
  status: "APPROVED" | "WARNING" | "BLOCKED";
  score: number;
  special_ad_categories: string[];
  requires_cofepris_notice?: boolean;
  issues: ComplianceIssue[];
}

export interface KPIScenario {
  scenario: string;
  estimated_leads: number;
  estimated_cpl_usd: number;
  estimated_clicks: number;
  estimated_revenue_usd: number;
  estimated_roas: number;
}

export interface KPIForecast {
  days: number;
  total_budget_usd: number;
  scenarios: KPIScenario[];
}

export interface CampaignStrategy {
  automated_campaign_setup: {
    platform?: string;
    budget_daily?: number;
    target_geo?: string;
    bid_strategy?: string;
    optimization_goal?: string;
    objective?: string;
    special_ad_categories?: string[];
    funnel_stages?: string[];
  };
  meta_targeting_plan?: MetaTargetingPlan;
  generative_creatives: { format?: string; image_prompts?: string[]; ad_copies?: string[] };
  ad_copy_variants?: AdCopyVariant[];
  strategic_rationale?: string;
  db_reference: string;
  ai_confidence_score: number;
  ai_provider?: string;
  image_prompts: string[];
  ad_copies: string[];
  compliance?: ComplianceReport | null;
  kpi_forecast?: KPIForecast | null;
}

export interface VectorMatch {
  pattern_id: string;
  niche?: string;
  format: string;
  days_running?: number;
  visual_style: string;
  ctr_score: number;
  similarity: number;
}

export interface CompetitorAd {
  id: string;
  page_name: string;
  format: string;
  days_running: number;
  ctr_score: number;
  headline: string;
  copy_excerpt: string;
  snapshot_url?: string | null;
  source: "meta_ads_library" | "vector_db_benchmark";
}

export interface BriefResponse {
  client_id: string;
  niche?: string;
  strategy: CampaignStrategy;
  vector_db_matches: VectorMatch[];
  competitor_ads?: CompetitorAd[];
  ads_library_source?: string;
  ads_library_url?: string | null;
}

export interface AutoBriefDraft extends BriefRequest {
  search_keywords: string[];
  destination_recommendation: string;
  ai_provider: string;
}

export interface AutoBriefResponse extends BriefResponse {
  generated_brief: AutoBriefDraft;
  ads_library_indexed?: number;
}

export interface ResearchCompetitorsResponse {
  niche: string;
  country: string;
  keywords_used: string[];
  source: "meta_ads_library" | "vector_db_benchmark";
  indexed_count: number;
  ads_library_url?: string | null;
  ads_library_note?: string | null;
  competitor_ads: CompetitorAd[];
}

export interface MetaCityMatch {
  key: string;
  name: string;
  region?: string;
  country_code?: string;
}

export interface GeoLocationResult {
  id: string;
  name: string;
  label: string;
  kind: "colonia" | "city" | "country";
  country_code: string;
  latitude: number;
  longitude: number;
  default_radius_km: number;
  city_key?: string | null;
}

export interface UploadReferenceResponse {
  filename: string;
  image_b64: string;
  size_kb: number;
}

export interface GenerateCreativesRequest {
  image_prompts: string[];
  reference_image_b64?: string;
  aspect_ratios?: string[];
  provider?: ImageProvider;
}

export type CreativeResult =
  | { index: number; prompt: string; status: "success"; image_b64: string; aspect_ratio?: string; model?: string }
  | { index: number; prompt: string; status: "error"; error: string; aspect_ratio?: string };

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
  destination_type?: "WHATSAPP" | "WEBSITE";
  campaign_goal?: string;
  whatsapp_phone_number?: string;
  page_id: string;
  instagram_user_id?: string;
  geo_scope?: "LOCAL" | "NATIONAL" | "INTERNATIONAL";
  countries?: string[];
  custom_locations?: { latitude: number; longitude: number; radius: number; distance_unit?: string; name?: string }[];
  city_key?: string;
  city_radius_km?: number;
  age_min?: number;
  age_max?: number;
  genders?: number[];
  special_ad_categories?: string[];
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
  ad_id?: string;
  adquantum_id: string;
}

export interface CampaignRow {
  id: string;
  platform: string;
  platform_campaign_id?: string | null;
  name: string;
  niche?: string | null;
  status: CampaignStatus;
  budget_daily_usd: number | null;
  roas: number | null;
  ctr: number | null;
  cpl_usd?: number | null;
  frequency?: number | null;
  spend_total_usd: number | null;
  leads: number | null;
  health: CampaignHealth;
  pending_swaps?: number;
  swap_count: number;
  created_at: string | null;
}

export interface CampaignsResponse {
  campaigns: CampaignRow[];
  total: number;
}

export interface SocialPost {
  id: string;
  platform: string;
  page_id: string | null;
  topic: string;
  content_pillar: string | null;
  hook: string | null;
  caption: string;
  hashtags: string[];
  cta: string | null;
  image_prompt: string | null;
  has_image?: boolean;
  image_b64?: string | null;
  suggested_schedule: string | null;
  status: "DRAFT" | "SCHEDULED" | "PUBLISHED" | "FAILED";
  scheduled_for: string | null;
  published_at: string | null;
  meta_post_id: string | null;
  compliance_score: number | null;
  error_message: string | null;
  created_at: string | null;
}

export interface GenerateSocialPostsRequest {
  topic: string;
  count?: number;
  tone?: string;
  city?: string;
  save_as_drafts?: boolean;
}

export interface GenerateSocialPostsResponse {
  niche: string;
  ai_provider: string;
  posts: SocialPost[];
}
