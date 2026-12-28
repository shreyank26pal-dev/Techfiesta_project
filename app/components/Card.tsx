import type { ReactNode } from "react";
import styles from "./Card.module.css";

export type CardVariant = "elevated" | "aurora-top" | "aurora-bottom";

export interface CardProps {
  variant?: CardVariant;
  as?: "div" | "article" | "section";
  className?: string;
  children: ReactNode;
}

export default function Card({
  variant = "elevated",
  as = "div",
  className,
  children,
}: CardProps) {
  const Tag = as;

  return (
    <Tag
      className={[
        styles.card,
        variant === "elevated" ? styles.elevated : "",
        variant === "aurora-top" ? "aurora-top" : variant === "aurora-bottom" ? "aurora-bottom" : "",
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      {children}
    </Tag>
  );
}