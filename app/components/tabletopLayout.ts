export type CardType = "outcomes" | "pdf" | "txt" | "md" | "docx" | "textbox";

export interface CardItem {
  id: string;
  type: CardType;
  title: string;
  body: string;
  colSpan: number;
  rowSpan: number;
}

export interface TileMetrics {
  cols: number;
  pad: number;
  gap: number;
  rowHeight: number;
  width: number;
}

export interface TilePosition {
  id: string;
  x: number;
  y: number;
  w: number;
  h: number;
}

/**
 * Dense row-major packing: for each card in array order, find the first free
 * grid rectangle (colSpan clamped to the column count), mark it occupied and
 * derive pixel geometry from pad/gap/rowHeight/cellWidth.
 */
export function computeTileLayout(
  cards: CardItem[],
  m: TileMetrics
): { positions: TilePosition[]; height: number } {
  const cols = Math.max(1, m.cols);
  const cellWidth = (m.width - 2 * m.pad - (cols - 1) * m.gap) / cols;

  // occupied[r][c] === true means the grid cell is taken.
  const occupied: boolean[][] = [];
  const isOccupied = (r: number, c: number): boolean =>
    r < occupied.length && Boolean(occupied[r][c]);

  const positions: TilePosition[] = [];
  let rows = 0;

  for (const card of cards) {
    const colSpan = Math.max(1, Math.min(card.colSpan, cols));
    const rowSpan = Math.max(1, card.rowSpan);

    // Scan row-major for the first rectangle that fits.
    let row = 0;
    let col = 0;
    let placed = false;
    while (!placed) {
      for (let c = 0; c + colSpan <= cols; c++) {
        let free = true;
        for (let r = row; r < row + rowSpan && free; r++) {
          for (let k = c; k < c + colSpan; k++) {
            if (isOccupied(r, k)) {
              free = false;
              break;
            }
          }
        }
        if (free) {
          col = c;
          placed = true;
          break;
        }
      }
      if (!placed) row++;
    }

    for (let r = row; r < row + rowSpan; r++) {
      while (occupied.length <= r) occupied.push([]);
      for (let c = col; c < col + colSpan; c++) {
        occupied[r][c] = true;
      }
    }

    rows = Math.max(rows, row + rowSpan);

    positions.push({
      id: card.id,
      x: m.pad + col * (cellWidth + m.gap),
      y: m.pad + row * (m.rowHeight + m.gap),
      w: colSpan * cellWidth + (colSpan - 1) * m.gap,
      h: rowSpan * m.rowHeight + (rowSpan - 1) * m.gap,
    });
  }

  const height = 2 * m.pad + rows * m.rowHeight + Math.max(0, rows - 1) * m.gap;

  return { positions, height };
}