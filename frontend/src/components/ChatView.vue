<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { askQuestion, type AskResponse } from '../api'
import CitationCard from './CitationCard.vue'

interface Message {
  id: number
  question: string
  status: 'pending' | 'done' | 'error'
  response?: AskResponse
  error?: string
}

const props = defineProps<{ documentIds: string[]; documentCount: number }>()

const SUGGESTIONS = [
  'Summarize the key points.',
  'What dates or deadlines are mentioned?',
  'What obligations or requirements are described?',
]

const messages = ref<Message[]>([])
const question = ref('')
const textarea = ref<HTMLTextAreaElement>()
const list = ref<HTMLElement>()
let nextId = 0

const waiting = computed(() => messages.value.some((m) => m.status === 'pending'))

const blockedReason = computed(() => {
  if (!props.documentCount) return 'Upload a document to start asking questions.'
  if (!props.documentIds.length) return 'Select at least one document in the sidebar.'
  return ''
})

const scopeLabel = computed(() => {
  const total = props.documentCount
  const count = props.documentIds.length
  if (count === total) return total === 1 ? 'Searching 1 document' : `Searching all ${total} documents`
  return `Searching ${count} of ${total} documents`
})

const canSend = computed(() => !waiting.value && !blockedReason.value && question.value.trim().length > 0)

function resize() {
  const el = textarea.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 200)}px`
}

watch(question, () => nextTick(resize))

onMounted(() => textarea.value?.focus())

async function scrollToBottom() {
  await nextTick()
  list.value?.scrollTo({ top: list.value.scrollHeight, behavior: 'smooth' })
}

async function run(message: Message) {
  message.status = 'pending'
  message.error = undefined
  scrollToBottom()
  try {
    message.response = await askQuestion(message.question, props.documentIds)
    message.status = 'done'
  } catch (error) {
    message.error = error instanceof Error ? error.message : 'Something went wrong.'
    message.status = 'error'
  } finally {
    await scrollToBottom()
    textarea.value?.focus()
  }
}

function send(text: string = question.value) {
  const value = text.trim()
  if (!value || waiting.value || blockedReason.value) return
  messages.value.push({ id: nextId++, question: value, status: 'pending' })
  question.value = ''
  run(messages.value[messages.value.length - 1])
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    send()
  }
}
</script>

<template>
  <section class="chat">
    <div ref="list" class="messages">
      <div v-if="!messages.length" class="welcome">
        <h2>Ask your documents</h2>
        <p>Every answer is drawn only from your files, with each claim linked to the exact page it came from.</p>
        <div v-if="!blockedReason" class="suggestions">
          <button v-for="suggestion in SUGGESTIONS" :key="suggestion" class="suggestion" @click="send(suggestion)">
            {{ suggestion }}
          </button>
        </div>
      </div>

      <TransitionGroup name="rise">
        <article v-for="message in messages" :key="message.id" class="exchange">
          <div class="question">{{ message.question }}</div>

          <div class="answer">
            <div class="avatar" aria-hidden="true">
              <svg viewBox="0 0 24 24"><path d="M12 4 20 12 12 20 4 12Z" /></svg>
            </div>

            <div class="content">
              <div v-if="message.status === 'pending'" class="typing" aria-label="Generating answer">
                <span /><span /><span />
              </div>

              <div v-else-if="message.status === 'error'" class="failed" role="alert">
                <p>{{ message.error }}</p>
                <button class="retry" :disabled="waiting || !!blockedReason" @click="run(message)">
                  <svg class="icon" viewBox="0 0 24 24" aria-hidden="true">
                    <path d="M4 12a8 8 0 0 1 14-5.3L20 9M20 4v5h-5M20 12a8 8 0 0 1-14 5.3L4 15M4 20v-5h5" />
                  </svg>
                  Try again
                </button>
              </div>

              <div v-else-if="message.response && !message.response.found" class="not-found">
                <span class="label">
                  <svg class="icon" viewBox="0 0 24 24" aria-hidden="true">
                    <circle cx="11" cy="11" r="6.5" />
                    <path d="m20 20-4.2-4.2" />
                  </svg>
                  Not found in documents
                </span>
                <p>{{ message.response.answer }}</p>
              </div>

              <template v-else-if="message.response">
                <p class="text">{{ message.response.answer }}</p>
                <div class="sources">
                  <span class="sources-label">Sources</span>
                  <CitationCard
                    v-for="(citation, index) in message.response.citations"
                    :key="index"
                    :citation="citation"
                    :index="index + 1"
                  />
                </div>
              </template>
            </div>
          </div>
        </article>
      </TransitionGroup>
    </div>

    <form class="composer" @submit.prevent="send()">
      <div class="field" :class="{ disabled: !!blockedReason }">
        <textarea
          ref="textarea"
          v-model="question"
          rows="1"
          :placeholder="blockedReason || 'Ask a question about your documents…'"
          :disabled="waiting || !!blockedReason"
          aria-label="Question"
          @keydown="onKeydown"
        />
        <button type="submit" class="send" :disabled="!canSend" aria-label="Send question">
          <svg class="icon" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 19V5M6 11l6-6 6 6" />
          </svg>
        </button>
      </div>
      <div class="hints">
        <span>{{ blockedReason ? '' : scopeLabel }}</span>
        <span><kbd>Enter</kbd> to send · <kbd>Shift</kbd> + <kbd>Enter</kbd> for a new line</span>
      </div>
    </form>
  </section>
</template>

<style scoped>
.chat {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: radial-gradient(1200px 500px at 50% -10%, rgba(200, 169, 110, 0.05), transparent 60%), var(--bg);
}

.messages {
  flex: 1;
  overflow-y: auto;
  padding: 48px 32px 24px;
  display: flex;
  flex-direction: column;
  gap: 40px;
}

.welcome {
  margin: auto;
  max-width: 520px;
  text-align: center;
  animation: appear 0.6s var(--ease);
}

.welcome h2 {
  margin: 0 0 8px;
  font-family: var(--serif);
  font-size: 40px;
  font-weight: 500;
  letter-spacing: -0.01em;
  line-height: 1.1;
}

.welcome p {
  margin: 0 auto;
  max-width: 420px;
  color: var(--muted);
  font-size: 14px;
}

.suggestions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  margin-top: 32px;
}

.suggestion {
  padding: 8px 14px;
  border: 1px solid var(--border-strong);
  border-radius: 999px;
  background: transparent;
  color: var(--muted);
  font-size: 13px;
  cursor: pointer;
  transition: border-color 0.2s, color 0.2s, background 0.2s;
}

.suggestion:hover {
  border-color: var(--accent-line);
  color: var(--text);
  background: var(--accent-soft);
}

.exchange {
  display: flex;
  flex-direction: column;
  gap: 20px;
  width: 100%;
  max-width: 760px;
  margin: 0 auto;
}

.question {
  align-self: flex-end;
  max-width: 78%;
  padding: 12px 16px;
  border: 1px solid var(--border);
  border-radius: 16px 16px 4px 16px;
  background: var(--surface);
  white-space: pre-wrap;
}

.answer {
  display: flex;
  gap: 14px;
}

.avatar {
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border: 1px solid var(--accent-line);
  border-radius: 50%;
}

.avatar svg {
  width: 12px;
  height: 12px;
  fill: var(--accent);
}

.content {
  flex: 1;
  min-width: 0;
  padding-top: 4px;
}

.text {
  margin: 0;
  font-size: 15px;
  line-height: 1.75;
  white-space: pre-wrap;
}

.sources {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 8px;
  margin-top: 20px;
}

.sources-label {
  color: var(--faint);
  font-size: 11px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.typing {
  display: flex;
  gap: 5px;
  padding: 10px 0;
}

.typing span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--accent);
  animation: pulse 1.2s var(--ease) infinite;
}

.typing span:nth-child(2) {
  animation-delay: 0.15s;
}

.typing span:nth-child(3) {
  animation-delay: 0.3s;
}

.not-found {
  padding: 14px 16px;
  border: 1px dashed var(--border-strong);
  border-radius: var(--radius);
  color: var(--muted);
}

.not-found p {
  margin: 0;
  white-space: pre-wrap;
}

.label {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
  color: var(--faint);
  font-size: 11px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.label .icon {
  width: 13px;
  height: 13px;
}

.failed {
  padding: 12px 16px;
  border: 1px solid rgba(224, 138, 126, 0.2);
  border-radius: var(--radius);
  background: var(--error-soft);
  color: var(--error);
}

.failed p {
  margin: 0 0 8px;
}

.retry {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 0;
  border: none;
  background: none;
  color: var(--text);
  font-size: 13px;
  cursor: pointer;
}

.retry .icon {
  width: 14px;
  height: 14px;
}

.retry:hover:not(:disabled) {
  color: var(--accent-strong);
}

.retry:disabled {
  opacity: 0.4;
  cursor: default;
}

.composer {
  padding: 16px 32px 20px;
}

.field {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  max-width: 760px;
  margin: 0 auto;
  padding: 8px 8px 8px 18px;
  border: 1px solid var(--border-strong);
  border-radius: 16px;
  background: var(--surface);
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.35);
  transition: border-color 0.2s;
}

.field:focus-within {
  border-color: var(--accent-line);
}

.field.disabled {
  opacity: 0.6;
}

textarea {
  flex: 1;
  min-height: 24px;
  max-height: 200px;
  padding: 7px 0;
  border: none;
  outline: none;
  resize: none;
  background: transparent;
  color: inherit;
  font: inherit;
  font-size: 15px;
  line-height: 1.6;
}

textarea::placeholder {
  color: var(--faint);
}

.send {
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border: none;
  border-radius: 11px;
  background: var(--accent);
  color: var(--on-accent);
  cursor: pointer;
  transition: background 0.2s, opacity 0.2s, transform 0.2s var(--ease);
}

.send .icon {
  stroke-width: 2;
}

.send:hover:not(:disabled) {
  background: var(--accent-strong);
  transform: translateY(-1px);
}

.send:disabled {
  background: var(--border-strong);
  color: var(--faint);
  cursor: default;
}

.hints {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  max-width: 760px;
  margin: 8px auto 0;
  padding: 0 6px;
  color: var(--faint);
  font-size: 11px;
}

kbd {
  font-family: inherit;
  color: var(--muted);
}

.rise-enter-active {
  transition: opacity 0.4s var(--ease), transform 0.4s var(--ease);
}

.rise-enter-from {
  opacity: 0;
  transform: translateY(8px);
}

@keyframes pulse {
  0%,
  100% {
    opacity: 0.25;
    transform: scale(0.85);
  }
  50% {
    opacity: 1;
    transform: scale(1);
  }
}

@keyframes appear {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
}

@media (max-width: 760px) {
  .messages {
    padding: 28px 16px 16px;
  }

  .composer {
    padding: 12px 16px 16px;
  }

  .welcome h2 {
    font-size: 32px;
  }

  .hints span:last-child {
    display: none;
  }
}
</style>
