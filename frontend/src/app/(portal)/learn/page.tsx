import type { Metadata } from "next";

import { PortalShell } from "@/components/portal/portal-shell";

export const metadata: Metadata = { title: "My learning" };

export default function LearnPage() {
  return <PortalShell title="My learning" />;
}
