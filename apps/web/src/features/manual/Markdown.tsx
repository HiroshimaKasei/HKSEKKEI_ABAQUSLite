import { Fragment, useMemo, type ReactNode } from 'react'

/** The subset of Markdown that docs/manual uses. */
type Block =
  | { kind: 'heading'; level: number; text: string; id: string }
  | { kind: 'paragraph'; text: string }
  | { kind: 'list'; ordered: boolean; start: number; items: Block[][] }
  | { kind: 'table'; head: string[]; rows: string[][] }
  | { kind: 'quote'; blocks: Block[] }
  | { kind: 'code'; text: string }

export type Section = { id: string; text: string; level: number }

const ITEM = /^(\s*)([-*]|\d+\.)\s+(.*)$/
const ANCHOR = /^<a id="([\w-]+)"><\/a>$/

function cells(line: string) {
  return line.trim().replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map((cell) => cell.trim().replace(/\\\|/g, '|'))
}

function parse(lines: string[], counter = { value: 0 }): Block[] {
  const blocks: Block[] = []
  let anchor = ''
  let at = 0
  while (at < lines.length) {
    const line = lines[at]
    if (!line.trim()) { at++; continue }
    const mark = ANCHOR.exec(line.trim())
    if (mark) { anchor = mark[1]; at++; continue }
    const heading = /^(#{1,5})\s+(.*)$/.exec(line)
    if (heading) {
      blocks.push({ kind: 'heading', level: heading[1].length, text: heading[2], id: anchor || 's' + ++counter.value })
      anchor = ''
      at++
      continue
    }
    if (line.startsWith('```')) {
      const from = ++at
      while (at < lines.length && !lines[at].startsWith('```')) at++
      blocks.push({ kind: 'code', text: lines.slice(from, at).join('\n') })
      at++
      continue
    }
    if (line.startsWith('>')) {
      const from = at
      while (at < lines.length && lines[at].startsWith('>')) at++
      blocks.push({ kind: 'quote', blocks: parse(lines.slice(from, at).map((text) => text.replace(/^>\s?/, '')), counter) })
      continue
    }
    if (line.trim().startsWith('|') && /^\s*\|[\s:|-]+\|\s*$/.test(lines[at + 1] ?? '')) {
      const head = cells(line)
      const rows: string[][] = []
      for (at += 2; at < lines.length && lines[at].trim().startsWith('|'); at++) rows.push(cells(lines[at]))
      blocks.push({ kind: 'table', head, rows })
      continue
    }
    const first = ITEM.exec(line)
    if (first) {
      const ordered = first[2] !== '-' && first[2] !== '*'
      const base = first[1].length
      const items: Block[][] = []
      while (at < lines.length) {
        const item = ITEM.exec(lines[at])
        if (!item || item[1].length !== base || (item[2] !== '-' && item[2] !== '*') !== ordered) break
        const indent = item[0].length - item[3].length
        const body = [item[3]]
        for (at++; at < lines.length; at++) {
          const next = lines[at]
          const depth = next.length - next.trimStart().length
          if (!next.trim()) {
            // A blank line belongs to the item only when an indented line follows.
            const after = lines.slice(at + 1).find((text) => text.trim())
            if (!after || after.length - after.trimStart().length < Math.min(indent, base + 2)) break
            body.push('')
          } else if (depth > base) body.push(next.slice(Math.min(depth, indent)))
          else if (ITEM.test(next) || /^(#|\||>|```|<a id)/.test(next) || !body[body.length - 1]) break
          else body.push(next)
        }
        items.push(parse(body, counter))
        while (at < lines.length && !lines[at].trim() && ITEM.exec(lines[at + 1] ?? '')?.[1].length === base) at++
      }
      blocks.push({ kind: 'list', ordered, start: ordered ? parseInt(first[2], 10) : 1, items })
      continue
    }
    const text = [line.trim()]
    for (at++; at < lines.length; at++) {
      const next = lines[at]
      if (!next.trim() || ITEM.test(next) || /^(#|\||>|```|<a id)/.test(next.trim())) break
      text.push(next.trim())
    }
    blocks.push({ kind: 'paragraph', text: text.reduce((all, part) => all + joint(all, part) + part) })
  }
  return blocks
}

/** Wrapped lines join with a space, except between Japanese characters. */
function joint(before: string, after: string) {
  const wide = /[\u3000-\u30ff\u4e00-\u9fff\uff00-\uffef]/
  return wide.test(before.slice(-1)) || wide.test(after[0]) ? '' : ' '
}

const plain = (text: string) => text.replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/[*`]/g, '')

export function readManual(source: string): { blocks: Block[]; sections: Section[] } {
  // The links under the title lead between files; the viewer has its own.
  const lines = source.replace(/\r\n/g, '\n').split('\n')
  const nav = lines.findIndex((line) => /^\[[^\]]+\]\([^)]+\)( ·|$)/.test(line))
  if (nav > 0 && nav < 4) lines.splice(nav, 1)
  const blocks = parse(lines)
  const sections = blocks.flatMap((block) =>
    block.kind === 'heading' && (block.level === 2 || block.level === 3)
      ? [{ id: block.id, text: plain(block.text), level: block.level }] : [])
  return { blocks, sections }
}

type Links = {
  /** Follows a link to another manual page, or gives an address, or null for plain text. */
  resolve: (target: string) => { page: string; section?: string } | string | null
  image: (target: string) => string
  open: (page: string, section?: string) => void
  enlarge: (address: string, alt: string) => void
}

function inline(text: string, links: Links): ReactNode[] {
  const out: ReactNode[] = []
  const pattern = /!\[([^\]]*)\]\(([^)]+)\)|\[((?:[^\][]|\[[^\]]*\])*)\]\(([^)]+)\)|\*\*((?:[^*]|\*(?!\*))+)\*\*|\*([^*\s](?:[^*]*[^*\s])?)\*|`([^`]+)`/g
  let last = 0
  for (const match of text.matchAll(pattern)) {
    if (match.index > last) out.push(text.slice(last, match.index).replace(/\\([*_|`<])/g, '$1'))
    last = match.index + match[0].length
    const key = match.index
    const [, alt, picture, label, target, bold, slanted, code] = match
    if (picture) {
      const address = links.image(picture)
      out.push(<button key={key} type="button" className="manual-image" onClick={() => links.enlarge(address, alt)}>
        <img src={address} alt={alt} loading="lazy" />
        <span>{alt}</span>
      </button>)
    } else if (target) {
      const found = links.resolve(target)
      const words = inline(label, links)
      out.push(found === null ? <Fragment key={key}>{words}</Fragment>
        : typeof found === 'string'
          ? <a key={key} href={found} {...(found.startsWith('/') ? { download: true } : { target: '_blank', rel: 'noreferrer' })}>{words}</a>
          : <button key={key} type="button" className="link-button" onClick={() => links.open(found.page, found.section)}>{words}</button>)
    } else if (bold) out.push(<strong key={key}>{inline(bold, links)}</strong>)
    else if (slanted) out.push(<em key={key}>{inline(slanted, links)}</em>)
    else out.push(<code key={key}>{code}</code>)
  }
  if (last < text.length) out.push(text.slice(last).replace(/\\([*_|`<])/g, '$1'))
  return out
}

function render(blocks: Block[], links: Links): ReactNode[] {
  return blocks.map((block, index) => {
    switch (block.kind) {
      case 'heading': {
        const Tag = ('h' + block.level) as 'h1'
        return <Tag key={index} id={'manual-' + block.id} data-section={block.id}>{inline(block.text, links)}</Tag>
      }
      case 'paragraph':
        return <p key={index}>{inline(block.text, links)}</p>
      case 'quote':
        return <blockquote key={index}>{render(block.blocks, links)}</blockquote>
      case 'code':
        return <pre key={index}><code>{block.text}</code></pre>
      case 'table':
        return <div key={index} className="manual-table"><table>
          <thead><tr>{block.head.map((cell, at) => <th key={at}>{inline(cell, links)}</th>)}</tr></thead>
          <tbody>{block.rows.map((row, at) => <tr key={at}>{row.map((cell, column) => <td key={column}>{inline(cell, links)}</td>)}</tr>)}</tbody>
        </table></div>
      case 'list': {
        const items = block.items.map((item, at) => {
          const [first, ...rest] = item
          const check = first?.kind === 'paragraph' ? /^\[[ x]\]\s+(.*)$/s.exec(first.text) : null
          return <li key={at} className={check ? 'manual-check' : undefined}>
            {check ? <label><input type="checkbox" /><span>{inline(check[1], links)}</span></label>
              : first?.kind === 'paragraph' ? inline(first.text, links) : first ? render([first], links) : null}
            {render(rest, links)}
          </li>
        })
        return block.ordered ? <ol key={index} start={block.start}>{items}</ol> : <ul key={index}>{items}</ul>
      }
    }
  })
}

export function Markdown({ blocks, links }: { blocks: Block[]; links: Links }) {
  return <>{useMemo(() => render(blocks, links), [blocks, links])}</>
}
