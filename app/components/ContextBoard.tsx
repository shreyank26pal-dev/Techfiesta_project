"use client";

import {
  useEffect,
  useRef,
  useState,
  type MouseEvent as ReactMouseEvent,
} from "react";
import Card from "./Card";
import { formatBloom } from "../lib/outcomeFormat";
import { computeTileLayout, type TilePosition } from "./tabletopLayout";
import styles from "./ContextBoard.module.css";

export interface BoardDocument {
  id: string;
  kind: "document";
  filename: string;
  ext: string;
  status: "uploading" | "ready" | "error";
  docId?: string;
  destination?: string;
  preview: string;
  error?: string;
}

export interface BoardNote {
  id: string;
  kind: "note";
  body: string;
}

export interface DraftItem {
  id: string;
  text: string;
  co_code?: string;
  locked?: boolean;
}

export interface BoardDraft {
  id: string;
  kind: "draft";
  items: DraftItem[];
  sourceLabel?: string;
}

export type BoardCard = BoardDocument | BoardNote | BoardDraft;

export interface ContextBoardProps {
  cards: BoardCard[];
  savedOutcomes: Array<{ id?: string | null; co_code: string; statement: string; bloom_target_level: string }>;
  savedLoading: boolean;
  onAddNote: () => void;
  onAddDraft: () => void;
  onRemoveCard: (id: string) => void;
  onUpdateNote: (id: string, body: string) => void;
  onUpdateDraft: (id: string, items: DraftItem[]) => void;
  onUploadFiles: (files: File[]) => void;
  onLoadSaved: (draftCardId: string, selected: Array<{ co_code: string; statement: string }>) => void;
}

const PAD = 24;
const GAP = 16;
const ROW_H = 180;
const ACCEPTED_FILES = ".pdf,.txt,.md,.docx,.png,.jpg,.jpeg,.webp";

function savedOutcomeKey(outcome: { id?: string | null; co_code: string }): string {
  return outcome.id || outcome.co_code;
}

function PlusIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M12 5v14" />
      <path d="M5 12h14" />
    </svg>
  );
}

function UploadIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
      <path d="m17 8-5-5-5 5" />
      <path d="M12 3v12" />
    </svg>
  );
}

function MessageIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9h.5a8.5 8.5 0 0 1 8 8v.5Z" />
      <path d="M8 12h.01M12 12h.01M16 12h.01" />
    </svg>
  );
}

function ListIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M8 6h13M8 12h13M8 18h13" />
      <path d="M3.5 6h.01M3.5 12h.01M3.5 18h.01" />
    </svg>
  );
}

function DocIcon({ ext }: { ext: string }) {
  const cls =
    ext === "pdf" || ext === "png" || ext === "jpg" || ext === "jpeg" || ext === "webp"
      ? styles.iconPdf
      : ext === "docx"
        ? styles.iconDocx
        : styles.iconPlain;
  return (
    <svg className={cls} width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5z" />
      <path d="M14 3v5h5" />
    </svg>
  );
}

export default function ContextBoard({
  cards,
  savedOutcomes,
  savedLoading,
  onAddNote,
  onAddDraft,
  onRemoveCard,
  onUpdateNote,
  onUpdateDraft,
  onUploadFiles,
  onLoadSaved,
}: ContextBoardProps) {
  const [width, setWidth] = useState(0);
  const [cursorMenu, setCursorMenu] = useState<{ x: number; y: number } | null>(null);
  const [fabMenuOpen, setFabMenuOpen] = useState(false);
  const [spawns, setSpawns] = useState<Record<string, { x: number; y: number }>>({});
  const [toast, setToast] = useState<string | null>(null);
  const [toastTick, setToastTick] = useState(0);
  const [editingDraft, setEditingDraft] = useState<string | null>(null);
  const [draftText, setDraftText] = useState("");
  const [savedModalFor, setSavedModalFor] = useState<string | null>(null);
  const [savedSelection, setSavedSelection] = useState<Set<string>>(new Set());

  const stageRef = useRef<HTMLDivElement>(null);
  const layerRef = useRef<HTMLDivElement>(null);
  const fabAnchorRef = useRef<HTMLDivElement>(null);
  const fabButtonRef = useRef<HTMLButtonElement>(null);
  const cursorMenuRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const pendingSpawnRef = useRef<{ x: number; y: number } | null>(null);
  const prevIdsRef = useRef<Set<string>>(new Set());
  const prevStatusRef = useRef<Map<string, string>>(new Map());
  const toastTimerRef = useRef<number | null>(null);
  const seenDraftItemIdsRef = useRef<Set<string> | null>(null);

  const showToast = (message: string) => {
    setToast(message);
    setToastTick((tick) => tick + 1);
    if (toastTimerRef.current !== null) {
      window.clearTimeout(toastTimerRef.current);
    }
    toastTimerRef.current = window.setTimeout(() => setToast(null), 3000);
  };

  useEffect(
    () => () => {
      if (toastTimerRef.current !== null) {
        window.clearTimeout(toastTimerRef.current);
      }
    },
    []
  );

  useEffect(() => {
    const el = layerRef.current;
    if (!el) return;
    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        setWidth(entry.contentRect.width);
      }
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  // Close menus on outside click or Escape.
  useEffect(() => {
    if (!cursorMenu && !fabMenuOpen) return;
    const onPointerDown = (event: MouseEvent) => {
      const target = event.target as Node;
      if (cursorMenu && cursorMenuRef.current && !cursorMenuRef.current.contains(target)) {
        pendingSpawnRef.current = null;
        setCursorMenu(null);
      }
      if (fabMenuOpen && fabAnchorRef.current && !fabAnchorRef.current.contains(target)) {
        setFabMenuOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        pendingSpawnRef.current = null;
        setCursorMenu(null);
        setFabMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [cursorMenu, fabMenuOpen]);

  // Close the saved COs modal on Escape.
  useEffect(() => {
    if (savedModalFor === null) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setSavedModalFor(null);
        setSavedSelection(new Set());
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [savedModalFor]);

  // Detect new cards and animate them in from the spawn point.
  useEffect(() => {
    const prev = prevIdsRef.current;
    const next = new Set(cards.map((card) => card.id));
    prevIdsRef.current = next;
    const newCards = cards.filter((card) => !prev.has(card.id));
    if (newCards.length === 0) return;

    let spawn = pendingSpawnRef.current;
    pendingSpawnRef.current = null;
    if (!spawn) {
      const layer = layerRef.current;
      const fab = fabButtonRef.current;
      if (layer && fab) {
        const layerRect = layer.getBoundingClientRect();
        const fabRect = fab.getBoundingClientRect();
        spawn = {
          x: fabRect.left + fabRect.width / 2 - layerRect.left,
          y: fabRect.top + fabRect.height / 2 - layerRect.top,
        };
      }
    }
    if (!spawn) return;
    const point = spawn;
    setSpawns((current) => ({
      ...current,
      [newCards[0].id]: point,
    }));
  }, [cards]);

  // Drop spawn overrides after two frames so tiles animate into their slot.
  useEffect(() => {
    if (Object.keys(spawns).length === 0) return;
    let innerFrame = 0;
    const outerFrame = requestAnimationFrame(() => {
      innerFrame = requestAnimationFrame(() => setSpawns({}));
    });
    return () => {
      cancelAnimationFrame(outerFrame);
      if (innerFrame !== 0) cancelAnimationFrame(innerFrame);
    };
  }, [spawns]);

  // Toast on upload completion/failure.
  useEffect(() => {
    const previous = prevStatusRef.current;
    const next = new Map<string, string>();
    for (const card of cards) {
      if (card.kind !== "document") continue;
      next.set(card.id, card.status);
      const before = previous.get(card.id);
      if (before === "uploading" && card.status === "ready") {
        showToast(`Uploaded ${card.filename}`);
      } else if (before === "uploading" && card.status === "error") {
        showToast("Upload failed");
      }
    }
    prevStatusRef.current = next;
  }, [cards]);

  // Start editing draft items appended after mount (FAB / cursor-menu path).
  // Locked items (imported saved COs) are marked seen but never auto-edited.
  useEffect(() => {
    const seen = seenDraftItemIdsRef.current;
    const nextSeen = new Set<string>();
    let freshUnlocked: DraftItem | null = null;
    for (const card of cards) {
      if (card.kind !== "draft") continue;
      for (const item of card.items) {
        nextSeen.add(item.id);
        if (seen !== null && !seen.has(item.id) && !item.locked && freshUnlocked === null) {
          freshUnlocked = item;
        }
      }
    }
    seenDraftItemIdsRef.current = nextSeen;
    if (seen !== null && freshUnlocked) {
      setEditingDraft(freshUnlocked.id);
      setDraftText(freshUnlocked.text);
    }
  }, [cards]);

  const handleCanvasClick = (event: ReactMouseEvent<HTMLElement>) => {
    if ((event.target as HTMLElement).closest("[data-card-tile]")) return;
    const stage = stageRef.current;
    if (!stage) return;
    setFabMenuOpen(false);
    const stageRect = stage.getBoundingClientRect();
    setCursorMenu({
      x: Math.max(8, Math.min(event.clientX - stageRect.left, stageRect.width - 190)),
      y: Math.max(8, Math.min(event.clientY - stageRect.top, stageRect.height - 130)),
    });
    const layer = layerRef.current;
    if (layer) {
      const layerRect = layer.getBoundingClientRect();
      pendingSpawnRef.current = {
        x: event.clientX - layerRect.left,
        y: event.clientY - layerRect.top,
      };
    }
  };

  const openFilePicker = () => {
    setFabMenuOpen(false);
    setCursorMenu(null);
    fileInputRef.current?.click();
  };

  const handleFilesSelected = (event: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (files.length > 0) onUploadFiles(files);
  };

  const addNote = () => {
    const layer = layerRef.current;
    const fab = fabButtonRef.current;
    if (layer && fab) {
      const layerRect = layer.getBoundingClientRect();
      const fabRect = fab.getBoundingClientRect();
      pendingSpawnRef.current = {
        x: fabRect.left + fabRect.width / 2 - layerRect.left,
        y: fabRect.top + fabRect.height / 2 - layerRect.top,
      };
    }
    onAddNote();
    setFabMenuOpen(false);
    setCursorMenu(null);
  };

  const addDraft = () => {
    const layer = layerRef.current;
    const fab = fabButtonRef.current;
    if (layer && fab) {
      const layerRect = layer.getBoundingClientRect();
      const fabRect = fab.getBoundingClientRect();
      pendingSpawnRef.current = {
        x: fabRect.left + fabRect.width / 2 - layerRect.left,
        y: fabRect.top + fabRect.height / 2 - layerRect.top,
      };
    }
    onAddDraft();
    setFabMenuOpen(false);
    setCursorMenu(null);
  };

  const measured = width > 0;
  const cols = width > 900 ? 3 : width > 600 ? 2 : 1;
  const layoutCards = cards.map((card) => {
    if (card.kind === "draft") {
      return {
        id: card.id,
        type: "outcomes" as const,
        title: "",
        body: "",
        colSpan: 2,
        rowSpan: Math.max(1, Math.ceil((102 + card.items.length * 68) / ROW_H)),
      };
    }
    return {
      id: card.id,
      type: card.kind === "document" ? ("pdf" as const) : ("textbox" as const),
      title: "",
      body: "",
      colSpan: 1,
      rowSpan: 1,
    };
  });

  const layout: { positions: TilePosition[]; height: number } = measured
    ? computeTileLayout(layoutCards, {
        cols,
        pad: PAD,
        gap: GAP,
        rowHeight: ROW_H,
        width,
      })
    : { positions: [], height: 0 };
  const cardById = new Map(cards.map((card) => [card.id, card]));

  const renderCard = (card: BoardCard) => {
    if (card.kind === "document") {
      const isRich = ["pdf", "docx", "png", "jpg", "jpeg", "webp"].includes(card.ext);
      return (
        <Card
          as="article"
          variant={isRich ? "aurora-top" : "elevated"}
          className={styles.docCard}
        >
          <header className={styles.docHeader}>
            <DocIcon ext={card.ext} />
            <h3 className={`type-title-md ${styles.docTitle}`}>{card.filename}</h3>
            <button
              type="button"
              className={styles.removeButton}
              aria-label={`Remove ${card.filename}`}
              onClick={() => onRemoveCard(card.id)}
            >
              ×
            </button>
          </header>
          {card.status === "error" ? (
            <p className={`type-body-md ${styles.docError}`}>
              {card.error ?? "Upload failed"}
            </p>
          ) : (
            <p className={`type-body-md ${styles.docBody}`}>
              {card.preview || "Uploading…"}
            </p>
          )}
        </Card>
      );
    }

    if (card.kind === "note") {
      return (
        <Card as="article" variant="elevated" className={styles.docCard}>
          <header className={styles.docHeader}>
            <MessageIcon />
            <h3 className={`type-title-md ${styles.docTitle}`}>Context</h3>
            <button
              type="button"
              className={styles.removeButton}
              aria-label="Remove context note"
              onClick={() => onRemoveCard(card.id)}
            >
              ×
            </button>
          </header>
          <textarea
            className={`type-body-md ${styles.textboxArea}`}
            aria-label="Context note"
            placeholder="Write a note…"
            value={card.body}
            onChange={(event) => onUpdateNote(card.id, event.target.value)}
          />
        </Card>
      );
    }

    return (
      <Card as="article" variant="aurora-bottom" className={styles.tileCard}>
        <header className={styles.draftsHeader}>
          <h2 className="type-headline-md">Selected COs</h2>
          <div className={styles.draftHeaderActions}>
            <button
              type="button"
              className={styles.addButton}
              aria-label="Add draft CO"
              onClick={() => {
                const newId = `draft-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
                onUpdateDraft(card.id, [...card.items, { id: newId, text: "" }]);
                setEditingDraft(newId);
                setDraftText("");
              }}
            >
              <span>+ Draft</span>
            </button>
            <button
              type="button"
              className={styles.savedButton}
              disabled={savedOutcomes.length === 0 || savedLoading}
              onClick={() => {
                setSavedSelection(new Set());
                setSavedModalFor(card.id);
              }}
            >
              {savedLoading ? "…" : "+ Saved"}
            </button>
          </div>
        </header>
        <ul className={styles.draftsList}>
          {card.items.length === 0 ? (
            <li className={styles.draftsEmpty}>No selected COs yet</li>
          ) : (
            card.items.map((item, index) => (
              <li key={item.id} className={styles.draftItem}>
                {editingDraft === item.id && !item.locked ? (
                  <div className={styles.draftEditForm}>
                    <textarea
                      className={`type-body-md ${styles.draftEditArea}`}
                      aria-label="Draft text"
                      value={draftText}
                      onChange={(event) => setDraftText(event.target.value)}
                    />
                    <div className={styles.draftEditActions}>
                      <button
                        type="button"
                        className={styles.draftCancelButton}
                        onClick={() => setEditingDraft(null)}
                      >
                        Cancel
                      </button>
                      <button
                        type="button"
                        className={styles.draftSaveButton}
                        onClick={() => {
                          const text = draftText.trim();
                          if (text) {
                            onUpdateDraft(
                              card.id,
                              card.items.map((row) =>
                                row.id === item.id ? { ...row, text, locked: true } : row
                              )
                            );
                          }
                          setEditingDraft(null);
                        }}
                      >
                        Save
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    {item.co_code && (
                      <span className={styles.coPill}>{item.co_code}</span>
                    )}
                    <span className={`type-body-md ${styles.draftText}`}>
                      {item.text || "Untitled"}
                    </span>
                    <div className={styles.draftActions}>
                      {!item.locked && (
                        <button
                          type="button"
                          className={styles.iconButton}
                          aria-label={`Edit draft ${index + 1}`}
                          onClick={() => {
                            setEditingDraft(item.id);
                            setDraftText(item.text);
                          }}
                        >
                          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                            <path d="M17 3a2.85 2.85 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z" />
                          </svg>
                        </button>
                      )}
                      <button
                        type="button"
                        className={styles.miniRemove}
                        aria-label={`Remove draft ${index + 1}`}
                        onClick={() =>
                          onUpdateDraft(
                            card.id,
                            card.items.filter((row) => row.id !== item.id)
                          )
                        }
                      >
                        ×
                      </button>
                    </div>
                  </>
                )}
              </li>
            ))
          )}
        </ul>
      </Card>
    );
  };

  return (
    <div ref={stageRef} className={styles.stage}>
      <section
        aria-label="Context board"
        className={`fixed-canvas-grid ${styles.canvas}`}
        onClick={handleCanvasClick}
      >
        <div
          ref={layerRef}
          className={styles.layer}
          style={measured ? { height: layout.height } : undefined}
        >
          {cards.length === 0 && (
            <p className={styles.emptyHint}>Click to add</p>
          )}
          {measured &&
            layout.positions.map((pos) => {
              const card = cardById.get(pos.id);
              if (!card) return null;
              const spawn = spawns[pos.id];
              return (
                <div
                  key={pos.id}
                  data-card-tile
                  className={styles.tile}
                  style={
                    spawn
                      ? {
                          left: Math.max(8, Math.min(spawn.x, Math.max(8, width - pos.w - 8))),
                          top: Math.max(8, Math.min(spawn.y, Math.max(8, layout.height - pos.h - 8))),
                          width: Math.max(0, pos.w),
                          height: pos.h,
                          transition: "none",
                        }
                      : {
                          left: pos.x,
                          top: pos.y,
                          width: Math.max(0, pos.w),
                          height: pos.h,
                        }
                  }
                >
                  {renderCard(card)}
                </div>
              );
            })}
        </div>

        {cursorMenu && (
          <div
            ref={cursorMenuRef}
            className={`${styles.fabMenu} ${styles.cursorMenu}`}
            style={{ left: cursorMenu.x, top: cursorMenu.y }}
          >
            <button type="button" className={styles.menuOption} onClick={openFilePicker}>
              <UploadIcon />
              <span>Upload files</span>
            </button>
            <button type="button" className={styles.menuOption} onClick={addNote}>
              <MessageIcon />
              <span>Context</span>
            </button>
            <button type="button" className={styles.menuOption} onClick={addDraft}>
              <ListIcon />
              <span>Selected COs</span>
            </button>
          </div>
        )}

        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept={ACCEPTED_FILES}
          className={styles.hiddenInput}
          onChange={handleFilesSelected}
          aria-hidden="true"
          tabIndex={-1}
        />

        <div className={styles.fabAnchor} ref={fabAnchorRef}>
          <button
            type="button"
            ref={fabButtonRef}
            className={`${styles.fabButton}${fabMenuOpen ? ` ${styles.fabButtonOpen}` : ""}`}
            aria-label="Add context"
            aria-expanded={fabMenuOpen}
            onClick={() => {
              setCursorMenu(null);
              setFabMenuOpen((open) => !open);
            }}
          >
            <PlusIcon />
            <span>Add context</span>
          </button>
          {fabMenuOpen && (
            <div className={styles.fabMenu}>
              <button type="button" className={styles.menuOption} onClick={openFilePicker}>
                <UploadIcon />
                <span>Upload files</span>
              </button>
              <button type="button" className={styles.menuOption} onClick={addNote}>
                <MessageIcon />
                <span>Context</span>
              </button>
              <button type="button" className={styles.menuOption} onClick={addDraft}>
                <ListIcon />
                <span>Selected COs</span>
              </button>
            </div>
          )}
        </div>

        {toast && (
          <div key={toastTick} className={styles.toast} role="status" aria-live="polite">
            {toast}
          </div>
        )}
      </section>

      {savedModalFor !== null && (
        <div
          className={styles.savedModalOverlay}
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) {
              setSavedModalFor(null);
              setSavedSelection(new Set());
            }
          }}
        >
          <div
            className={styles.savedModal}
            role="dialog"
            aria-modal="true"
            aria-label="Import saved COs"
          >
            <div className={styles.savedModalHeader}>
              <h2 className={styles.savedModalTitle}>Import saved COs</h2>
            </div>
            <div className={styles.savedModalList}>
              {savedOutcomes.map((outcome) => {
                const key = savedOutcomeKey(outcome);
                return (
                  <label key={key} className={styles.savedModalRow}>
                    <input
                      type="checkbox"
                      checked={savedSelection.has(key)}
                      onChange={(e) => {
                        const next = new Set(savedSelection);
                        if (e.target.checked) next.add(key);
                        else next.delete(key);
                        setSavedSelection(next);
                      }}
                    />
                    <span className={styles.savedModalText}>
                      <span className={styles.savedModalCode}>{outcome.co_code}</span>
                      <span className={styles.savedModalStatement}>{outcome.statement}</span>
                      <span className={styles.savedModalBloom}>
                        {formatBloom(outcome.bloom_target_level)}
                      </span>
                    </span>
                  </label>
                );
              })}
            </div>
            <div className={styles.savedModalFooter}>
              <button
                type="button"
                className={styles.savedModalCancel}
                onClick={() => {
                  setSavedModalFor(null);
                  setSavedSelection(new Set());
                }}
              >
                Cancel
              </button>
              <button
                type="button"
                className={styles.savedModalImport}
                disabled={savedSelection.size === 0}
                onClick={() => {
                  const selected = savedOutcomes
                    .filter((o) => savedSelection.has(savedOutcomeKey(o)))
                    .map((o) => ({ co_code: o.co_code, statement: o.statement }));
                  if (savedModalFor) onLoadSaved(savedModalFor, selected);
                  setSavedModalFor(null);
                  setSavedSelection(new Set());
                }}
              >
                Import selected
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
