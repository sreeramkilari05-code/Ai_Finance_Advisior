import { cn } from "@/lib/utils";
export function Card({ className, children }: React.HTMLAttributes<HTMLDivElement>) { return <div className={cn("premium-card rounded-2xl border", className)}>{children}</div>; }
