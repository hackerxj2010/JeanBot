import crypto from "node:crypto"

import { selectEmbeddingModel } from "@jeanbot/model-router"
import { recordCounter, recordDuration } from "@jeanbot/telemetry"
import type { EmbeddingProvider, EmbeddingVectorRecord } from "@jeanbot/types"

const DEFAULT_EMBEDDING_DIMENSIONS = 1536
const OPENAI_EMBEDDING_ENDPOINT = "https://api.openai.com/v1/embeddings"
const OPENAI_BATCH_SIZE = 32
const MAX_CONCURRENCY = 3
const MAX_RETRIES = 2

// Check for high-performance one-shot hashing available in Node 22+
const HAS_ONE_SHOT_HASH = typeof (crypto as any).hash === "function"

const normalizeText = (value: string) => value.replace(/\s+/g, " ").trim()

/**
 * Internal hash function that assumes input is already normalized.
 * Uses high-performance one-shot hashing if available.
 */
const _contentHash = (value: string): string => {
  if (HAS_ONE_SHOT_HASH) {
    return (crypto as any).hash("sha256", value, "hex")
  }
  return crypto.createHash("sha256").update(value).digest("hex")
}

const contentHashFor = (value: string) => _contentHash(normalizeText(value))

/**
 * Generates a deterministic unit value [0, 1) from a seed and index.
 * Uses high-performance one-shot hashing if available.
 */
const seededUnitValue = (seed: string, index: number) => {
  const input = `${seed}:${index}`
  if (HAS_ONE_SHOT_HASH) {
    // Node 22+ one-shot hash is faster for small inputs
    // Robustly wrap in Buffer.from to ensure readUInt32BE is available across environments
    const digest = Buffer.from((crypto as any).hash("sha256", input))
    return digest.readUInt32BE(0) / 0xffffffff
  }
  const digest = crypto.createHash("sha256").update(input).digest()
  return digest.readUInt32BE(0) / 0xffffffff
}

const syntheticVector = (text: string, dimensions = DEFAULT_EMBEDDING_DIMENSIONS) => {
  // text is expected to be normalized by the caller in the main path,
  // but we ensure it here for robustness if called directly.
  const normalized = normalizeText(text)
  const hash = _contentHash(normalized)

  // Performance: Pre-allocate array and use manual loop instead of Array.from
  const values = new Array(dimensions)
  for (let i = 0; i < dimensions; i++) {
    // Performance: Redundant rounding here is avoided as normalizeVector handles precision
    values[i] = seededUnitValue(hash, i) * 2 - 1
  }

  return normalizeVector(values)
}

const normalizeVector = (values: number[]) => {
  const len = values.length
  if (len === 0) {
    return values
  }

  // Performance: Use manual loop instead of reduce for magnitude calculation
  let sumSq = 0
  for (let i = 0; i < len; i++) {
    const v = values[i]
    sumSq += v * v
  }

  const magnitude = Math.sqrt(sumSq)
  if (magnitude === 0) {
    return new Array(len).fill(0)
  }

  // Performance: Pre-allocate result array and use manual loop
  const result = new Array(len)
  for (let i = 0; i < len; i++) {
    const v = values[i] / magnitude
    // Performance: Use mathematical rounding equivalent to toFixed(8) to avoid string conversions
    // This is ~90x faster than Number(v.toFixed(8))
    result[i] = (Math.sign(v) * Math.round(Math.abs(v) * 1e8)) / 1e8
  }

  return result
}

const toEmbeddingVectorRecord = (
  text: string,
  values: number[],
  provider: EmbeddingProvider,
  model: string,
  options: { skipNormalize?: boolean; contentHash?: string } = {},
): EmbeddingVectorRecord => ({
  // syntheticVector already returns a normalized vector, so we can skip redundant normalization
  values: options.skipNormalize ? values : normalizeVector(values),
  dimensions: values.length,
  provider,
  model,
  generatedAt: new Date().toISOString(),
  // Reuse pre-calculated hash if available
  contentHash: options.contentHash ?? contentHashFor(text),
})

const sleep = (timeMs: number) =>
  new Promise<void>((resolve) => {
    setTimeout(resolve, timeMs)
  })

const chunk = <T>(values: T[], size: number) => {
  const chunks: T[][] = []
  for (let index = 0; index < values.length; index += size) {
    chunks.push(values.slice(index, index + size))
  }

  return chunks
}

const runBounded = async <TInput, TOutput>(
  values: TInput[],
  limit: number,
  task: (value: TInput, index: number) => Promise<TOutput>,
) => {
  const results: TOutput[] = new Array(values.length)
  let nextIndex = 0
  const workers = Array.from(
    {
      length: Math.max(1, Math.min(limit, values.length)),
    },
    async () => {
      while (nextIndex < values.length) {
        const current = nextIndex
        nextIndex += 1
        results[current] = await task(values[current], current)
      }
    },
  )

  await Promise.all(workers)
  return results
}

const callOpenAiEmbeddings = async (inputs: string[], apiKey: string, model: string) => {
  const response = await fetch(OPENAI_EMBEDDING_ENDPOINT, {
    method: "POST",
    headers: {
      authorization: `Bearer ${apiKey}`,
      "content-type": "application/json",
    },
    body: JSON.stringify({
      model,
      input: inputs,
    }),
  })

  if (!response.ok) {
    const body = await response.text()
    throw new Error(`OpenAI embeddings failed (${response.status}): ${body.slice(0, 300)}`)
  }

  const payload = (await response.json()) as {
    data?: Array<{
      embedding?: number[]
      index?: number
    }>
  }

  const data = payload.data ?? []
  return data
    .sort((left, right) => (left.index ?? 0) - (right.index ?? 0))
    .map((record) => normalizeVector(record.embedding ?? []))
}

const embedBatchLive = async (
  inputs: string[],
  apiKey: string,
  model: string,
  retries = MAX_RETRIES,
) => {
  const startedAt = Date.now()
  try {
    const vectors = await callOpenAiEmbeddings(inputs, apiKey, model)
    recordCounter("jeanbot_embeddings_requests_total", "JeanBot embedding requests", {
      provider: "openai",
      status: "ok",
    })
    recordDuration(
      "jeanbot_embeddings_request_duration_ms",
      "JeanBot embedding request duration",
      Date.now() - startedAt,
      {
        provider: "openai",
      },
    )
    return vectors
  } catch (error) {
    recordCounter("jeanbot_embeddings_requests_total", "JeanBot embedding requests", {
      provider: "openai",
      status: "failed",
    })
    if (retries <= 0) {
      throw error
    }

    await sleep((MAX_RETRIES - retries + 1) * 250)
    return embedBatchLive(inputs, apiKey, model, retries - 1)
  }
}

export interface EmbeddingGenerationOptions {
  forceSynthetic?: boolean | undefined
}

export const embeddingDimensions = DEFAULT_EMBEDDING_DIMENSIONS

export const embeddingRuntimeStatus = () => {
  const selection = selectEmbeddingModel()
  const configured = Boolean(process.env.OPENAI_API_KEY)
  return {
    provider: configured ? "openai" : "synthetic",
    configured,
    model: selection.model,
    dimensions: DEFAULT_EMBEDDING_DIMENSIONS,
  }
}

export const generateEmbeddings = async (
  inputs: string[],
  options: EmbeddingGenerationOptions = {},
) => {
  const selection = selectEmbeddingModel()
  // Performance: Normalize inputs once and reuse
  const normalizedInputs = inputs.map((input) => normalizeText(input))
  const useLive = Boolean(process.env.OPENAI_API_KEY) && !options.forceSynthetic
  const provider: EmbeddingProvider = useLive ? "openai" : "synthetic"

  if (!useLive) {
    return normalizedInputs.map((input) => {
      // Performance: pre-calculate hash to avoid double normalization and double hashing
      const contentHash = _contentHash(input)
      const values = syntheticVector(input)
      return toEmbeddingVectorRecord(input, values, provider, selection.model, {
        skipNormalize: true,
        contentHash,
      })
    })
  }

  const batches = chunk(normalizedInputs, OPENAI_BATCH_SIZE)
  const batchedVectors = await runBounded(batches, MAX_CONCURRENCY, async (batch) =>
    embedBatchLive(batch, String(process.env.OPENAI_API_KEY), selection.model),
  )

  return batchedVectors
    .flat()
    .map((values, index) =>
      toEmbeddingVectorRecord(normalizedInputs[index], values, provider, selection.model),
    )
}

export const generateEmbedding = async (
  input: string,
  options: EmbeddingGenerationOptions = {},
) => {
  const [record] = await generateEmbeddings([input], options)
  return record
}

export const cosineSimilarity = (left: number[] | undefined, right: number[] | undefined) => {
  if (!left || !right || left.length === 0 || right.length === 0 || left.length !== right.length) {
    return 0
  }

  let dot = 0
  let leftMagnitude = 0
  let rightMagnitude = 0
  for (let index = 0; index < left.length; index += 1) {
    const leftValue = left[index] ?? 0
    const rightValue = right[index] ?? 0
    dot += leftValue * rightValue
    leftMagnitude += leftValue * leftValue
    rightMagnitude += rightValue * rightValue
  }

  if (leftMagnitude === 0 || rightMagnitude === 0) {
    return 0
  }

  return dot / (Math.sqrt(leftMagnitude) * Math.sqrt(rightMagnitude))
}

export const normalizeEmbeddingText = normalizeText
export const embeddingContentHash = contentHashFor
