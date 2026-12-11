import { useEffect, useState } from 'react'
import { RealApp } from './app/RealApp'
import { Intro } from './app/Intro'
import { Buddy } from './app/Buddy'

const useHash = () => {
  const [hash, setHash] = useState(location.hash)
  useEffect(() => {
    const on = () => setHash(location.hash)
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  return hash
}

// 주소: #/login · #/home · #/c/<세션 id> · #/buddy(데스크톱 마스코트 오버레이)
export default function App() {
  const hash = useHash()
  if (hash === '#/buddy') return <Buddy />
  return <><RealApp hash={hash} /><Intro /></>
}
