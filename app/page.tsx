"use client";

import { useState } from "react";
import GeneratorView from "./components/GeneratorView";
import SavedOutcomesView from "./components/SavedOutcomesView";
import Tabs from "./components/Tabs";
import WorkspaceRail from "./components/WorkspaceRail";
import { useCourses } from "./lib/useCourses";
import styles from "./page.module.css";

const WORKSPACE_TABS = [
  { value: "generator", label: "Generator" },
  { value: "saved", label: "Saved COs" },
];

export default function Home() {
  const [tab, setTab] = useState("generator");
  const { courseId, offline } = useCourses();

  return (
    <div className={`${styles.shell} page-canvas-bg`}>
      <WorkspaceRail activeRoute="co-factory" />
      <main className={styles.main}>
        <div className={styles.tabsRow}>
          <Tabs
            items={WORKSPACE_TABS}
            value={tab}
            defaultValue="generator"
            ariaLabel="CO Factory workspace"
            onValueChange={setTab}
          />
        </div>
        {tab === "generator" ? (
          <GeneratorView key={courseId} courseId={courseId} offline={offline} />
        ) : (
          <SavedOutcomesView
            key={courseId}
            courseId={courseId}
            offline={offline}
            onOpenGenerator={() => setTab("generator")}
          />
        )}
      </main>
    </div>
  );
}
