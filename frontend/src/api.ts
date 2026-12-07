export interface DocumentInfo {
  id: string
  name: string
  page_count: number
  chunk_count: number
  created_at: string
}

export interface UploadedDocument extends DocumentInfo {
  pages_without_text: number
}

export interface Citation {
  document_id: string
  document_name: string
  page: number
  quote: string
}

export interface AskResponse {
  answer: string
  found: boolean
  citations: Citation[]
}

const UNREACHABLE = 'Could not reach the server. Make sure the backend is running.'

function errorMessage(status: number, body: string): string {
  try {
    const detail = JSON.parse(body).detail
    if (typeof detail === 'string') return detail
  } catch {
    return status >= 500 ? UNREACHABLE : `Request failed with status ${status}.`
  }
  return `Request failed with status ${status}.`
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, init)
  } catch {
    throw new Error(UNREACHABLE)
  }
  if (!response.ok) throw new Error(errorMessage(response.status, await response.text()))
  return (response.status === 204 ? undefined : await response.json()) as T
}

export function listDocuments(): Promise<DocumentInfo[]> {
  return request('/api/documents')
}

export function deleteDocument(id: string): Promise<void> {
  return request(`/api/documents/${id}`, { method: 'DELETE' })
}

export function askQuestion(question: string, documentIds: string[]): Promise<AskResponse> {
  return request('/api/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, document_ids: documentIds }),
  })
}

export function documentFileUrl(id: string, page: number): string {
  return `/api/documents/${id}/file#page=${page}`
}

export function uploadDocument(file: File, onProgress: (fraction: number) => void): Promise<UploadedDocument> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    const form = new FormData()
    form.append('files', file)
    xhr.open('POST', '/api/documents')
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total)
    }
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) resolve(JSON.parse(xhr.responseText)[0])
      else reject(new Error(errorMessage(xhr.status, xhr.responseText)))
    }
    xhr.onerror = () => reject(new Error(UNREACHABLE))
    xhr.send(form)
  })
}
