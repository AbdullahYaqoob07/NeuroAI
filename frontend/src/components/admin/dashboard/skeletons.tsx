const pulse = "animate-pulse rounded-2xl bg-white shadow-sm ring-1 ring-border/60";

export function KpiSkeleton() {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {Array.from({ length: 8 }, (_, i) => (
        <div key={i} className={`${pulse} h-32`} />
      ))}
    </div>
  );
}

export function ChartsSkeleton() {
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <div className={`${pulse} h-80 lg:col-span-2`} />
      <div className={`${pulse} h-80`} />
      <div className={`${pulse} h-80 lg:col-span-2`} />
      <div className={`${pulse} h-80`} />
    </div>
  );
}

export function ActivitySkeleton() {
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      {Array.from({ length: 3 }, (_, i) => (
        <div key={i} className={`${pulse} h-72`} />
      ))}
    </div>
  );
}

export function TableSkeleton({ rows = 8 }: { rows?: number }) {
  return (
    <div className="surface grid gap-3 p-5">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="h-10 animate-pulse rounded-lg bg-secondary/70" />
      ))}
    </div>
  );
}
