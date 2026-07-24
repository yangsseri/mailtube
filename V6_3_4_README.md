# V6.3.4 - Closed-network HTML mail rendering fix

## Main changes

- Prefer the original `text/html` part from the EML at display time.
  - Existing parsed records are fixed without a full reparse when the original EML remains available.
- Preserve HTML mail tables and layout markup/styles as much as possible.
  - `table`, `tr`, `td`, `th`, `style`, SVG/MathML and common mail attributes remain available.
- Block only remote image loading in closed-network mode.
  - `<img src=http://...>`, `<img src=https://...>` and protocol-relative image URLs are removed.
  - Remote CSS `url(...)` image requests are replaced with `none`.
- Continue to display CID images and `data:image/...` content through local/internal paths.
- Remove the external-image load button. The `external=1` query parameter is ignored.
- No database schema change and no full parser rerun is required.

## Apply

1. Stop the web service.
2. Run `upgrade_v6_3_4.bat`.
3. Start the web service again.
4. Hard-refresh the browser with `Ctrl+F5`.

`collectstatic` is executed by the upgrade script.
