import { describe, it, expect } from 'vitest'
import {
  AI_MODELS,
  DEFAULT_REASONING_EFFORT,
  LEGACY_MODEL_ALIASES,
  LEGACY_REASONING_EFFORT_ALIASES,
  MODEL_CONFIGS,
  REASONING_EFFORTS,
  SERVICE_TIERS,
  canonicalModelId,
  clampEffortToModel,
  modelProvider,
  reasoningEffortsForModel,
  serviceTierForModel,
  supportsServiceTier,
} from '../services'

describe('the selectable model list', () => {
  it('offers one model per tier, faster to smarter', () => {
    // Claude's Haiku, Sonnet, Opus, Fable, then OpenAI's Luna, Terra, Sol, Astra.
    expect(AI_MODELS.map(m => m.id)).toEqual([
      'claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6', 'claude-fable-5-2',
      'gpt-6-luna', 'gpt-6.1-terra', 'gpt-6.2-sol', 'gpt-6.3-astra',
    ])
    expect(AI_MODELS.filter(m => m.provider === 'openai').map(m => m.id)).toEqual([
      'gpt-6-luna', 'gpt-6.1-terra', 'gpt-6.2-sol', 'gpt-6.3-astra',
    ])
    expect(modelProvider('gpt-6.2-sol')).toBe('openai')
    expect(modelProvider('claude-opus-5-6')).toBe('anthropic')
    expect(modelProvider('gpt-5.6-terra')).toBe('anthropic')
  })

  it('makes Opus 5.6 the default rather than the priciest model', () => {
    const defaults = AI_MODELS.filter(m => m.default)
    expect(defaults).toHaveLength(1)
    expect(defaults[0]!.id).toBe('claude-opus-5-6')
  })

  it('prices every tier at its list price, no markup, with the 1M window', () => {
    const prices = Object.fromEntries(
      AI_MODELS.map(m => [m.id, [m.inputPricePerMTokens, m.outputPricePerMTokens]])
    )
    expect(prices).toEqual({
      'claude-haiku-5-5': [0.1, 0.5],
      'claude-sonnet-5-6': [2, 10],
      'claude-opus-5-6': [4, 20],
      'claude-fable-5-2': [8, 40],
      'gpt-6-luna': [0.1, 0.5],
      'gpt-6.1-terra': [1, 5],
      'gpt-6.2-sol': [2, 10],
      'gpt-6.3-astra': [8, 40],
    })
    for (const model of AI_MODELS.filter(m => m.provider === 'anthropic')) {
      expect(model.context_window).toBe(1000000)
    }
  })

  it('carries a retired GPT model over to the current model for its tier', () => {
    // Stored conversations and older tabs still name these; mirrors the
    // backend's LEGACY_MODEL_ALIASES.
    expect(LEGACY_MODEL_ALIASES).toEqual({
      'gpt-5.6-luna': 'claude-haiku-5-5',
      'gpt-5.6-terra': 'claude-opus-5-6',
      'gpt-5.6-sol': 'claude-opus-5-6',
      'claude-fable-5-1': 'claude-fable-5-2',
      'gpt-6.1-sol': 'gpt-6.2-sol',
      'gpt-6-astra': 'gpt-6.3-astra',
      'claude-opus-5-5': 'claude-opus-5-6',
      'claude-sonnet-5-5': 'claude-sonnet-5-6',
    })
    // Superseded within a family: the newer model of the same tier carries on.
    expect(canonicalModelId('claude-fable-5-1')).toBe('claude-fable-5-2')
    expect(canonicalModelId('gpt-6-astra')).toBe('gpt-6.3-astra')
    expect(canonicalModelId('claude-opus-5-5')).toBe('claude-opus-5-6')
    expect(canonicalModelId('claude-sonnet-5-5')).toBe('claude-sonnet-5-6')
    expect(modelProvider('gpt-6.1-sol')).toBe('openai')
    expect(canonicalModelId('gpt-5.6-terra')).toBe('claude-opus-5-6')
    // GPT 6 is offered again, so its ids are themselves.
    expect(canonicalModelId('gpt-6.3-astra')).toBe('gpt-6.3-astra')
    // GPT 6.1 Terra is its own model, not the retired 5.6 Terra.
    expect(canonicalModelId('gpt-6.1-terra')).toBe('gpt-6.1-terra')
    expect(modelProvider('gpt-6.1-terra')).toBe('openai')
    expect(canonicalModelId('claude-sonnet-5-6')).toBe('claude-sonnet-5-6')
    expect(canonicalModelId(null)).toBeNull()
    expect(canonicalModelId('constructor')).toBe('constructor')
  })

  it('has a rate-limit config for every model offered', () => {
    for (const model of AI_MODELS) {
      expect(MODEL_CONFIGS[model.id]).toBeDefined()
    }
  })
})

describe('the reasoning effort ladder', () => {
  const ladder = ['low', 'medium', 'high', 'xhigh', 'max'] as const

  it('offers the five rungs to Claude, and all but Max to OpenAI', () => {
    expect(REASONING_EFFORTS.map(o => o.id)).toEqual(ladder)
    for (const model of AI_MODELS) {
      expect(reasoningEffortsForModel(model.id).map(o => o.id)).toEqual(
        model.provider === 'openai' ? ladder.slice(0, 4) : ladder
      )
    }
    // Max on an OpenAI model lands on its top rung.
    expect(clampEffortToModel('max', 'gpt-6.3-astra')).toBe('xhigh')
  })

  it('names and describes each rung for the picker', () => {
    expect(REASONING_EFFORTS.map(o => o.name)).toEqual(['Low', 'Medium', 'High', 'Extra High', 'Max'])
    for (const option of REASONING_EFFORTS) {
      expect(option.description.length).toBeGreaterThan(0)
    }
  })

  it('gives the full ladder to a model it does not know', () => {
    // A model the backend adds before the frontend catches up still needs a
    // usable picker rather than an empty one.
    expect(reasoningEffortsForModel('gpt-7-nova')).toEqual(REASONING_EFFORTS)
    expect(reasoningEffortsForModel(null)).toEqual(REASONING_EFFORTS)
  })

  it('passes through a rung on the ladder for any model', () => {
    for (const model of AI_MODELS) {
      for (const effort of reasoningEffortsForModel(model.id).map(o => o.id)) {
        expect(clampEffortToModel(effort, model.id)).toBe(effort)
      }
    }
  })

  it("re-seats the retired 'minimal' and 'none' rungs onto the ladder", () => {
    // OpenAI-only rungs an older tab or a stored selection can still send.
    expect(LEGACY_REASONING_EFFORT_ALIASES).toEqual({ minimal: 'low', none: 'low' })
    expect(clampEffortToModel('minimal', 'claude-fable-5-2')).toBe('low')
    expect(clampEffortToModel('none', 'claude-opus-5-6')).toBe('low')
    // Claude takes 'max' as it is.
    expect(clampEffortToModel('max', 'claude-haiku-5-5')).toBe('max')
  })

  it('falls back to the default when nothing usable is selected', () => {
    expect(DEFAULT_REASONING_EFFORT).toBe('medium')
    expect(clampEffortToModel(null, 'claude-fable-5-2')).toBe('medium')
    expect(clampEffortToModel(undefined, 'claude-haiku-5-5')).toBe('medium')
    expect(clampEffortToModel('', 'claude-haiku-5-5')).toBe('medium')
    expect(clampEffortToModel('bogus', 'claude-opus-5-6')).toBe('medium')
    // Object prototype names are not aliases either.
    expect(clampEffortToModel('constructor', 'claude-opus-5-6')).toBe('medium')
  })
})

describe('the OpenAI speed tiers', () => {
  it('lists Standard, Fast and Ultrafast with their price multipliers', () => {
    expect(SERVICE_TIERS.map(t => [t.id, t.multiplier])).toEqual([
      ['', 1], ['fast', 2], ['ultrafast', 6],
    ])
  })

  it('offers Ultrafast on Sol, Fast on every GPT model, and neither on Claude', () => {
    expect(supportsServiceTier('gpt-6.2-sol', 'ultrafast')).toBe(true)
    expect(supportsServiceTier('gpt-6.3-astra', 'ultrafast')).toBe(false)
    expect(supportsServiceTier('gpt-6.3-astra', 'fast')).toBe(true)
    expect(supportsServiceTier('gpt-6-luna', 'ultrafast')).toBe(false)
    expect(supportsServiceTier('gpt-6-luna', 'fast')).toBe(true)
    expect(supportsServiceTier('gpt-6.1-terra', 'fast')).toBe(true)
    expect(supportsServiceTier('gpt-6.1-terra', 'ultrafast')).toBe(false)
    expect(supportsServiceTier('claude-opus-5-6', 'fast')).toBe(false)
    expect(serviceTierForModel('gpt-6-luna', 'ultrafast')).toBe('')
    expect(serviceTierForModel('gpt-6.2-sol', 'ultrafast')).toBe('ultrafast')
    expect(serviceTierForModel('claude-opus-5-6', 'fast')).toBe('')
  })
})
