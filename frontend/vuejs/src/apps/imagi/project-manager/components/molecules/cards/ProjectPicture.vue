<!--
  ProjectPicture.vue: an app's home page, at the top of its card.

  The server takes the picture (Build/services/app_pictures.py) and takes it
  again after the app changes. It needs the sign-in header, so it is fetched
  rather than named in an <img src>. While the server says a new one is on its
  way, this asks again every few seconds, and the picture it has stays up. The
  last one seen is kept (utils/seenPictures.ts), so coming back to the page shows
  it at once.
-->
<template>
  <div class="pm-picture">
    <img v-if="src" :src="src" alt="" class="pm-picture__image" draggable="false">
    <span v-else-if="asked" class="pm-picture__none">{{ updating ? 'Taking a picture…' : 'No picture yet' }}</span>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { ProjectService } from '@/apps/imagi/build/services/projectService'
import { keepPicture, seenPicture } from '../../../utils/seenPictures'

const props = defineProps<{ projectId: string | number }>()

const ASK_AGAIN_MS = 3000
// Two and a half minutes: a first build, then its picture
const MOST_ASKS = 50

const src = ref(seenPicture(props.projectId))
const updating = ref(false)
const asked = ref(false)
let asks = 0
let timer: ReturnType<typeof setTimeout> | undefined
let gone = false

async function load() {
  asks += 1
  try {
    const picture = await ProjectService.getProjectPicture(String(props.projectId))
    if (gone) return
    updating.value = picture.updating && asks < MOST_ASKS
    if (picture.image) src.value = keepPicture(props.projectId, picture.image)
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
