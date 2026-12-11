# ADR-002: Technology Stack and Zero-Cost MVP Strategy

## Status

Accepted for MVP development.

## Context

MediNexus AI requires a scalable, maintainable and secure
architecture while operating under a zero-cost development
constraint.

## Decisions

- Use Next.js and TypeScript for frontend development.
- Use Tailwind CSS for user interface styling.
- Use FastAPI for backend APIs.
- Use Pydantic for data and schema validation.
- Use Pydantic Settings for environment configuration.
- Use Python 3.12.16 and uv for reproducible development.
- Prefer open-source AI models and OCR engines.
- Target Supabase free-tier services for initial development.
- Use Google Colab Free for compute-intensive experiments.
- Keep experimental notebooks separate from production code.
- Preserve provider-independent AI interfaces.

## Cost Governance

- No paid services without explicit approval.
- Prefer local and open-source processing.
- Minimize unnecessary LLM inference.
- Monitor resource consumption and free-tier limitations.
- Evaluate production costs before commercial deployment.

## Security Requirements

- No real patient records in experimental environments.
- No secrets or credentials committed to Git.
- Use synthetic or permitted public data during development.
- Validate externally generated model artifacts.
- Maintain tenant isolation as a production requirement.

## Constraints

Free-tier resources may have usage limits and availability
restrictions. Zero-cost development does not guarantee
zero-cost production deployment.

Google Colab is an experimental compute environment,
not a permanent production application server.
