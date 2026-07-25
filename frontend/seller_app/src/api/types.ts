export type UserRole = "buyer" | "seller" | "delivery" | "admin";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  trust_score: number;
  reputation_rank: number;
  is_active: boolean;
  created_at: string;
}

export interface TokenPairWithUser {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}

export type OrderStatus =
  | "draft"
  | "pending_payment"
  | "paid_escrow"
  | "shipped"
  | "out_for_delivery"
  | "handed_off"
  | "ai_verifying"
  | "awaiting_double_check"
  | "completed_released"
  | "cancelled"
  | "disputed";

export interface Order {
  id: string;
  buyer_id: string;
  seller_id: string;
  delivery_agent_id: string | null;
  product_title: string;
  product_description: string;
  product_price: string;
  listing_images: string[];
  status: OrderStatus;
  shipping_address: string;
  delivery_deadline: string | null;
  created_at: string;
  updated_at: string;
}

export interface EscrowBalance {
  funds_secured_in_escrow: string;
  funds_released_to_date: string;
  pending_orders_count: number;
}

export interface RankingFile {
  order_id: string;
  product_rank_score: number;
  seller_reliability_score: number;
  buyer_trust_score: number;
  compared_to_peers_percentile: number;
  created_at: string;
}
