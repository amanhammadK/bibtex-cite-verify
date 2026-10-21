import { readFileSync } from "fs";
import { fileURLToPath } from "url";
import { dirname, join } from "path";

const __dirname = dirname(fileURLToPath(import.meta.url));
const DATA_PATH = join(__dirname, "..", "data", "dataset.json");

export interface DataRecord { [key: string]: any; }

function load(): DataRecord[] {
  try {
    return JSON.parse(readFileSync(DATA_PATH, "utf-8"));
  } catch {
    return [];
  }
}

function numericValues(rows: DataRecord[], field: string): number[] {
  return rows.map((r) => r[field]).filter((v) => typeof v === "number" && !isNaN(v));
}

function mean(vals: number[]): number { return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : 0; }
function stddev(vals: number[]): number {
  if (vals.length < 2) return 0;
  const m = mean(vals);
  return Math.sqrt(vals.reduce((s, v) => s + (v - m) ** 2, 0) / (vals.length - 1));
}
function percentile(vals: number[], p: number): number {
  if (!vals.length) return 0;
  const s = [...vals].sort((a, b) => a - b);
  const idx = (p / 100) * (s.length - 1);
  const lo = Math.floor(idx), hi = Math.ceil(idx);
  return lo === hi ? s[lo] : s[lo] + (s[hi] - s[lo]) * (idx - lo);
}
function median(vals: number[]): number { return percentile(vals, 50); }
function round(n: number | null | undefined, dp = 2): number | null {
  if (n == null || isNaN(n)) return null;
  return Math.round(n * 10 ** dp) / 10 ** dp;
}
function monthOf(dateStr: string): number {
  const d = new Date(dateStr);
  return isNaN(d.getTime()) ? 0 : d.getMonth() + 1;
}
function quarterOf(month: number): string {
  return month > 0 ? `Q${Math.ceil(month / 3)}` : "Q?";
}
const STOPWORDS = new Set(["a", "an", "the", "and", "or", "but", "for", "with", "via", "from", "into", "over", "under", "our", "we", "of", "in", "on", "to", "is", "are", "using", "towards", "new", "novel", "large", "based", "methods", "approach", "approaches", "method", "results", "result", "performance", "state", "art", "real", "world", "we", "present", "achieves", "demonstrate", "significant", "improved", "consistent", "reduced", "comparable", "improves", "improving", "existing", "over", "best", "high", "first", "second", "third", "et", "al", "more", "than", "can", "be", "show", "shows", "shown", "propose", "proposed", "this", "that", "these", "those", "their", "them", "not", "no", "also", "very", "much", "many", "such", "which", "who", "what", "when", "where", "why", "how", "all", "any", "both", "each", "few", "most", "other", "some"]);

function tokenize(text: string): string[] {
  return (text || "")
    .toLowerCase()
    .replace(/[^a-z0-9\s-]/g, " ")
    .split(/\s+/)
    .filter((t) => t.length >= 3 && !STOPWORDS.has(t));
}

export interface QueryResult {
  total: number;
  returned: number;
  offset: number;
  records: DataRecord[];
}

export async function query(
  filters: DataRecord = {},
  limit = 25,
  offset = 0,
  sortBy?: string,
  sortDir: "asc" | "desc" = "asc"
): Promise<QueryResult> {
  let rows = load();
  for (const [key, value] of Object.entries(filters)) {
    rows = rows.filter((r) => String(r[key]) === String(value));
  }
  if (sortBy) {
    rows.sort((a, b) => {
      const va = a[sortBy], vb = b[sortBy];
      if (va === vb) return 0;
      const cmp = va < vb ? -1 : 1;
      return sortDir === "asc" ? cmp : -cmp;
    });
  }
  const total = rows.length;
  const records = rows.slice(offset, offset + limit);
  return { total, returned: records.length, offset, records };
}

export async function getRecord(idValue: string, idField = "id"): Promise<DataRecord | null> {
  const rows = load();
  return rows.find((r) => String(r[idField]) === String(idValue)) ?? null;
}

export async function stats(fields?: string[]): Promise<DataRecord> {
  const rows = load();
  const numeric: Record<string, number[]> = {};
  const categorical: Record<string, Record<string, number>> = {};
  for (const r of rows) {
    for (const [k, v] of Object.entries(r)) {
      if (fields && !fields.includes(k)) continue;
      if (typeof v === "number" && !isNaN(v)) {
        (numeric[k] = numeric[k] || []).push(v);
      } else if (typeof v === "string" || typeof v === "boolean") {
        const key = String(v);
        if (!categorical[k]) categorical[k] = {};
        categorical[k][key] = (categorical[k][key] || 0) + 1;
      }
    }
  }
  const numericFields: Record<string, any> = {};
  for (const [k, vals] of Object.entries(numeric)) {
    numericFields[k] = {
      min: round(Math.min(...vals)), max: round(Math.max(...vals)),
      mean: round(mean(vals)), median: round(median(vals)),
      stddev: round(stddev(vals)), p25: round(percentile(vals, 25)),
      p75: round(percentile(vals, 75)), p95: round(percentile(vals, 95)),
    };
  }
  return { count: rows.length, numericFields, categoricalFields: categorical };
}

/* ------------------------- Research Analytics ------------------------- */

export async function citationNetworkAnalysis(): Promise<DataRecord> {
  const rows = load();
  const citations = numericValues(rows, "citations");
  const totalCitations = citations.reduce((s, v) => s + v, 0);
  const sorted = [...citations].sort((a, b) => a - b);
  const gini = (() => {
    if (!sorted.length) return 0;
    const n = sorted.length;
    const cum = sorted.reduce((acc, v) => acc + v, 0) || 1;
    let num = 0;
    for (let i = 0; i < n; i++) num += (i + 1) * sorted[i];
    return (2 * num) / (n * cum) - (n + 1) / n;
  })();
  const byCategory: Record<string, number[]> = {};
  for (const r of rows) {
    const cat = Array.isArray(r.categories) && r.categories.length ? String(r.categories[0]) : String(r.categories);
    (byCategory[cat] = byCategory[cat] || []).push(Number(r.citations) || 0);
  }
  const catStats: DataRecord = {};
  for (const [cat, vals] of Object.entries(byCategory)) {
    catStats[cat] = { papers: vals.length, meanCitations: round(mean(vals)), medianCitations: round(median(vals)) };
  }
  const topCited = [...rows]
    .map((r) => ({ id: r.id, title: r.title, citations: Number(r.citations) || 0, downloads: Number(r.downloads) || 0 }))
    .sort((a, b) => b.citations - a.citations)
    .slice(0, 10);
  const authorCitations: Record<string, number[]> = {};
  for (const r of rows) {
    const authors = Array.isArray(r.authors) ? r.authors : [];
    for (const a of authors) {
      (authorCitations[String(a)] = authorCitations[String(a)] || []).push(Number(r.citations) || 0);
    }
  }
  const authorH = (vals: number[]): number => {
    const s = [...vals].sort((a, b) => b - a);
    let h = 0;
    for (let i = 0; i < s.length; i++) if (s[i] >= i + 1) h = i + 1;
    return h;
  };
  const influentialAuthors = Object.entries(authorCitations)
    .map(([name, vals]) => ({ author: name, papers: vals.length, totalCitations: vals.reduce((s, v) => s + v, 0), hIndex: authorH(vals) }))
    .sort((a, b) => b.hIndex - a.hIndex)
    .slice(0, 10);
  const avgCoauthors = rows.length ? rows.reduce((s, r) => s + (Array.isArray(r.authors) ? r.authors.length : 0), 0) / rows.length : 0;
  return {
    papers: rows.length,
    totalCitations,
    citationDistribution: {
      mean: round(mean(citations)), median: round(median(citations)),
      p90: round(percentile(citations, 90)), p99: round(percentile(citations, 99)),
      max: round(Math.max(...citations)),
      giniCoefficient: round(gini, 3),
    },
    byCategory: catStats,
    topCitedPapers: topCited,
    influentialAuthors,
    avgCoauthors: round(avgCoauthors),
    citationPerDownload: round(totalCitations / Math.max(rows.reduce((s, r) => s + (Number(r.downloads) || 0), 0), 1), 4),
  };
}

export async function trendingTopics(): Promise<DataRecord> {
  const rows = load();
  const termFreq: Record<string, number> = {};
  const recentFreq: Record<string, number> = {};
  const olderFreq: Record<string, number> = {};
  for (const r of rows) {
    const text = `${r.title} ${r.abstract}`;
    const tokens = tokenize(text);
    const month = monthOf(String(r.submitted_date));
    const isRecent = month >= 10;
    for (const t of tokens) {
      termFreq[t] = (termFreq[t] || 0) + 1;
      if (isRecent) recentFreq[t] = (recentFreq[t] || 0) + 1;
      else olderFreq[t] = (olderFreq[t] || 0) + 1;
    }
  }
  const totalRecent = Object.values(recentFreq).reduce((s, v) => s + v, 0) || 1;
  const totalOlder = Object.values(olderFreq).reduce((s, v) => s + v, 0) || 1;
  const momentum: DataRecord[] = [];
  for (const [term, freq] of Object.entries(termFreq)) {
    const recent = recentFreq[term] || 0;
    const older = olderFreq[term] || 0;
    const recentRate = recent / totalRecent;
    const olderRate = older / totalOlder;
    const score = (recentRate - olderRate) / Math.max(recentRate + olderRate, 1e-6);
    if (freq >= 5) momentum.push({ term, frequency: freq, recent: recent, older: older, momentum: round(score, 3) });
  }
  momentum.sort((a, b) => (b.momentum ?? 0) - (a.momentum ?? 0));
  return {
    papers: rows.length,
    topTopics: Object.entries(termFreq).sort((a, b) => b[1] - a[1]).slice(0, 15).map(([term, count]) => ({ term, count })),
    risingTopics: momentum.slice(0, 15),
    decliningTopics: momentum.slice(-10).reverse(),
  };
}

// ============================================================================
// RESEARCH ANALYTICS ENGINE
// Real analytics: citation analysis, trending topics, author productivity,
// cross-category discovery, and research gap identification.
// ============================================================================

function round2(v: number): number {
  return Math.round(v * 100) / 100;
}

function tokens(text: string): string[] {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, " ")
    .split(/\s+/)
    .filter((w) => w.length > 3)
    .filter((w) => !STOPWORDS.has(w));
}

const STOPWORDS = new Set([
  "this", "that", "with", "from", "they", "have", "been", "were", "will", "would", "which", "their", "them",
  "using", "based", "model", "method", "approach", "results", "show", "shows", "state", "art", "also", "our",
  "paper", "novel", "propose", "present", "data", "over", "into", "than", "then", "these", "those", "such",
  "performance", "significant", "existing", "new", "two", "three", "can", "may", "due", "systems", "system",
  "problem", "research", "work", "however", "further", "still", "although", "moreover", "previous", "prior",
]);

function stopwordFilter(tokens: string[], stopwords: Set<string>): string[] {
  return tokens.filter((w) => !stopwords.has(w));
}

function extractNgrams(text: string, n = 2): string[] {
  const t = tokens(text);
  const out: string[] = [];
  for (let i = 0; i <= t.length - n; i++) out.push(t.slice(i, i + n).join(" "));
  return out;
}

function analyzeCategory(rows: Record[], category: string): Record {
  const catRows = rows.filter((r) => (r.categories || []).includes(category));
  const citations = catRows.map((r) => Number(r.citations) || 0);
  const downloads = catRows.map((r) => Number(r.downloads) || 0);
  return {
    category,
    papers: catRows.length,
    avgCitations: round2(mean(citations)),
    medianCitations: round2(median(citations)),
    totalCitations: citations.reduce((s, v) => s + v, 0),
    avgDownloads: round2(mean(downloads)),
    citationRatio: downloads.length ? round2((mean(citations) / Math.max(mean(downloads), 1)) * 1000) / 10 : 0,
    avgAuthors: round2(mean(catRows.map((r) => (r.authors || []).length))),
  };
}

export async function citationAnalysis(): Promise<Record> {
  const rows = load();
  const citations = rows.map((r) => Number(r.citations) || 0);
  const downloads = rows.map((r) => Number(r.downloads) || 0);
  const categories = new Set<string>();
  for (const r of rows) for (const c of r.categories || []) categories.add(c);
  const byCategory = [...categories].map((c) => analyzeCategory(rows, c));
  byCategory.sort((a, b) => b.avgCitations - a.avgCitations);
  return {
    totalPapers: rows.length,
    totalCitations: citations.reduce((s, v) => s + v, 0),
    avgCitations: round2(mean(citations)),
    medianCitations: round2(median(citations)),
    citationStddev: round2(stddev(citations)),
    p90Citations: round2(percentile(citations, 90)),
    topPaper: rows.slice().sort((a, b) => (Number(b.citations) || 0) - (Number(a.citations) || 0))[0],
    avgDownloads: round2(mean(downloads)),
    byCategory: byCategory.slice(0, 15),
  };
}

export async function trendingTopics(limit = 15): Promise<Record> {
  const rows = load();
  const freq: Record<string, number> = {};
  const firstHalf = rows.slice(0, Math.ceil(rows.length / 2));
  const secondHalf = rows.slice(Math.ceil(rows.length / 2));
  const freqFirst: Record<string, number> = {};
  const freqSecond: Record<string, number> = {};
  const count = (rows: Record[], m: Record<string, number>) => {
    for (const r of rows) {
      for (const tok of stopwordFilter(tokens(String(r.abstract || "")), STOPWORDS)) m[tok] = (m[tok] || 0) + 1;
      for (const tok of stopwordFilter(tokens(String(r.title || "")), STOPWORDS)) m[tok] = (m[tok] || 0) + 1;
      freq[tok] = (freq[tok] || 0) + 1;
    }
  };
  count(firstHalf, freqFirst);
  count(secondHalf, freqSecond);
  const trending: Record[] = [];
  for (const tok of Object.keys(freq)) {
    if (freq[tok] < 5) continue;
    const a = (freqFirst[tok] || 0) / Math.max(firstHalf.length, 1);
    const b = (freqSecond[tok] || 0) / Math.max(secondHalf.length, 1);
    const growth = a > 0 ? (b - a) / a : b > 0 ? 1 : 0;
    if (growth > 0.15) {
      trending.push({
        term: tok,
        mentionsFirstHalf: freqFirst[tok] || 0,
        mentionsSecondHalf: freqSecond[tok] || 0,
        growthRate: round2(growth * 100),
      });
    }
  }
  trending.sort((x, y) => y.growthRate - x.growthRate);
  const topTerms = Object.entries(freq)
    .sort((a, b) => b[1] - a[1])
    .slice(0, limit)
    .map(([term, count]) => ({ term, count }));
  return {
    method: "relative_growth_rate",
    trendingTopics: trending.slice(0, limit),
    topTermsOverall: topTerms,
  };
}

export async function authorProductivity(topN = 15): Promise<Record> {
  const rows = load();
  const authorStats: Record<string, { papers: number; citations: number; categories: Set<string> }> = {};
  for (const r of rows) {
    for (const a of r.authors || []) {
      const name = String(a);
      if (!authorStats[name]) authorStats[name] = { papers: 0, citations: 0, categories: new Set() };
      authorStats[name].papers++;
      authorStats[name].citations += Number(r.citations) || 0;
      for (const c of r.categories || []) authorStats[name].categories.add(String(c));
    }
  }
  const authors = Object.entries(authorStats)
    .map(([name, s]) => ({
      name,
      papers: s.papers,
      totalCitations: s.citations,
      avgCitationsPerPaper: round2(s.citations / s.papers),
      categories: s.categories.size,
    }))
    .sort((a, b) => b.papers - a.papers);
  return {
    totalAuthors: authors.length,
    avgPapersPerAuthor: round2(mean(authors.map((a) => a.papers))),
    topByOutput: authors.slice(0, topN),
    topByCitation: authors.slice().sort((a, b) => b.totalCitations - a.totalCitations).slice(0, topN),
    soloAuthors: authors.filter((a) => a.papers === 1).length,
  };
}

export async function crossCategoryDiscovery(): Promise<Record> {
  const rows = load();
  const pairs: Record<string, number> = {};
  const singleCount: Record<string, number> = {};
  for (const r of rows) {
    const cats = (r.categories || []).map(String);
    if (cats.length === 1) singleCount[cats[0]] = (singleCount[cats[0]] || 0) + 1;
    for (let i = 0; i < cats.length; i++) {
      for (let j = i + 1; j < cats.length; j++) {
        const key = [cats[i], cats[j]].sort().join(" + ");
        pairs[key] = (pairs[key] || 0) + 1;
      }
    }
  }
  const coOccurrence = Object.entries(pairs)
    .map(([pair, count]) => ({ pair, count, pctOfPapers: round2((count / rows.length) * 100) }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 15);
  const isolation = Object.entries(singleCount)
    .map(([cat, count]) => ({ category: cat, singleCategoryPapers: count, pctOfPapers: round2((count / rows.length) * 100) }))
    .sort((a, b) => b.singleCategoryPapers - a.singleCategoryPapers);
  return {
    totalPapers: rows.length,
    mostCoOccurringPairs: coOccurrence,
    mostIsolatedCategories: isolation,
  };
}

export async function researchGaps(): Promise<Record> {
  const rows = load();
  const categories = new Set<string>();
  for (const r of rows) for (const c of r.categories || []) categories.add(c);
  const analysis = [...categories].map((c) => analyzeCategory(rows, c));
  const gaps = analysis
    .filter((a) => a.papers >= 20)
    .map((a) => ({
      ...a,
      citationDensity: round2(a.totalCitations / a.papers),
      downloadEfficiency: round2(a.avgDownloads / Math.max(a.papers, 1)),
    }))
    .sort((a, b) => a.citationDensity - b.citationDensity);
  const avgPapers = mean(analysis.map((a) => a.papers));
  const sparse = analysis
    .filter((a) => a.papers < avgPapers * 0.5)
    .map((a) => ({ category: a.category, papers: a.papers, avgCitations: a.avgCitations }))
    .sort((a, b) => a.papers - b.papers);
  return {
    method: "low_citation_density_and_sparse_coverage",
    underCitedCategories: gaps.slice(0, 10),
    sparseCategories: sparse.slice(0, 10),
    recommendation:
      "Low citation density in a well-populated category suggests unexplored sub-areas; sparse categories with high citations suggest fast-moving opportunity.",
  };
}

export interface ProcessResult {
  result: string;
  status: string;
  timestamp: string;
}

export async function processItem(input: string): Promise<ProcessResult> {
  return {
    result: `processed: ${input}`,
    status: "completed",
    timestamp: new Date().toISOString(),
  };
}

