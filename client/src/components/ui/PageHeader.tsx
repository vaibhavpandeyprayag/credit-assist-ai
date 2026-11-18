import type { ReactNode } from "react";

interface PageHeaderProps {
  title: string;
  subtitle?: string;
  action?: ReactNode;
}

export default function PageHeader({ title, subtitle, action }: PageHeaderProps) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 className="text-2xl font-bold text-charcoal">{title}</h1>
        {subtitle && <p className="mt-1 text-charcoal/70">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}
