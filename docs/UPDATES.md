# Updating LongScan

## For users

1. Download the [latest portable ZIP](https://github.com/geeameal/LongScan/releases/latest/download/LongScan-Windows.zip) and extract the entire folder. Versions before 0.1.5 need this one-time manual upgrade.
2. Run LongScan.exe as a normal Windows user, not as administrator. Keep the original launcher and its _internal folder intact.
3. Open **Updates → Check for updates** at any time. When enabled, automatic checks run on every startup (v0.2.1 onward), and daily while the app stays open. v0.2.0 and earlier check only once per day.
4. Read the notification and decide whether to download the newer release. Finish scanning and export any unsaved documents before accepting the restart. The app downloads the official release ZIP and verifies it, prepares a separate folder, then tests and starts the new version. The original portable folder is not overwritten.
5. The manual rollback menu was removed in v0.2.1. A failed installation leaves the working version available. Earlier binaries remain usable; this is not a forced-upgrade or remote-disable mechanism.

Automatic checking can be switched off in the Updates menu. LongScan continues to scan and process PDFs offline; an internet connection is needed only for update checks and downloads. Update requests go to GitHub; they do not upload scanned documents or require a LongScan account.

The stable ZIP URL remains the same across releases. GitHub Actions artifacts are for development; use GitHub Releases for public distribution.

## For organizations

LongScan's updater is per-user, for official portable Windows builds, and never requests elevation. Managed copies and update state live in:

- `%LOCALAPPDATA%\LongScan\versions\` — separate version folders (retained for recovery)
- `%LOCALAPPDATA%\LongScan\active-version.json` — active and previous versions
- `%LOCALAPPDATA%\LongScan\update-settings.json` — notification preference and last check

Multiple versions require extra disk space. There is no centralized device reporting, forced remote installation, or automatic deletion of old versions. Organizations may deploy and maintain an approved extracted version using their existing software-distribution process.

An IT administrator can create `%ProgramData%\LongScan\update-policy.json` before deployment, and restrict write access to that directory and file to authorized administrators. Example:

```json
{
  "mode": "manual",
  "max_version": "0.1.5"
}
```

- `notify`: allow startup/daily notification and manual checks (default).
- `manual`: allow only manual checks and user-confirmed installation.
- `disabled`: disable in-app checks, updates and managed-version redirection.
- Optional `max_version`: refuse updates and managed redirection beyond this stable version. If the newest release is above this cap, LongScan will not offer it. It does not search for older approved releases or forcibly downgrade installed copies.

Invalid policy files disable self-updates. This policy is cooperative, not a Windows application-control or security boundary; use organizational access controls and software-deployment policies to enforce approved software versions. Restart LongScan after changing policy. For controlled deployment, test on representative devices and use a manually verified release before enabling updates.

## Integrity and recovery

An update is accepted only from the official LongScan GitHub repository's stable release, using HTTPS and the expected asset names. LongScan checks the published size and SHA-256 checksum (and GitHub's asset digest if provided), checks archive paths, and runs a packaged self-test before activating the new copy.

**These checks are not an independent publisher signature.** Releases are not yet Authenticode-signed and the checksum comes from the same release source; an attacker controlling that source could alter both. Organizations requiring signed binaries should use their own approved deployment and keep self-updates disabled until publisher signing is available.

If a download or startup check fails, the original version remains available. If necessary, open PowerShell in the original extracted LongScan folder and run:

```powershell
.\LongScan.exe --ignore-managed
```

This starts that copy without redirecting to a managed version. Export any needed PDF before restarting. For additional recovery, close all LongScan instances and have IT remove or rename only the active-version.json file in the per-user update directory. Do not delete scanned documents or the original portable folder.
