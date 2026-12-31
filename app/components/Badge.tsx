import type { ReactNode } from "react";
import styles from "./Badge.module.css";

export type BadgeVariant = "numeric" | "dot";

export interface BadgeProps {
  variant?: BadgeVariant;
  className?: string;
  children: ReactNode;
}

export default function Badge({
  variant = "numeric",
  className,
  children,
}: BadgeProps) {
  if (variant === "dot") {
    return (
      <span className={[styles.badge, className].filter(Boolean).join(" ")}>
        <span className={styles.dot} aria-hidden="true" />
        {children}
      </span>
    );
  }

  return (
    <span className={[styles.badge, styles.numeric, className].filter(Boolean).join(" ")}>
      {children}
    </span>
  );
}