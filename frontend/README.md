# TsunamiGuard frontend

This dependency-free static dashboard is styled from the supplied Figma reference.

Serve it from the repository root after starting the backend:

```powershell
python -m http.server 5173 --directory frontend
```

Then open `http://127.0.0.1:5173`. It requests the read-only dashboard endpoint
at `http://127.0.0.1:8000/api/v1/sensors/dashboard/overview` every 15 seconds.
