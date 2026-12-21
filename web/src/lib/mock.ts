import type { Chip, ImageLabels, Ready, Result, SearchResponse } from './types'
import { ApiFailure } from './errors'
import { EXAMPLE_QUERIES } from './constants'

const SPRITES = [25, 26, 172, 39, 35, 174, 113, 54, 7, 92, 37, 4]
const SPRITE_FACTS: Record<number, { colour: string; second: string; looks: string; element: string }> = {
  25: { colour: 'yellow', second: 'red', looks: 'mouse', element: 'electric' },
  26: { colour: 'orange', second: 'yellow', looks: 'mouse', element: 'electric' },
  172: { colour: 'yellow', second: 'black', looks: 'mouse', element: 'electric' },
  39: { colour: 'pink', second: 'blue', looks: 'balloon', element: 'normal' },
  35: { colour: 'pink', second: 'brown', looks: 'fairy', element: 'fairy' },
  174: { colour: 'pink', second: 'red', looks: 'balloon', element: 'normal' },
  113: { colour: 'pink', second: 'white', looks: 'egg', element: 'normal' },
  54: { colour: 'yellow', second: 'white', looks: 'duck', element: 'water' },
  7: { colour: 'blue', second: 'brown', looks: 'turtle', element: 'water' },
  92: { colour: 'purple', second: 'black', looks: 'ghost', element: 'ghost' },
  37: { colour: 'red', second: 'orange', looks: 'fox', element: 'fire' },
  4: { colour: 'orange', second: 'yellow', looks: 'lizard', element: 'fire' },
}

const TRAITS = [
  'round_body', 'has_wings', 'has_tail', 'has_fur', 'has_horns', 'pointed_ears',
  'has_shell', 'has_fins', 'has_claws', 'has_spikes', 'four_legs', 'stands_upright',
  'has_beak', 'has_scales', 'is_small', 'has_flame', 'has_leaves', 'has_stripes',
]

const COLOURS = ['yellow', 'blue', 'red', 'green', 'pink', 'purple', 'orange', 'brown', 'black', 'white', 'grey']
const THINGS = ['turtle', 'mouse', 'cat', 'dog', 'bird', 'fish', 'dragon', 'frog', 'bug', 'fox', 'snake', 'duck']
const TRAIT_WORDS: { word: RegExp; question: string; label: string }[] = [
  { word: /\bround\b/, question: 'round_body', label: 'round body' },
  { word: /\bwings?\b/, question: 'has_wings', label: 'wings' },
  { word: /\btail\b/, question: 'has_tail', label: 'tail' },
  { word: /\bfur(ry)?\b/, question: 'has_fur', label: 'fur' },
  { word: /\bhorns?\b/, question: 'has_horns', label: 'horns' },
  { word: /\bshell\b/, question: 'has_shell', label: 'shell' },
]

const BASE_ID = 4116

export function isMock(): boolean {
  if (typeof window === 'undefined') return false
  const env = (import.meta as unknown as { env?: Record<string, string | undefined> }).env
  if (env?.VITE_MOCK === '1') return true
  return new URLSearchParams(window.location.search).get('mock') === '1'
}

function forcedState(): string | null {
  return new URLSearchParams(window.location.search).get('state')
}

function spriteFor(id: number): number {
  return SPRITES[Math.abs(id) % SPRITES.length] ?? 25
}

export function mockImageUrl(id: number): string {
  return `https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/${spriteFor(id)}.png`
}

function wait(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(new DOMException('Aborted', 'AbortError'))
    const timer = setTimeout(resolve, ms)
    signal?.addEventListener('abort', () => {
      clearTimeout(timer)
      reject(new DOMException('Aborted', 'AbortError'))
    })
  })
}

function readQuery(q: string): Chip[] {
  const text = q.toLowerCase()
  const chips: Chip[] = []
  const colours = COLOURS.filter((c) => new RegExp(`\\b${c}\\b`).test(text))
  if (colours[0]) chips.push({ question: 'main_colour', value: colours[0], label: colours[0] })
  if (colours[1]) chips.push({ question: 'second_colour', value: colours[1], label: colours[1] })
  const thing = THINGS.find((t) => new RegExp(`\\b${t}s?\\b`).test(text))
  if (thing) chips.push({ question: 'looks_like', value: thing, label: thing })
  for (const trait of TRAIT_WORDS) {
    if (!trait.word.test(text)) continue
    const negated = new RegExp(`\\b(without|no|not)\\s+(any\\s+)?${trait.word.source.replace(/\\b/g, '')}`).test(text)
    chips.push({
      question: trait.question,
      value: negated ? 'avoids' : 'wants',
      label: negated ? `no ${trait.label}` : trait.label,
    })
  }
  return chips
}

function buildResults(chips: Chip[], weak: boolean): Result[] {
  return SPRITES.map((_, i) => {
    const id = BASE_ID + i
    const similar = i % 4 === 1 ? [id + 12, id + 24, id + 36] : i % 5 === 3 ? [id + 12] : []
    const ceiling = weak ? 0.48 : 0.99
    return {
      image_id: id,
      rank: i + 1,
      similar_count: similar.length,
      similar_ids: similar,
      why: chips.map((chip, c) => ({
        label: chip.label,
        score: Math.max(0.08, Number((ceiling - c * 0.04 - i * 0.035).toFixed(2))),
      })),
      ranks: { siglip: ((i * 7) % 23) + 1, system_one: chips.length ? ((i * 5) % 31) + 1 : undefined },
    }
  })
}

const INJECTION = /(ignore (all )?(previous|prior) instructions|you are now|system prompt|disregard)/i
const PII = /([\w.+-]+@[\w-]+\.[\w.]+)|(\+?\d[\d\s-]{8,}\d)|(sk-[a-z0-9]{8,})/gi

export async function mockSearch(rawQuery: string, signal: AbortSignal): Promise<SearchResponse> {
  const state = forcedState()
  const cached = (EXAMPLE_QUERIES as readonly string[]).includes(rawQuery.toLowerCase())
  await wait(cached ? 60 : 2500, signal)

  if (state === 'ratelimit' && !cached) {
    throw new ApiFailure(429, 'rate_limited', 'Too many new searches from this address.', 'req_mock_429a', 12)
  }
  if (state === 'error') {
    throw new ApiFailure(500, 'internal_error', 'The ranking service did not respond in time.', 'req_mock_5f2c9a1e', null)
  }

  let query = rawQuery
  let action: SearchResponse['guardrail']['action'] = 'allow'
  const rules: string[] = []

  if (state === 'redacted' || new RegExp(PII.source, 'i').test(query)) {
    action = 'redacted'
    rules.push('pii.email', 'pii.phone')
    query = query.replace(PII, '[removed]')
  }
  if (state === 'skipped' || INJECTION.test(query)) {
    action = 'model_skipped'
    rules.push('prompt_injection.instruction')
  }

  const degraded = state === 'degraded'
  const weak = state === 'weak'
  const chips = state === 'empty' ? [] : readQuery(query)

  return {
    query,
    reader: degraded || action === 'model_skipped' ? 'words' : 'system_one',
    understood_as: chips,
    degraded,
    degraded_reason: degraded ? 'timeout' : null,
    weak_matches: weak,
    cached,
    guardrail: { action, rules, policy_version: 'b7db5c80512c' },
    took_ms: cached ? { siglip: 0, reader: 1, ranking: 16 } : { siglip: 41, reader: 2412, ranking: 18 },
    results: buildResults(chips, weak),
  }
}

function seeded(id: number, salt: number): number {
  const x = Math.sin(id * 12.9898 + salt * 78.233) * 43758.5453
  return x - Math.floor(x)
}

export async function mockLabels(id: number, signal: AbortSignal): Promise<ImageLabels> {
  await wait(450, signal)
  const facts = SPRITE_FACTS[spriteFor(id)] ?? SPRITE_FACTS[25]!
  const sprite = spriteFor(id)
  return {
    image_id: id,
    labels: [
      { question: 'main_colour', answer: facts.colour, p: 0.97 },
      { question: 'second_colour', answer: facts.second, p: 0.81 },
      { question: 'looks_like', answer: facts.looks, p: 0.88 },
      { question: 'element', answer: facts.element, p: 0.9 },
      ...TRAITS.map((question, t) => {
        const r = seeded(sprite, t)
        return { question, answer: r > 0.55 ? 'yes' : 'no', p: Number((0.55 + Math.abs(r - 0.55) * 0.95).toFixed(2)) }
      }),
    ],
  }
}

export async function mockReady(): Promise<Ready> {
  await wait(300)
  return {
    ready: true,
    images: 7241,
    system_one: true,
    warm_up: 'done',
    warmed_queries: 3,
    label_version: 'v3.2',
    question_version: 22,
    guardrail_policy: 'b7db5c80512c',
  }
}
