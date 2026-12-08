export const config = {
  apiUrl: (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api").replace(/\/$/, ""),
  hotelName: process.env.NEXT_PUBLIC_HOTEL_NAME ?? "Hotel Suryaputri",
  midtransClientKey: process.env.NEXT_PUBLIC_MIDTRANS_CLIENT_KEY ?? "",
  midtransEnv: process.env.NEXT_PUBLIC_MIDTRANS_ENV === "production" ? "production" : "sandbox",
  paymentMode: process.env.NEXT_PUBLIC_PAYMENT_MODE ?? "",
  googleClientId: process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID ?? "",
  googleRedirectUri: process.env.NEXT_PUBLIC_GOOGLE_REDIRECT_URI ?? "",
} as const;
