# FINORA — GitHub Contributor Attribution Audit

**Date:** 2026-12-06  
**Repository:** `https://github.com/akilcodes-7/FINORA`  
**Branch:** `main`  
**Owner GitHub Account:** `akilcodes-7` (GitHub User ID: `250490414`, verified via `https://api.github.com/users/akilcodes-7`)

---

## 1. Original Attribution & Root Cause

All three initial commits on `main` were originally authored and committed with:
- **Author & Committer:** `Akilan G P <akilan27@gmail.com>` (inherited from global `C:/Users/HP/.gitconfig`)

Because `akilan27@gmail.com` was linked to the `akilangh` GitHub account rather than `akilcodes-7`, GitHub's Contributors panel attributed those commits to `akilangh`.

---

## 2. Corrected Identity

- **Repo-local `user.name`:** `Akilan G P`
- **Repo-local `user.email`:** `250490414+akilcodes-7@users.noreply.github.com`
- **Global Git configuration:** Unmodified.

---

## 3. Commits Rewritten & Tree Verification

Only local `main` was rewritten (`git filter-branch -f --env-filter ... -- main`), matching only `akilan27@gmail.com` and preserving all commit messages, timestamps, parent relationships, and file trees.

| Old Commit Hash | New Commit Hash | Tree Hash (Identical Before & After) | Timestamp | Commit Message |
| --- | --- | --- | --- | --- |
| `e46c84a2b329c3fea078eff1f37e391e6ea185aa` | `38e4693934ec2b5aa1dbab281c37d05c21565881` | `228c99f47e15975f3fbf7bbf5dee69d917542237` | `2026-12-05 08:34:45 +0530` | `Initial commit: FINORA financial intelligence platform` |
| `a972c040a32289d52b3a8beeb210757f3fd7fee4` | `113715ba99e3d85e66041e113e7ed5c485f5f8e4` | `38fdc46ac1c326fa0c3807b59dd911cb4c115985` | `2026-12-05 08:44:02 +0530` | `docs: organize technical reports under docs/reports and update README` |
| `8f8664994009d860f44143803c1d2dd6d0731f9b` | `557870b29015fb56d993b4994862907337171275` | `2d5e5a7a37eaa2bfe58dc611d2a12d49cf64329d` | `2026-12-05 08:54:22 +0530` | `docs: restructure FINORA documentation for contributors and reviewers` |

- **Other Contributors Preserved:** `Ruhan-codes` had `0` commits on `main` or any remote ref prior to the rewrite.

---

## 4. Backup & Push Verification

- **Mirror Backup:** `D:\Finnova-git-backup.git` (created via `git clone --mirror D:\Finnova D:\Finnova-git-backup.git`, verified with `git fsck --full`).
- **Pre-Push Lease Check:** Verified `origin/main` was at `8f8664994009d860f44143803c1d2dd6d0731f9b` before pushing.
- **Push Command:** `git push --force-with-lease=refs/heads/main:8f8664994009d860f44143803c1d2dd6d0731f9b origin main`
- **Remote Verification (`git ls-remote origin refs/heads/main`):** `557870b29015fb56d993b4994862907337171275` (forced update succeeded; `refs/original/refs/heads/main` cleaned up afterward).

---

## 5. Remaining Notes

- GitHub caches repository contributor graphs and may take a short time to refresh the **Contributors** sidebar on `https://github.com/akilcodes-7/FINORA`.
- Any existing local clones (if any exist) should sync with `git fetch origin && git reset --hard origin/main`.
- You can remove `D:\Finnova-git-backup.git` once you have visually confirmed the Contributors display on GitHub.
