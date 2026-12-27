"""ASGI entry point for the synthetic Vercel preview."""

from medinexus.visitor_pilot import create_app
from medinexus.visitor_supabase import SupabaseVisitorCatalog

app = create_app(
    "https://medinexus-widget-staging.vercel.app",
    standalone=True,
    catalog=SupabaseVisitorCatalog.from_environment(),
)
