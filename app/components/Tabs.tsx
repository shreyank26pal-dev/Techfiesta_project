"use client";

import { useState } from "react";
import styles from "./Tabs.module.css";

export interface TabsProps {
  items: { value: string; label: string }[];
  value?: string;
  defaultValue?: string;
  ariaLabel: string;
  className?: string;
  onValueChange?: (value: string) => void;
}

export default function Tabs({
  items,
  value,
  defaultValue,
  ariaLabel,
  className,
  onValueChange,
}: TabsProps) {
  const [selected, setSelected] = useState(defaultValue ?? items[0]?.value);
  const current = value ?? selected;

  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className={[styles.tabs, className].filter(Boolean).join(" ")}
    >
      {items.map((item) => (
        <button
          key={item.value}
          type="button"
          role="tab"
          aria-selected={current === item.value}
          className={
            current === item.value ? `${styles.tab} ${styles.tabSelected}` : styles.tab
          }
          onClick={() => {
            setSelected(item.value);
            onValueChange?.(item.value);
          }}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}