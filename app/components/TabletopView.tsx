"use client";

import {
  useEffect,
  useRef,
  useState,
  type MouseEvent as ReactMouseEvent,
} from "react";
import Card from "./Card";
import type { CourseOutcome } from "../data/outcomes";
import { DEFAULT_COURSE_ID, uploadObeDocument } from "../lib/obeApi";
import {
  computeTileLayout,
  type CardItem,
  type CardType,
  type TilePosition,
} from "./tabletopLayout";
import styles from "./TabletopView.module.css";

const PAD = 24;
const GAP = 16;
const ROW_H = 180;

const DEFAULT_CARDS: CardItem[] = [
  {
    id: "outcomes",
    type: "outcomes",
    title: "Base",
    body: "",
    colSpan: 1,
    rowSpan: 2,
  },
];

interface Draft {
  id: string;
  text: string;
}

export type AddableCardType = Exclude<CardType, "outcomes">;

export interface CardTemplate {
  title: string;
  body: string;
}

export const CARD_TEMPLATES: Record<AddableCardType, CardTemplate> = {
  pdf: {
    title: "Department Rubric Notes.pdf",
    body: "4-point analytical writing criteria from faculty committee.",
  },
  docx: {
    title: "Fall Syllabus Draft.docx",
    body: "Course schedule, weekly readings, and 3 unaligned objectives.",
  },
  txt: {
    title: "Course Context Notes.txt",
    body: "Academic Rhetoric & Inquiry — 4 active outcomes loaded.",
  },
  md: {
    title: "Alignment Notes.md",
    body: "AAC&U VALUE rubrics and Bloom's taxonomy mapping.",
  },
  textbox: { title: "Context", body: "" },
};

function cardIconColor(type: CardType): string {
  if (type === "pdf") return styles.iconPdf;
  if (type === "docx") return styles.iconDocx;
  return styles.iconPlain;
}

/** Shared inline SVG for tile icons; glyph and color vary by card type. */
function CardTileIcon({ type }: { type: CardType }) {
  return (
    <svg
      className={cardIconColor(type)}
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
      {type === "textbox" ? (
        <MessageBubbleGlyph />
      ) : (
        <>
          <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5z" />
          <path d="M14 3v5h5" />
        </>
      )}
    </svg>
  );
}

export interface TabletopViewProps {
  outcomes: CourseOutcome[];
  courseId?: string;
  onInputsChange?: (inputs: {
    docIds: string[];
    contextNotes: string[];
    drafts: string[];
  }) => void;
}

/** Inline SVG plus icon for the Base card's "Add to base" button. */
function PlusIcon() {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M12 5v14" />
      <path d="M5 12h14" />
    </svg>
  );
}

/** Inline SVG pen icon for the draft edit button. */
function PenIcon() {
  return (
    <svg
      width="13"
      height="13"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M17 3a2.85 2.85 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z" />
    </svg>
  );
}

/** Inline SVG upload icon for the canvas FAB's "Upload files" option. */
function UploadIcon() {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
      <path d="m17 8-5-5-5 5" />
      <path d="M12 3v12" />
    </svg>
  );
}

/** Rounded speech-bubble glyph (bubble with three dots) shared by the
 * context-card menu icon and tile icon. */
function MessageBubbleGlyph() {
  return (
    <>
      <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
      <path d="M8 11.5h.01" />
      <path d="M11.5 11.5h.01" />
      <path d="M15 11.5h.01" />
    </>
  );
}

/** Inline SVG message icon for the canvas menus' "Context" option. */
function MessageIcon() {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <MessageBubbleGlyph />
    </svg>
  );
}

/** File extensions accepted by the canvas "Upload files" option. */
const UPLOAD_EXTENSIONS: Record<string, AddableCardType> = {
  pdf: "pdf",
  txt: "txt",
  md: "md",
  docx: "docx",
  png: "pdf",
  jpg: "pdf",
  jpeg: "pdf",
  webp: "pdf",
};

export default function TabletopView({
  outcomes,
  courseId = DEFAULT_COURSE_ID,
  onInputsChange,
}: TabletopViewProps) {
  const [cards, setCards] = useState<CardItem[]>(DEFAULT_CARDS);
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [menuOpen, setMenuOpen] = useState(false);
  const [newDraftText, setNewDraftText] = useState("");
  const [editingDraftId, setEditingDraftId] = useState<string | null>(null);
  const [editText, setEditText] = useState("");
  const [fabMenuOpen, setFabMenuOpen] = useState(false);
  const [cursorMenu, setCursorMenu] = useState<{ x: number; y: number } | null>(
    null
  );
  const [spawns, setSpawns] = useState<Record<string, { x: number; y: number }>>(
    {}
  );
  const [toast, setToast] = useState<string | null>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const layerRef = useRef<HTMLDivElement>(null);
  const menuAnchorRef = useRef<HTMLDivElement>(null);
  const fabAnchorRef = useRef<HTMLDivElement>(null);
  const fabButtonRef = useRef<HTMLButtonElement>(null);
  const cursorMenuRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const pendingSpawnRef = useRef<{ x: number; y: number } | null>(null);
  const draftIdRef = useRef(0);
  const cardIdRef = useRef(0);
  const toastTimerRef = useRef<number | null>(null);
  const [width, setWidth] = useState(0);
  const [docIdMap, setDocIdMap] = useState<Record<string, string>>({});

  useEffect(() => {
    if (!onInputsChange) return;
    const docIds = cards
      .map((c) => docIdMap[c.id])
      .filter((id): id is string => Boolean(id));
    const contextNotes = cards
      .filter((c) => c.type === "textbox" && c.body.trim().length > 0)
      .map((c) => c.body.trim());
    const draftTexts = drafts
      .map((d) => d.text.trim())
      .filter((t) => t.length > 0);
    onInputsChange({ docIds, contextNotes, drafts: draftTexts });
  }, [cards, drafts, docIdMap, onInputsChange]);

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

  // Prompt before refresh/close while the tabletop is mounted (the whole
  // session) so unsaved table work isn't lost.
  useEffect(() => {
    const onBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => {
      window.removeEventListener("beforeunload", onBeforeUnload);
    };
  }, []);

  // Close the drafts menu on outside click or Escape.
  useEffect(() => {
    if (!menuOpen) return;
    const onPointerDown = (event: MouseEvent) => {
      const anchor = menuAnchorRef.current;
      if (anchor && !anchor.contains(event.target as Node)) {
        setMenuOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMenuOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [menuOpen]);

  // Close the canvas FAB menu on outside click or Escape.
  useEffect(() => {
    if (!fabMenuOpen) return;
    const onPointerDown = (event: MouseEvent) => {
      const anchor = fabAnchorRef.current;
      if (anchor && !anchor.contains(event.target as Node)) {
        setFabMenuOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setFabMenuOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [fabMenuOpen]);

  // Close the cursor menu on outside click or Escape. Dropping the pending
  // spawn point too keeps a stale canvas click from attaching to a later
  // addition made through another menu.
  useEffect(() => {
    if (!cursorMenu) return;
    const onPointerDown = (event: MouseEvent) => {
      const anchor = cursorMenuRef.current;
      if (anchor && !anchor.contains(event.target as Node)) {
        pendingSpawnRef.current = null;
        setCursorMenu(null);
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        pendingSpawnRef.current = null;
        setCursorMenu(null);
      }
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [cursorMenu]);

  // Clear any pending toast auto-dismiss timer on unmount.
  useEffect(
    () => () => {
      if (toastTimerRef.current !== null) {
        window.clearTimeout(toastTimerRef.current);
      }
    },
    []
  );

  // Two frames after spawn overrides are set, drop them so the tiles'
  // left/top transition animates from the spawn point to the tiled
  // position. Waiting for the spawn frame to commit guarantees the
  // transition has a starting position to animate from.
  useEffect(() => {
    if (Object.keys(spawns).length === 0) return;
    let innerFrame = 0;
    const outerFrame = requestAnimationFrame(() => {
      innerFrame = requestAnimationFrame(() => {
        setSpawns({});
      });
    });
    return () => {
      cancelAnimationFrame(outerFrame);
      if (innerFrame !== 0) cancelAnimationFrame(innerFrame);
    };
  }, [spawns]);

  const nextDraftId = () => {
    draftIdRef.current += 1;
    return `draft-${draftIdRef.current}`;
  };

  // crypto.randomUUID when available; a counter ref otherwise.
  const nextCardId = () => {
    if (
      typeof crypto !== "undefined" &&
      typeof crypto.randomUUID === "function"
    ) {
      return crypto.randomUUID();
    }
    cardIdRef.current += 1;
    return `card-${cardIdRef.current}`;
  };

  const showToast = (message: string) => {
    setToast(message);
    if (toastTimerRef.current !== null) {
      window.clearTimeout(toastTimerRef.current);
    }
    toastTimerRef.current = window.setTimeout(() => setToast(null), 3500);
  };

  // The spawn point for the next added card: the pending canvas click
  // coordinates when a cursor menu opened them, otherwise the FAB
  // button's center relative to the layer. Clears pendingSpawnRef so the
  // point is consumed exactly once.
  const consumeSpawnPoint = () => {
    const pending = pendingSpawnRef.current;
    pendingSpawnRef.current = null;
    if (pending) return pending;
    const layer = layerRef.current;
    const fabButton = fabButtonRef.current;
    if (!layer || !fabButton) return null;
    const layerRect = layer.getBoundingClientRect();
    const fabRect = fabButton.getBoundingClientRect();
    return {
      x: fabRect.left + fabRect.width / 2 - layerRect.left,
      y: fabRect.top + fabRect.height / 2 - layerRect.top,
    };
  };

  // New cards go right after the Base card (index 1) so dense tiling packs
  // them beside Base and existing cards shift automatically. The first new
  // card mounts at the spawn point and transitions to its tiled position;
  // a useEffect drops the spawn override two frames later.
  const insertCardsAfterBase = (newCards: CardItem[]) => {
    if (newCards.length === 0) return;
    setCards((prev) => [...prev.slice(0, 1), ...newCards, ...prev.slice(1)]);
    const spawn = consumeSpawnPoint();
    if (spawn) {
      const firstId = newCards[0].id;
      setSpawns((prev) => ({ ...prev, [firstId]: spawn }));
    }
  };

  // Canvas click opens the context menu at the cursor; clicks on tiles are
  // ignored so card controls keep working.
  const handleCanvasClick = (event: ReactMouseEvent<HTMLElement>) => {
    if ((event.target as HTMLElement).closest("[data-card-tile]")) return;
    const stage = stageRef.current;
    if (!stage) return;
    setMenuOpen(false);
    setFabMenuOpen(false);
    const stageRect = stage.getBoundingClientRect();
    setCursorMenu({
      x: Math.max(
        8,
        Math.min(event.clientX - stageRect.left, stageRect.width - 200)
      ),
      y: Math.max(
        8,
        Math.min(event.clientY - stageRect.top, stageRect.height - 120)
      ),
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

  const handleFilesSelected = async () => {
    const input = fileInputRef.current;
    if (!input) return;
    const files = Array.from(input.files ?? []);
    // Reset so the same file can be picked again.
    input.value = "";
    const newCards: CardItem[] = [];
    const uploadedEntries: Array<{ cardId: string; file: File }> = [];
    let invalidMessage: string | null = null;
    for (const file of files) {
      const dot = file.name.lastIndexOf(".");
      const ext = (dot >= 0 ? file.name.slice(dot + 1) : file.name).toLowerCase();
      const type = UPLOAD_EXTENSIONS[ext];
      if (type) {
        const cardId = nextCardId();
        newCards.push({
          id: cardId,
          type,
          title: file.name,
          body: `Uploading ${ext.toUpperCase()} document...`,
          colSpan: 1,
          rowSpan: 1,
        });
        uploadedEntries.push({ cardId, file });
      } else if (invalidMessage === null) {
        const label = dot >= 0 ? `.${ext}` : file.name;
        invalidMessage = `Unsupported file type: ${label} — use PDF, TXT, MD, DOCX, or PNG/JPG.`;
      }
    }
    insertCardsAfterBase(newCards);
    if (invalidMessage) showToast(invalidMessage);

    for (const { cardId, file } of uploadedEntries) {
      try {
        const uploaded = await uploadObeDocument(courseId, file, "AUTO");
        setDocIdMap((prev) => ({ ...prev, [cardId]: uploaded.id }));
        const preview = uploaded.text_preview
          ? uploaded.text_preview.slice(0, 140)
          : `Parsed ${uploaded.source_extension.toUpperCase()} (${uploaded.target_destination})`;
        setCards((prev) =>
          prev.map((c) =>
            c.id === cardId
              ? {
                  ...c,
                  body: `${preview} [${uploaded.target_destination} · LLM: ${uploaded.recommended_llm ?? "qwen"}]`,
                }
              : c
          )
        );
        showToast(
          `Routed ${uploaded.original_filename} → ${uploaded.target_destination} (${uploaded.recommended_llm ?? "qwen"})`
        );
      } catch (err) {
        setCards((prev) =>
          prev.map((c) =>
            c.id === cardId
              ? {
                  ...c,
                  body: `Local card (backend offline: ${err instanceof Error ? err.message : "upload error"})`,
                }
              : c
          )
        );
      }
    }
  };

  const openFilePicker = () => {
    setFabMenuOpen(false);
    setCursorMenu(null);
    fileInputRef.current?.click();
  };

  const addTextboxCard = () => {
    insertCardsAfterBase([
      {
        id: nextCardId(),
        type: "textbox",
        title: "Context",
        body: "",
        colSpan: 1,
        rowSpan: 1,
      },
    ]);
    setFabMenuOpen(false);
    setCursorMenu(null);
  };

  const addDraftFromOutcome = (outcome: CourseOutcome) => {
    setDrafts((prev) => [
      ...prev,
      {
        id: nextDraftId(),
        text: outcome.statement,
      },
    ]);
    setMenuOpen(false);
  };

  const addNewDraft = () => {
    const text = newDraftText.trim();
    if (!text) return;
    setDrafts((prev) => [...prev, { id: nextDraftId(), text }]);
    setNewDraftText("");
    setMenuOpen(false);
  };

  const startEditingDraft = (draft: Draft) => {
    setEditingDraftId(draft.id);
    setEditText(draft.text);
  };

  const cancelDraftEdit = () => {
    setEditingDraftId(null);
  };

  const saveDraftEdit = () => {
    if (editingDraftId === null) return;
    const id = editingDraftId;
    const text = editText.trim();
    // A blank save is ignored; the draft keeps its current text.
    if (text) {
      setDrafts((prev) =>
        prev.map((draft) => (draft.id === id ? { ...draft, text } : draft))
      );
    }
    setEditingDraftId(null);
  };

  const removeDraft = (id: string) => {
    setDrafts((prev) => prev.filter((draft) => draft.id !== id));
    setEditingDraftId((current) => (current === id ? null : current));
  };

  // The drafts tile grows with its content: header/base ~140px plus ~92px
  // per draft row, rounded up to whole rows (minimum 2).
  const layoutCards = cards.map((card) =>
    card.type === "outcomes"
      ? {
          ...card,
          rowSpan: Math.max(2, Math.ceil((140 + drafts.length * 92) / ROW_H)),
        }
      : card
  );

  // Skip layout until ResizeObserver has measured the layer: a zero-width
  // first paint would yield negative tile widths, and tiles mounting at
  // width 0 would flash through the width transition when the real width
  // arrives. Tiles mount directly at their final size instead.
  const measured = width > 0;
  const cols = width > 900 ? 3 : width > 600 ? 2 : 1;
  const layout: { positions: TilePosition[]; height: number } = measured
    ? computeTileLayout(layoutCards, {
        cols,
        pad: PAD,
        gap: GAP,
        rowHeight: ROW_H,
        width,
      })
    : { positions: [], height: 0 };
  const cardById = new Map(layoutCards.map((card) => [card.id, card]));

  const removeCard = (id: string) => {
    setCards((prev) => prev.filter((card) => card.id !== id));
  };

  const updateCardBody = (id: string, body: string) => {
    setCards((prev) =>
      prev.map((card) => (card.id === id ? { ...card, body } : card))
    );
  };

  const renderTileContent = (card: CardItem) => {
    if (card.type === "outcomes") {
      return (
        <Card
          as="article"
          variant="aurora-bottom"
          className={styles.tileCard}
        >
          <header className={styles.draftsHeader}>
            <h2 className="type-headline-md">Base</h2>
            <div className={styles.menuAnchor} ref={menuAnchorRef}>
              <button
                type="button"
                className={styles.addButton}
                aria-label="Add to base"
                aria-expanded={menuOpen}
                onClick={() => setMenuOpen((open) => !open)}
              >
                <PlusIcon />
                <span>Add</span>
              </button>
              {menuOpen && (
                <div className={styles.draftMenu}>
                  <div className={styles.menuSection}>
                    <h3 className={`type-label-sm ${styles.menuSectionLabel}`}>
                      From bag
                    </h3>
                    {outcomes.map((o) => (
                      <button
                        key={o.id}
                        type="button"
                        className={styles.outcomePickButton}
                        onClick={() => addDraftFromOutcome(o)}
                      >
                        <span
                          className={`type-body-md ${styles.outcomePreview}`}
                        >
                          {o.statement}
                        </span>
                      </button>
                    ))}
                  </div>
                  <div className={styles.menuSection}>
                    <h3 className={`type-label-sm ${styles.menuSectionLabel}`}>
                      New draft
                    </h3>
                    <textarea
                      className={`type-body-md ${styles.newDraftArea}`}
                      aria-label="New draft"
                      placeholder="Write a draft…"
                      value={newDraftText}
                      onChange={(event) => setNewDraftText(event.target.value)}
                    />
                    <button
                      type="button"
                      className={styles.menuAddButton}
                      onClick={addNewDraft}
                    >
                      Add draft
                    </button>
                  </div>
                </div>
              )}
            </div>
          </header>
          <ul className={styles.draftsList}>
            {drafts.length === 0 ? (
              <li className={styles.draftsEmpty}>
                <span className="type-body-md">
                  Add base course outcomes from your bag to improve results, or
                  start off with a prompt.
                </span>
              </li>
            ) : (
              drafts.map((draft) => (
                <li key={draft.id} className={styles.draftItem}>
                  {editingDraftId === draft.id ? (
                    <div className={styles.draftEditForm}>
                      <textarea
                        className={`type-body-md ${styles.draftEditArea}`}
                        aria-label="Draft text"
                        value={editText}
                        onChange={(event) => setEditText(event.target.value)}
                      />
                      <div className={styles.draftEditActions}>
                        <button
                          type="button"
                          className={styles.draftSaveButton}
                          onClick={saveDraftEdit}
                        >
                          Save
                        </button>
                        <button
                          type="button"
                          className={styles.draftCancelButton}
                          onClick={cancelDraftEdit}
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <p className={`type-body-md ${styles.draftText}`}>
                      {draft.text}
                    </p>
                  )}
                  <div className={styles.draftActions}>
                    <button
                      type="button"
                      className={styles.iconButton}
                      aria-label="Edit draft"
                      onClick={() => startEditingDraft(draft)}
                    >
                      <PenIcon />
                    </button>
                    <button
                      type="button"
                      className={styles.removeButton}
                      aria-label="Remove draft"
                      onClick={() => removeDraft(draft.id)}
                    >
                      ×
                    </button>
                  </div>
                </li>
              ))
            )}
          </ul>
        </Card>
      );
    }

    return (
      <Card
        as="article"
        variant={
          card.type === "pdf" || card.type === "docx" ? "aurora-top" : "elevated"
        }
        className={styles.docCard}
      >
        <header className={styles.docHeader}>
          <CardTileIcon type={card.type} />
          <h3 className={`type-title-md ${styles.docTitle}`}>{card.title}</h3>
          <button
            type="button"
            className={styles.removeButton}
            aria-label={`Remove ${card.title}`}
            onClick={() => removeCard(card.id)}
          >
            ×
          </button>
        </header>
        {card.type === "textbox" ? (
          <textarea
            className={`type-body-md ${styles.textboxArea}`}
            aria-label={card.title}
            placeholder="Write a note…"
            value={card.body}
            onChange={(event) => updateCardBody(card.id, event.target.value)}
          />
        ) : (
          <p className={`type-body-md ${styles.docBody}`}>{card.body}</p>
        )}
      </Card>
    );
  };

  return (
    <div ref={stageRef} className={styles.stage}>
      <section
        aria-label="Workspace canvas"
        className={`fixed-canvas-grid ${styles.canvas}`}
        onClick={handleCanvasClick}
      >
        <div
          ref={layerRef}
          className={styles.layer}
          style={measured ? { height: layout.height } : undefined}
        >
          {measured &&
            layout.positions.map((pos) => {
              const card = cardById.get(pos.id);
              if (!card) return null;
              const spawn = spawns[pos.id];
              return (
                <div
                  key={pos.id}
                  data-card-tile
                  className={
                    card.type === "outcomes" && menuOpen
                      ? `${styles.tile} ${styles.tileOpen}`
                      : styles.tile
                  }
                  style={
                    spawn
                      ? {
                          left: Math.max(
                            8,
                            Math.min(
                              spawn.x,
                              Math.max(8, width - pos.w - 8)
                            )
                          ),
                          top: Math.max(
                            8,
                            Math.min(
                              spawn.y,
                              Math.max(8, layout.height - pos.h - 8)
                            )
                          ),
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
                  {renderTileContent(card)}
                </div>
              );
            })}
        </div>
      </section>
      {cursorMenu && (
        <div
          ref={cursorMenuRef}
          className={`${styles.fabMenu} ${styles.cursorMenu}`}
          style={{ left: cursorMenu.x, top: cursorMenu.y }}
        >
          <button
            type="button"
            className={styles.menuOption}
            onClick={openFilePicker}
          >
            <UploadIcon />
            <span>Upload files</span>
          </button>
          <button
            type="button"
            className={styles.menuOption}
            onClick={addTextboxCard}
          >
            <MessageIcon />
            <span>Context</span>
          </button>
        </div>
      )}
      <input
        ref={fileInputRef}
        type="file"
        multiple
        accept=".pdf,.txt,.md,.docx,.png,.jpg,.jpeg,.webp"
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
          aria-label="Add files or context"
          aria-expanded={fabMenuOpen}
          onClick={() => setFabMenuOpen((open) => !open)}
        >
          <PlusIcon />
        </button>
        {fabMenuOpen && (
          <div className={styles.fabMenu}>
            <button
              type="button"
              className={styles.menuOption}
              onClick={openFilePicker}
            >
              <UploadIcon />
              <span>Upload files</span>
            </button>
            <button
              type="button"
              className={styles.menuOption}
              onClick={addTextboxCard}
            >
              <MessageIcon />
              <span>Context</span>
            </button>
          </div>
        )}
      </div>
      {toast && (
        <div className={styles.toast} role="status" aria-live="polite">
          {toast}
        </div>
      )}
    </div>
  );
}