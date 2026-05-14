export interface ProductSummary {
  title: string;
  price_text: string;
  price_value?: number;
  price_currency: string;
  rating?: number;
  reviews_count?: number;
  thumbnail?: string;
  link?: string;
  seller?: string;
  source: string;
}

export interface DealItem {
  title: string;
  link?: string;
  source: string;
  description?: string;
  expires_at?: string;
}

export interface ReviewInsight {
  summary: string;
  pros: string[];
  cons: string[];
  complaints: string[];
  value_score: string;
}

export interface ImageCard {
  prompt: string;
  image_base64: string;
  attribution: string;
}

export interface ChatResponse {
  assistant_message: string;
  products: ProductSummary[];
  review_insights?: ReviewInsight;
  deals: DealItem[];
  image_card?: ImageCard;
  sources: string[];
}

export interface ChatRequestPayload {
  message: string;
  budget?: number;
  category?: string;
  preferred_brands?: string[];
  include_image_card?: boolean;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  timestamp: string;
}
