"use client";

import { useState } from "react";
import BagView from "./components/BagView";
import Button from "./components/Button";
import FactoryView from "./components/FactoryView";
import Tabs from "./components/Tabs";
import TabletopView from "./components/TabletopView";
import WorkspaceRail from "./components/WorkspaceRail";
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
      <WorkspaceRail activeRoute="co-factory" />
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
