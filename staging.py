"""ASGI entry point for the synthetic Vercel preview."""

from medinexus.visitor_pilot import create_app

app = create_app("https://medinexus-widget-staging.vercel.app", standalone=True)
