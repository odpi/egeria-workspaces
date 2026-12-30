# Jupyter Lab

Jupyter Lab provides interactive Python notebooks for Egeria API exploration, data science work, and hands-on learning.

Open it from the portal tile, or directly:

| Environment | Address |
|---|---|
| Quickstart | `http://localhost:8888/?token=egeria` |
| Quickstart in demo mode | from the portal tile only |
| Freshstart | `http://localhost:7888/?token=egeria` |

---

## Getting started

The notebooks are pre-loaded with the Egeria Python client (`pyegeria`). The workbooks directory is mounted at `/home/jovyan/coco-workbooks` inside the container.

### Default token

```
egeria
```

In demo mode there is no token to type: the portal signs you in when you open the tile.

---

## Available workbook collections

| Path | Contents |
|---|---|
| `/home/jovyan/coco-workbooks` | Coco Pharmaceuticals scenario workbooks |
| `/home/jovyan/workbooks` | General Egeria API workbooks |
| `/home/jovyan/work` | Your personal working directory |

---

## Connecting to Egeria from a notebook

```python
from pyegeria import EgeriaTech

egeria = EgeriaTech(
    view_server="qs-view-server",
    platform_url="https://host.docker.internal:9443",
    user_id="erinoverview",
    user_pwd="secret"
)
```

This is for Quickstart. In Freshstart the platform is on port 8443 and the view server is `fs-view-server`; sign in as a user you created there.

---

## Further reading

- [pyegeria documentation](https://egeria-project.org/guides/developer/python-client/)
- [Coco Pharmaceuticals scenarios](../quickstart/coco/scenarios.md)
- [Techniques and best practices for notebooks](data-initialization-notebooks.md#techniques-and-best-practices): efficient searches, waits and re-runnable creates, which also apply to notebooks run here
