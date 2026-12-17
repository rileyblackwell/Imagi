<!--
  ModelChoice.vue — the model, as an AI account toggle over one segmented choice.

  The workspace settings' model control: the person's connected AI accounts
  (ChatGPT, Gemini, ...) on top, then that account's lineup faster → smarter,
  each with its tier under its name, the chosen one lifted. Switching the
  account picks that account's model at the same tier (Opus 5.5 → Sol), so a
  model is always chosen. The toggle is left out when there is only one.
-->
<template>
  <div>
    <ChoiceSegments
      v-if="accounts.length > 1"
      :options="accounts"
      :model-value="account"
      :label="`${label} AI account`"
      @update:model-value="id => switchAccount(id as AIAccountId)"
    />
    <p
      v-else-if="accounts.length === 0"
      class="text-[12px] leading-[1.45] text-sl-muted"
    >
      No AI account is connected yet. Connect ChatGPT or another AI account to choose a model.
    </p>
    <ChoiceSegments
      v-if="accounts.length > 0"
      :class="{ 'mt-2': accounts.length > 1 }"
      :options="models"
      :model-value="modelValue"
      :label="label"
      @update:model-value="id => emit('update:modelValue', id)"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useAgentStore } from '../../../stores/agentStore'
import { useAIAccountsStore } from '../../../stores/aiAccountsStore'
import { AI_MODELS } from '../../../types/services'
import { accountForModel, offeredAccounts, type AIAccountId } from '../../../utils/aiAccounts'
import ChoiceSegments from './ChoiceSegments.vue'

const props = defineProps<{
  modelValue: string | null
  /** The group's accessible name */
  label: string
}>()

const emit = defineEmits<{ (e: 'update:modelValue', id: string): void }>()

const store = useAgentStore()
const aiAccounts = useAIAccountsStore()
onMounted(() => { void aiAccounts.fetchConnected() })

const lineup = computed(() => store.availableModels.length > 0 ? store.availableModels : AI_MODELS)
// Only the accounts the person has connected (every account with models
// while that is unknown).
const accounts = computed(() => offeredAccounts(lineup.value, aiAccounts.connected))

/** The account of the chosen model, or the first offered one. */
function accountOf(id: string | null): AIAccountId | null {
  const own = accountForModel(lineup.value.find(m => m.id === id))
  return own && accounts.value.some(a => a.id === own) ? own : accounts.value[0]?.id ?? null
}
// Opens on the account of the model in use, and follows it when it changes.
const account = ref<AIAccountId | null>(accountOf(props.modelValue))
watch(() => props.modelValue, id => { account.value = accountOf(id) })
watch(accounts, list => {
  if (!list.some(a => a.id === account.value)) account.value = accountOf(props.modelValue)
})

// Faster → smarter within each family, the order the composer's model menu uses.
const RANK: Record<string, number> = {
  'claude-haiku-5-5': 0,
  'claude-sonnet-5-5': 1,
  'claude-opus-5-5': 2,
  'claude-fable-5-2': 3,
  'gpt-6-luna': 10,
  'gpt-6.1-terra': 11,
  'gpt-6.2-sol': 12,
  'gpt-6.3-astra': 13,
}
const TIERS: Record<string, string> = {
  'claude-haiku-5-5': 'Fast',
  'claude-sonnet-5-5': 'Quick',
  'claude-opus-5-5': 'Balanced',
  'claude-fable-5-2': 'Frontier',
  'gpt-6-luna': 'Fast',
  'gpt-6.1-terra': 'Quick',
  'gpt-6.2-sol': 'Balanced',
  'gpt-6.3-astra': 'Frontier',
}

/** "Haiku 5.5", "Sol", "Fable 5.2": the name without its family prefix. */
function shortName(name: string): string {
  return name.replace(/^(?:GPT\s*\d+(?:\.\d+)?|Claude)\s*/i, '').trim() || name
}

/**
 * Shows another account's lineup and picks its model at the tier the
 * current one has (Balanced stays Balanced), or its first model.
 */
function switchAccount(id: AIAccountId) {
  if (id === account.value) return
  account.value = id
  const tier = props.modelValue ? TIERS[props.modelValue] : undefined
  const next = models.value.find(m => tier && m.sub === tier) ?? models.value[0]
  if (next && next.id !== props.modelValue) emit('update:modelValue', next.id)
}

const models = computed(() =>
  [...lineup.value]
    .filter(m => /^(gpt|claude|gemini)-/.test(m.id) && accountForModel(m) === account.value)
    .sort((a, b) => (RANK[a.id] ?? 99) - (RANK[b.id] ?? 99))
    .map(m => ({ id: m.id, name: shortName(m.name), sub: TIERS[m.id] ?? '' }))
)
</script>
