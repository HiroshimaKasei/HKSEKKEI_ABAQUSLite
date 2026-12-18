/**
 * Undo/redo through saved model states.
 *
 * Every saved change is already an immutable revision. This list only remembers
 * which revisions were steps of the work, where the user stands in it, and what
 * each step did. It lives in localStorage, because applying a partition rebuilds
 * the page and a closed window must not lose the way back.
 */
import { useCallback, useEffect, useState } from 'react'
import { request, type Project, type Revision } from '../../api'
import { componentLabel } from './componentLabel'

export type StepKind = 'start' | 'import' | 'partition' | 'delete' | 'disable' | 'enable' | 'geometry' | 'settings'
export type HistoryEntry = { revision: string; kind: StepKind; name?: string; time: number }
export type ModelHistory = { entries: HistoryEntry[]; at: number }

const KEY = 'abaqus-qol.model-history'
const MAX_ENTRIES = 60
const MAX_MODELS = 20

/** What changed between two saved states, in one word and the name it concerns. */
export function describeStep(before: Project, after: Project): { kind: StepKind; name?: string } {
  const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)
  if (before.source.kind !== after.source.kind || before.source.digest !== after.source.digest) return { kind: 'import' }
  const names = (parts: Project['components']) => parts.map(componentLabel).join(', ') || undefined
  const kept = new Set(after.components.map((part) => part.id))
  const lost = before.components.filter((part) => !kept.has(part.id))
  if (lost.length) return { kind: 'delete', name: names(lost) }
  const faces = new Set(after.faces.map((face) => face.id))
  const split = before.faces.filter((face) => !faces.has(face.id))
  if (split.length) return { kind: 'partition', name: split.map((face) => face.name).join(', ') }
  if (!same([before.vertices, before.edges, before.components.length], [after.vertices, after.edges, after.components.length])) {
    return { kind: 'geometry' }
  }
  const was = new Map(before.components.map((part) => [part.id, !!part.disabled]))
  const switched = after.components.filter((part) => was.get(part.id) !== !!part.disabled)
  if (switched.length) return { kind: switched[0].disabled ? 'disable' : 'enable', name: names(switched) }
  return { kind: 'settings' }
}

/** Add a saved state after the current one. A new change ends the redo branch. */
export function addStep(history: ModelHistory, entry: HistoryEntry): ModelHistory {
  const entries = history.entries.slice(0, history.at + 1)
  // Consecutive setting edits are one step: typing saves many times.
  if (entry.kind === 'settings' && entries[entries.length - 1]?.kind === 'settings') entries.pop()
  entries.push(entry)
  const kept = entries.slice(-MAX_ENTRIES)
  return { entries: kept, at: kept.length - 1 }
}

function readAll(): [string, ModelHistory][] {
  try {
    const value = JSON.parse(localStorage.getItem(KEY) ?? '[]')
    return Array.isArray(value) ? value : []
  } catch {
    return []
  }
}
function read(project: string): ModelHistory | null {
  const found = readAll().find(([id]) => id === project)?.[1]
  return found?.entries?.[found.at] ? found : null
}
function write(project: string, history: ModelHistory) {
  try {
    const others = readAll().filter(([id]) => id !== project)
    localStorage.setItem(KEY, JSON.stringify([[project, history], ...others].slice(0, MAX_MODELS)))
  } catch {
    // Without storage the history lasts until the page is rebuilt.
  }
}

// The state a change started from. It must outlive the page rebuild of a partition.
let seen: { id: string; setup: Project } | null = null

export function useModelHistory(rev: Revision, enabled: boolean) {
  const [history, setHistory] = useState<ModelHistory>(() => read(rev.project) ??
    { entries: [{ revision: rev.id, kind: 'start', time: Date.now() }], at: 0 })
  const store = useCallback((next: ModelHistory) => {
    write(rev.project, next)
    setHistory(next)
  }, [rev.project])
  useEffect(() => {
    if (!enabled) return
    let live = true
    async function record() {
      const known = read(rev.project)
      const current = known?.entries[known.at]
      if (!known || !current) {
        store({ entries: [{ revision: rev.id, kind: 'start', time: Date.now() }], at: 0 })
      } else if (current.revision === rev.id) {
        setHistory(known)
      } else {
        let before = seen?.id === current.revision ? seen.setup : null
        try {
          before ??= (await request<Revision>('/api/revisions/' + current.revision)).setup
        } catch {
          // The earlier state is gone, so there is no way back to offer.
        }
        if (!live) return
        store(before
          ? addStep(known, { revision: rev.id, ...describeStep(before, rev.setup), time: Date.now() })
          : { entries: [{ revision: rev.id, kind: 'start', time: Date.now() }], at: 0 })
      }
      seen = { id: rev.id, setup: rev.setup }
    }
    void record()
    return () => { live = false }
  }, [rev.id, rev.project, rev.setup, enabled, store])

  /** Restoring copies an old state to a new revision; the step then names the copy. */
  const moved = useCallback((index: number, revision: string) => {
    const known = read(rev.project) ?? history
    store({
      at: index,
      entries: known.entries.map((entry, i) => i === index ? { ...entry, revision } : entry),
    })
  }, [history, rev.project, store])
  return { history, moved }
}
