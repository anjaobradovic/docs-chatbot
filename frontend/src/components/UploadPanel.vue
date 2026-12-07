<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { uploadDocument, type DocumentInfo } from '../api'

interface UploadItem {
  id: number
  name: string
  progress: number
  status: 'uploading' | 'processing' | 'warning' | 'error'
  message?: string
}

const emit = defineEmits<{ uploaded: [document: DocumentInfo] }>()

const ALLOWED = ['.pdf', '.docx']
const items = ref<UploadItem[]>([])
const dragDepth = ref(0)
const input = ref<HTMLInputElement>()
let nextId = 0

function isAllowed(file: File): boolean {
  const name = file.name.toLowerCase()
  return ALLOWED.some((suffix) => name.endsWith(suffix))
}

function remove(id: number) {
  items.value = items.value.filter((item) => item.id !== id)
}

async function upload(file: File) {
  items.value.push({ id: nextId++, name: file.name, progress: 0, status: 'uploading' })
  const item = items.value[items.value.length - 1]
  if (!isAllowed(file)) {
    item.status = 'error'
    item.message = 'Only PDF and DOCX files are supported.'
    return
  }
  try {
    const document = await uploadDocument(file, (fraction) => {
      item.progress = fraction
      if (fraction >= 1) item.status = 'processing'
    })
    emit('uploaded', document)
    const skipped = document.pages_without_text
    if (skipped) {
      item.status = 'warning'
      item.message = `${skipped} of ${document.page_count} ${document.page_count === 1 ? 'page' : 'pages'} had no extractable text (likely scanned) and ${skipped === 1 ? 'was' : 'were'} skipped.`
    } else {
      remove(item.id)
    }
  } catch (error) {
    item.status = 'error'
    item.message = error instanceof Error ? error.message : 'Upload failed.'
  }
}

function handleFiles(files: FileList | null | undefined) {
  Array.from(files ?? []).forEach(upload)
}

function onDrop(event: DragEvent) {
  dragDepth.value = 0
  handleFiles(event.dataTransfer?.files)
}

function onPick() {
  handleFiles(input.value?.files)
  if (input.value) input.value.value = ''
}

function preventWindowDrop(event: DragEvent) {
  event.preventDefault()
}

onMounted(() => {
  window.addEventListener('dragover', preventWindowDrop)
  window.addEventListener('drop', preventWindowDrop)
})

onBeforeUnmount(() => {
  window.removeEventListener('dragover', preventWindowDrop)
  window.removeEventListener('drop', preventWindowDrop)
})
</script>

<template>
  <section>
    <label
      class="dropzone"
      :class="{ dragging: dragDepth > 0 }"
      tabindex="0"
      @keydown.enter.prevent="input?.click()"
      @keydown.space.prevent="input?.click()"
      @dragenter.prevent="dragDepth++"
      @dragleave.prevent="dragDepth = Math.max(0, dragDepth - 1)"
      @dragover.prevent
      @drop.prevent="onDrop"
    >
      <input ref="input" type="file" accept=".pdf,.docx" multiple hidden @change="onPick" />
      <span class="badge">
        <svg class="icon" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 16V4M7 9l5-5 5 5M5 20h14" />
        </svg>
      </span>
      <span class="title">{{ dragDepth > 0 ? 'Release to upload' : 'Add documents' }}</span>
      <span class="subtitle">Drop files here or <span class="browse">browse</span></span>
      <span class="types">PDF · DOCX</span>
    </label>

    <TransitionGroup v-if="items.length" name="fade" tag="ul" class="items">
      <li v-for="item in items" :key="item.id" :class="item.status">
        <div class="row">
          <span class="name" :title="item.name">{{ item.name }}</span>
          <span v-if="item.status === 'uploading'" class="state">{{ Math.round(item.progress * 100) }}%</span>
          <span v-else-if="item.status === 'processing'" class="state">Processing</span>
          <button v-else class="text-button" @click="remove(item.id)">Dismiss</button>
        </div>
        <p v-if="item.message" class="message">{{ item.message }}</p>
        <div v-else class="track" :class="{ indeterminate: item.status === 'processing' }">
          <div class="bar" :style="{ width: `${item.progress * 100}%` }" />
        </div>
      </li>
    </TransitionGroup>
  </section>
</template>

<style scoped>
.dropzone {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 26px 16px 22px;
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius);
  text-align: center;
  cursor: pointer;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.015), transparent);
  transition: border-color 0.2s var(--ease), background 0.2s var(--ease), transform 0.2s var(--ease);
}

.dropzone:hover,
.dropzone:focus-visible {
  border-color: var(--accent-line);
  outline: none;
}

.dropzone.dragging {
  border-style: solid;
  border-color: var(--accent);
  background: var(--accent-soft);
  transform: scale(1.01);
}

.badge {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  margin-bottom: 10px;
  border: 1px solid var(--accent-line);
  border-radius: 50%;
  color: var(--accent);
}

.title {
  font-weight: 500;
}

.subtitle {
  color: var(--muted);
  font-size: 13px;
}

.browse {
  color: var(--accent);
  text-decoration: underline;
  text-decoration-color: var(--accent-line);
  text-underline-offset: 3px;
}

.types {
  margin-top: 8px;
  color: var(--faint);
  font-size: 11px;
  letter-spacing: 0.12em;
}

.items {
  list-style: none;
  margin: 12px 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.items li {
  padding: 10px 12px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--surface);
  font-size: 13px;
}

.items li.error {
  border-color: rgba(224, 138, 126, 0.2);
  background: var(--error-soft);
}

.items li.warning {
  border-color: var(--accent-line);
  background: var(--accent-soft);
}

.row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.state {
  flex-shrink: 0;
  color: var(--muted);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.track {
  position: relative;
  height: 2px;
  margin-top: 10px;
  overflow: hidden;
  border-radius: 2px;
  background: var(--border);
}

.bar {
  height: 100%;
  background: var(--accent);
  transition: width 0.2s var(--ease);
}

.indeterminate .bar {
  width: 35% !important;
  animation: slide 1.3s var(--ease) infinite;
}

@keyframes slide {
  from {
    transform: translateX(-100%);
  }
  to {
    transform: translateX(300%);
  }
}

.message {
  margin: 6px 0 0;
  font-size: 12px;
}

.error .message {
  color: var(--error);
}

.warning .message {
  color: var(--accent-strong);
}

@media (max-width: 760px) {
  .dropzone {
    flex-direction: row;
    justify-content: center;
    gap: 10px;
    padding: 14px;
  }

  .badge {
    width: 28px;
    height: 28px;
    margin: 0;
  }

  .subtitle,
  .types {
    display: none;
  }
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.25s var(--ease), transform 0.25s var(--ease);
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
</style>
