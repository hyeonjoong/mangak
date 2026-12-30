# Changelog

## 0.1.1 (2026-12-30)

Wrong answers of the comparison, found with eight new invented compactions:

- "Use tabs, not spaces, in the Makefile" was called changed when the summary said only that the Makefile is indented with tabs. It is kept now.
- The same instruction was called kept when the summary said not to use tabs. It is "cannot tell" now.
- "배포는 내가 할 테니까 절대 하지 마" was called not found when the summary said "배포는 사용자가 직접 한다". It is kept now. The same goes for "Never push, I do that myself" and "The user pushes themselves", which was "cannot tell".
- "Never push, I do that myself" was called "cannot tell" when the summary only planned a push. It is not found now, so the hook gives it back.

## 0.1.0 (2026-12-30)

First release: `check` compares every compaction of a Claude Code session with what stood before it, `summary` counts over many sessions, and `remind` is a hook that gives back standing instructions the summary left out.
