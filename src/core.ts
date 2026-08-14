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

export async function authorProductivity(): Promise<DataRecord> {
  const rows = load();
  const authorStats: Record<string, { papers: number; citations: number; downloads: number }> = {};
  for (const r of rows) {
    const authors = Array.isArray(r.authors) ? r.authors : [];
    const cites = Number(r.citations) || 0;
    const dl = Number(r.downloads) || 0;
    for (const a of authors) {
      const key = String(a);
      const cur = authorStats[key] || { papers: 0, citations: 0, downloads: 0 };
      cur.papers += 1;
      cur.citations += cites;
      cur.downloads += dl;
      authorStats[key] = cur;
    }
  }
  const stats = Object.entries(authorStats)
    .map(([author, s]) => ({
      author,
      papers: s.papers,
      totalCitations: s.citations,
      totalDownloads: s.downloads,
      citationsPerPaper: round(s.citations / Math.max(s.papers, 1)),
      productivityIndex: round(s.citations / Math.sqrt(s.papers), 2),
    }))
    .sort((a, b) => b.productivityIndex! - a.productivityIndex!);
  const paperCounts = stats.map((s) => s.papers);
  return {
    uniqueAuthors: stats.length,
    papersPerAuthor: {
      mean: round(mean(paperCounts)), max: Math.max(...paperCounts),
      p90: round(percentile(paperCounts, 90)),
    },
    topByProductivity: stats.slice(0, 15),
    topByPapers: [...stats].sort((a, b) => b.papers - a.papers).slice(0, 10),
    collaboration: {
      avgAuthorsPerPaper: round(rows.length ? rows.reduce((s, r) => s + (Array.isArray(r.authors) ? r.authors.length : 0), 0) / rows.length : 0),
      singleAuthorPapers: rows.filter((r) => Array.isArray(r.authors) && r.authors.length === 1).length,
      papersWith5PlusAuthors: rows.filter((r) => Array.isArray(r.authors) && r.authors.length >= 5).length,
    },
  };
}

export async function crossCategoryDiscovery(): Promise<DataRecord> {
  const rows = load();
  const catCounts: Record<string, number> = {};
  const cooccur: Record<string, Record<string, number>> = {};
  for (const r of rows) {
    const cats = Array.isArray(r.categories) ? r.categories.map((c) => String(c)) : [String(r.categories)];
    for (const c of cats) catCounts[c] = (catCounts[c] || 0) + 1;
    for (let i = 0; i < cats.length; i++) {
      for (let j = i + 1; j < cats.length; j++) {
        const a = cats[i], b = cats[j];
        (cooccur[a] = cooccur[a] || {})[b] = (cooccur[a][b] || 0) + 1;
        (cooccur[b] = cooccur[b] || {})[a] = (cooccur[b][a] || 0) + 1;
      }
    }
  }
  const pairs: DataRecord[] = [];
  for (const [a, bMap] of Object.entries(cooccur)) {
    for (const [b, count] of Object.entries(bMap)) {
      if (a >= b) continue;
      const total = catCounts[a] + catCounts[b] - count;
      const expected = (catCounts[a] * catCounts[b]) / Math.max(rows.length, 1);
      pairs.push({
        categoryA: a, categoryB: b, coOccurrences: count,
        lift: round(count / Math.max(expected, 1e-6), 3),
        affinityPct: round((count / Math.max(total, 1)) * 100),
      });
    }
  }
  pairs.sort((x, y) => (y.lift ?? 0) - (x.lift ?? 0));
  const multiCatPapers = rows.filter((r) => Array.isArray(r.categories) && r.categories.length > 1).length;
  const singleCatPapers = rows.filter((r) => !Array.isArray(r.categories) || r.categories.length <= 1).length;
  return {
    papers: rows.length,
    categoryDistribution: Object.entries(catCounts).sort((a, b) => b[1] - a[1]),
    crossCategoryPapers: { multi: multiCatPapers, single: singleCatPapers, multiSharePct: round((multiCatPapers / rows.length) * 100) },
    topCrossCategoryPairs: pairs.slice(0, 15),
    bridgingCategories: Object.entries(cooccur).map(([c, m]) => ({ category: c, distinctPartners: Object.keys(m).length })).sort((a, b) => b.distinctPartners - a.distinctPartners).slice(0, 8),
  };
}

export async function researchGapIdentification(): Promise<DataRecord> {
  const rows = load();
  const catStats: Record<string, { papers: number; citations: number[] }> = {};
  const termStats: Record<string, { papers: number; citations: number[] }> = {};
  for (const r of rows) {
    const cat = Array.isArray(r.categories) && r.categories.length ? String(r.categories[0]) : String(r.categories);
    const cites = Number(r.citations) || 0;
    (catStats[cat] = catStats[cat] || { papers: 0, citations: [] });
    catStats[cat].papers += 1;
    catStats[cat].citations.push(cites);
    for (const t of tokenize(`${r.title} ${r.abstract}`)) {
      (termStats[t] = termStats[t] || { papers: 0, citations: [] });
      termStats[t].papers += 1;
      termStats[t].citations.push(cites);
    }
  }
  const globalMean = mean(numericValues(rows, "citations"));
  const categoryGaps = Object.entries(catStats)
    .map(([cat, s]) => ({
      category: cat,
      papers: s.papers,
      meanCitations: round(mean(s.citations)),
      citationDeficitPct: round(((globalMean - mean(s.citations)) / Math.max(globalMean, 1)) * 100),
    }))
    .sort((a, b) => (b.citationDeficitPct ?? 0) - (a.citationDeficitPct ?? 0));
  const topicGaps = Object.entries(termStats)
    .filter(([, s]) => s.papers >= 8)
    .map(([term, s]) => ({
      term,
      papers: s.papers,
      meanCitations: round(mean(s.citations)),
      gapIndex: round(mean(s.citations) / Math.max(globalMean, 1e-6), 3),
    }))
    .sort((a, b) => (a.gapIndex ?? 0) - (b.gapIndex ?? 0))
    .slice(0, 15);
  return {
    papers: rows.length,
    globalMeanCitations: round(globalMean),
    underperformingCategories: categoryGaps,
    highActivityLowImpactTopics: topicGaps,
    researchIntensity: Object.entries(catStats).map(([cat, s]) => ({ category: cat, papers: s.papers })).sort((a, b) => b.papers - a.papers).slice(0, 10),
  };
}

/* ------------------------- processItem dispatcher ------------------------- */

export async function processItem(input: string, params: any = {}): Promise<any> {
  const action = (params.action || "query") as string;
  const timestamp = new Date().toISOString();
  try {
    switch (action) {
      case "query":
        return { status: "completed", input, result: await query(params.filters || {}, params.limit || 25, params.offset || 0), timestamp };
      case "stats":
        return { status: "completed", input, result: await stats(params.fields), timestamp };
      case "citation_network":
        return { status: "completed", input, result: await citationNetworkAnalysis(), timestamp };
      case "trending_topics":
        return { status: "completed", input, result: await trendingTopics(), timestamp };
      case "author_productivity":
        return { status: "completed", input, result: await authorProductivity(), timestamp };
      case "cross_category":
        return { status: "completed", input, result: await crossCategoryDiscovery(), timestamp };
      case "research_gaps":
        return { status: "completed", input, result: await researchGapIdentification(), timestamp };
      default:
        return { status: "error", input, error: `Unknown action: ${action}`, timestamp };
    }
  } catch (e) {
    return { status: "error", input, error: String(e), timestamp };
  }
}