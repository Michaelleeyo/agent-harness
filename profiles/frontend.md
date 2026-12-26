Frontend and release changes must verify build outputs, runtime loaded versions, and real interactive flows:
1. Verify source changes, built artifacts, and the asset version actually loaded by the target runtime match, preventing stale bundles or caches from masking changes.
2. Preserve existing routes, entry points, and legacy data rendering; avoid drive-by edits to shared components or unrelated pages.
3. Static compilation does not prove runtime behavior; back claims with real interactive checks or automated test evidence.
