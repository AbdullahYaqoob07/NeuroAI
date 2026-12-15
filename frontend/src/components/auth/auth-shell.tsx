import type { ReactNode } from "react";

import { BrandMark } from "@/components/brand/brand-mark";

export function AuthShell({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-svh bg-background lg:grid-cols-[1.1fr_1fr]">
      <aside className="relative hidden overflow-hidden bg-navy p-12 lg:flex lg:flex-col lg:justify-between">
        <div
          aria-hidden
          className="pointer-events-none absolute -top-32 -left-24 size-[28rem] animate-[pulse_7s_ease-in-out_infinite] rounded-full bg-brand-blue/30 blur-3xl"
        />
        <div
          aria-hidden
          className="pointer-events-none absolute -right-32 bottom-10 size-[24rem] animate-[pulse_9s_ease-in-out_infinite] rounded-full bg-[#6594d8]/20 blur-3xl"
        />
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(rgb(255_255_255/0.08)_1px,transparent_1px)] [background-size:24px_24px]"
        />

        <BrandMark inverted className="relative animate-in fade-in-0 slide-in-from-top-4 duration-700" />

        <p
          aria-hidden
          className="relative font-heading text-[clamp(5rem,9vw,9rem)] leading-none font-extrabold tracking-tight text-outline animate-in fade-in-0 slide-in-from-bottom-8 duration-1000"
        >
          Neuro AI
        </p>
      </aside>

      <main className="flex items-center justify-center px-5 py-10 sm:px-8">
        <div className="w-full max-w-md">
          <div className="mb-8 flex justify-center lg:hidden">
            <BrandMark />
          </div>
          {children}
        </div>
      </main>
    </div>
  );
}
