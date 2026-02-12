<p align="center">
  <h1 align="center">DocForge</h1>
  <p align="center">
    <strong>PDFs &amp; Planilhas &rarr; Dados estruturados, prontos para IA</strong>
  </p>
  <p align="center">
    <a href="#instalacao">Instalacao</a> &bull;
    <a href="#uso-rapido">Uso Rapido</a> &bull;
    <a href="#cli">CLI</a> &bull;
    <a href="#api">API</a> &bull;
    <a href="#arquitetura">Arquitetura</a>
  </p>
</p>

---

## O que e o DocForge?

DocForge e uma ferramenta open source que transforma **PDFs e planilhas** (XLSX, CSV) em **dados estruturados JSON**, prontos para alimentar LLMs, pipelines RAG e automacoes. Tudo via **CLI** ou **API REST**.

### Principais recursos

- **Extracao de alta precisao** &mdash; Texto, tabelas, headers e metadados de PDFs e planilhas
- **Multi-formato** &mdash; PDF (pdfplumber), XLSX (openpyxl), CSV (pandas)
- **Ingestao incremental** &mdash; SHA-256 hashing evita reprocessamento
- **Chunks RAG-ready** &mdash; Texto e tabelas divididos em chunks com metadados e referencias de origem
- **Busca BM25** &mdash; Consulta em linguagem natural com ranking e source references
- **API REST** &mdash; FastAPI com endpoints para criar projetos, ingerir e consultar
- **Storage SQLite** &mdash; Zero configuracao, totalmente self-hosted
- **Auditavel** &mdash; Cada resultado inclui referencia exata: arquivo, pagina, sheet, range de celulas

---

## Instalacao

```bash
# Clone o repositorio
git clone https://github.com/jvitor211/DocForge.git
cd DocForge

# Instale em modo editavel
pip install -e .
```

### Dependencias

- Python 3.10+
- pdfplumber, openpyxl, pandas, sqlalchemy, fastapi, typer, rank-bm25, rich, pydantic

Todas as dependencias sao instaladas automaticamente via `pip install -e .`

---

## Uso Rapido

### 1. Parse de arquivo unico

```bash
docforge parse relatorio.pdf
```

Gera o JSON estruturado do documento diretamente no stdout.

### 2. Ingestao de diretorio

```bash
docforge ingest ./documentos --project meu-projeto
```

Escaneia recursivamente, parseia todos os arquivos suportados e armazena no SQLite.

### 3. Consulta por linguagem natural

```bash
docforge query meu-projeto "faturamento trimestral"
```

Retorna os trechos mais relevantes com score BM25 e referencias de origem.

### 4. Iniciar API REST

```bash
docforge serve --port 8000
```

Acesse a documentacao interativa em `http://localhost:8000/docs`

---

## CLI

| Comando | Descricao |
|---|---|
| `docforge parse <arquivo>` | Parseia um arquivo e retorna JSON estruturado |
| `docforge ingest <dir> --project <nome>` | Ingestao incremental de diretorio |
| `docforge query <projeto> "<pergunta>"` | Busca BM25 nos chunks indexados |
| `docforge serve --port 8000` | Inicia API FastAPI com Uvicorn |

---

## API

| Metodo | Endpoint | Descricao |
|---|---|---|
| `POST` | `/projects` | Criar projeto |
| `GET` | `/projects` | Listar projetos |
| `POST` | `/projects/{name}/ingest` | Ingerir documentos de um diretorio |
| `GET` | `/projects/{name}/files` | Listar arquivos ingeridos |
| `POST` | `/projects/{name}/query` | Busca semantica nos chunks |
| `GET` | `/health` | Health check |

### Exemplo com Python

```python
import requests

# Criar projeto
r = requests.post("http://localhost:8000/projects", json={"name": "financeiro"})

# Ingerir documentos
requests.post("http://localhost:8000/projects/financeiro/ingest",
    json={"path": "./relatorios/"})

# Consultar
r = requests.post("http://localhost:8000/projects/financeiro/query",
    json={"question": "receita bruta Q3"})

for result in r.json()["results"]:
    print(result["content"], result["source_ref"])
```

---

## Arquitetura

```
docforge/
  |-- cli/           # Interface de linha de comando (Typer)
  |-- api/           # API REST (FastAPI)
  |-- parsers/
  |   |-- pdf/       # Extracao PDF (pdfplumber + camelot fallback)
  |   |-- sheets/    # Extracao XLSX (openpyxl) e CSV (pandas)
  |-- normalizers/   # Padronizacao para schema unificado
  |-- chunker/       # Chunking inteligente com overlap
  |-- search/        # Engine BM25 (rank-bm25)
  |-- scanner/       # Scan recursivo + SHA-256
  |-- store/         # SQLAlchemy models + repositorios (SQLite)
  |-- schemas.py     # Schemas Pydantic unificados
  |-- config.py      # Configuracoes centralizadas
```

---

## Formatos Suportados

| Formato | Motor | Recursos |
|---|---|---|
| **PDF** | pdfplumber | Texto por pagina, tabelas com bbox, fallback Camelot |
| **XLSX** | openpyxl | Multi-sheet, merged cells, inferencia de headers |
| **CSV** | pandas | Auto-deteccao de delimitador e encoding |

---

## Stack Tecnica

| Componente | Tecnologia |
|---|---|
| CLI | Typer + Rich |
| API | FastAPI + Uvicorn |
| PDF Parser | pdfplumber |
| XLSX Parser | openpyxl |
| CSV Parser | pandas |
| Busca | rank-bm25 |
| Storage | SQLAlchemy + SQLite |
| Schemas | Pydantic v2 |

---

## Licenca

MIT - veja [LICENSE](LICENSE) para detalhes.

---

<p align="center">
  Feito com dedicacao por <a href="https://github.com/jvitor211">@jvitor211</a>
</p>
