# Shopee Automation Skills · 1.0.0-rc.2

Three independent Agent Skills for authorized product collection, English image production and Shopee Global Product preparation. Skill procedures are primarily in Chinese. The host supplies an authenticated browser and a reference-image generation tool. Direct merchant API support is experimental and has not been verified against a live account.

## Local trial
Use Python 3.9+ in a fresh virtual environment. Run from the extracted repository.

```sh
python -m pip install -r requirements.txt
python doctor.py
python examples/demo.py
python -m unittest discover -s tests -v
```

Look for OFFLINE SIMULATION OK. The temporary product folder contains synthetic tiles and test-only review records. Nothing is sent to Shopee. Run python install.py for Codex, add --host claude for Claude Code, or use --dest PATH for a separate directory. Select one skill with --skill and its folder name. Existing names are refused. Restart the host and specify the Python interpreter you configured.

1. Ask the collector to capture a permitted Pinduoduo item. Complete login manually. Compare two full ordered scans before accepting COLLECTED_READY.
2. Ask the builder to create English images from this folder. Check source fidelity, white references, nine main images, SKU mapping and detail screens. Only record actual visual decisions.
3. The uploader requires the complete approved folder. Create listing.json using the supplied example with your own verified data. Run python scripts/listing.py PRODUCT from the uploader directory for local preview. Add --simulate to exercise the in-memory transport. Review every price, weight, stock, category and currency.

Never commit merchant keys, tokens, customer data or approvals. Keep credentials outside the repository. See [operations](skills/shopee-global-product-uploader/references/operations.md) before attempting a write. Verify API contracts and permissions first. Never retry an uncertain write. No shop publishing routes are included. See [scope](docs/verification.md) and [security](SECURITY.md).
