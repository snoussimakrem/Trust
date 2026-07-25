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

export interface OrderDetail extends Order {
  buyer?: { id: string; full_name: string; trust_score: number; reputation_rank: number };
}

export interface QRScanResult {
  success: boolean;
  order_id: string;
  message: string;
  scanned_at: string | null;
}
