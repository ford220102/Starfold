# Starfold tvOS editions (unofficial)
Based on upstream JarvanSun/Starfold, MIT, commit 6a72044240a8e47307280651867976297011bc5f.
Two separately installable native tvOS builds with distinct bundle IDs and names: Starfold Remote and Starfold Cloud.
They reuse the unchanged upstream streaming and sign-in implementation. Only visible entry points and stream mode selection differ; no change to authentication, entitlement checks or networking. TV uses existing dark presentation with green Aurora palette by default.
Top Shelf/deep links are disabled for the two editions, retaining upstream behavior for the default combined edition.
Manual public GitHub Actions uses standard Xcode 27 runner. Artifacts are unsigned AppleTVOS device apps requiring signing with your own Apple credentials. Real gameplay and login must be checked on the actual device; compilation alone is not functional verification. Microsoft does not officially support the platform. No passwords, tokens or signing keys in this repository. Independent project, not the official Xbox app.
