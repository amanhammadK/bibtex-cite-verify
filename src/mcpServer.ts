import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import {
  ListToolsRequestSchema, CallToolRequestSchema,
  type ListToolsResult, type CallToolResult,
} from "@modelcontextprotocol/sdk/types.js";
import {
  query, getRecord, stats,
  citationNetworkAnalysis, trendingTopics, authorProductivity,
  crossCategoryDiscovery, researchGapIdentification, processItem,
} from "./core.js";

export const server = new Server(
  { name: "arxiv-papers-dataset", version: "2.0.0" },
  { capabilities: { tools: {} } }
);

const text = (r: any): CallToolResult => ({ content: [{ type: "text", text: JSON.stringify(r, null, 2) }] });
const call = async (fn: () => Promise<any>): Promise<CallToolResult> => text(await fn());

server.setRequestHandler(ListToolsRequestSchema, async (): Promise<ListToolsResult> => ({
  tools: [
    {
      name: "query_dataset",
      description: "Filter arXiv paper records by field equality and paginate",
      inputSchema: {
        type: "object",
        properties: {
          filters: { type: "object", description: "e.g. { primary_category: \"cs.LG\" }" },
          limit: { type: "number", default: 25 },
          offset: { type: "number", default: 0 },
        },
      },
    },
    {
      name: "get_record",
      description: "Fetch a single record by id field",
      inputSchema: {
        type: "object",
        properties: { idValue: { type: "string" }, idField: { type: "string", default: "id" } },
        required: ["idValue"],
      },
    },
    {
      name: "get_stats",
      description: "Summary statistics for numeric and categorical fields",
      inputSchema: { type: "object", properties: { fields: { type: "array", items: { type: "string" } } } },
    },
    {
      name: "citation_network_analysis",
      description: "Citation distribution, Gini, top cited papers, influential authors with h-index",
      inputSchema: { type: "object", properties: {} },
    },
    {
      name: "trending_topics",
      description: "TF-based topic extraction with rising/declining momentum over time",
      inputSchema: { type: "object", properties: {} },
    },
    {
      name: "author_productivity",
      description: "Per-author productivity: papers, citations, citations-per-paper, productivity index",
      inputSchema: { type: "object", properties: {} },
    },
    {
      name: "cross_category_discovery",
      description: "Cross-category co-occurrence, lift, and bridging categories",
      inputSchema: { type: "object", properties: {} },
    },
    {
      name: "research_gap_identification",
      description: "Categories and topics with high activity but low citation impact",
      inputSchema: { type: "object", properties: {} },
    },
    {
      name: "process_item",
      description: "Generic dispatcher: params.action = citation_network|trending_topics|author_productivity|cross_category|research_gaps|query|stats",
      inputSchema: {
        type: "object",
        properties: { input: { type: "string" }, params: { type: "object" } },
      },
    },
  ],
}));

server.setRequestHandler(CallToolRequestSchema, async (request): Promise<CallToolResult> => {
  const { name, arguments: args } = request.params;
  switch (name) {
    case "query_dataset":
      return call(() => query((args?.filters as any) || {}, (args?.limit as number) || 25, (args?.offset as number) || 0));
    case "get_record":
      return call(() => getRecord(args?.idValue as string, (args?.idField as string) || "id"));
    case "get_stats":
      return call(() => stats(args?.fields as string[]));
    case "citation_network_analysis":
      return call(() => citationNetworkAnalysis());
    case "trending_topics":
      return call(() => trendingTopics());
    case "author_productivity":
      return call(() => authorProductivity());
    case "cross_category_discovery":
      return call(() => crossCategoryDiscovery());
    case "research_gap_identification":
      return call(() => researchGapIdentification());
    case "process_item":
      return call(() => processItem((args?.input as string) || "", (args?.params as any) || {}));
    default:
      throw new Error("Unknown tool");
  }
});