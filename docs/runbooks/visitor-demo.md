# Run the synthetic visitor widget demo

The local demo indexes fictional hospital notices and embeds a visitor FAQ widget. Use synthetic administrative content. The demo binds to loopback, and the admin page and onboarding API require HTTP Basic authentication. Public uploads are disabled.

## Start the demo

From the repository root in PowerShell 7, with the locked development environment already provisioned, enter a local demo password of at least 16 characters. The default admin username is `demo-admin`, configured in [visitor-demo.toml](../../configs/visitor-demo.toml).

```powershell
$env:MEDINEXUS_DEMO_ADMIN_PASSWORD = Read-Host -MaskInput 'Local demo password'
try {
    uv run --locked --offline --no-sync uvicorn medinexus.visitor_demo:app --host 127.0.0.1 --port 8765
} finally {
    Remove-Item Env:MEDINEXUS_DEMO_ADMIN_PASSWORD -ErrorAction SilentlyContinue
}
```

Open [local onboarding](http://127.0.0.1:8765/admin) and sign in using the browser prompt. By default, SQLite stores each hospital's active document under `data/local/visitor-demo.sqlite3`. For a fresh walkthrough, set `MEDINEXUS_DEMO_DB` to a separate local SQLite path before starting the demo.

## Assign hospital admin accounts

For the tenant-scoped rehearsal, copy the demo TOML to a local configuration file and set `MEDINEXUS_DEMO_CONFIG` to its path. Add a table mapping each login name to its hospital's widget ID. Use lowercase letters, digits, and single hyphens between words.

```toml
[tenant_admins]
cedar-admin = "cedar-demo"
maple-admin = "maple-demo"
```

Configure separate passwords of at least 16 characters in the server process through `MEDINEXUS_DEMO_TENANT_PASSWORD_CEDAR_ADMIN` and `MEDINEXUS_DEMO_TENANT_PASSWORD_MAPLE_ADMIN`. The suffix is the configured username in uppercase with hyphens replaced by underscores. Keep passwords out of the TOML and source control. Use a distinct password for each account. Sign in through separate browser sessions when testing both accounts.

With a nonempty account table, only the configured tenant accounts can sign in. Each admin sees only their hospital's catalog entry, uses the assigned widget ID for the first upload, and can replace that hospital's active document. The API returns `403` for another hospital's upload or replacement. An empty account table retains the existing single-admin rehearsal setup. This account configuration is for a loopback synthetic demo. Production identity and deployment are separate milestones.

### Try the local HTTPS admin session prototype

Use the tenant configuration above and add `admin_session_origin = "https://localhost:8773"` at the top level of the local TOML. Keep the widget origin on `127.0.0.1` and use your trusted local TLS certificate for `localhost`. Exposing the HTTPS listener only on loopback keeps the prototype local. The widget origins in the configuration still control embedding.

```powershell
uv run --locked --offline --no-sync uvicorn medinexus.visitor_demo:app --host 127.0.0.1 --port 8773 --no-proxy-headers --ssl-certfile <local-cert> --ssl-keyfile <local-key>
```

Open [local HTTPS admin](https://localhost:8773/admin). The dashboard uses a host-only Secure, HttpOnly, SameSite Strict cookie. Writes require the exact HTTPS admin origin and a session-specific CSRF token. Sessions expire after 15 minutes and **Sign out** revokes the local session immediately. The in-memory prototype uses one process and clears sessions on restart.

To open the generated widget URLs, run a second loopback listener on port 8765 with the same session-enabled TOML and SQLite path. Run both listeners directly and keep proxy-header processing disabled. Admin routes require the configured HTTPS origin and bound listener port. Admin and onboarding requests on the HTTP widget listener return 404.

```powershell
uv run --locked --offline --no-sync uvicorn medinexus.visitor_demo:app --host 127.0.0.1 --port 8765 --no-proxy-headers
```

## Upload, preview and replace a notice

1. Add Cedar using the widget ID `cedar-demo` and upload the [fictional Cedar notice](../../configs/demo/cedar-visitor-hours.html). Give it a citation title and choose one of the configured local preview origins.
2. Review the staged notice and its SHA-256 in the dashboard, then select **Publish reviewed version**. Open the preview and ask “Where is the help desk?” The answer should cite the Cedar notice and its help desk section. The dashboard provides the iframe code after publication.
3. Add and publish Maple using the widget ID `maple-demo` and the [fictional Maple notice](../../configs/demo/maple-visitor-hours.txt). Ask “Where is the appointment desk?” in both previews. Maple has cited evidence for this question and Cedar should return an uncited fallback.
4. Stage a revised notice and confirm that questions return an uncited fallback while review is pending. Publish the replacement and reopen the same preview. Check the revised citation. Subjects removed from the notice should return a fallback when no evidence remains.

Existing local SQLite sources without a publication record need to be uploaded again as replacements and reviewed. Publication binds the hospital, source, document version, upload fingerprint and indexed content. Drafts, expired notices and records whose content no longer matches the staged digest are excluded from visitor search.

TXT, HTML and PDF uploads are limited to 256 KiB. Use one labeled fact per line or paragraph, such as `Help desk location: Beside the main entrance.` PDF citations include page numbers. Scanned PDFs require verified local Poppler and Tesseract provisioning. The TXT and HTML walkthrough uses the default demo and needs no OCR or model downloads.

## Local API contract

| Method and route | Request and expected response |
|---|---|
| `GET /onboarding` | Requires admin authentication. Returns `200` with `{"hospitals": [...]}`, sorted by `slug`, with `Cache-Control: no-store`. Each record includes `slug`, `document_title`, `widget_url`, `preview_url`, `allowed_origin`, `document_sha256`, `publication` and `published`. |
| `POST /onboarding/{slug}` | Requires admin authentication. Send `hospital_name`, `document_title` and `origin` as query parameters and the raw document as the body. Returns `201` with staged metadata, including `publication` and `published: false`. |
| `PUT /onboarding/{slug}` | Requires admin authentication. Send the new `document_title` as a query parameter and the raw replacement as the body. Returns `200` with the same fields as `POST`. A rejected intake leaves the current index active. |
| `POST /onboarding/{slug}/publish` | Requires an admin authorized for the hospital. Send the exact `publication` object from staged metadata as JSON. Returns `204` on publication or `409` when the version, fingerprint, expiry or staged content fails validation. |
| `POST /hospitals/{slug}/questions` | Send JSON with `question` and optional `language` (`en` or `ur-Latn`). Returns `answer` and `citation`. A fallback has a null citation. |

For uploads set `Content-Type` to `text/plain`, `text/html` or `application/pdf`. Use the generated preview URL to verify the embed against the configured frame origin.
