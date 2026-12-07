<script setup lang="ts">
import { documentFileUrl, type Citation } from '../api'

defineProps<{ citation: Citation; index: number }>()
</script>

<template>
  <a
    class="citation"
    :href="documentFileUrl(citation.document_id, citation.page)"
    target="_blank"
    rel="noopener"
    :aria-label="`Source ${index}: ${citation.document_name}, page ${citation.page}. Opens in a new tab.`"
  >
    <span class="number">{{ index }}</span>
    <div class="body">
      <blockquote>{{ citation.quote }}</blockquote>
      <div class="source">
        <span class="name">{{ citation.document_name }}</span>
        <span class="dot">·</span>
        <span class="page">Page {{ citation.page }}</span>
        <svg class="icon open" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" />
        </svg>
      </div>
    </div>
  </a>
</template>

<style scoped>
.citation {
  display: flex;
  gap: 14px;
  padding: 14px 16px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface);
  color: inherit;
  text-decoration: none;
  transition: border-color 0.2s var(--ease), background 0.2s var(--ease), transform 0.2s var(--ease);
}

.citation:hover {
  border-color: var(--accent-line);
  background: var(--surface-hover);
  transform: translateY(-1px);
}

.number {
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  margin-top: 2px;
  border: 1px solid var(--accent-line);
  border-radius: 50%;
  color: var(--accent);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}

.body {
  min-width: 0;
  flex: 1;
}

blockquote {
  margin: 0;
  font-family: var(--serif);
  font-size: 17px;
  font-style: italic;
  line-height: 1.45;
  color: var(--text);
  white-space: pre-line;
}

blockquote::before {
  content: '“';
  color: var(--accent);
}

blockquote::after {
  content: '”';
  color: var(--accent);
}

.source {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
  color: var(--muted);
  font-size: 12px;
}

.name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dot {
  color: var(--faint);
}

.page {
  flex-shrink: 0;
}

.open {
  width: 13px;
  height: 13px;
  margin-left: auto;
  opacity: 0;
  color: var(--accent);
  transition: opacity 0.2s;
}

.citation:hover .open,
.citation:focus-visible .open {
  opacity: 1;
}
</style>
