"""DocForge CLI — interface de linha de comando com Typer.

Comandos:
  docforge ingest <path> --project <name>   Ingestão de diretório
  docforge parse <file>                     Parsear arquivo único
  docforge query <project> "<pergunta>"     Busca semântica
  docforge serve                            Iniciar API HTTP
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from docforge.logging_config import setup_logging

app = typer.Typer(
    name="docforge",
    help="⚒️  DocForge — PDFs & Planilhas → Dados IA-ready",
    add_completion=False,
    rich_markup_mode="rich",
)
console = Console()


@app.callback()
def main_callback(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Ativar logs detalhados"),
):
    """Inicialização global."""
    setup_logging("DEBUG" if verbose else "INFO")


# ══════════════════════════════════════════
# INGEST
# ══════════════════════════════════════════

@app.command()
def ingest(
    path: str = typer.Argument(..., help="Caminho do diretório com documentos"),
    project: str = typer.Option("default", "--project", "-p", help="Nome do projeto"),
):
    """📥 Ingerir todos os arquivos (PDF/XLSX/CSV) de um diretório."""
    from docforge.config import settings
    from docforge.chunker.chunker import chunk_document
    from docforge.normalizers.normalizer import parse_and_normalize
    from docforge.scanner.scanner import scan_directory
    from docforge.store.database import get_session, init_db
    from docforge.store.repository import ChunkRepository, DocumentRepository, ProjectRepository

    start_time = time.time()
    dir_path = Path(path).resolve()

    if not dir_path.is_dir():
        console.print(f"[red]✗ Diretório não encontrado:[/red] {dir_path}")
        raise typer.Exit(1)

    # Setup DB
    db_url = settings.db_url(project)
    init_db(db_url)
    session = get_session(db_url)

    try:
        project_repo = ProjectRepository(session)
        doc_repo = DocumentRepository(session)
        chunk_repo = ChunkRepository(session)
        proj = project_repo.get_or_create(project)

        # Scan
        files = scan_directory(dir_path)

        stats = {"ingested": 0, "skipped": 0, "errors": 0, "chunks": 0}
        errors_detail: list[str] = []

        for scanned in files:
            # Check incremental
            if doc_repo.exists_by_sha256(proj.id, scanned.sha256):
                stats["skipped"] += 1
                continue

            try:
                # Parse + normalize
                doc = parse_and_normalize(scanned.path)

                # Chunk
                chunks = chunk_document(doc)

                # Persist document
                page_count = doc.pdf.page_count if doc.pdf else 0
                db_doc = doc_repo.create(
                    project_id=proj.id,
                    file_path=str(scanned.path),
                    file_name=scanned.file_name,
                    file_type=scanned.extension,
                    sha256=scanned.sha256,
                    file_size_bytes=scanned.size_bytes,
                    page_count=page_count,
                    table_count=doc.total_tables,
                    parse_result_json=doc.model_dump_json(indent=None),
                    status="ingested",
                )

                # Persist chunks
                chunk_dicts = [
                    {
                        "document_id": db_doc.id,
                        "chunk_index": i,
                        "kind": c.kind.value,
                        "content": c.content,
                        "source_ref": c.source_ref,
                        "token_estimate": c.token_estimate,
                    }
                    for i, c in enumerate(chunks)
                ]
                chunk_repo.bulk_insert(chunk_dicts)

                stats["ingested"] += 1
                stats["chunks"] += len(chunks)

            except Exception as e:
                stats["errors"] += 1
                errors_detail.append(f"{scanned.file_name}: {e}")

        elapsed = time.time() - start_time

        # ── Relatório ──
        console.print()
        panel_content = (
            f"📂 Projeto: [bold cyan]{project}[/bold cyan]\n"
            f"📁 Diretório: {dir_path}\n\n"
            f"[green]✓ Ingeridos:[/green] [bold]{stats['ingested']}[/bold]\n"
            f"[yellow]⏭️  Ignorados:[/yellow] [bold]{stats['skipped']}[/bold] (já existentes)\n"
            f"[red]✗ Erros:[/red] [bold]{stats['errors']}[/bold]\n"
            f"[cyan]🧩 Chunks:[/cyan] [bold]{stats['chunks']}[/bold]\n\n"
            f"⏱  Tempo: [bold]{elapsed:.1f}s[/bold]"
        )

        if errors_detail:
            panel_content += "\n\n[red]Detalhes dos erros:[/red]\n"
            for err in errors_detail:
                panel_content += f"  • {err}\n"

        console.print(Panel(panel_content, title="⚒️  DocForge — Relatório de Ingestão", border_style="blue"))

    finally:
        session.close()


# ══════════════════════════════════════════
# PARSE
# ══════════════════════════════════════════

@app.command()
def parse(
    file: str = typer.Argument(..., help="Caminho do arquivo para parsear"),
    pretty: bool = typer.Option(True, "--pretty/--compact", help="Output JSON formatado"),
):
    """🔎 Parsear um arquivo único e retornar JSON estruturado."""
    from docforge.normalizers.normalizer import parse_and_normalize

    file_path = Path(file).resolve()
    if not file_path.is_file():
        console.print(f"[red]✗ Arquivo não encontrado:[/red] {file_path}")
        raise typer.Exit(1)

    if file_path.suffix.lower() not in (".pdf", ".xlsx", ".csv"):
        console.print(f"[red]✗ Tipo não suportado:[/red] {file_path.suffix}")
        raise typer.Exit(1)

    try:
        doc = parse_and_normalize(file_path)
        output = doc.model_dump_json(indent=2 if pretty else None)
        console.print_json(output)
    except Exception as e:
        console.print(f"[red]✗ Erro ao parsear:[/red] {e}")
        raise typer.Exit(1)


# ══════════════════════════════════════════
# QUERY
# ══════════════════════════════════════════

@app.command()
def query(
    project: str = typer.Argument(..., help="Nome do projeto"),
    question: str = typer.Argument(..., help="Pergunta em linguagem natural"),
    top_k: int = typer.Option(5, "--top", "-k", help="Quantidade de resultados"),
):
    """💬 Buscar nos documentos ingeridos de um projeto."""
    from docforge.search.engine import search

    results = search(project, question, top_k=top_k)

    if not results:
        console.print("[yellow]Nenhum resultado encontrado.[/yellow]")
        raise typer.Exit(0)

    console.print(f"\n[bold cyan]🎯 Top {len(results)} resultados para:[/bold cyan] \"{question}\"\n")

    for i, r in enumerate(results, 1):
        # Construir referência legível
        ref_parts = []
        if "file" in r.source_ref:
            ref_parts.append(str(r.source_ref["file"]))
        if "page" in r.source_ref:
            ref_parts.append(f"pág. {r.source_ref['page']}")
        if "sheet" in r.source_ref:
            ref_parts.append(f"Sheet: {r.source_ref['sheet']}")
        if "cell_range" in r.source_ref:
            ref_parts.append(f"Range: {r.source_ref['cell_range']}")
        if "table_index" in r.source_ref:
            ref_parts.append(f"Tabela {r.source_ref['table_index']}")

        ref_str = " | ".join(ref_parts) if ref_parts else "N/A"
        kind_emoji = "📄" if r.chunk_kind == "text" else "📊"

        # Preview do conteúdo (truncar)
        preview = r.content[:300].replace("\n", " ")
        if len(r.content) > 300:
            preview += "..."

        table = Table(show_header=False, box=None, padding=(0, 1))
        table.add_column(width=4)
        table.add_column()
        table.add_row(f"[bold cyan]{i}.[/bold cyan]", f"{kind_emoji} [bold]{ref_str}[/bold]")
        table.add_row("", f"[dim]Score: {r.score} | Tipo: {r.chunk_kind}[/dim]")
        table.add_row("", preview)
        console.print(table)
        console.print()


# ══════════════════════════════════════════
# SERVE
# ══════════════════════════════════════════

@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", "--host", help="Host da API"),
    port: int = typer.Option(8000, "--port", help="Porta da API"),
):
    """🚀 Iniciar servidor API (FastAPI + Uvicorn)."""
    import uvicorn
    console.print(f"[bold cyan]🚀 Iniciando DocForge API em {host}:{port}[/bold cyan]")
    uvicorn.run("docforge.api.app:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    app()
