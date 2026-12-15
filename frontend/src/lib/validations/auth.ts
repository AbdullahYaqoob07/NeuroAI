import { z } from "zod";

const email = z
  .string()
  .trim()
  .toLowerCase()
  .min(1, "Enter your email.")
  .max(254, "Email is too long.")
  .pipe(z.email("Enter a valid email."));

export const portalSchema = z.enum(["student", "admin"]);

export const emailStepSchema = z.object({ email });

export const signUpSchema = z.object({
  fullName: z
    .string()
    .trim()
    .min(1, "Enter your full name.")
    .max(120, "Name must be 120 characters or fewer."),
  email,
});

export const codeStepSchema = z.object({
  code: z.string().regex(/^\d{6}$/, "Enter the 6-digit code."),
});

export const verifySchema = z.object({
  email,
  code: codeStepSchema.shape.code,
  portal: portalSchema,
});

export type EmailStepValues = z.input<typeof emailStepSchema>;
export type SignUpValues = z.input<typeof signUpSchema>;
export type CodeStepValues = z.input<typeof codeStepSchema>;
export type VerifyValues = z.input<typeof verifySchema>;
