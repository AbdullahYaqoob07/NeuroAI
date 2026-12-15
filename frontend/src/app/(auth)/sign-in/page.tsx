import type { Metadata } from "next";

import { PortalChooser } from "@/components/auth/portal-chooser";

export const metadata: Metadata = { title: "Sign in" };

export default function SignInPage() {
  return <PortalChooser />;
}
