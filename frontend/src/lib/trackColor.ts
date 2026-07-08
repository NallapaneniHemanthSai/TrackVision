// Mirrors the per-ID palette in backend/app/utils/drawing.py. OpenCV draws
// those tuples as BGR, so we reverse each to RGB here to match the colours
// burned into the streamed frames.
const PALETTE: ReadonlyArray<readonly [number, number, number]> = [
  [244, 133, 66],
  [55, 68, 219],
  [0, 180, 244],
  [88, 157, 15],
  [188, 71, 171],
  [193, 172, 0],
  [67, 112, 255],
  [36, 157, 158],
]

export function colorForId(id: number): readonly [number, number, number] {
  const i = ((id % PALETTE.length) + PALETTE.length) % PALETTE.length
  return PALETTE[i]
}
