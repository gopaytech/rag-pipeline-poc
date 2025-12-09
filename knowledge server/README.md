# Knowledge Server

A Model Context Protocol (MCP) server that provides AI agents with access to a knowledge base built from PDF and Markdown documents using RAG (Retrieval-Augmented Generation).

## Features

- **Document Loading**: Supports PDF and Markdown files from local directories, Lark Docs, Lark Wikis, and Lark Wiki Spaces
- **Dual Vector Storage**: Uses Milvus with two separate collections:
  - Standard chunked documents for traditional RAG
  - Proposition-based storage for atomic fact retrieval
- **Advanced Text Splitting**: 
  - Recursive character text splitting for traditional chunks
  - LLM-powered proposition extraction for atomic facts
- **Embeddings**: Configurable embeddings via Ollama
- **LLM Integration**: Configurable LLM for proposition generation
- **MCP Integration**: Exposes dual knowledge base queries through FastMCP server
- **Lark Integration**: Direct integration with Lark Suite for loading documents, wikis, and entire wiki spaces
- **Flexible Configuration**: YAML-based configuration for easy customization

## Architecture

```
 ┌─────────────┐      ┌──────────────┐      ┌─────────────────────┐
 │  Datasource │─────▶│    Loader    │─────▶│     Splitters       │
 │   (YAML)    │      │  Directory   │      │  ┌───────────────┐  │
 │             │      │  Lark Doc    │      │  │  Recursive    │  │
 │             │      │  Lark Wiki   │      │  │  Character    │  │
 │             │      │  Lark Space  │      │  └───────┬───────┘  │
 └─────────────┘      └──────────────┘      │  ┌───────▼───────┐  │
                                            │  │ Proposition   │  │
                                            │  │  (LLM-based)  │  │
                                            │  └───────┬───────┘  │
                                            └──────────┼──────────┘
                                                       │
                                     ┌─────────────────┴──────────────┐
                                     ▼                                 ▼
┌─────────────┐      ┌──────────────┐      ┌────────────┐  ┌──────────────────┐
│  MCP Client │◀─────│  MCP Server  │◀─────│   Milvus   │  │     Milvus       │
│  (AI Agent) │      │  (FastMCP)   │      │  (Chunks)  │  │ (Propositions)   │
└─────────────┘      └──────────────┘      └────────────┘  └──────────────────┘
```

## Installation

1. Ensure Python 3.12+ is installed
2. Install dependencies using uv:
   ```bash
   uv sync
   ```

## Configuration

### 1. Create Configuration File

Copy the example configuration:
```bash
cp config.example.yaml config.yaml
```

Edit `config.yaml`:
```yaml
log_level: DEBUG
vector_store:
  type: milvus
  url: "http://localhost:19530"
  collection_name: knowledge_base
  reset_collection: true
  enable_full_text_search: true
proposition_vector_store:
  type: milvus
  url: "http://localhost:19530"
  collection_name: proposition_base
  reset_collection: true
  enable_full_text_search: true
chunk_size: 1000
chunk_overlap: 200
embeddings:
  source: ollama
  model: embeddinggemma:latest
llm:
  source: ollama
  model: llama3.2:latest
lark:
  domain: "https://open.larksuite.com"
  app_id: "your_app_id"
  app_secret: "your_app_secret"
```

**Configuration Options:**
- `log_level`: Logging level (DEBUG, INFO, WARNING, ERROR) - applies to both application and Lark client
- `vector_store`: Milvus configuration for traditional chunked documents
- `proposition_vector_store`: Milvus configuration for proposition-based storage
- `chunk_size`: Size of text chunks for splitting (used by both splitters)
- `chunk_overlap`: Overlap between chunks (used by both splitters)
- `embeddings`: Ollama embeddings configuration for vector generation
- `llm`: Ollama LLM configuration for proposition extraction
- `lark`: Lark Suite API credentials (required only if using Lark datasources)

### 2. Configure Data Sources

Create `datasource.yaml` with one or more data sources:

**Local Directory (PDF and Markdown files):**
```yaml
datasource:
  - type: directory
    path: ../datasets/
```

**Lark Document:**
```yaml
datasource:
  - type: lark-doc
    id: "doc-id"
```

**Lark Wiki:**
```yaml
datasource:
  - type: lark-wiki
    id: "wiki-id"
```

**Lark Wiki Space (loads all documents in a space):**
```yaml
datasource:
  - type: lark-space
    id: "space-id"
```

**Multiple Sources:**
```yaml
datasource:
  - type: directory
    path: ../datasets/
  - type: lark-doc
    id: "doc-id"
  - type: lark-wiki
    id: "wiki-id"
  - type: lark-space
    id: "space-id"
```

**Supported Datasource Types:**
- `directory`: Load PDF and Markdown files from a local directory
- `lark-doc`: Load a single Lark document by ID
- `lark-wiki`: Load a single wiki page by ID
- `lark-space`: Load all documents from a Lark wiki space by space ID (recursively loads all child pages)

### 3. Start Milvus

Using Docker Compose:
```bash
docker-compose up -d
```

This will start Milvus on `http://localhost:19530`.

## Usage

### Running the Server

Using Python directly:
```bash
uv run python main.py
```

Or using the Makefile:
```bash
make run
```

The server will:
1. Load documents from configured datasources
2. Split documents using both splitters:
   - Recursive character splitter for traditional chunks
   - Proposition splitter (LLM-powered) for atomic facts
3. Generate embeddings using Ollama
4. Store vectors in two Milvus collections
5. Start the MCP server on streamable-http transport

### Querying the Knowledge Base

The server exposes two MCP tools:

**Traditional Chunk-based Search:**
```python
query_knowledge_base(
    query: str,      # Search query
    top_k: int = 4   # Number of results to return
) -> list[str]
```
Returns larger contextual chunks suitable for general question answering.

**Proposition-based Search:**
```python
query_proposition_base(
    query: str,      # Search query
    top_k: int = 4   # Number of results to return
) -> list[str]
```
Returns atomic facts extracted by LLM, ideal for precise factual queries.

### When to Use Each Query Type

- **`query_knowledge_base`**: Best for questions requiring context, explanations, or multi-sentence answers
- **`query_proposition_base`**: Best for specific factual queries, entity relationships, or precise data points

## Project Structure

```
.
├── config/
│   └── config.py           # Configuration loader
├── loader/
│   ├── factory.py          # Loader factory and datasource abstraction
│   ├── directory.py        # Directory loader (PDF/MD)
│   └── lark.py             # Lark Suite loaders (Doc/Wiki/Space)
├── model/
│   ├── factory.py          # Embeddings and LLM factories
│   └── model_garden.py     # Model configurations
├── splitter/
│   └── proposition.py      # LLM-powered proposition splitter
├── vector_store/
│   └── milvus.py          # Milvus vector store implementation
├── main.py                 # Application entry point
├── config.yaml             # Runtime configuration
├── datasource.yaml         # Data source definitions
├── Makefile               # Development tasks
└── pyproject.toml         # Project dependencies
```

## Dependencies

- **langchain-community**: Document loaders and utilities
- **langchain-ollama**: Ollama embeddings integration
- **mcp**: Model Context Protocol server
- **pymilvus**: Milvus vector database client
- **pypdf**: PDF parsing
- **pyyaml**: YAML configuration parsing
- **lark-oapi**: Lark Suite Open API SDK

## Development

### Code Style

Run all checks:
```bash
make check
```

Or run individual tasks:
```bash
make lint      # Run ruff check --fix
make format    # Run ruff format
make type-check # Run ty check
```

Format code using Ruff:
```bash
uv run ruff format .
uv run ruff check --fix
```

### Type Checking

Type checking is configured with `ty` (ignored rules in `pyproject.toml`).

## Troubleshooting

### Import Errors

If you encounter `ImportError: cannot import name 'Blob'`, ensure you're using the correct import:
```python
from langchain_community.document_loaders.blob_loaders import Blob
```

### Lark API Issues

**Authentication Errors:**
- Verify `app_id` and `app_secret` in `config.yaml`
- Ensure your Lark app has the required permissions:
  - `docx:document` for document access
  - `wiki:wiki` for wiki access

**Document Not Found:**
- Verify the document/wiki ID is correct
- Check that your app has access to the document/wiki
- Ensure the document/wiki hasn't been deleted

**Getting Document IDs:**
- For Lark Docs: The ID is in the URL: `https://xxx.larksuite.com/docx/{document_id}`
- For Lark Wikis: The ID is in the URL: `https://xxx.larksuite.com/wiki/{wiki_id}`
- For Lark Spaces: The space ID can be found in wiki space settings or via the Lark API

### Milvus Connection Issues

Verify Milvus is running:
```bash
docker-compose ps
```

Check Milvus logs:
```bash
docker-compose logs milvus-standalone
```
