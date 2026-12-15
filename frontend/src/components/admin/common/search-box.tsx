"use client";

import { SearchIcon, XIcon } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState, useTransition } from "react";

import { Spinner } from "@/components/ui/spinner";

import { hrefWith, type Params } from "./url";

/** Debounced search that updates ?q= in the URL so results render on the server. */
export function SearchBox({ params, placeholder }: { params: Params; placeholder: string }) {
  const router = useRouter();
  const pathname = usePathname();
  const [value, setValue] = useState(params.q ?? "");
  const [pending, startTransition] = useTransition();
  const first = useRef(true);

  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    const timer = setTimeout(() => {
      startTransition(() => {
        router.replace(hrefWith(pathname, params, { q: value.trim(), page: undefined }), {
          scroll: false,
        });
      });
    }, 300);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only the typed value triggers search
  }, [value]);

  return (
    <div className="group relative w-full sm:w-72">
      <SearchIcon className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground transition-colors group-focus-within:text-brand-blue" />
      <input
        type="search"
        value={value}
        onChange={(event) => setValue(event.target.value)}
        placeholder={placeholder}
        aria-label={placeholder}
        className="h-10 w-full rounded-xl border border-border bg-white pr-9 pl-9 text-sm shadow-sm transition-all duration-300 outline-none placeholder:text-muted-foreground/70 focus:border-brand-blue focus:ring-4 focus:ring-brand-blue/15 [&::-webkit-search-cancel-button]:hidden"
      />
      <span className="absolute top-1/2 right-3 -translate-y-1/2">
        {pending ? (
          <Spinner className="size-4 text-brand-blue" />
        ) : value ? (
          <button
            type="button"
            aria-label="Clear search"
            onClick={() => setValue("")}
            className="grid place-items-center text-muted-foreground hover:text-navy"
          >
            <XIcon className="size-4" />
          </button>
        ) : null}
      </span>
    </div>
  );
}
