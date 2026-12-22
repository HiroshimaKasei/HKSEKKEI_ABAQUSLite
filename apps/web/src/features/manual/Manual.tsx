import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties } from 'react'
import { createPortal } from 'react-dom'
import { BookOpen, ExternalLink, X } from 'lucide-react'
import { go } from '../../api'
import { useI18n, type TranslationKey } from '../../i18n'
import { CHAPTER_IDS, CHAPTERS, MANUAL_EVENT, type Chapter, type ManualTarget } from './chapters'
import { Markdown, readManual } from './Markdown'
import './manual.css'

const texts = new Map<string, Promise<string>>()
function load(language: string, chapter: string) {
  const address = `/api/manual/${language}/${chapter}.md`
  let text = texts.get(address)
  if (!text) {
    text = fetch(address).then((response) => {
      if (!response.ok) throw new Error(String(response.status))
      return response.text()
    })
    text.catch(() => texts.delete(address))
    texts.set(address, text)
  }
  return text
}

const chapterName = (id: string) => ('manual.chapter.' + id) as TranslationKey

/** One chapter with its list of sections, at `target`. */
function ManualChapter({ target, onOpen }: { target: ManualTarget; onOpen: (target: ManualTarget) => void }) {
  const { t, lang: language } = useI18n()
  const [source, setSource] = useState<{ chapter: string; text: string } | null>(null)
  const [failed, setFailed] = useState(false)
  const [large, setLarge] = useState<{ address: string; alt: string } | null>(null)
  const [current, setCurrent] = useState('')
  const body = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let live = true
    setFailed(false)
    load(language, target.chapter)
      .then((text) => { if (live) setSource({ chapter: target.chapter, text }) })
      .catch(() => { if (live) setFailed(true) })
    return () => { live = false }
  }, [language, target.chapter])

  const page = useMemo(() => (source ? readManual(source.text) : null), [source])
  const ready = !!page && source?.chapter === target.chapter

  const show = useCallback((section?: string) => {
    const pane = body.current
    if (!pane) return
    const heading = section ? pane.querySelector<HTMLElement>(`[data-section="${CSS.escape(section)}"]`) : null
    pane.scrollTop = heading ? heading.offsetTop - 8 : 0
    setCurrent(heading ? section! : '')
  }, [])
  useEffect(() => { if (ready) show(target.section) }, [ready, target, show])

  const links = useMemo(() => ({
    resolve: (address: string) => {
      if (/^https?:/.test(address)) return address
      const [file, section] = address.split('#')
      const name = file.split('/').pop()!
      if (/\.(dxf|step)$/.test(name)) return '/api/manual/examples/' + name
      const id = name.replace(/\.md$/, '')
      if (!file) return { page: target.chapter, section }
      return CHAPTER_IDS.includes(id) ? { page: id, section } : null
    },
    image: (address: string) => '/api/manual/' + address.replace(/^(\.\.\/)+/, ''),
    open: (id: string, section?: string) => onOpen({ chapter: id as Chapter, section }),
    enlarge: (address: string, alt: string) => setLarge({ address, alt }),
  }), [onOpen, target.chapter])

  // The section being read, so the list beside the text follows the scrolling.
  const onScroll = () => {
    const pane = body.current
    if (!pane) return
    let found = ''
    for (const heading of pane.querySelectorAll<HTMLElement>('h2[data-section], h3[data-section]')) {
      if (heading.offsetTop - 60 > pane.scrollTop) break
      found = heading.dataset.section!
    }
    setCurrent(found)
  }

  return (
    <div className="manual-chapter">
      <nav className="manual-sections" aria-label={t('manual.contents')}>
        <select aria-label={t('manual.contents')} value={current} onChange={(event) => show(event.target.value)}>
          <option value="">{t('manual.top')}</option>
          {page?.sections.map((section) => (
            <option key={section.id} value={section.id}>{(section.level === 3 ? '\u2003' : '') + section.text}</option>
          ))}
        </select>
        <ul>
          {page?.sections.map((section) => (
            <li key={section.id} className={'level-' + section.level}>
              <button type="button" aria-current={current === section.id || undefined} onClick={() => show(section.id)}>{section.text}</button>
            </li>
          ))}
        </ul>
      </nav>
      <div className="manual-body" ref={body} onScroll={onScroll} tabIndex={0} data-testid="manual-body" data-chapter={ready ? target.chapter : ''} lang={language}>
        {failed ? <p role="alert" className="error-text">{t('manual.failed')}</p>
          : page ? <Markdown blocks={page.blocks} links={links} /> : <p>{t('manual.loading')}</p>}
      </div>
      {large && createPortal(
        <div className="dialog-backdrop manual-large" role="dialog" aria-modal="true" aria-label={large.alt}
          onClick={() => setLarge(null)} onKeyDown={(event) => { if (event.key === 'Escape') { event.stopPropagation(); setLarge(null) } }}>
          <button type="button" className="icon" autoFocus aria-label={t('manual.close')}><X /></button>
          <img src={large.address} alt={large.alt} />
        </div>, document.body)}
    </div>
  )
}

function ChapterSelect({ value, onChange }: { value: string; onChange: (chapter: Chapter) => void }) {
  const { t } = useI18n()
  return (
    <select className="manual-select" aria-label={t('manual.chapter')} value={value} data-testid="manual-chapter"
      onChange={(event) => onChange(event.target.value as Chapter)}>
      {CHAPTERS.map((part) => (
        <optgroup key={part.group} label={t(part.group)}>
          {part.ids.map((id) => <option key={id} value={id}>{t(chapterName(id))}</option>)}
        </optgroup>
      ))}
    </select>
  )
}

/**
 * In the workspace the manual covers the drawing area only, so the steps, the
 * run buttons and the setup panel stay usable while the reader follows along.
 */
function useWorkArea(open: boolean): CSSProperties | undefined {
  const [area, setArea] = useState<CSSProperties>()
  useLayoutEffect(() => {
    if (!open) return
    const measure = () => {
      const card = window.innerWidth > 1100 ? document.querySelector('.workgrid > .canvas-card')?.getBoundingClientRect() : null
      setArea(card?.width ? { top: Math.round(card.top), left: Math.round(card.left), width: 'auto', maxWidth: 'none' } : undefined)
    }
    const later = () => window.setTimeout(measure, 150)
    measure()
    const watch = new ResizeObserver(measure)
    const card = document.querySelector('.workgrid > .canvas-card')
    if (card) watch.observe(card)
    window.addEventListener('resize', measure)
    window.addEventListener('hashchange', later)
    return () => {
      watch.disconnect()
      window.removeEventListener('resize', measure)
      window.removeEventListener('hashchange', later)
    }
  }, [open])
  return area
}

export function ManualDrawer() {
  const { t } = useI18n()
  const [target, setTarget] = useState<ManualTarget | null>(null)
  useEffect(() => {
    const open = (event: Event) => setTarget((event as CustomEvent<ManualTarget>).detail)
    // The full page shows the same text, so the panel gives way to it.
    const leave = () => { if (window.location.hash.startsWith('#manual')) setTarget(null) }
    window.addEventListener(MANUAL_EVENT, open)
    window.addEventListener('hashchange', leave)
    return () => {
      window.removeEventListener(MANUAL_EVENT, open)
      window.removeEventListener('hashchange', leave)
    }
  }, [])
  const openTarget = useCallback((next: ManualTarget) => setTarget(next), [])
  const area = useWorkArea(!!target)
  if (!target) return null
  return (
    <aside className="manual-drawer" data-testid="manual" aria-label={t('manual.title')} style={area}
      onKeyDown={(event) => { if (event.key === 'Escape') setTarget(null) }}>
      <header>
        <BookOpen aria-hidden="true" />
        <ChapterSelect value={target.chapter} onChange={(chapter) => setTarget({ chapter })} />
        <button type="button" className="icon" aria-label={t('manual.full')} title={t('manual.full')}
          onClick={() => { go('manual/' + target.chapter + (target.section ? '/' + target.section : '')); setTarget(null) }}><ExternalLink /></button>
        <button type="button" className="icon" aria-label={t('manual.close')} title={t('manual.close')} data-testid="manual-close"
          onClick={() => setTarget(null)}><X /></button>
      </header>
      <ManualChapter target={target} onOpen={openTarget} />
    </aside>
  )
}

/** The whole manual as a page of its own: #manual/<chapter>/<section>. */
export function ManualPage({ chapter, section }: { chapter?: string; section?: string }) {
  const { t } = useI18n()
  const id = (chapter && CHAPTER_IDS.includes(chapter) ? chapter : CHAPTERS[0].ids[0]) as Chapter
  const target = useMemo(() => ({ chapter: id, section }), [id, section])
  const open = useCallback((next: ManualTarget) => go('manual/' + next.chapter + (next.section ? '/' + next.section : '')), [])
  return (
    <main className="page manual-page" data-testid="manual-page">
      <nav className="manual-chapters" aria-label={t('manual.title')}>
        <h1><BookOpen aria-hidden="true" />{t('manual.title')}</h1>
        {CHAPTERS.map((part) => (
          <section key={part.group}>
            <h2>{t(part.group)}</h2>
            {part.ids.map((item) => (
              <a key={item} href={'#manual/' + item} aria-current={item === id ? 'page' : undefined}>{t(chapterName(item))}</a>
            ))}
          </section>
        ))}
      </nav>
      <ManualChapter target={target} onOpen={open} />
    </main>
  )
}
