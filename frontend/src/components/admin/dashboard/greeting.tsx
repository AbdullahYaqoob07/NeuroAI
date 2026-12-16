import { getCurrentUser } from "@/lib/auth/session";
import { accountName } from "@/lib/utils";

export async function Greeting() {
  const user = await getCurrentUser();
  return (
    <p className="text-sm text-muted-foreground animate-in fade-in-0">
      Welcome back, <span className="font-semibold text-navy">{accountName(user)}</span>
    </p>
  );
}
