import type { ComponentType, SVGProps } from "react";

interface StatCardProps {
  label: string;
  value: string | number;
  hint?: string;
  icon: ComponentType<SVGProps<SVGSVGElement>>;
}

export default function StatCard({ label, value, hint, icon: Icon }: StatCardProps) {
  return (
    <div className="rounded-2xl border border-line bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between">
        <p className="text-sm font-medium text-charcoal/70">{label}</p>
        <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary">
          <Icon />
        </span>
      </div>
      <p className="mt-3 text-3xl font-bold text-charcoal">{value}</p>
      {hint && <p className="mt-1 text-xs text-charcoal/60">{hint}</p>}
    </div>
  );
}
