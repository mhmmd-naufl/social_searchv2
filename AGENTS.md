# AGENTS.md

## Git & GitHub Rules (WAJIB)

- **Semua commit dan push HARUS memakai identitas akun GitHub pemilik repo** (`mhmmd-naufl` / Muhammad Naufal Aulia). Jangan pernah commit dengan identitas AI agent (Devin, Claude, Copilot, Cursor, dll).
- **Dilarang keras** menambahkan AI agent sebagai contributor, co-author, atau co-committer. Ini mencakup:
  - Trailer `Co-Authored-By:` untuk bot/agent (mis. `devin-ai-integration[bot]`).
  - Footer `Generated with ...` di pesan commit.
  - Author/committer email bot atau noreply bot di commit.
- Pesan commit harus ditulis sebagai milik pemilik repo, tanpa atribusi AI.
- Identitas git yang benar (repo ini, via `git config` lokal):
  - `user.name`: `mhmmd-naufl`
  - `user.email`: `novalqwerty15@gmail.com`
  - GitHub account: `mhmmd-naufl` (noreply email: `113650411+mhmmd-naufl@users.noreply.github.com`)
- Sebelum push, selalu verifikasi `git log --format='%an <%ae> %cn <%ce>'` tidak mengandung identitas AI.
- Remote: `origin` -> `https://github.com/mhmmd-naufl/social_searchv2.git`
