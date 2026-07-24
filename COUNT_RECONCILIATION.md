# Count reconciliation

`remote_found` is the number of files present on the mail server at the time of the current run.
`DB summary total` is the cumulative number of manifest rows for the target date.

The two values can differ when a user deletes a remote message after an earlier backup, or when a new file appears between runs. Manifest rows are intentionally retained as history.

Example:

- First run: remote_found=6737, downloaded=6725, failed=12
- Later, 56 old remote files are deleted and 1 new file appears
- Second run: remote_found=6682, already_downloaded=6681, downloaded_this_run=1
- DB total: 6738 (6737 historical rows + 1 new row)

Use the `DB summary` line to compare with SQL counts.
