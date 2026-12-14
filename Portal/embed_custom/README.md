# embed_custom

Esri's Experience Builder Embed widget (1.8), with `allow-downloads` added to the
sandboxed iframe so embedded pages can trigger file downloads.

## Register in Portal

Use the jsDelivr URL, not raw.githubusercontent.com (GitHub serves raw files as
text/plain with nosniff, so the browser refuses to run widget.js):

    https://cdn.jsdelivr.net/gh/braywilliam01/GISTools@<commit>/Portal/embed_custom/manifest.json

Pin to a commit hash or tag. `@main` is cached by jsDelivr for up to ~12 hours.

## Layout

- `manifest.json`, `config.json`, `icon.svg`, `dist/` - the deployable widget (production build)
- `src/` - source; the change is the `sandbox` attribute in `src/runtime/widget.tsx`

`dist/runtime/widget.js` was patched in place (same one-string change) rather than
rebuilt. To rebuild properly, copy this folder into an Experience Builder Developer
Edition `client/your-extensions/widgets/` and run `npm run build:prod`.

Note: only URLs outside `.arcgis.com` / `.esri.com` get the sandboxed iframe;
Esri-domain URLs are embedded without a sandbox at all.
