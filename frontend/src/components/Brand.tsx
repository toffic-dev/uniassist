// KNUST crest and small inline icons shared across the app.
import type { SVGProps } from 'react'

export function Crest({ className = 'h-9' }: { className?: string }) {
  return <img src="/knust-crest.png" alt="KNUST crest" className={`w-auto select-none ${className}`} draggable={false} />
}

/** The crest on a white tile, used as the assistant's avatar and in coloured headers. */
export function CrestTile({ size = 'md' }: { size?: 'sm' | 'md' | 'lg' }) {
  const box = { sm: 'h-8 w-8 rounded-full', md: 'h-11 w-11 rounded-xl', lg: 'h-20 w-20 rounded-3xl' }[size]
  const img = { sm: 'h-6', md: 'h-8', lg: 'h-14' }[size]
  return (
    <div className={`grid shrink-0 place-items-center bg-white shadow-sm ring-1 ring-black/5 ${box}`} aria-hidden>
      <Crest className={img} />
    </div>
  )
}

type IconProps = SVGProps<SVGSVGElement>
const base = { width: 18, height: 18, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 2,
  strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const, 'aria-hidden': true }

export const SendIcon = (p: IconProps) => <svg {...base} {...p}><path d="M5 12h14M13 6l6 6-6 6" /></svg>
export const PlusIcon = (p: IconProps) => <svg {...base} {...p}><path d="M12 5v14M5 12h14" /></svg>
export const MailIcon = (p: IconProps) => <svg {...base} {...p}><rect x="3" y="5" width="18" height="14" rx="2" /><path d="m3 7 9 6 9-6" /></svg>
export const LinkIcon = (p: IconProps) => <svg {...base} {...p}><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" /></svg>
export const PinIcon = (p: IconProps) => <svg {...base} {...p}><path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11Z" /><circle cx="12" cy="10" r="2.5" /></svg>
export const PhoneIcon = (p: IconProps) => <svg {...base} {...p}><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2" /></svg>
export const ThumbUpIcon = (p: IconProps) => <svg {...base} {...p}><path d="M7 10v11H4V10zM7 10l4-7a2 2 0 0 1 3 2l-1 5h6a2 2 0 0 1 2 2.3l-1.4 7A2 2 0 0 1 17.6 21H7" /></svg>
export const ThumbDownIcon = (p: IconProps) => <svg {...base} {...p}><path d="M17 14V3h3v11zM17 14l-4 7a2 2 0 0 1-3-2l1-5H5a2 2 0 0 1-2-2.3l1.4-7A2 2 0 0 1 6.4 3H17" /></svg>
export const ArrowIcon = (p: IconProps) => <svg {...base} {...p}><path d="M7 17 17 7M8 7h9v9" /></svg>
