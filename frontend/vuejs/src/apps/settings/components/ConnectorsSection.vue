<!-- Settings > Connectors: services the apps you build will be able to use,
     such as Stripe. A list of the ones you've added (name and web address,
     each with Remove and a confirm step), then a form to add one. The apps
     you build can't use them yet; the page says so in one line. -->
<template>
  <SettingsSection
    id="settings-connectors"
    title="Connectors"
    lede="Connect services like Stripe so the apps you build can use them."
  >
    <div v-if="loading" :class="[card, 'p-6']" role="status" aria-live="polite">
      <span class="sr-only">Loading your connectors…</span>
      <div class="h-4 w-48 rounded-full bg-sl-chip-bg-hover animate-pulse motion-reduce:animate-none" aria-hidden="true"></div>
    </div>

    <div v-else-if="loadError" :class="[card, 'p-6 flex flex-wrap items-center justify-between gap-4']">
      <p class="m-0 text-[0.9375rem] text-sl-text" role="alert">{{ loadError }}</p>
      <button type="button" class="btn btn--second btn--sm" @click="load">Try again</button>
    </div>

    <template v-else>
      <ul v-if="connectors.length" :class="[card, 'm-0 p-0 list-none divide-y divide-sl-line']" class="connector-list">
        <li v-for="connector in connectors" :key="connector.id" class="connector px-6 py-4 flex flex-wrap items-center justify-between gap-3">
          <div class="min-w-0">
            <p class="m-0 text-[0.9375rem] font-semibold text-sl-text">{{ connector.name }}</p>
            <p class="m-0 mt-0.5 text-[0.875rem] text-sl-muted break-all">{{ connector.url }}</p>
          </div>

          <div v-if="confirming === connector.id" class="flex items-center gap-2" role="group" :aria-label="`Remove ${connector.name}?`">
            <span class="text-[0.875rem] text-sl-muted">Remove {{ connector.name }}?</span>
            <button
              type="button"
              class="connector__confirm btn btn--delete btn--sm"
              :disabled="removing === connector.id"
              :aria-busy="removing === connector.id || undefined"
              @click="remove(connector)"
            ><i v-if="removing !== connector.id" class="fas fa-trash-can" aria-hidden="true"></i>{{ removing === connector.id ? 'Removing…' : 'Remove' }}</button>
            <button type="button" class="btn btn--quiet btn--sm" :disabled="removing === connector.id" @click="confirming = null">Keep</button>
          </div>
          <button
            v-else
            type="button"
            class="connector__remove btn btn--quiet btn--sm"
            @click="confirming = connector.id"
          >Remove</button>
        </li>
      </ul>
      <p v-else :class="[card, note, 'px-6 py-5']" class="connector-empty">You haven't added any connectors yet.</p>
      <p v-if="removeError" role="alert" :class="fieldError">{{ removeError }}</p>
    </template>

    <form :class="[card, 'mt-6 p-6 grid gap-5']" novalidate @submit.prevent="add">
      <h3 class="m-0 font-sl text-[1.125rem] font-bold tracking-[-0.01em] text-sl-text">Add connector</h3>

      <div>
        <label for="connector-name" :class="label">Name</label>
        <input
          id="connector-name"
          v-model.trim="name"
          type="text"
          placeholder="Stripe"
          autocomplete="off"
          :class="[input, errors.name ? inputBad : inputOk]"
          :aria-invalid="errors.name ? 'true' : undefined"
          :aria-describedby="errors.name ? 'connector-name-error' : undefined"
          :disabled="adding"
        />
        <p v-if="errors.name" id="connector-name-error" :class="fieldError">{{ errors.name }}</p>
      </div>

      <div>
        <label for="connector-url" :class="label">Web address</label>
        <input
          id="connector-url"
          v-model.trim="url"
          type="url"
          inputmode="url"
          placeholder="https://"
          autocomplete="off"
          :class="[input, errors.url ? inputBad : inputOk]"
          :aria-invalid="errors.url ? 'true' : undefined"
          :aria-describedby="errors.url ? 'connector-url-error connector-url-hint' : 'connector-url-hint'"
          :disabled="adding"
        />
        <p v-if="errors.url" id="connector-url-error" :class="fieldError">{{ errors.url }}</p>
        <p id="connector-url-hint" class="mt-2" :class="note">The service gives you this address. It starts with https://</p>
      </div>

      <p v-if="formError" role="alert" class="!mt-0" :class="fieldError">{{ formError }}</p>

      <div>
        <button id="connector-add" type="submit" class="btn btn--second" :disabled="adding" :aria-busy="adding || undefined">
          {{ adding ? 'Adding…' : 'Add connector' }}
        </button>
      </div>
    </form>

    <p class="mt-5" :class="note">
      Connectors you add are saved now. The apps you build will be able to use them soon.
    </p>
  </SettingsSection>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import SettingsSection from './SettingsSection.vue'
import { SettingsAPI, errorMessage, fieldErrors, type Connector } from '../services/api'
import { card, label, input, inputOk, inputBad, fieldError, note } from '../styles'

const connectors = ref<Connector[]>([])
const loading = ref(true)
const loadError = ref('')
const confirming = ref<number | null>(null)
const removing = ref<number | null>(null)
const removeError = ref('')

const name = ref('')
const url = ref('')
const adding = ref(false)
const errors = reactive<{ name?: string; url?: string }>({})
const formError = ref('')

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    connectors.value = await SettingsAPI.listConnectors()
  } catch (error) {
    loadError.value = errorMessage(error, "We couldn't load your connectors. Check your connection and try again.")
  } finally {
    loading.value = false
  }
}

function validate(): boolean {
  errors.name = undefined
  errors.url = undefined
  if (!name.value) errors.name = 'Give it a name.'
  if (!url.value) {
    errors.url = 'Enter the web address.'
  } else if (!/^https:\/\/[^\s/]+\.[^\s]+$/i.test(url.value)) {
    errors.url = 'Enter a web address that starts with https://'
  }
  return !errors.name && !errors.url
}

async function add() {
  formError.value = ''
  if (!validate()) return
  adding.value = true
  try {
    const created = await SettingsAPI.addConnector({ name: name.value, url: url.value })
    connectors.value = [...connectors.value, created]
    name.value = ''
    url.value = ''
  } catch (error) {
    const fields = fieldErrors(error)
    errors.name = fields.name
    errors.url = fields.url
    if (!fields.name && !fields.url) {
      formError.value = errorMessage(error, "We couldn't add that connector. Try again.")
    }
  } finally {
    adding.value = false
  }
}

async function remove(connector: Connector) {
  removing.value = connector.id
  removeError.value = ''
  try {
    await SettingsAPI.removeConnector(connector.id)
    connectors.value = connectors.value.filter((c) => c.id !== connector.id)
    confirming.value = null
  } catch (error) {
    removeError.value = errorMessage(error, `We couldn't remove ${connector.name}. Try again.`)
  } finally {
    removing.value = null
  }
}

onMounted(load)
</script>
