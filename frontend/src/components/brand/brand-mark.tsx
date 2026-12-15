import Image from "next/image";
import Link from "next/link";

import { cn } from "@/lib/utils";

export function BrandMark({ className, inverted = false }: { className?: string; inverted?: boolean }) {
  return (
    <Link
      href="/"
      className={cn(
        "group inline-flex items-center gap-2.5 font-heading text-xl font-bold tracking-tight",
        inverted ? "text-white" : "text-navy",
        className,
      )}
    >
      <Image
        src="/brand/neuro-ai-brain.png"
        alt=""
        width={40}
        height={40}
        priority
        className="size-10 transition-transform duration-500 group-hover:rotate-[-8deg] group-hover:scale-110"
      />
      Neuro AI
    </Link>
  );
}
