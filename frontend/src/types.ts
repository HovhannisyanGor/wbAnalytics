export interface Snapshot {
  id: number;
  captured_at: string;
  price: number | null;
  sale_price: number | null;
  rating: number | null;
  reviews_count: number;
  total_stock: number;
  sales_by_reviews: number | null;
  sales_by_stock: number | null;
}

export interface Product {
  id: number;
  wb_article: number;
  name: string;
  created_at: string;
  last_snapshot: Snapshot | null;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
}
