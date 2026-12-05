# Usage and Examples

## CLI
```bash
siglum validate ./bundle --strict --json
siglum trust ./bundle/metrics/margin.md --json
siglum resolve /metrics/margin.md --from-file ./bundle/index.md --bundle-root ./bundle --json
siglum graph ./bundle --json
siglum migrate ./bundle --apply --json
siglum mcp
```

## Python SDK
```python
import siglum

rep = siglum.validate_bundle("./bundle")
print(rep.errors_count, rep.i204_concepts)
```
