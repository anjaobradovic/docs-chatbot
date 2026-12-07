<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { deleteDocument, listDocuments, type DocumentInfo } from './api'
import ChatView from './components/ChatView.vue'
import DocumentList from './components/DocumentList.vue'
import UploadPanel from './components/UploadPanel.vue'

const documents = ref<DocumentInfo[]>([])
const selected = ref(new Set<string>())
const deleting = ref(new Set<string>())
const loading = ref(true)
const error = ref('')

const selectedIds = computed(() => documents.value.filter((d) => selected.value.has(d.id)).map((d) => d.id))

onMounted(async () => {
  try {
    documents.value = await listDocuments()
    selected.value = new Set(documents.value.map((d) => d.id))
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Could not load documents.'
  } finally {
    loading.value = false
  }
})

function onUploaded(document: DocumentInfo) {
  documents.value.unshift(document)
  selected.value.add(document.id)
}

function toggle(id: string) {
  if (selected.value.has(id)) selected.value.delete(id)
  else selected.value.add(id)
}

function selectAll(value: boolean) {
  selected.value = new Set(value ? documents.value.map((d) => d.id) : [])
}

async function remove(document: DocumentInfo) {
  deleting.value.add(document.id)
  error.value = ''
  try {
    await deleteDocument(document.id)
    documents.value = documents.value.filter((d) => d.id !== document.id)
    selected.value.delete(document.id)
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Could not delete the document.'
  } finally {
    deleting.value.delete(document.id)
  }
}
</script>

<template>
  <div class="layout">
    <aside class="sidebar">
      <header class="brand">
        <h1>Docs Chatbot</h1>
        <p>Cited answers from your files</p>
      </header>

      <UploadPanel @uploaded="onUploaded" />

      <p v-if="error" class="error" role="alert">
        <span>{{ error }}</span>
        <button class="text-button" @click="error = ''">Dismiss</button>
      </p>

      <DocumentList
        :documents="documents"
        :selected="selected"
        :deleting="deleting"
        :loading="loading"
        @toggle="toggle"
        @select-all="selectAll"
        @delete="remove"
      />
    </aside>

    <main class="main">
      <ChatView :document-ids="selectedIds" :document-count="documents.length" />
    </main>
  </div>
</template>

<style scoped>
.layout {
  display: grid;
  grid-template-columns: 320px 1fr;
  height: 100vh;
  height: 100dvh;
}

.sidebar {
  display: flex;
  flex-direction: column;
  gap: 28px;
  padding: 28px 20px;
  overflow-y: auto;
  border-right: 1px solid var(--border);
  background: var(--sidebar);
}

.brand {
  padding: 0 4px;
}

h1 {
  margin: 0;
  font-family: var(--serif);
  font-size: 22px;
  font-weight: 600;
  letter-spacing: 0.01em;
  line-height: 1.1;
}

.brand p {
  margin: 2px 0 0;
  color: var(--muted);
  font-size: 12px;
}

.error {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
  margin: 0;
  padding: 10px 12px;
  border: 1px solid rgba(224, 138, 126, 0.2);
  border-radius: 10px;
  color: var(--error);
  background: var(--error-soft);
  font-size: 13px;
}

.main {
  min-width: 0;
  min-height: 0;
}

@media (max-width: 760px) {
  .layout {
    grid-template-columns: 1fr;
    grid-template-rows: auto 1fr;
  }

  .sidebar {
    max-height: 45dvh;
    gap: 20px;
    padding: 20px 16px;
    border-right: none;
    border-bottom: 1px solid var(--border);
  }
}
</style>
