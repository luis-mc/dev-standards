# DS327 report: public files

Status: in progress (points 1 to 3 pushed; 4 to 7 next).

## Applied

- 1 Licence (D347): `LICENSE`, `"license": "MIT"` in every `plugin.json`.
- 2 Manifests (D348): every `plugin.json` gains `homepage`, `repository`, `keywords`, `author.url`; delivery, docs, project-setup gain `network.hosts`; one description per plugin in both files.
- 3 Marketplace (D348): description, `owner.url`, `category` and `tags` per plugin.
- Change notes: `docs/architecture/changes/DS327-public-files-<plugin>.md`, one per plugin.

## Not applied

- `$schema` in marketplace.json: the validator accepts the key, but no official schema URL could be confirmed in the docs.

## Tests run
