type P = { size?: number }
const base = (size = 18) => ({ width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.7, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const, 'aria-hidden': true })

export const IconPlus = ({ size }: P) => <svg {...base(size)}><path d="M12 5v14M5 12h14" /></svg>
export const IconChevron = ({ size = 14 }: P) => <svg {...base(size)}><path d="M6 9l6 6 6-6" /></svg>
export const IconChevronRight = ({ size = 16 }: P) => <svg {...base(size)}><path d="M9 6l6 6-6 6" /></svg>
export const IconDots = ({ size }: P) => <svg {...base(size)} fill="currentColor" stroke="none"><circle cx="5" cy="12" r="1.8" /><circle cx="12" cy="12" r="1.8" /><circle cx="19" cy="12" r="1.8" /></svg>
export const IconClose = ({ size }: P) => <svg {...base(size)}><path d="M6 6l12 12M18 6L6 18" /></svg>
export const IconSend = ({ size }: P) => <svg {...base(size)} strokeWidth={2}><path d="M12 19V5M6 11l6-6 6 6" /></svg>
export const IconAttach = ({ size }: P) => <svg {...base(size)} strokeWidth={1.6}><path d="M21 11.5l-8.6 8.6a5 5 0 0 1-7.1-7.1l8.6-8.6a3.5 3.5 0 0 1 5 5l-8.5 8.5a2 2 0 0 1-2.9-2.9l7.9-7.9" /></svg>
export const IconErp = ({ size }: P) => <svg {...base(size)} strokeWidth={1.6}><rect x="4" y="4" width="16" height="16" rx="2" /><path d="M4 9h16M9 9v11" /></svg>
export const IconExternal = ({ size = 14 }: P) => <svg {...base(size)} strokeWidth={1.8}><path d="M7 17L17 7M9 7h8v8" /></svg>
export const IconCheck = ({ size = 14 }: P) => <svg {...base(size)} strokeWidth={2}><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
export const IconMenu = ({ size }: P) => <svg {...base(size)}><path d="M4 7h16M4 12h16M4 17h16" /></svg>
