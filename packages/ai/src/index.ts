import crypto from "node:crypto";

import { selectEmbeddingModel } from "@jeanbot/model-router";
import { recordCounter, recordDuration } from "@jeanbot/telemetry";
import type { EmbeddingProvider, EmbeddingVectorRecord } from "@jeanbot/types";

const DEFAULT_EMBEDDING_DIMENSIONS = 1536;
const OPENAI_EMBEDDING_ENDPOINT = "https://api.openai.com/v1/embeddings";
const OPENAI_BATCH_SIZE = 32;
const MAX_CONCURRENCY = 3;
const MAX_RETRIES = 2;

const normalizeText = (value: string) => value.replace(/\s+/g, " ").trim();

/**
 * Optimizes hashing using Node 22's one-shot crypto.hash API.
 * Falls back to createHash if unavailable (though engines specify Node >=22).
 */
const fastHash = (data: string | Buffer, encoding?: "hex") => {
  // @ts-expect-error - crypto.hash is available in Node 22 but missing in some types
  if (typeof crypto.hash === "function") {
    // @ts-expect-error - crypto.hash returns Buffer, Uint8Array or string based on encoding
    return crypto.hash("sha256", data, encoding);
  }
  const hash = crypto.createHash("sha256").update(data);
  return encoding ? hash.digest(encoding) : hash.digest();
};

const contentHashFor = (value: string, skipNormalize = false) => {
  const normalized = skipNormalize ? value : normalizeText(value);
  return fastHash(normalized, "hex") as string;
};

const seededUnitValue = (seed: string, index: number) => {
  const digest = fastHash(`${seed}:${index}`) as Buffer;
  // crypto.hash returns Uint8Array in Node 22, Buffer.from ensures compatibility with readUInt32BE
  const int = Buffer.from(digest).readUInt32BE(0);
  return int / 0xffffffff;
};

const syntheticVector = (text: string, dimensions = DEFAULT_EMBEDDING_DIMENSIONS, skipNormalize = false) => {
  const normalized = skipNormalize ? text : normalizeText(text);
  const hash = contentHashFor(normalized, true);
  const values = new Array(dimensions);
  for (let i = 0; i < dimensions; i++) {
    const centered = seededUnitValue(hash, i) * 2 - 1;
    // Faster equivalent of Number(val.toFixed(8)) using math instead of string conversion
    values[i] = Math.round(centered * 1e8) / 1e8;
  }
  // Maintain bit-for-bit determinism by rounding even for synthetic vectors
  return normalizeVector(values);
};

const normalizeVector = (values: number[]) => {
  const length = values.length;
  if (length === 0) {
    return values;
  }

  let sumSq = 0;
  for (let i = 0; i < length; i++) {
    const val = values[i];
    if (val !== undefined) {
      sumSq += val * val;
    }
  }

  const magnitude = Math.sqrt(sumSq);
  const result = new Array(length);

  if (magnitude === 0) {
    for (let i = 0; i < length; i++) {
      result[i] = 0;
    }
    return result;
  }

  for (let i = 0; i < length; i++) {
    const val = values[i];
    if (val !== undefined) {
      const normalized = val / magnitude;
      result[i] = Math.round(normalized * 1e8) / 1e8;
    } else {
      result[i] = 0;
    }
  }
  return result;
};

const toEmbeddingVectorRecord = (
  text: string,
  values: number[],
  provider: EmbeddingProvider,
  model: string,
  options: { skipNormalize?: boolean; skipNormalizeVector?: boolean } = {}
): EmbeddingVectorRecord => ({
  values: options.skipNormalizeVector ? values : normalizeVector(values),
  dimensions: values.length,
  provider,
  model,
  generatedAt: new Date().toISOString(),
  contentHash: contentHashFor(text, options.skipNormalize)
});

const sleep = (timeMs: number) =>
  new Promise<void>((resolve) => {
    setTimeout(resolve, timeMs);
  });

const chunk = <T>(values: T[], size: number) => {
  const chunks: T[][] = [];
  for (let index = 0; index < values.length; index += size) {
    chunks.push(values.slice(index, index + size));
  }

  return chunks;
};

const runBounded = async <TInput, TOutput>(
  values: TInput[],
  limit: number,
  task: (value: TInput, index: number) => Promise<TOutput>
) => {
  const results: TOutput[] = new Array(values.length);
  let nextIndex = 0;
  const workers = Array.from({
    length: Math.max(1, Math.min(limit, values.length))
  }, async () => {
    while (nextIndex < values.length) {
      const current = nextIndex;
      nextIndex += 1;
      results[current] = await task(values[current], current);
    }
  });

  await Promise.all(workers);
  return results;
};

const callOpenAiEmbeddings = async (
  inputs: string[],
  apiKey: string,
  model: string
) => {
  const response = await fetch(OPENAI_EMBEDDING_ENDPOINT, {
    method: "POST",
    headers: {
      authorization: `Bearer ${apiKey}`,
      "content-type": "application/json"
    },
    body: JSON.stringify({
      model,
      input: inputs
    })
  });

  if (!response.ok) {
    const body = await response.text();
    throw new Error(`OpenAI embeddings failed (${response.status}): ${body.slice(0, 300)}`);
  }

  const payload = (await response.json()) as {
    data?: Array<{
      embedding?: number[];
      index?: number;
    }>;
  };

  const data = payload.data ?? [];
  return data
    .sort((left, right) => (left.index ?? 0) - (right.index ?? 0))
    .map((record) => normalizeVector(record.embedding ?? []));
};

const embedBatchLive = async (
  inputs: string[],
  apiKey: string,
  model: string,
  retries = MAX_RETRIES
) => {
  const startedAt = Date.now();
  try {
    const vectors = await callOpenAiEmbeddings(inputs, apiKey, model);
    recordCounter("jeanbot_embeddings_requests_total", "JeanBot embedding requests", {
      provider: "openai",
      status: "ok"
    });
    recordDuration(
      "jeanbot_embeddings_request_duration_ms",
      "JeanBot embedding request duration",
      Date.now() - startedAt,
      {
        provider: "openai"
      }
    );
    return vectors;
  } catch (error) {
    recordCounter("jeanbot_embeddings_requests_total", "JeanBot embedding requests", {
      provider: "openai",
      status: "failed"
    });
    if (retries <= 0) {
      throw error;
    }

    await sleep((MAX_RETRIES - retries + 1) * 250);
    return embedBatchLive(inputs, apiKey, model, retries - 1);
  }
};

export interface EmbeddingGenerationOptions {
  forceSynthetic?: boolean | undefined;
}

export const embeddingDimensions = DEFAULT_EMBEDDING_DIMENSIONS;

export const embeddingRuntimeStatus = () => {
  const selection = selectEmbeddingModel();
  const configured = Boolean(process.env.OPENAI_API_KEY);
  return {
    provider: configured ? "openai" : "synthetic",
    configured,
    model: selection.model,
    dimensions: DEFAULT_EMBEDDING_DIMENSIONS
  };
};

export const generateEmbeddings = async (
  inputs: string[],
  options: EmbeddingGenerationOptions = {}
) => {
  const selection = selectEmbeddingModel();
  const normalizedInputs = inputs.map((input) => normalizeText(input));
  const useLive = Boolean(process.env.OPENAI_API_KEY) && !options.forceSynthetic;
  const provider: EmbeddingProvider = useLive ? "openai" : "synthetic";

  if (!useLive) {
    return normalizedInputs.map((input) =>
      toEmbeddingVectorRecord(
        input,
        syntheticVector(input, DEFAULT_EMBEDDING_DIMENSIONS, true),
        provider,
        selection.model,
        { skipNormalize: true, skipNormalizeVector: true }
      )
    );
  }

  const batches = chunk(normalizedInputs, OPENAI_BATCH_SIZE);
  const batchedVectors = await runBounded(batches, MAX_CONCURRENCY, async (batch) =>
    embedBatchLive(batch, String(process.env.OPENAI_API_KEY), selection.model)
  );

  return batchedVectors
    .flat()
    .map((values, index) => {
      const input = normalizedInputs[index];
      if (input === undefined) {
        throw new Error(`Input at index ${index} is missing.`);
      }
      return toEmbeddingVectorRecord(
        input,
        values,
        provider,
        selection.model,
        { skipNormalize: true }
      );
    });
};

export const generateEmbedding = async (
  input: string,
  options: EmbeddingGenerationOptions = {}
) => {
  const [record] = await generateEmbeddings([input], options);
  return record;
};

export const cosineSimilarity = (left: number[] | undefined, right: number[] | undefined) => {
  if (!left || !right || left.length === 0 || right.length === 0 || left.length !== right.length) {
    return 0;
  }

  let dot = 0;
  let leftMagnitude = 0;
  let rightMagnitude = 0;
  for (let index = 0; index < left.length; index += 1) {
    const leftValue = left[index] ?? 0;
    const rightValue = right[index] ?? 0;
    dot += leftValue * rightValue;
    leftMagnitude += leftValue * leftValue;
    rightMagnitude += rightValue * rightValue;
  }

  if (leftMagnitude === 0 || rightMagnitude === 0) {
    return 0;
  }

  return dot / (Math.sqrt(leftMagnitude) * Math.sqrt(rightMagnitude));
};

export const normalizeEmbeddingText = normalizeText;
export const embeddingContentHash = contentHashFor;
