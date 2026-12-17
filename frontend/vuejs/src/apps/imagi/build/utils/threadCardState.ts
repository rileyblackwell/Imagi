/**
 * Where a thread stands, in the words its card shows: the one place the
 * coordinator's chat and the Threads tab read a thread's state from, so a
 * thread looks and reads the same wherever it appears.
 *
 * Three states, as Riley set them: Working (blue, a spinning ring), Failed
 * (red, an X, and Retry) and Finished (green, a check). A thread that is
 * starting, lined up behind other work, or paused on a question is still
 * working; a thread that stopped for any reason has failed.
 */
import type { AgentInstance } from '../types/services'
import { isHeldThread } from '../stores/agentStore'
import { scheduleLine } from './threadSchedule'

export type ThreadCardState = 'working' | 'failed' | 'finished'

export const THREAD_CARD_LABEL: Record<ThreadCardState, string> = {
  working: 'Working',
  failed: 'Failed',
  finished: 'Finished',
}

/** What a finished card says when the run signed off with nothing at all. */
export const NO_SIGN_OFF = 'It finished without saying what it changed. Open it to see the work.'

/** What a failed card says when the run ended before it said
 *  anything: what that means for the app, which is what the owner needs. */
export const NO_LAST_WORDS =
  'It stopped before it could say anything. Nothing it started has been added to the app.'

/** A question the thread asked without leaving its words behind. */
export const NO_QUESTION_TEXT = 'This thread needs an answer from you before it can carry on.'

export function threadCardState(instance: AgentInstance | null | undefined): ThreadCardState {
  if (!instance) return 'working'
  // A live run beats every stored status: a thread picked back up is
  // working again whatever its last outcome was.
  if (instance.isProcessing) return 'working'
  if (instance.archivedAt) return 'finished'
  if (isHeldThread(instance)) return 'working'
  switch (instance.reviewStatus) {
    case 'active':
    case 'input':
    case 'ready':
      return 'working'
    case 'failed':
      return 'failed'
    default:
      return 'finished'
  }
}

/** Paused on the user: a question, takes to pick from, or on hold because
 *  work it waits on failed. Still Working, with a quiet note saying so. */
export function threadCardWaitsOnYou(instance: AgentInstance | null | undefined): string {
  if (!instance || instance.isProcessing || instance.archivedAt) return ''
  if (isHeldThread(instance)) return instance.schedule?.status === 'blocked' ? 'On hold' : ''
  if (instance.reviewStatus === 'input') return 'Needs your answer'
  if (instance.reviewStatus === 'ready') return 'Needs your pick'
  return ''
}

/** The thread's own closing words, whole: its summary of the changes or the
 *  question it stopped on (the preview is the standby for an older DTO). */
function saidBy(instance: AgentInstance): string {
  return instance.lastAssistantSummary || instance.lastMessagePreview || ''
}

/**
 * The fuller description behind the card's dropdown, in the user's
 * language: what it is doing while it runs, what came of it once it has.
 */
export function threadCardDescription(instance: AgentInstance | null | undefined): string {
  if (!instance) return ''
  const doing = instance.overview || instance.brief || ''
  switch (threadCardState(instance)) {
    case 'working':
      if (instance.reviewStatus === 'input' && !instance.isProcessing) {
        return saidBy(instance) || NO_QUESTION_TEXT
      }
      if (instance.reviewStatus === 'ready' && !instance.isProcessing) {
        return saidBy(instance) || doing
      }
      return doing
    case 'failed':
      return saidBy(instance) || NO_LAST_WORDS
    default:
      if (instance.reviewStatus === 'dismissed') return 'This one was discarded. Nothing from it was added to the app.'
      return saidBy(instance) || doing || NO_SIGN_OFF
  }
}

/** The one line on how the coordinator placed it, when there is one
 *  ("Starts after Menu page"), with its reason while it is held. */
export function threadCardPlan(instance: AgentInstance | null | undefined): string {
  const line = scheduleLine(instance?.schedule)
  if (!line) return ''
  const reason = line.kind !== 'forked' ? instance?.schedule?.reason || '' : ''
  return reason ? `${line.text} · ${reason}` : line.text
}
