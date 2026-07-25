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
  qr_code_id: string | null;
  transaction_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface QRCodeResponse {
  order_id: string;
  payload: string;
  qr_image_url: string | null;
  status: "active" | "expired" | "scanned";
  expires_in_seconds: number;
  expiration_timestamp: string;
}

export interface AIAnalysisResult {
  match_percentage: number;
  discrepancy_notes: string[];
  recommendation: "release_funds" | "partial_refund_percentage" | "hold_for_double_check";
  partial_refund_percentage: number | null;
}

export interface VerificationResponse {
  verification: {
    id: string;
    order_id: string;
    image_url: string;
    captured_at: string;
    ai_analysis_result: AIAnalysisResult | null;
    status: "pending" | "processed" | "failed";
  };
  order_status: string;
  funds_released: boolean;
}

export interface ProposedSolution {
  suggested_partial_refund: number | null;
  return_required: boolean;
  replacement_offered: boolean;
  summary: string;
}

export interface Dispute {
  id: string;
  order_id: string;
  initiator_id: string;
  status: "pending" | "ai_negotiating" | "resolved";
  proposed_solution: ProposedSolution | null;
  final_action: string | null;
  created_at: string;
}

export interface RankingFile {
  order_id: string;
  product_rank_score: number;
  seller_reliability_score: number;
  buyer_trust_score: number;
  compared_to_peers_percentile: number;
  created_at: string;
}
