// Hand-written to match docs/api-contract.md. JSON is snake_case and dates are ISO 8601 strings.
// No type here has a token field: tokens only ever travel in httpOnly cookies.

export type Role = "user" | "admin";

export interface User {
  id: string;
  name: string;
  email: string;
  role: Role;
  email_verified: boolean;
  created_at: string;
}

export interface RegisterRequest {
  name: string;
  email: string;
  password: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface LoginResponse {
  user: User;
  access_expires_at: string;
}

export interface VerifyEmailResponse {
  user: User;
  already_verified: boolean;
}

// 202 body of /auth/verify-email/resend and /auth/password/forgot.
export interface MessageResponse {
  detail: string;
}

export interface Dashboard {
  member_since: string;
  email_verified_at: string | null;
  active_sessions: number;
  previous_login_at: string | null;
}

export interface SessionInfo {
  id: string;
  user_agent: string | null;
  ip_address: string | null;
  created_at: string;
  last_used_at: string;
  current: boolean;
}

export interface UserPage {
  items: User[];
  total: number;
  page: number;
  page_size: number;
}

// RFC 9457 body of every error response.
export interface ProblemDetail {
  type: string;
  title: string;
  status: number;
  detail: string;
  code: string;
  errors?: { field: string; message: string }[];
  request_id: string;
}
