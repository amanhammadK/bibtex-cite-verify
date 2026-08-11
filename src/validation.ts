import { z } from "zod";
import { readFileSync } from "fs";
import { fileURLToPath } from "url";
import { dirname, join } from "path";

const __dirname = dirname(fileURLToPath(import.meta.url));
const DATA_PATH = join(__dirname, "..", "data", "dataset.json");

export const ArxivPaperSchema = z.object({
  id: z.string(),
  title: z.string(),
  abstract: z.string(),
  authors: z.array(z.string()).min(1),
  categories: z.array(z.string()).min(1),
  submitted_date: z.string(),
  updated_date: z.string().optional(),
  journal_ref: z.string().nullable().optional(),
  doi: z.string().nullable().optional(),
  citations: z.number().int().min(0),
  downloads: z.number().int().min(0),
  pages: z.number().int().min(1).optional(),
});

export const DatasetSchema = z.array(ArxivPaperSchema);
export type ArxivPaper = z.infer<typeof ArxivPaperSchema>;

export function loadAndValidate(): { valid: ArxivPaper[]; errors: z.ZodError[] } {
  const raw = JSON.parse(readFileSync(DATA_PATH, "utf-8"));
  const valid: ArxivPaper[] = [];
  const errors: z.ZodError[] = [];
  for (const item of raw) {
    const result = ArxivPaperSchema.safeParse(item);
    if (result.success) {
      valid.push(result.data);
    } else {
      errors.push(result.error);
    }
  }
  return { valid, errors };
}

export function validateRecord(record: unknown): record is ArxivPaper {
  return ArxivPaperSchema.safeParse(record).success;
}
