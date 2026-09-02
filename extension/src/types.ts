export type Decision =
  | "allow"
  | "warn"
  | "require_password"
  | "block"
  | "fail_closed";

export type ProtectionMode = "allow" | "warn" | "password" | "block";

export interface PolicyRule {
  path: string;
  mode: string;
  decision?: string;
  resources?: string[];
  actions?: string[];
  enabled?: boolean;
  lock_id?: string;
  unlocked?: boolean;
  policy_id?: string;
  policy_name?: string;
  description?: string;
}

export interface EvaluationResult {
  decision: Decision;
  mode: ProtectionMode;
  matched_rule: PolicyRule | null;
  path: string;
  relative_path: string;
  reason: string;
  authorized: boolean;
  authorization: string | null;
  fail_closed: boolean;
  policy_name?: string;
  action?: string;
  explanation?: string;
  candidates?: PolicyRule[];
}

export interface ProjectStatus {
  project_id: string;
  root_path: string;
  rule_count: number;
  protected_count: number;
  warn_count: number;
  block_count: number;
  allow_count: number;
  password_count: number;
  unlocked: boolean;
  unlock: { duration?: string; kind?: string; remaining_seconds?: number | null } | null;
  has_password: boolean;
  policy_path: string;
  rules: PolicyRule[];
  policy_name?: string;
  policy_enabled?: boolean;
}

export interface AuditEvent {
  timestamp: string;
  project_id: string;
  path: string;
  operation: string;
  result: string;
  mode?: string | null;
  authorization?: string | null;
  source?: string | null;
  reason?: string | null;
  provenance_source?: string | null;
  provenance_confidence?: string | null;
}

export interface SecurityStatus {
  recovery_configured: boolean;
  policy_integrity_verified: boolean;
  policy_signed: boolean;
  authorization_active: boolean;
  active_scopes: string[];
  offline_mode: boolean;
  password_protection_active: boolean;
}

export class EngineUnavailableError extends Error {
  constructor(message = "CodeLock engine unavailable.") {
    super(message);
    this.name = "EngineUnavailableError";
  }
}
