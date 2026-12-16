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

const password = z.string()
  .min(8, "Enter at least 8 characters.")
  .max(128, "Password must be 128 characters or fewer.");

export const credentialsSchema = emailStepSchema.extend({ password });

export const adminCredentialsSchema = credentialsSchema.extend({
  password: password.refine(
    (value) => /\p{Lu}/u.test(value) && /[\p{P}\p{S}]/u.test(value),
    "Password must contain at least one uppercase letter and one special character.",
  ),
});

const name = z.string().trim()
  .max(120, "Name must be 120 characters or fewer.");

export const registrationSchema = emailStepSchema.extend({
  firstName: name.min(1, "Enter your first name."),
  lastName: name.min(1, "Enter your last name."),
});

export const signUpSchema = registrationSchema.extend({
  password,
  confirmPassword: z.string().min(1, "Confirm your password."),
}).refine(
  ({ password, confirmPassword }) => !confirmPassword || password === confirmPassword,
  { path: ["confirmPassword"], message: "Passwords do not match." },
);

export const codeStepSchema = z.object({
  code: z.string().regex(/^\d{6}$/, "Enter the 6-digit code."),
});

export const verifySchema = credentialsSchema.extend({
  code: codeStepSchema.shape.code,
  portal: portalSchema,
});

export type EmailStepValues = z.input<typeof emailStepSchema>;
export type CredentialsValues = z.input<typeof credentialsSchema>;
export type RegistrationValues = z.input<typeof registrationSchema>;
export type SignUpValues = z.input<typeof signUpSchema>;
export type CodeStepValues = z.input<typeof codeStepSchema>;
export type VerifyValues = z.input<typeof verifySchema>;
