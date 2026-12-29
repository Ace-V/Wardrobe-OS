/**
 * TypeScript API contracts aligned with WardrobeOS FastAPI backend (/api/v1).
 */

export type AvailabilityStatus =
  | "AVAILABLE"
  | "IN_LAUNDRY"
  | "STORED_AWAY"
  | "DONATED"
  | "DISCARDED";

export type ImageType = "FRONT" | "BACK" | "DETAIL" | "OTHER";

export type SortField =
  | "created_at"
  | "updated_at"
  | "name"
  | "purchase_price"
  | "purchase_date";

export type SortOrder = "asc" | "desc";

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  version: string;
  database: "ok" | "error";
  timestamp: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
  has_next: boolean;
}

export interface Subcategory {
  id: string;
  category_id: string;
  name: string;
  slug: string;
  description: string | null;
  sort_order: number;
  is_system: boolean;
}

export interface Category {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  parent_id: string | null;
  sort_order: number;
  is_system: boolean;
  subcategories: Subcategory[];
  children: Category[];
}

export interface CategoryBrief {
  id: string;
  name: string;
  slug: string;
}

export interface SubcategoryBrief {
  id: string;
  name: string;
  slug: string;
}

export interface Brand {
  id: string;
  name: string;
  slug: string;
  website: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface BrandBrief {
  id: string;
  name: string;
  slug: string;
}

export interface Season {
  id: string;
  name: string;
  slug: string;
}

export interface Occasion {
  id: string;
  name: string;
  slug: string;
}

export interface ClothingImage {
  id: string;
  clothing_item_id: string;
  original_filename: string | null;
  image_format: string;
  file_size_bytes: number;
  width: number | null;
  height: number | null;
  image_type: ImageType;
  is_primary: boolean;
  uploaded_at: string;
  image_url: string;
  thumbnail_url: string;
}

export interface ClothingItemSummary {
  id: string;
  name: string;
  category: CategoryBrief;
  subcategory: SubcategoryBrief | null;
  brand: BrandBrief | null;
  primary_color: string | null;
  secondary_color: string | null;
  availability_status: AvailabilityStatus;
  purchase_date: string | null;
  purchase_price: string | null;
  currency: string;
  primary_image: ClothingImage | null;
  seasons: Season[];
  occasions: Occasion[];
  created_at: string;
  updated_at: string;
}

export interface ClothingItem {
  id: string;
  name: string;
  description: string | null;
  category: CategoryBrief;
  subcategory: SubcategoryBrief | null;
  brand: BrandBrief | null;
  primary_color: string | null;
  secondary_color: string | null;
  pattern: string | null;
  fabric: string | null;
  fit: string | null;
  gender: string | null;
  purchase_date: string | null;
  purchase_price: string | null;
  currency: string;
  availability_status: AvailabilityStatus;
  ai_metadata: Record<string, unknown> | null;
  images: ClothingImage[];
  seasons: Season[];
  occasions: Occasion[];
  created_at: string;
  updated_at: string;
}

export interface ClothingItemCreatePayload {
  name: string;
  description?: string | null;
  category_id: string;
  subcategory_id?: string | null;
  brand_id?: string | null;
  primary_color?: string | null;
  secondary_color?: string | null;
  pattern?: string | null;
  fabric?: string | null;
  fit?: string | null;
  gender?: string | null;
  purchase_date?: string | null;
  purchase_price?: string | null;
  currency?: string;
  availability_status?: AvailabilityStatus;
  season_ids?: string[];
  occasion_ids?: string[];
}

export type ClothingItemPatchPayload = Partial<ClothingItemCreatePayload>;

export interface ClothingListQuery {
  q?: string;
  category_id?: string;
  subcategory_id?: string;
  brand_id?: string;
  color?: string;
  season_id?: string;
  occasion_id?: string;
  availability_status?: AvailabilityStatus;
  sort_by?: SortField;
  sort_order?: SortOrder;
  page?: number;
  page_size?: number;
}

export interface CategoryItemCount {
  category_id: string;
  name: string;
  slug: string;
  item_count: number;
}

export interface DashboardSummary {
  total_items: number;
  total_categories: number;
  category_counts: CategoryItemCount[];
  recently_added: ClothingItemSummary[];
  recently_updated: ClothingItemSummary[];
  availability_distribution: Record<AvailabilityStatus, number>;
}

export type AIJobStatus = "queued" | "running" | "succeeded" | "failed" | "cancelled";

export interface AIJob<T = Record<string, unknown>> {
  id: string;
  job_type: string;
  status: AIJobStatus;
  attempts: number;
  error_message: string | null;
  result: T | null;
  created_at: string;
  completed_at: string | null;
}

export interface ClothingAnalysisResult {
  name: string;
  description: string | null;
  category: string;
  subcategory: string | null;
  brand: string | null;
  primary_color: string | null;
  secondary_color: string | null;
  pattern: string | null;
  fabric: string | null;
  fit: string | null;
  gender: string | null;
  formality_level: number | null;
  warmth_level: number | null;
  clothing_role: string | null;
  layer_role: string | null;
  style_tags: string[];
  weather_tags: string[];
  season_tags: string[];
  occasion_tags: string[];
  confidence: Record<string, number>;
  warnings: string[];
}

export interface OutfitSuggestionRequest {
  occasion?: string;
  weather?: string;
  style?: string;
  notes?: string;
  count?: number;
}

export interface OutfitSuggestion {
  title: string;
  item_ids: string[];
  rationale: string;
  occasion_fit: string | null;
  weather_fit: string | null;
  confidence: number;
}

export interface OutfitSuggestionResult {
  request: Required<Pick<OutfitSuggestionRequest, "count">> &
    Omit<OutfitSuggestionRequest, "count">;
  suggestions: OutfitSuggestion[];
}

export interface SavedOutfit extends OutfitSuggestion {
  id: string;
  occasion: string | null;
  source: string;
  created_at: string;
  updated_at: string;
}

export interface OutfitFeedback {
  id: string;
  outfit_id: string;
  rating: number;
  note: string | null;
  signals: Record<string, boolean> | null;
  created_at: string;
  updated_at: string;
}

export interface ApplyClothingAnalysisResponse {
  item_id: string;
  already_applied: boolean;
  item: ClothingItem | null;
}
