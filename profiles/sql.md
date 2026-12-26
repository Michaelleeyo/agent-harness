SQL and schema/data migrations require static and boundary verification before execution:
1. Verify target SQL dialect, column types, nullability constraints, index impact, and table-locking risk.
2. Every mutation script must specify explicit `WHERE` boundaries, idempotency behavior, and a rollback plan; never run unbounded updates or deletes.
3. When legacy data compatibility applies, verify both newly written rows and historical records on read and write paths.
