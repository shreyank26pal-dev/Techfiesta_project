import Link from "next/link";
import styles from "./WorkspaceRail.module.css";

export interface WorkspaceRailProps {
  activeRoute: "co-factory" | "co-po-mapping";
}

export default function WorkspaceRail({ activeRoute }: WorkspaceRailProps) {
  return (
    <aside aria-label="Workspace navigation" className={styles.nav}>
      <Link href="/" aria-label="Home" className={styles.homeBlip}>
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
      </Link>
      <Link
        href="/"
        aria-current={activeRoute === "co-factory" ? "page" : undefined}
        className={[
          "vertical-blip",
          activeRoute === "co-factory" ? "aurora-top" : "",
          styles.blipLabel,
          activeRoute === "co-factory" ? styles.blipActive : styles.blipInactive,
        ]
          .filter(Boolean)
          .join(" ")}
      >
        CO Factory
      </Link>
      <Link
        href="/co-po-mapping"
        aria-current={activeRoute === "co-po-mapping" ? "page" : undefined}
        className={[
          "vertical-blip",
          activeRoute === "co-po-mapping" ? "aurora-top" : "",
          styles.blipLabel,
          activeRoute === "co-po-mapping"
            ? styles.blipActive
            : styles.blipInactive,
        ]
          .filter(Boolean)
          .join(" ")}
      >
        CO–PO/PSO Matrix
      </Link>
    </aside>
  );
}
