<!--
  ProjectPicture.vue: an app's home page, at the top of its card.

  The server takes the picture (Build/services/app_pictures.py) and takes it
  again after the app changes. utils/appPictures.ts fetches and keeps them, and
  has usually done so before the page opens, so the picture is up at once. This
  asks whether it is still the latest, and while the server says a new one is on
  its way, asks again every few seconds. The picture it has stays up meanwhile.
-->
<template>
  <div class="pm-picture">
    <img v-if="src" :src="src" alt="" class="pm-picture__image" draggable="false">
    <span v-else-if="asked" class="pm-picture__none">{{ updating ? 'Taking a picture…' : 'No picture yet' }}</span>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { pictureUrl, refreshPicture } from '../../../utils/appPictures'

const props = defineProps<{ projectId: string | number }>()

const ASK_AGAIN_MS = 3000
// Two and a half minutes: a first build, then its picture
const MOST_ASKS = 50

const src = computed(() => pictureUrl(props.projectId))
const updating = ref(false)
const asked = ref(false)
let asks = 0
let timer: ReturnType<typeof setTimeout> | undefined
let gone = false

async function load() {
  asks += 1
  try {
    const more = await refreshPicture(props.projectId)
    if (gone) return
    updating.value = more && asks < MOST_ASKS
  } catch {
    // The card works without its picture
    updating.value = false
  }
  asked.value = true
  if (updating.value && !gone) timer = setTimeout(load, ASK_AGAIN_MS)
}

onMounted(load)
onBeforeUnmount(() => {
  gone = true
  clearTimeout(timer)
})
</script>
