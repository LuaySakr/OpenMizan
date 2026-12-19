# License Recommendation

OpenMizan (`LuaySakr/OpenMizan`) currently has no `LICENSE` file (`licenseInfo: null`). Choosing a software license is an irrevocable public decision that requires explicit repository owner authorization; therefore no `LICENSE` file has been committed automatically.

## Options Compared

| License | Summary | Patent Grant | Copyleft | Fit for OpenMizan |
| --- | --- | --- | --- | --- |
| **Apache-2.0** (Recommended) | Permissive open source with explicit contributor patent license and required notice preservation | Yes | No | Strongest fit: encourages broad auditing, institutional adoption, and fork contributions while protecting against patent claims and preserving attribution/NOTICE files |
| MIT | Very short permissive license | No explicit grant | No | Simple, widely adopted, slightly weaker legal clarity for contributors and patent issues |
| AGPL-3.0 | Strong network copyleft requiring modified hosted services to release source | Yes | Yes (network) | Guarantees hosted forks stay open source, but can discourage adoption by conservative institutional/nonprofit teams |

## Recommendation

Adopt **Apache-2.0** for source code, with a clear `NOTICE` file stating that:
- OpenMizan code is licensed under Apache-2.0.
- Third-party public data retains its respective source rights (see `docs/SOURCE_RIGHTS_MATRIX.md`).
- AAOIFI standard text is copyrighted by AAOIFI and not redistributed under Apache-2.0.

## Owner Action Required

When ready, approve one of the options above and commit the chosen `LICENSE` (and optional `NOTICE`) file via PR.
