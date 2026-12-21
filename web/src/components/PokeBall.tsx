type PokeBallProps = {
  className?: string
  variant?: 'filled' | 'outline'
}

export function PokeBall({ className = '', variant = 'filled' }: PokeBallProps) {
  const filled = variant === 'filled'
  return (
    <span
      aria-hidden="true"
      className={`relative inline-block shrink-0 overflow-hidden rounded-full border-[0.09em] ${
        filled
          ? 'border-night bg-[linear-gradient(to_bottom,var(--color-cheek)_50%,var(--color-ink)_50%)]'
          : 'border-current'
      } ${className}`}
    >
      <span className={`absolute inset-x-0 top-1/2 h-[0.09em] -translate-y-1/2 ${filled ? 'bg-night' : 'bg-current'}`} />
      <span
        className={`absolute left-1/2 top-1/2 size-[34%] -translate-x-1/2 -translate-y-1/2 rounded-full border-[0.09em] ${
          filled ? 'border-night bg-ink' : 'border-current bg-night'
        }`}
      />
    </span>
  )
}
