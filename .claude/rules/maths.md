---
paths:
  - "packages/**"
  - "kinds/**"
  - "web/**"
  - "template/**"
  - "scripts/**"
  - "docs/**"
  - "README.md"
  - "myst.yml"
---

# Maths notation

Maths follows `eman-style-math`: the letter says what kind of object a symbol is, the subscript says which variable it belongs to, and every symbol is defined before it is used. In code, comments and docstrings it is Unicode only (π_d, Σ⁻¹, ∑, ℓ), never `$…$`; identifiers stay ASCII. In GitHub issues and PRs, display maths goes in a `math` fence.
