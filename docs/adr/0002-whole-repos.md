# 2. Keep whole repos

Accepted, 2026-12-25.

**Decision:** an added repo is a plain clone of the complete repo, never a copy of one skill folder. The catalog records its commit.

**Why:** skills link to files outside their folder and to other skills. Copies break those links. With the exact commit recorded, an update can be compared before you accept it.

**Cost:** more disk space, and files from skills that are off are on disk too. Only the catalog decides what is used.
