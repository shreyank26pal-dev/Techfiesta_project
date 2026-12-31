"use client";

import { useState } from "react";
import styles from "./Tabs.module.css";

export interface TabsProps {
  items: { value: string; label: string }[];
  defaultValue?: string;
  ariaLabel: string;
  className?: string;
  onValueChange?: (value: string) => void;
}

export default function Tabs({
  items,
  defaultValue,
  ariaLabel,
  className,
  onValueChange,
}: TabsProps) {
  const [selected, setSelected] = useState(defaultValue ?? items[0]?.value);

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
          aria-selected={selected === item.value}
          className={
            selected === item.value ? `${styles.tab} ${styles.tabSelected}` : styles.tab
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