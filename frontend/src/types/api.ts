export interface User {
  id: number;
  email: string;
  full_name: string;
  role: string;
  organization: string;
  is_active: boolean;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  database: {
    connected: boolean;
    dialect: string;
  };
  disclaimer: string;
  timestamp: string;
}

export interface DatasetSummary {
  id: number;
  name: string;
  symbol: string;
  symbols_json: string[];
  asset_type: string;
  source: string;
  is_sample: boolean;
  version: string;
  row_count: number;
  start_date: string | null;
  end_date: string | null;
  sha256_hash: string;
  schema_valid: boolean;
  created_at: string;
}

export interface ValidationReport {
  id: number;
  dataset_id: number;
  status: 'PASSED' | 'PASSED_WITH_WARNINGS' | 'FAILED';
  total_rows: number;
  valid_rows: number;
  missing_count: number;
  duplicate_count: number;
  invalid_date_count: number;
  negative_price_count: number;
  ohlc_mismatch_count: number;
  missing_trading_days_count: number;
  report_json: {
    errors: string[];
    warnings: string[];
    columns_detected: string[];
    missing_by_column: Record<string, number>;
    missing_trading_days_sample: string[];
    options_summary?: Record<string, unknown> | null;
    provenance_note: string;
  };
  created_at: string;
}
