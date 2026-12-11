import { useEffect, useState } from 'react'
import { RealApp } from './app/RealApp'
import { Intro } from './app/Intro'

const useHash = () => {
  const [hash, setHash] = useState(location.hash)
  useEffect(() => {
    const on = () => setHash(location.hash)
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  return hash
}

// 주소: #/login · #/home · #/c/<세션 id>
export default function App() {
  return <><RealApp hash={useHash()} /><Intro /></>
}
