# Docker Image Submission

This folder contains the Food-Delivery application as two Docker image archives:

- `cosc310-backend.tar` — FastAPI backend and its data files
- `cosc310-frontend.tar` — Nginx server hosting the web application
- `docker-compose.yml` — starts the loaded images without rebuilding them

## Requirements

Install and start Docker Desktop (or another Docker Engine). The commands below
work in PowerShell, Command Prompt, and common Unix shells.

## Load and run the images

Open a terminal in this folder and load both images:

```text
docker load --input cosc310-backend.tar
docker load --input cosc310-frontend.tar
```

Start the application using the included Compose file:

```text
docker compose up --no-build --detach
```

Open the application at <http://127.0.0.1:5500>. The backend health check is at
<http://127.0.0.1:8000/health>, and interactive API documentation is at
<http://127.0.0.1:8000/docs>.

## Demonstration accounts

These are demo-only accounts included in the backend image:

| Role | Username | Password |
|---|---|---|
| Customer | `JDoe` | `janeDoe` |
| Restaurant owner | `PastaGalore` | `password` |
| Driver | `jordan_rivera` | `DriverPass1` |

Do not reuse these passwords for any personal or production account.

To check container status or view backend logs:

```text
docker compose ps
docker compose logs -f backend frontend
```

To stop and remove the containers:

```text
docker compose down
```

Application data is stored inside the backend container. Removing that
container also removes data created during that run. The backend image includes
the data snapshot present when the image was built.

## Rebuild and export updated images

Run these commands from the repository root: the outer `COSC-310-project`
folder containing `docker-compose.yml` (not the inner `project-root` folder).
If your terminal is currently in `project-root`, move up one level first:

```text
Set-Location ..
```

Then build and export the images:

```text
docker compose build --pull backend frontend
docker save --output .\docker-submission\cosc310-backend.tar cosc310-backend:local
docker save --output .\docker-submission\cosc310-frontend.tar cosc310-frontend:local
```

The `docker save` commands write or overwrite the `.tar` files in this folder.
