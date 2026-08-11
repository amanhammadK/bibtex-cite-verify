# arxiv-papers-dataset

2,000 arXiv-style papers with titles, abstracts, and categories

## Quick Start

```bash
npm install && python scripts/generate.py
cp .env.example .env
# Edit .env with your credentials
npm run dev
```


## Tools

- **query** — Query papers by category, keyword, or date
- **stats** — Get publication statistics and category distributions

## Docker

```bash
docker build -t arxiv-papers-dataset .
docker run -p 8080:8080 --env-file .env arxiv-papers-dataset
```

## Health Check

```bash
curl http://localhost:8080/health
```

## API

Connect via MCP protocol:
- **SSE endpoint:** `http://localhost:8080/sse`
- **Message endpoint:** `http://localhost:8080/message`

## License

MIT
