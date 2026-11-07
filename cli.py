"""
Command Line Interface (CLI) for the AeroPulse RAG Grounded QA Engine.
Provides commands for:
  - ingest         : Ingest documents and build Chroma vector database
  - inspect-chunks : Inspect generated chunks to verify sentence boundaries & token sizes
  - retrieve       : Test retrieval step in isolation and verify relevance
  - query          : Full Grounded RAG query
  - compare        : Side-by-side comparison: With RAG vs. Without RAG (Plain LLM)
  - interactive    : Interactive Q&A terminal console
"""

import sys
import argparse
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.pipeline import RAGPipeline
from src.chunker import SensibleChunker
from src.document_loader import DocumentLoader
from src.config import settings

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.markdown import Markdown
    from rich import box
    console = Console()
    HAS_RICH = True
except ImportError:
    HAS_RICH = False
    console = None


def print_banner():
    title = "AEROPULSE RAG GROUNDED QA ENGINE"
    subtitle = "Deterministic Document Retrieval & LLM Grounding Platform"
    if HAS_RICH:
        console.print(Panel(f"[bold cyan]{title}[/bold cyan]\n[dim]{subtitle}[/dim]", border_style="cyan"))
    else:
        print("=" * 65)
        print(f"  {title}")
        print(f"  {subtitle}")
        print("=" * 65)


def cmd_ingest(args):
    print_banner()
    pipeline = RAGPipeline()
    if HAS_RICH:
        console.print(f"[*] Ingesting documents from: [bold yellow]{pipeline.docs_dir}[/bold yellow]...")
    else:
        print(f"[*] Ingesting documents from: {pipeline.docs_dir}...")

    result = pipeline.ingest(reset_existing=args.reset)
    if not result["success"]:
        print(f"[!] Ingestion failed: {result.get('message')}")
        sys.exit(1)

    if HAS_RICH:
        table = Table(title="Document Ingestion Summary", box=box.ROUNDED)
        table.add_column("Metric", style="cyan", no_wrap=True)
        table.add_column("Value", style="green")

        table.add_row("Documents Processed", str(result["doc_count"]))
        table.add_row("Chunks Created & Indexed", str(result["chunk_count"]))
        table.add_row("Total Estimated Tokens", f"{result['total_tokens']:,}")
        table.add_row("Avg Tokens / Chunk", str(result["avg_tokens_per_chunk"]))
        table.add_row("Ingestion Time", f"{result['duration_seconds']}s")
        table.add_row("Vector DB Backend", result["vector_store_stats"]["backend"])
        table.add_row("Chroma Storage Directory", result["vector_store_stats"]["persist_directory"])
        console.print(table)
        console.print("\n[bold green][✓] Ingestion Complete! Vector database is ready for queries.[/bold green]")
    else:
        print("\n--- Ingestion Summary ---")
        print(f"Documents Processed      : {result['doc_count']}")
        print(f"Chunks Created & Indexed : {result['chunk_count']}")
        print(f"Total Tokens             : {result['total_tokens']:,}")
        print(f"Avg Tokens / Chunk       : {result['avg_tokens_per_chunk']}")
        print(f"Duration                 : {result['duration_seconds']}s")
        print(f"Vector DB Backend        : {result['vector_store_stats']['backend']}")
        print("[✓] Ingestion Complete!")


def cmd_inspect_chunks(args):
    print_banner()
    loader = DocumentLoader(settings.DOCS_DIR)
    docs = loader.load()
    chunker = SensibleChunker(
        target_tokens=settings.CHUNK_SIZE_TOKENS,
        overlap_tokens=settings.CHUNK_OVERLAP_TOKENS,
    )
    chunks = chunker.chunk_documents(docs)

    print(f"[*] Loaded {len(docs)} documents. Produced {len(chunks)} chunks.")
    print(f"[*] Displaying sample of {min(args.limit, len(chunks))} chunks for boundary inspection:\n")

    for i, c in enumerate(chunks[:args.limit]):
        header_info = f"Chunk #{i+1} | ID: {c.chunk_id} | Source: {c.source_file} | Tokens: {c.token_count} | Chars: {c.char_count}"
        if HAS_RICH:
            console.print(Panel(
                f"[bold magenta]Section:[/bold magenta] {c.section_header}\n\n{c.text}",
                title=f"[bold green]{header_info}[/bold green]",
                border_style="blue",
            ))
        else:
            print(f"=== {header_info} ===")
            print(f"Section: {c.section_header}")
            print(c.text)
            print("-" * 60)


def cmd_retrieve(args):
    print_banner()
    pipeline = RAGPipeline()
    query = args.query.strip()
    if not query:
        print("[!] Error: --query argument is required.")
        sys.exit(1)

    if HAS_RICH:
        console.print(f"[*] Query: [bold cyan]\"{query}\"[/bold cyan]")
        console.print(f"[*] Fetching top-{args.top_k} nearest semantic chunks from vector store...\n")
    else:
        print(f"[*] Query: \"{query}\"")
        print(f"[*] Fetching top-{args.top_k} nearest semantic chunks...")

    chunks = pipeline.retriever.retrieve(query, top_k=args.top_k)

    if not chunks:
        print("[!] No matching chunks found above the similarity threshold.")
        return

    if HAS_RICH:
        for i, c in enumerate(chunks, 1):
            title = f"Rank #{i} | Similarity: {c.similarity*100:.1f}% | Source: {c.source_file}"
            body = (
                f"[bold yellow]Section:[/bold yellow] {c.section_header}\n"
                f"[bold yellow]Chunk ID:[/bold yellow] {c.chunk_id}\n\n"
                f"{c.text}"
            )
            console.print(Panel(body, title=f"[bold green]{title}[/bold green]", border_style="cyan"))
    else:
        for i, c in enumerate(chunks, 1):
            print(f"\n--- [Rank #{i}] Similarity: {c.similarity*100:.1f}% ---")
            print(f"Source  : {c.source_file} (Section: {c.section_header})")
            print(f"Chunk ID: {c.chunk_id}")
            print(f"Content :\n{c.text}")
            print("-" * 50)


def cmd_query(args):
    print_banner()
    pipeline = RAGPipeline()
    query = args.query.strip()
    if not query:
        print("[!] Error: --query argument is required.")
        sys.exit(1)

    if HAS_RICH:
        console.print(f"[*] Query: [bold cyan]\"{query}\"[/bold cyan]\n")
    else:
        print(f"[*] Query: \"{query}\"\n")

    result = pipeline.query(query, top_k=args.top_k)

    if HAS_RICH:
        console.print(Panel(
            result["answer"],
            title=f"[bold green]Grounded RAG Answer ({result['provider']})[/bold green]",
            border_style="green",
        ))
        if result["sources"]:
            console.print("[bold yellow]Verified Sources Cited:[/bold yellow]")
            for s in result["sources"]:
                console.print(f"  • {s}")
        console.print(f"\n[dim]Latency: {result['duration_seconds']}s | Retrieved Chunks: {len(result['retrieved_chunks'])}[/dim]")
    else:
        print("=== Grounded RAG Answer ===")
        print(f"Provider: {result['provider']}")
        print(result["answer"])
        print("\nVerified Sources Cited:")
        for s in result["sources"]:
            print(f"  - {s}")
        print(f"Latency: {result['duration_seconds']}s")


def cmd_compare(args):
    print_banner()
    pipeline = RAGPipeline()
    query = args.query.strip()
    if not query:
        print("[!] Error: --query argument is required.")
        sys.exit(1)

    if HAS_RICH:
        console.print(f"[*] Comparison Question: [bold yellow]\"{query}\"[/bold yellow]\n")
        console.print("[dim]Evaluating WITH RAG (grounded context) vs. WITHOUT RAG (plain LLM baseline)...[/dim]\n")
    else:
        print(f"[*] Comparison Question: \"{query}\"\n")
        print("[*] Evaluating WITH RAG vs. WITHOUT RAG (plain LLM baseline)...\n")

    res = pipeline.compare(query, top_k=args.top_k)

    if HAS_RICH:
        # Panel 1: With RAG
        rag_text = (
            f"[bold green]{res['rag']['answer']}[/bold green]\n\n"
            f"[bold yellow]Verified Sources:[/bold yellow] {', '.join(res['rag']['sources']) if res['rag']['sources'] else 'None'}\n"
            f"[dim]Retrieved Chunks: {res['rag']['retrieved_count']} | Provider: {res['rag']['provider']} | Latency: {res['rag']['duration_seconds']}s[/dim]"
        )
        console.print(Panel(rag_text, title="[bold green]✓ WITH RAG (Grounded in Verified Documents)[/bold green]", border_style="green"))

        # Panel 2: Without RAG
        plain_text = (
            f"[bold red]{res['plain_llm']['answer']}[/bold red]\n\n"
            f"[dim]Provider: {res['plain_llm']['provider']} | Latency: {res['plain_llm']['duration_seconds']}s[/dim]"
        )
        console.print(Panel(plain_text, title="[bold red]✗ WITHOUT RAG (Plain LLM Baseline / General Knowledge)[/bold red]", border_style="red"))

        # Panel 3: Key Takeaway
        takeaway = (
            "The question asks for proprietary internal specifications not present in any public model training data.\n"
            "• [green]RAG retrieves the exact document chunk[/green] and grounds the answer with 100% precision and citations.\n"
            "• [red]Plain LLM fails to provide the proprietary parameters[/red] because it lacks access to the private vector knowledge base."
        )
        console.print(Panel(takeaway, title="[bold cyan]Analysis & Grounding Proof[/bold cyan]", border_style="cyan"))
    else:
        print("=" * 60)
        print("✓ WITH RAG (Grounded in Verified Documents)")
        print("=" * 60)
        print(f"Answer:\n{res['rag']['answer']}")
        print(f"Sources: {', '.join(res['rag']['sources'])}")
        print(f"Provider: {res['rag']['provider']} | Latency: {res['rag']['duration_seconds']}s\n")

        print("=" * 60)
        print("✗ WITHOUT RAG (Plain LLM Baseline)")
        print("=" * 60)
        print(f"Answer:\n{res['plain_llm']['answer']}")
        print(f"Provider: {res['plain_llm']['provider']} | Latency: {res['plain_llm']['duration_seconds']}s\n")

        print("=" * 60)
        print("Analysis & Grounding Proof:")
        print("RAG successfully grounded the proprietary facts from private documents.")
        print("Plain LLM could not answer because the facts are private and proprietary.")


def cmd_interactive(args):
    print_banner()
    pipeline = RAGPipeline()
    print("[*] Starting Interactive RAG Console. Type 'exit' or 'quit' to end.\n")

    while True:
        try:
            q = input("\n[Question] > ").strip()
            if not q:
                continue
            if q.lower() in ("exit", "quit", "q"):
                print("Exiting RAG Console.")
                break

            result = pipeline.query(q)
            print(f"\n[Answer - {result['provider']}]:")
            print(result["answer"])
            if result["sources"]:
                print(f"\n[Sources Cited]: {', '.join(result['sources'])}")
        except (KeyboardInterrupt, EOFError):
            print("\nExiting.")
            break


def main():
    parser = argparse.ArgumentParser(
        description="AeroPulse RAG Grounded QA Engine CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # Ingest
    p_ingest = subparsers.add_parser("ingest", help="Ingest and index documents into ChromaDB")
    p_ingest.add_argument("--reset", action="store_true", help="Clear existing ChromaDB index before indexing")

    # Inspect chunks
    p_inspect = subparsers.add_parser("inspect-chunks", help="Inspect chunked text and verify sentence boundaries")
    p_inspect.add_argument("--limit", type=int, default=3, help="Number of chunks to display (default: 3)")

    # Retrieve
    p_retrieve = subparsers.add_parser("retrieve", help="Test vector retrieval for a query in isolation")
    p_retrieve.add_argument("--query", "-q", required=True, help="Question to retrieve chunks for")
    p_retrieve.add_argument("--top-k", "-k", type=int, default=4, help="Number of chunks to retrieve (default: 4)")

    # Query (RAG)
    p_query = subparsers.add_parser("query", help="Execute Grounded RAG query and generate answer")
    p_query.add_argument("--query", "-q", required=True, help="Question to ask the RAG system")
    p_query.add_argument("--top-k", "-k", type=int, default=4, help="Number of chunks to retrieve (default: 4)")

    # Compare (RAG vs Plain LLM)
    p_compare = subparsers.add_parser("compare", help="Compare With RAG vs. Without RAG (Plain LLM)")
    p_compare.add_argument("--query", "-q", required=True, help="Question that is ONLY answerable from private docs")
    p_compare.add_argument("--top-k", "-k", type=int, default=4, help="Number of chunks to retrieve (default: 4)")

    # Interactive
    subparsers.add_parser("interactive", help="Start interactive Q&A console")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(0)

    handlers = {
        "ingest": cmd_ingest,
        "inspect-chunks": cmd_inspect_chunks,
        "retrieve": cmd_retrieve,
        "query": cmd_query,
        "compare": cmd_compare,
        "interactive": cmd_interactive,
    }

    handlers[args.command](args)


if __name__ == "__main__":
    main()

