"use client";

import { useState } from "react";
import BagView from "./components/BagView";
import Button from "./components/Button";
import FactoryView from "./components/FactoryView";
import Tabs from "./components/Tabs";
import TabletopView from "./components/TabletopView";
import { generatedOutcomes, type CourseOutcome } from "./data/outcomes";
import styles from "./page.module.css";

const MODES = [
  { value: "bag", label: "bag" },
  { value: "tabletop", label: "tabletop" },
  { value: "factory", label: "factory" },
];

export default function Home() {
  const [mode, setMode] = useState("tabletop");
  const [outcomes, setOutcomes] = useState<CourseOutcome[]>(generatedOutcomes);

  const updateOutcome = (id: string, statement: string) => {
    setOutcomes((prev) =>
      prev.map((o) => (o.id === id ? { ...o, statement } : o))
    );
  };

  return (
    <div className={`${styles.shell} page-canvas-bg`}>
      <aside aria-label="Workspace navigation" className={styles.nav}>
        <a href="#" aria-label="Home" className={styles.homeBlip}>
          <svg
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M3 10.5 12 3l9 7.5" />
            <path d="M5 9.5V21h14V9.5" />
            <path d="M9.5 21v-6h5v6" />
          </svg>
        </a>
        <a href="#" className={`vertical-blip aurora-top ${styles.blipLabel}`}>
          CO Factory
        </a>
      </aside>
      <main className={styles.main}>
        <div className={styles.tabsRow}>
          <Tabs
            items={MODES}
            defaultValue="tabletop"
            ariaLabel="Workspace mode"
            onValueChange={setMode}
          />
        </div>
        <div className={styles.tabletopPane} hidden={mode !== "tabletop"}>
          <TabletopView outcomes={outcomes} />
          <Button className={styles.generateButton}>generate</Button>
        </div>
        {mode === "bag" && (
          <BagView outcomes={outcomes} onUpdateOutcome={updateOutcome} />
        )}
        {mode === "factory" && <FactoryView outcomes={outcomes} />}
      </main>
    </div>
  );
}
