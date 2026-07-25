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

export type DisputeStatus = "pending" | "ai_negotiating" | "resolved";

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
  status: DisputeStatus;
  proposed_solution: ProposedSolution | null;
  final_action: string | null;
  created_at: string;
}
