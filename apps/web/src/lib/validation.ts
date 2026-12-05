import { z } from "zod";

// The same rules and messages as the API (apps/api/app/schemas/auth.py), so a user sees the
// same wording whether the browser or the server catches the problem (D-09).
export const PASSWORD_MIN_LENGTH = 8;
export const PASSWORD_MAX_LENGTH = 72;
export const NAME_MAX_LENGTH = 100;
export const PASSWORDS_DO_NOT_MATCH = "Passwords do not match";
// Shown under "new password" inputs, so the user knows the rules before submitting.
export const PASSWORD_RULES = `${PASSWORD_MIN_LENGTH}–${PASSWORD_MAX_LENGTH} characters, with at least one letter and one number.`;

// Never trimmed: spaces are part of the password.
export const passwordSchema = z
  .string()
  .min(
    PASSWORD_MIN_LENGTH,
    `Password must be at least ${PASSWORD_MIN_LENGTH} characters`,
  )
  .max(
    PASSWORD_MAX_LENGTH,
    `Password must be at most ${PASSWORD_MAX_LENGTH} characters`,
  )
  .regex(/[A-Za-z]/, "Password must contain a letter")
  .regex(/\d/, "Password must contain a number");

// Trimmed and lower-cased first, like the API does before it checks uniqueness.
export const emailSchema = z
  .string()
  .trim()
  .toLowerCase()
  .pipe(z.email("Enter a valid email address"));

export const nameSchema = z
  .string()
  .trim()
  .min(1, "Name is required")
  .max(NAME_MAX_LENGTH, `Name must be at most ${NAME_MAX_LENGTH} characters`);

// Login only checks that a password was typed: the password rules are for choosing a new one,
// and showing them here would hint at what a valid password looks like.
export const loginSchema = z.object({
  email: emailSchema,
  password: z.string().min(1, "Password is required"),
});

export const forgotPasswordSchema = z.object({ email: emailSchema });

// For forms with a "confirm password" field: the error is shown under that field.
function passwordsMatch(values: { password: string; confirmPassword: string }) {
  return values.password === values.confirmPassword;
}
const mismatchError = {
  error: PASSWORDS_DO_NOT_MATCH,
  path: ["confirmPassword"],
};

export const registerSchema = z
  .object({
    name: nameSchema,
    email: emailSchema,
    password: passwordSchema,
    confirmPassword: z.string(),
  })
  .refine(passwordsMatch, mismatchError);

export const resetPasswordSchema = z
  .object({
    password: passwordSchema,
    confirmPassword: z.string(),
  })
  .refine(passwordsMatch, mismatchError);

export type LoginValues = z.infer<typeof loginSchema>;
export type ForgotPasswordValues = z.infer<typeof forgotPasswordSchema>;
export type RegisterValues = z.infer<typeof registerSchema>;
export type ResetPasswordValues = z.infer<typeof resetPasswordSchema>;
