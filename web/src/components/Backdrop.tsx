import { PokeBall } from './PokeBall'

export function Backdrop({ word, home = false }: { word: string; home?: boolean }) {
  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 z-0 overflow-hidden">
      {home && (
        <div className="absolute inset-0 animate-fade">
          <div className="absolute -bottom-[18vmin] -right-[18vmin] text-pika opacity-[0.08]">
            <PokeBall variant="outline" className="size-[62vmin] animate-[spin_90s_linear_infinite] text-[1.4vmin] motion-reduce:animate-none" />
          </div>

          <div className="absolute left-[8%] top-[62%] h-28 w-16 rotate-12 bg-pika opacity-[0.22] [clip-path:polygon(40%_0,100%_0,62%_38%,100%_38%,20%_100%,42%_52%,0_52%)] sm:h-36 sm:w-20" />

          <div className="absolute right-[10%] top-[16%] hidden grid-cols-6 gap-3 opacity-25 sm:grid">
            {Array.from({ length: 24 }, (_, i) => (
              <span key={i} className="size-1 rounded-full bg-muted" />
            ))}
          </div>

          <PokeBall className="absolute right-[24%] top-[9%] size-6 rotate-[20deg] text-[1.3rem] opacity-30" />
          <PokeBall className="absolute left-[30%] top-[86%] size-4 -rotate-12 text-[0.85rem] opacity-25" />
          <PokeBall className="absolute right-[6%] top-[48%] hidden size-3 text-[0.65rem] opacity-30 md:block" />

          <span className="absolute left-[4%] top-[10%] size-10 rounded-full bg-cheek opacity-[0.12] blur-[2px]" />
          <span className="absolute left-[calc(4%+3.5rem)] top-[10%] size-10 rounded-full bg-cheek opacity-[0.12] blur-[2px]" />
        </div>
      )}
      <div className="absolute -right-40 -top-48 h-[30rem] w-[34rem] rounded-[42%_58%_63%_37%/45%_40%_60%_55%] bg-pika opacity-[0.09] blur-3xl" />
      <div className="absolute -bottom-56 -left-48 h-[34rem] w-[34rem] rounded-[58%_42%_38%_62%/52%_60%_40%_48%] bg-volt opacity-[0.16] blur-3xl" />

      <div className="absolute left-3 top-28 hidden h-[38vh] w-px bg-line sm:block md:left-6">
        <PokeBall className="absolute -left-2 top-0 size-4 text-[0.75rem]" />
      </div>
      <div className="absolute bottom-20 right-3 hidden h-[34vh] w-px bg-line sm:block md:right-6">
        <span className="absolute -left-[7px] top-1/3 size-[15px] rounded-full bg-pika" />
      </div>

      <div className="absolute inset-x-0 top-[20vh] flex justify-center">
        <span
          key={word}
          className="animate-fade select-none whitespace-nowrap font-display text-[clamp(6rem,21vw,19rem)] font-extrabold uppercase leading-none tracking-tighter text-ink opacity-[0.07]"
        >
          {word}
        </span>
      </div>
    </div>
  )
}
