import { useId, type ReactNode } from 'react'

type TooltipProps = {
  label: ReactNode
  children: ReactNode
  align?: 'left' | 'right'
}

export function Tooltip({ label, children, align = 'right' }: TooltipProps) {
  const id = useId()
  return (
    <span
      tabIndex={0}
      aria-describedby={id}
      className="group/tip relative inline-flex rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pika"
    >
      {children}
      <span
        id={id}
        role="tooltip"
        className={`pointer-events-none absolute top-full z-30 mt-2 w-max max-w-72 rounded-xl border border-line bg-surface px-3 py-2 text-xs leading-relaxed text-ink opacity-0 shadow-xl shadow-night/60 transition-opacity duration-150 group-hover/tip:opacity-100 group-focus-visible/tip:opacity-100 ${
          align === 'right' ? 'right-0' : 'left-0'
        }`}
      >
        {label}
      </span>
    </span>
  )
}
