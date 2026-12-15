/** Re-mounts on every admin navigation so each page slides in smoothly. */
export default function AdminTemplate({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-8 animate-in fade-in-0 slide-in-from-bottom-3 duration-500 ease-out">
      {children}
    </div>
  );
}
