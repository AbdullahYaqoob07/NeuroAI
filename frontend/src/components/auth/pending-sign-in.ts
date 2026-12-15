// Hands the email from sign up to the sign-in code step without putting it in the URL.
const KEY = "neuro:pending-sign-in";

export type PendingSignIn = { email: string; resendAt: number };

export function savePendingSignIn(value: PendingSignIn): void {
  sessionStorage.setItem(KEY, JSON.stringify(value));
}

export function takePendingSignIn(): PendingSignIn | null {
  const raw = sessionStorage.getItem(KEY);
  if (!raw) return null;
  sessionStorage.removeItem(KEY);
  try {
    const value = JSON.parse(raw) as Partial<PendingSignIn>;
    return typeof value.email === "string"
      ? { email: value.email, resendAt: Number(value.resendAt) || 0 }
      : null;
  } catch {
    return null;
  }
}

/** Timestamp after which "Resend code" becomes available. */
export function resendDeadline(resendAfterSeconds: number): number {
  return Date.now() + resendAfterSeconds * 1000;
}
