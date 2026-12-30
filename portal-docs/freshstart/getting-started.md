# Getting Started with Freshstart

---

## 1. Configure your environment

Create `compose-configs/egeria-freshstart/.env` with this line:
```
EGERIA_ADMIN_CALLER_PASSWORD=<the password of the EGERIA_ADMIN_CALLER_ID account>
```

`./fresh-start-local` fills in the other settings. The account is `bootstrap` unless you change it. The [Freshstart README](https://github.com/odpi/egeria-workspaces/blob/main/compose-configs/egeria-freshstart/README.md) gives its first password and says what to do when you change it.

`EGERIA_ADMIN_CALLER_PASSWORD` is the Portal's own Egeria account password. It has no default: without it the stack refuses to start, rather than signing in with a well-known password. `./fresh-start-local` never makes one up, because freshstart has real users. It keeps the value in `.env` (or an exported one) across runs, and never prints it.

**Upgrading (6.3):** this is a breaking change. A freshstart that relied on the old built-in default must set `EGERIA_ADMIN_CALLER_PASSWORD` in `.env` (or export it) before its next start.

---

## 2. Start the stack

From the top of the repository:

```bash
./fresh-start-local
```

The script waits until Egeria is ready, then prints the addresses. Egeria's own address is `https://localhost:8443`.

---

## 3. Open the portal

**https://localhost:7843**

The certificate is self-signed by default, so accept the browser warning once. `http://localhost:7885` redirects here.

Sign in as `bootstrap` the first time, then create accounts for your team under **Admin → Egeria Users**.

---

## 4. Connect with pyegeria

```python
from pyegeria import EgeriaTech

egeria = EgeriaTech(
    view_server="fs-view-server",
    platform_url="https://localhost:8443",
    user_id="<your user ID>",
    user_pwd="<your password>"
)

# Check the platform is running
print(egeria.get_platform_origin())
```

---

## 5. Connect Dr. Egeria

In Obsidian (or via the MCP plugin), set:
- **MCP Server URL:** `http://localhost:7800/sse`
- **MCP Access Token:** the value of `MCP_ACCESS_TOKEN` in `compose-configs/egeria-freshstart/.env`
- **Egeria Platform URL:** `https://host.docker.internal:8443`
- **View Server:** `fs-view-server`
- **User ID / Password:** your own Egeria account

---

## Next steps

- Explore the [Type System](https://localhost:7843/egeria-explorer) to understand the open metadata model
- Create your first [glossary term](../tools/dr-egeria/templates-basic.md) using Dr. Egeria
- Browse the [Jupyter workbooks](../tools/jupyter.md) for API examples
