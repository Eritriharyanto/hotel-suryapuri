export type Role = "customer" | "receptionist" | "admin";

export interface User {
  id: string | number;
  name: string;
  email: string;
  phone: string;
  role: Role;
  email_verified: boolean;
  has_password: boolean;
  created_at: string;
}

export interface Facility { id: number; name: string; description: string; icon: string }
export interface RoomImage { id: number; image_url: string; alt_text: string; sort_order: number }
export interface RoomType {
  id: number;
  name: string;
  description: string;
  capacity: number;
  size: string | number | null;
  price_per_night: string;
  facilities: Facility[];
  images: RoomImage[];
  room_numbers?: string[];
}
export interface Paginated<T> { count: number; next: string | null; previous: string | null; results: T[] }
export interface AvailabilityResult { room_type: RoomType; available_rooms: number; can_accommodate: boolean }
export interface AvailabilityResponse {
  check_in_date: string; check_out_date: string; nights: number; results: AvailabilityResult[];
}

export interface QuoteLine {
  room_type: number; room_type_name: string; quantity: number; price_per_night: string; nights: number; subtotal: string;
}
export interface Quote {
  nights: number; lines: QuoteLine[]; subtotal: string; discount: string; tax: string; tax_rate: string;
  service_charge: string; service_rate: string; total: string; promo_code: string | null;
}

export type ReservationStatus =
  | "waiting_payment" | "confirmed" | "checked_in" | "checked_out" | "cancelled" | "expired" | "no_show";
export type PaymentStatus = "pending" | "paid" | "failed" | "expired" | "refunded";

export interface PaymentSummary {
  id: string; status: PaymentStatus; amount: string; payment_method: string; paid_at: string | null;
  expired_at: string; can_pay: boolean;
}
export interface RefundSummary {
  id: number; amount: string; status: string; created_at: string; completed_at: string | null;
}
export interface ReservationRoom {
  room_number: string; room_type: string; guests: number; price_per_night: string; subtotal: string;
}
export interface Reservation {
  id: string;
  reservation_code: string;
  status: ReservationStatus;
  check_in_date: string;
  check_out_date: string;
  nights: number;
  guest_count: number;
  guest_name: string;
  guest_email: string;
  guest_phone: string;
  notes: string;
  rooms: ReservationRoom[];
  subtotal: string; discount: string; tax: string; tax_rate: string; service_charge: string; service_rate: string;
  total_price: string;
  hold_expires_at: string | null;
  cancelled_at: string | null;
  created_at: string;
  payment: PaymentSummary | null;
  refunds: RefundSummary[];
}
export interface CancellationDecision {
  allowed: boolean; reason: string; hours_before_checkin: number; refund_percent: string; refund_amount: string;
}

export interface Payment {
  id: string;
  reservation: string;
  reservation_code: string;
  payment_code: string;
  amount: string;
  status: PaymentStatus;
  payment_method: string;
  paid_at: string | null;
  expired_at: string;
  refunded_amount: string;
  can_pay: boolean;
  snap_token: string | null;
  redirect_url: string | null;
  created_at: string;
}

export interface AppNotification {
  id: number; type: string; title: string; message: string; data: Record<string, unknown>; is_read: boolean; created_at: string;
}

// ---- Panel resepsionis
export type RoomStatus = "available" | "occupied" | "cleaning" | "unavailable";
export interface StaffRoomLink {
  room_id: number; room_number: string; room_type: string; room_type_id: number; room_status: RoomStatus; guests: number;
  price_per_night: string; subtotal: string; is_active: boolean;
}
export interface CheckInInfo {
  check_in_at: string; receptionist: string; identity_type: string; identity_masked: string; notes: string; early_override_reason: string;
}
export interface CheckOutInfo { check_out_at: string; receptionist: string; notes: string }
export interface StaffReservation {
  id: string; reservation_code: string; status: ReservationStatus; check_in_date: string; check_out_date: string;
  nights: number; guest_count: number; guest_name: string; guest_email: string; guest_phone: string; total_price: string;
  rooms: StaffRoomLink[];
  payment: { status: PaymentStatus; amount: string; payment_method: string; paid_at: string | null } | null;
  check_in_info: CheckInInfo | null; check_out_info: CheckOutInfo | null; created_at: string;
}
export interface StaffReservationDetail extends StaffReservation {
  notes: string; subtotal: string; discount: string; tax: string; service_charge: string;
  history: { from_status: string; to_status: string; actor: string; reason: string; created_at: string }[];
  check_in_blockers: { code: string; message: string }[];
}
export interface StaffRoom {
  id: number; room_number: string; room_type: string; room_type_id: number; floor: number | null; status: RoomStatus;
  current_stay: StayBrief | null; next_arrival: StayBrief | null;
  date_status?: "available" | "unavailable"; date_reason?: "manual" | "booked" | "blocked" | null;
}
export interface StayBrief { reservation_id: string; reservation_code: string; guest_name: string; check_in_date: string; check_out_date: string }
export interface Dashboard {
  date: string; arrivals_today: number; arrivals_checked_in_today: number; late_arrivals: number; arrivals_tomorrow: number;
  departures_today: number; overdue_departures: number; in_house_reservations: number; in_house_guests: number;
  new_reservations_today: number; rooms: { total: number } & Record<RoomStatus, number>;
}

// ---- Phase 6
export interface GalleryImage { id: number; title: string; caption: string; alt_text: string; image_url: string }
export interface PublicReview { id: number; rating: number; comment: string; reviewer: string; stay_month: string; created_at: string }
export interface ReviewSummary { average: number | null; count: number; distribution: Record<string, number> }

export interface AdminDashboard {
  date: string; reservations_total: number; reservations_today: number; check_ins_today: number; check_outs_today: number;
  rooms: { total: number; available: number; occupied: number; cleaning: number; unavailable: number };
  revenue_today: number; revenue_month: number; payments_by_status: Record<string, number>; pending_refunds: number;
}
export interface Report {
  range: { start: string; end: string; days: number };
  totals: { revenue_gross: number; refunded: number; revenue_net: number; reservations_created: number; room_nights_sold: number; occupancy_rate: number; cancellation_rate: number };
  revenue: { date: string; gross: number; refund: number; net: number }[];
  reservations: { by_day: { date: string; count: number }[]; by_status: Record<string, number> };
  occupancy: { total_rooms: number; by_day: { date: string; sold: number; rate: number }[] };
  cancellations: Record<string, number>;
  payments: { by_status: Record<string, number>; by_method: { method: string; count: number; amount: number }[] };
  popular_room_types: { room_type: string; room_nights: number }[];
}
