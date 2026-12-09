import { z } from "zod";

const passwordPolicy = z
  .string()
  .min(12, "At least 12 characters")
  .regex(/[A-Z]/, "One uppercase letter")
  .regex(/[a-z]/, "One lowercase letter")
  .regex(/[0-9]/, "One digit")
  .regex(/[^A-Za-z0-9]/, "One symbol");

export const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

export const registerSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: passwordPolicy,
});

export type LoginValues = z.infer<typeof loginSchema>;
export type RegisterValues = z.infer<typeof registerSchema>;

export const tokenPairSchema = z.object({
  access_token: z.string(),
  refresh_token: z.string(),
  token_type: z.literal("bearer"),
});

export const userSchema = z.object({
  id: z.string(),
  email: z.string(),
  role: z.enum(["admin", "operator", "viewer"]),
  is_active: z.boolean(),
  created_at: z.string(),
});

export type TokenPair = z.infer<typeof tokenPairSchema>;
export type AuthUser = z.infer<typeof userSchema>;
