import { defineStore } from 'pinia'
import api from '@/shared/services/api'

/**
 * The models a person's new coordinators and threads start on, saved for the
 * whole account (GET/PUT /api/v1/agents/model-defaults/).
 *
 * Shown in Settings > Models and in the workspace settings, which edit the
 * same values. Saving ("Set new default") only reaches coordinators and
 * threads started afterwards; nothing running is switched.
 */

export type DefaultsRole = 'coordinator' | 'thread'

export interface DefaultsSide {
  model: string
  /** On the effort ladder: low, medium, high, xhigh, max */
  effort: string
  /** '' (Standard) or 'fast' */
  serviceTier: string
}

export type ModelDefaults = Record<DefaultsRole, DefaultsSide>

export const PLATFORM_DEFAULT_SIDE: DefaultsSide = {
  model: 'claude-opus-5-5',
  effort: 'medium',
  serviceTier: '',
}

function toSide(raw: any): DefaultsSide {
  return {
    model: typeof raw?.model === 'string' && raw.model ? raw.model : PLATFORM_DEFAULT_SIDE.model,
    effort: typeof raw?.effort === 'string' && raw.effort ? raw.effort : PLATFORM_DEFAULT_SIDE.effort,
    serviceTier: typeof raw?.service_tier === 'string' ? raw.service_tier : '',
  }
}

function toWire(side: DefaultsSide) {
  return { model: side.model, effort: side.effort, service_tier: side.serviceTier }
}

interface State {
  defaults: ModelDefaults
  /** Whether the person has ever saved their own */
  saved: boolean
  loaded: boolean
  loading: boolean
  saving: boolean
  error: string | null
}

export const useModelDefaultsStore = defineStore('modelDefaults', {
  state: (): State => ({
    defaults: { coordinator: { ...PLATFORM_DEFAULT_SIDE }, thread: { ...PLATFORM_DEFAULT_SIDE } },
    saved: false,
    loaded: false,
    loading: false,
    saving: false,
    error: null,
  }),

  actions: {
    async load(force = false) {
      if (this.loading || (this.loaded && !force)) return
      this.loading = true
      this.error = null
      try {
        const { data } = await api.get('/v1/agents/model-defaults/')
        this.defaults = { coordinator: toSide(data?.coordinator), thread: toSide(data?.thread) }
        this.saved = data?.saved === true
        this.loaded = true
      } catch (error: any) {
        console.error('Error loading model defaults:', error)
        this.error = "Your default models couldn't be loaded. Try again in a moment."
      } finally {
        this.loading = false
      }
    },

    /** Save both sides. Returns whether it worked; the server's answer (which
     *  may have adjusted a choice the model can't take) becomes the state. */
    async save(next: ModelDefaults): Promise<boolean> {
      this.saving = true
      this.error = null
      try {
        const { data } = await api.put('/v1/agents/model-defaults/', {
          coordinator: toWire(next.coordinator),
          thread: toWire(next.thread),
        })
        this.defaults = { coordinator: toSide(data?.coordinator), thread: toSide(data?.thread) }
        this.saved = true
        this.loaded = true
        return true
      } catch (error: any) {
        console.error('Error saving model defaults:', error)
        this.error = "Your new defaults weren't saved. Try again in a moment."
        return false
      } finally {
        this.saving = false
      }
    },
  },
})
