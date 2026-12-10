import { useEffect, useState, type ComponentType } from 'react'
import { RealApp } from './app/RealApp'
import type { ScreenGroup, ScreenMeta } from './screens/types'

type Mod = { meta: ScreenMeta; default: ComponentType }
const screens = Object.values(import.meta.glob<Mod>('./screens/*.tsx', { eager: true }))
  .filter((m) => m.meta)
  .sort((a, b) => a.meta.order - b.meta.order)

const groups: ScreenGroup[] = ['공통', '요청자', '구매 담당자', '예외·분기', '협상·법률', '요청 상태별 조치']
const FIGMA = 'https://www.figma.com/design/PM5PXSC5tkkuq7rWRSldFe/Ven-Fit-%C2%B7-%EC%99%80%EC%9D%B4%EC%96%B4%ED%94%84%EB%A0%88%EC%9E%84?node-id='

const useHash = () => {
  const [hash, setHash] = useState(location.hash)
  useEffect(() => {
    const on = () => { setHash(location.hash); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  return hash
}

function Index() {
  return (
    <main style={{ maxWidth: 1040, margin: '0 auto', padding: '56px 32px 80px', display: 'flex', flexDirection: 'column', gap: 40 }}>
      <header style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <img src="/brand/venfit-web-120x32.svg" width={120} height={32} alt="Ven:Fit" />
        <h1 className="t-greeting" style={{ margin: 0 }}>화면 목업</h1>
        <p className="t-body c-secondary" style={{ margin: 0 }}>
          피그마 「1. 최종 와이어프레임」을 화면마다 옮긴 클릭형 목업이에요. 서버 연결 없이 정해진 데이터로 움직여요.
        </p>
      </header>
      {groups.map((g) => {
        const list = screens.filter((s) => s.meta.group === g)
        if (!list.length) return null
        return (
          <section key={g} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <h2 className="t-title" style={{ margin: 0 }}>{g}</h2>
            <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 8 }}>
              {list.map(({ meta: m }) => (
                <li key={m.slug} className="card" style={{ padding: '14px 16px', gap: 6 }}>
                  <a href={`#/s/${m.slug}`} className="t-body-strong" style={{ textDecoration: 'none' }}>
                    <span className="num c-muted" style={{ marginRight: 8 }}>{m.code}</span>{m.title}
                  </a>
                  <span className="t-caption" style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
                    {m.variants?.map((v) => <a key={v.query} href={`#/s/${m.slug}?${v.query}`}>{v.label}</a>)}
                    {m.added
                      ? <span>명세서 기준 추가 · {m.added}</span>
                      : <a href={FIGMA + m.figma.replace(':', '-')} target="_blank" rel="noreferrer">피그마 원본</a>}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        )
      })}
    </main>
  )
}

// #/screens·#/s/<slug>는 화면 목업 카탈로그, 그 밖의 주소는 실제 앱(#/login·#/home·#/c/<id>)
export default function App() {
  const hash = useHash()
  if (hash === '#/screens') return <Index />
  if (!hash.startsWith('#/s/')) return <RealApp hash={hash} />
  const slug = hash.match(/^#\/s\/([^?]+)/)?.[1]
  const hit = screens.find((s) => s.meta.slug === slug)
  if (!hit) return <Index />
  const Screen = hit.default
  document.title = `${hit.meta.code} ${hit.meta.title} · Ven:Fit 목업`
  return <Screen key={hash} />
}
