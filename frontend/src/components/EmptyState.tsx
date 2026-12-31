import type { ReactNode } from "react";

type EmptyStateProps = {
  title: string;
  description: string;
  action?: ReactNode;
};

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="border-t border-[color:var(--rule)] py-14">
      <h3 className="title max-w-[18ch] text-[clamp(1.75rem,3.4vw,3rem)]">{title}</h3>
      <p className="quiet mt-4 max-w-[46ch] text-lg">{description}</p>
      {action && <div className="mt-7">{action}</div>}
    </div>
  );
}
