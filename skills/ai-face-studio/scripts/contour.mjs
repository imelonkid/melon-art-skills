// Measure changes of direction in a rendered contour, not a "correct" skull.
// Each sample is the distance from the posterior image edge to the first
// opaque pixel. Empty rows separate disconnected spans. No model units.
export function rearTurns(edge) {
  const top = edge.findIndex(Number.isFinite)
  const end = edge.findLastIndex(Number.isFinite)
  const span = Math.round((end - top + 1) * .08)
  if (span < 3) return []
  const turns = []
  for (let y = top + span; y <= end - span; y++) {
    if (!edge.slice(y - span, y + span + 1).every(Number.isFinite)) continue
    const left = edge[y - span], mid = edge[y], right = edge[y + span]
    turns[y] = (Math.atan2(left - mid, span) + Math.atan2(right - mid, span)) * 180 / Math.PI
  }
  // Rank local bends above the surrounding arc. A broad dome can turn just
  // as far as a lump but it distributes the turn over neighbouring rows.
  const peaks = new Map()
  for (let y = top + 2 * span; y <= end - 2 * span; y++) {
    if ([turns[y - span], turns[y], turns[y + span]].includes(undefined)) continue
    const degrees = turns[y]
    const delta = degrees - (turns[y - span] + turns[y + span]) / 2
    if (degrees * delta <= 0) continue
    const kind = degrees > 0 ? 'out' : 'in'
    const contrast = Math.abs(delta)
    if (contrast > (peaks.get(kind)?.contrast ?? 0)) {
      peaks.set(kind, { kind, y, inset: edge[y], span, degrees, contrast })
    }
  }
  return [...peaks.values()]
}
