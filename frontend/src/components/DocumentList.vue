<script setup lang="ts">
import { computed, ref } from 'vue'
import type { DocumentInfo } from '../api'

const props = defineProps<{
  documents: DocumentInfo[]
  selected: Set<string>
  deleting: Set<string>
  loading: boolean
}>()

const emit = defineEmits<{
  toggle: [id: string]
  selectAll: [value: boolean]
  delete: [document: DocumentInfo]
}>()

const confirming = ref<string | null>(null)

const allSelected = computed(() => props.documents.length > 0 && props.selected.size >= props.documents.length)

function fileType(name: string): string {
  return name.split('.').pop()?.toUpperCase() ?? ''
}

function confirmDelete(document: DocumentInfo) {
  confirming.value = null
  emit('delete', document)
}
</script>

<template>
  <section class="documents">
    <header>
      <h2>
        Documents
        <span v-if="documents.length" class="count">{{ selected.size }}/{{ documents.length }}</span>
      </h2>
      <button v-if="documents.length > 1" class="text-button" @click="emit('selectAll', !allSelected)">
        {{ allSelected ? 'Clear' : 'Select all' }}
      </button>
    </header>

    <div v-if="loading" class="skeletons">
      <div v-for="n in 3" :key="n" class="skeleton" />
    </div>

    <p v-else-if="!documents.length" class="empty">Your library is empty. Uploaded documents will appear here.</p>

    <TransitionGroup v-else name="list" tag="ul">
      <li
        v-for="document in documents"
        :key="document.id"
        :class="{ off: !selected.has(document.id), busy: deleting.has(document.id) }"
      >
        <template v-if="confirming === document.id">
          <span class="confirm-text">Delete <strong>{{ document.name }}</strong>?</span>
          <div class="confirm-actions">
            <button class="text-button" @click="confirming = null">Cancel</button>
            <button class="danger" @click="confirmDelete(document)">Delete</button>
          </div>
        </template>
        <template v-else>
          <label>
            <input type="checkbox" :checked="selected.has(document.id)" @change="emit('toggle', document.id)" />
            <span class="info">
              <span class="name" :title="document.name">{{ document.name }}</span>
              <span class="meta">
                {{ fileType(document.name) }} · {{ document.page_count }}
                {{ document.page_count === 1 ? 'page' : 'pages' }}
              </span>
            </span>
          </label>
          <button
            class="delete"
            :disabled="deleting.has(document.id)"
            :aria-label="`Delete ${document.name}`"
            @click="confirming = document.id"
          >
            <svg class="icon" viewBox="0 0 24 24" aria-hidden="true">
              <path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4h6v3" />
            </svg>
          </button>
        </template>
      </li>
    </TransitionGroup>
  </section>
</template>

<style scoped>
header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 0 4px 10px;
}

h2 {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  color: var(--muted);
  font-size: 11px;
  font-weight: 500;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.count {
  color: var(--faint);
  letter-spacing: 0.04em;
  font-variant-numeric: tabular-nums;
}

.empty {
  margin: 0 4px;
  color: var(--faint);
  font-size: 13px;
}

ul {
  position: relative;
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

li {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 52px;
  padding: 8px 8px 8px 10px;
  border: 1px solid transparent;
  border-radius: 10px;
  transition: background 0.15s, border-color 0.15s, opacity 0.15s;
}

li:hover {
  background: var(--surface);
  border-color: var(--border);
}

li.busy {
  opacity: 0.4;
  pointer-events: none;
}

label {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 12px;
  cursor: pointer;
}

input {
  appearance: none;
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 16px;
  height: 16px;
  margin: 0;
  border: 1px solid var(--border-strong);
  border-radius: 4px;
  background: transparent;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s;
}

input::after {
  content: '';
  width: 8px;
  height: 4px;
  margin-top: -2px;
  border-left: 1.5px solid var(--on-accent);
  border-bottom: 1.5px solid var(--on-accent);
  transform: rotate(-45deg) scale(0);
  transition: transform 0.15s var(--ease);
}

input:checked {
  border-color: var(--accent);
  background: var(--accent);
}

input:checked::after {
  transform: rotate(-45deg) scale(1);
}

.info {
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  transition: color 0.15s;
}

li.off .name {
  color: var(--muted);
}

.meta {
  color: var(--faint);
  font-size: 11px;
  letter-spacing: 0.04em;
}

.delete {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border: none;
  border-radius: 8px;
  background: none;
  color: var(--faint);
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.15s, color 0.15s, background 0.15s;
}

li:hover .delete,
.delete:focus-visible {
  opacity: 1;
}

.delete:hover {
  color: var(--error);
  background: var(--error-soft);
}

.confirm-text {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  color: var(--muted);
}

.confirm-text strong {
  color: var(--text);
  font-weight: 500;
}

.confirm-actions {
  display: flex;
  gap: 4px;
}

.danger {
  padding: 4px 10px;
  border: 1px solid rgba(224, 138, 126, 0.3);
  border-radius: 6px;
  background: var(--error-soft);
  color: var(--error);
  font-size: 12px;
  cursor: pointer;
}

.danger:hover {
  background: rgba(224, 138, 126, 0.16);
}

.skeletons {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.skeleton {
  height: 44px;
  border-radius: 10px;
  background: linear-gradient(90deg, var(--surface) 0%, var(--surface-hover) 50%, var(--surface) 100%);
  background-size: 200% 100%;
  animation: shimmer 1.4s linear infinite;
}

@keyframes shimmer {
  to {
    background-position: -200% 0;
  }
}

.list-enter-active,
.list-leave-active {
  transition: opacity 0.3s var(--ease), transform 0.3s var(--ease);
}

.list-enter-from {
  opacity: 0;
  transform: translateY(-6px);
}

.list-leave-to {
  opacity: 0;
  transform: translateX(-8px);
}

.list-leave-active {
  position: absolute;
  width: 100%;
}

.list-move {
  transition: transform 0.3s var(--ease);
}

@media (hover: none) {
  .delete {
    opacity: 1;
  }
}
</style>
