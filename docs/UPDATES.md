# Updating LongScan

## For users

1. Download the [latest portable ZIP](https://github.com/geeameal/LongScan/releases/latest/download/LongScan-Windows.zip) and extract the entire folder. Versions before 0.1.5 need this one-time manual upgrade.
2. Run LongScan.exe as a normal Windows user, not as administrator. Keep the original launcher and its _internal folder intact.
3. In v0.2.2 and later, signed stable release checks run at startup and daily during use, unless IT has configured an administrator policy. **Updates → Check for updates** checks on demand.
4. Optional updates can be declined. A verified mandatory update pauses new physical scans and image/PDF imports; you can still review, edit, add already-captured pages, and export your work. Select **Install required update** to retry. Export your unsaved work before accepting the restart.
5. LongScan downloads the official ZIP, verifies the publisher-signed manifest and ZIP digest, prepares a separate folder, and tests and starts the new version. The old working copy is retained for failure recovery. There is no rollback menu.

An unavailable or invalid update service cannot activate a scanning lock; a failed installation also releases the lock for that session. Update checks and downloads require internet; document processing runs locally, and scans and PDFs are not sent to GitHub. This is a cooperative update policy, not a remote hardware lock or a license enforcement system. Earlier binaries and modified open-source copies cannot be prevented from running.

The permanent ZIP download link remains the same. v0.2.2 is the transition release that introduces the pinned public key: install it from the official GitHub release. Earlier clients verify checksums but do not yet verify the publisher signature or enforce a minimum version.

## For organizations

LongScan's updater is per-user, for official portable Windows builds, and never requests elevation. Managed copies and update state live in:

- `%LOCALAPPDATA%\LongScan\versions\` — separate version folders (retained for recovery)
- `%LOCALAPPDATA%\LongScan\active-version.json` — active and previous versions
- `%LOCALAPPDATA%\LongScan\update-settings.json` — last check and legacy notification preference

An IT administrator can create `%ProgramData%\LongScan\update-policy.json` before deployment and restrict write access to authorized administrators:

```json
{
  "mode": "manual",
  "max_version": "0.2.2"
}
```

- `notify`: startup/daily checks and manual checks (default).
- `manual`: manual checks and user-confirmed installation only.
- `disabled`: disable in-app checks, updates and managed-version redirection.
- Optional `max_version`: refuse updates and managed redirection beyond the approved version. If the newest release exceeds the cap, LongScan will not offer it or impose its mandatory gate. It does not search for older releases or downgrade installed copies.

Invalid policy files disable self-updates. Restart LongScan after changing policy. This policy is cooperative; use organizational application control and software deployment for stronger enforcement.

## Integrity and recovery

v0.2.2 and later accept an update only from the official stable GitHub release with a valid Ed25519 signature under the pinned publisher public key. The signed manifest binds the version, minimum supported version, exact ZIP name, size and SHA-256 digest. The updater verifies the ZIP, checks archive paths and runs a packaged self-test before activation. The Windows EXE is not Authenticode-signed; Windows may still show an unrecognized-publisher warning.

If an update fails, the original version remains available. If necessary, close LongScan and run the following in PowerShell from the original extracted folder:

```powershell
.\LongScan.exe --ignore-managed
```

For further recovery, have IT remove or rename only active-version.json in the per-user update directory. Do not delete scanned documents or the original portable folder.

## For the publisher

The workflow signs the actual tested Windows ZIP before publishing. The Ed25519 private key is supplied in the GitHub Actions secret `LONGSCAN_SIGNING_PRIVATE_KEY`; the matching public key is pinned in `longscan/release_trust.py`. Never commit or share the private key. Store a protected offline backup; a lost signing key requires a manually installed trust-transition release. Restrict access to the main branch, signing workflow and secret; a party controlling the signing process could sign a malicious release.

To publish a new release:
1. Increment `longscan/__init__.py` to a new stable version.
2. For an **optional** update, retain the existing minimum supported version in `release-policy.json`. For a **mandatory** update, set the minimum to the new version (or an earlier compatible floor). The minimum cannot exceed the release version.
3. Push to the main branch. Tests, extracted-package smoke tests and signing must succeed before GitHub Releases is created.
4. Verify the official release includes `LongScan-Windows.zip`, `LongScan-Windows.zip.sha256` and `LongScan-update.json`. Test on a real Windows/scanner installation.

A mandatory release can be enforced only by copies that implement signature verification and the gate, and only when they successfully check the release. The v0.2.2 trust-bridge release set the minimum to 0.2.2. The v0.2.3 release raises the minimum to 0.2.3 to exercise the mandatory-update gate in v0.2.2.
