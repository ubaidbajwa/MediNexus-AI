"""Opt-in ASGI entry point for the protected synthetic E5 Preview."""

import sys
from pathlib import Path

from fastapi import FastAPI


def _create_app() -> FastAPI:
    source = Path(__file__).resolve().with_name("src")
    # The Vercel function bundles the source tree beside the entry point.
    sys.path.insert(0, str(source))
    from medinexus.knowledge.multilingual_embeddings import MultilingualEmbeddings
    from medinexus.visitor_pilot import create_app
    from medinexus.visitor_supabase import SupabaseVisitorCatalog

    model = MultilingualEmbeddings(source / "medinexus" / "_preview_e5", int8=True)
    catalog = SupabaseVisitorCatalog.from_environment(scorer=model.scores)
    if catalog is None:
        raise RuntimeError("The E5 Preview requires its staging catalog.")
    return create_app(
        "https://medinexus-widget-staging.vercel.app",
        standalone=True,
        catalog=catalog,
    )


app = _create_app()
