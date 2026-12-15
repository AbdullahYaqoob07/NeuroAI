import type { Metadata } from "next";

import { SignInForm } from "@/components/auth/sign-in-form";

export const metadata: Metadata = { title: "Student sign in" };

export default function StudentSignInPage() {
  return <SignInForm portal="student" />;
}
