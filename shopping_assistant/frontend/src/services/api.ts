import axios from "axios";
import {
  ChatRequestPayload,
  ChatResponse,
  DealItem,
  ImageCard,
  ProductSummary,
  ReviewInsight,
} from "../types";

const API_BASE = import.meta.env.VITE_CHATBOT_API_URL ?? "http://localhost:9000";

const client = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
});

export async function sendChat(payload: ChatRequestPayload): Promise<ChatResponse> {
  const { data } = await client.post<ChatResponse>("/api/chat", payload);
  return data;
}

export async function searchProducts(query: string): Promise<ProductSummary[]> {
  const { data } = await client.post<{ products: ProductSummary[] }>("/api/product-search", {
    query,
    filters: {},
  });
  return data.products;
}

export async function fetchDeals(): Promise<DealItem[]> {
  const { data } = await client.get<{ deals: DealItem[] }>("/api/deals");
  return data.deals;
}

export async function analyzeReviews(productName: string): Promise<ReviewInsight> {
  const { data } = await client.post<{ insights: ReviewInsight }>("/api/reviews", {
    product_name: productName,
  });
  return data.insights;
}

export async function generateImageCard(
  product_name: string,
  price_text?: string,
  highlights: string[] = []
): Promise<ImageCard> {
  const { data } = await client.post<{ card: ImageCard }>("/api/image-card", {
    product_name,
    price_text,
    highlights,
  });
  return data.card;
}
