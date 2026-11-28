import { z } from "zod";

export const passwordSchema = z
  .string()
  .min(8, "Use at least 8 characters.")
  .max(128)
  .refine((v) => /[A-Za-z]/.test(v) && /\d/.test(v), "Include both letters and numbers.");

export const loginSchema = z.object({
  email: z.string().trim().email("Enter a valid email address."),
  password: z.string().min(1, "Enter your password."),
});

export const registerSchema = z.object({
  full_name: z.string().trim().min(2, "Enter your name.").max(200),
  email: z.string().trim().email("Enter a valid email address."),
  password: passwordSchema,
  accept_terms: z.boolean().refine((v) => v, "You must accept the terms and privacy policy."),
});

export const forgotSchema = z.object({ email: z.string().trim().email("Enter a valid email address.") });

export const resetSchema = z
  .object({ password: passwordSchema, confirm: z.string() })
  .refine((d) => d.password === d.confirm, { message: "Passwords do not match.", path: ["confirm"] });

export const ACCEPTED_EXT = [".docx", ".pdf"];

export function validateFile(file: File, maxMb: number): string | null {
  const name = file.name.toLowerCase();
  if (name.endsWith(".doc")) return "Legacy .doc files are not supported. Save the document as .docx and try again.";
  if (!ACCEPTED_EXT.some((e) => name.endsWith(e))) return "Only Word (.docx) and PDF files are supported.";
  if (file.size === 0) return "This file is empty.";
  if (file.size > maxMb * 1024 * 1024) return `This file is larger than ${maxMb} MB.`;
  return null;
}
