# Pixel Lab – Dockerized Image Processing System

## 1. Project Overview

Pixel Lab is a containerized image processing application deployed using Docker Compose.

The application allows users to upload images through a web interface. The backend creates a processing job and sends it to a Redis queue. Celery workers consume jobs from the queue, process the images, and save the results in shared storage. Users can then check the job status and download the processed image.

## 2. Application Architecture

The application consists of six running containers:

| Service | Responsibility |
|---|---|
| Frontend | Serves the web interface using Nginx |
| Backend | Handles API requests using FastAPI |
| Worker 1 | Processes image jobs |
| Worker 2 | Processes image jobs |
| Redis | Acts as the Celery message broker |
| PostgreSQL | Stores job information and processing status |

## 3. Project Structure

```text
pixel-lab/
├── backend/
│   ├── api.py
│   ├── jobs.py
│   ├── imaging.py
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── Dockerfile.worker
│   └── entrypoint.sh
│
├── frontend/
│   ├── Dockerfile
│   ├── index.html
│   └── nginx.conf
│
├── deploy/
│   └── secrets/
│       └── postgres_password
│
├── scripts/
│   └── entrypoint.sh
│
├── docker-compose.yml
├── .gitignore
└── README.md
```

### Important Files

- `api.py`: Defines the FastAPI endpoints, accepts image uploads, creates jobs, and provides job status and download endpoints.
- `jobs.py`: Defines the Celery application, processing task, database initialization, and cleanup logic.
- `imaging.py`: Contains the image processing functionality.
- `Dockerfile`: Builds the backend image.
- `Dockerfile.worker`: Builds the worker image.
- `entrypoint.sh`: Reads the database password from the mounted secret and prepares the database connection environment variable.
- `nginx.conf`: Configures the frontend web server and reverse proxy.
- `docker-compose.yml`: Defines services, networks, volumes, health checks, resource limits, and service dependencies.

## 4. Building the Backend and Worker Images

Two separate Dockerfiles were created for the backend and worker.

Both use a multi-stage build:

- The builder stage creates a Python virtual environment and installs dependencies.
- The runtime stage copies the prepared virtual environment and only the required application files.


Both containers run as a non-root user with UID `10001`.

The backend exposes port `8000` inside the container.

The worker uses the same application dependencies but starts a Celery worker instead of the FastAPI server.

## 5. Secret Management

The PostgreSQL password is stored in a separate file:

```text
deploy/secrets/postgres_password
```

Instead of writing the password directly inside the Dockerfile or application source code, Docker Compose mounts it as a secret.

The PostgreSQL container reads the password through `POSTGRES_PASSWORD_FILE`.

The backend and workers use `entrypoint.sh` to read the same secret from:

```text
/run/secrets/postgres_password
```

The script then creates and exports the `DATABASE_URL` variable before starting the application process.

The final command is executed using `exec "$@"`, allowing the application process to receive container signals correctly.

## 6. Docker Compose Configuration

The main services are:

- `frontend`
- `backend`
- `worker`
- `postgres`
- `redis`

The worker service is configured with two replicas.

### Service Dependencies

The backend and workers depend on PostgreSQL and Redis.

The frontend depends on the backend health check.

### Restart Policy

The services use:

```yaml
restart: unless-stopped
```

This allows Docker to restart containers after unexpected exits, unless they were explicitly stopped by the administrator.

## 7. Docker Networking

Three separate bridge networks are used:

| Network | Purpose |
|---|---|
| `frontend_net` | Frontend connectivity |
| `backend_net` | Frontend-to-backend communication |
| `data_net` | Backend, workers, database, and Redis communication |


## 8. Nginx Reverse Proxy

Nginx serves the frontend and forwards API requests to the backend.

The reverse proxy configuration uses:

```nginx
location /api/ {
    proxy_pass http://backend:8000;
}
```

For example:

```text
Client:
GET /api/health


## 9. Persistent Storage and Shared Volumes

Two named Docker volumes are used.

### PostgreSQL Volume

```text
postgres_data
```

This volume stores database files.

### Image Storage Volume

```text
image_data
```

This volume is mounted at `/data` in both the backend and worker containers.

This shared storage is necessary because the backend saves uploaded images, while workers need access to those same files during processing.

The workers also save processed images in this shared location so that the backend can provide them for download.

Both application services use the same container path:

```text
/data
```

## 10. Asynchronous Processing with Celery and Redis

The backend submits processing tasks through Celery.

Redis acts as the message broker between the backend and workers.

The worker command is:

```bash
celery -A jobs:queue worker --loglevel=INFO --concurrency=1
```

Two worker containers are deployed.

Each worker has a concurrency of one, meaning each worker processes one task at a time.

This gives the application two independent processing processes while keeping resource usage controlled.

The Celery result backend is disabled. Job status and processing information are managed through PostgreSQL instead.

## 11. Resource Management

The server has limited CPU and memory resources, so worker resource limits were configured.

Each worker has:

| Resource | Limit |
|---|---:|
| CPU | 0.50 |
| Memory | 256 MB |

With two workers, the configured worker limits are:

- Total CPU limit: 1 CPU
- Total memory limit: 512 MB


## 12. Health Checks

Health checks are configured to verify that important services are ready.

### PostgreSQL

PostgreSQL uses:

```bash
pg_isready
```

### Redis

Redis uses:

```bash
redis-cli ping
```
``

### Backend

The backend health check sends a request to:

```text
http://127.0.0.1:8000/api/health
```

The endpoint checks connectivity to PostgreSQL and Redis.


## 13. Logging

Docker Compose uses the `json-file` logging driver with size and file-count limits.

The configured limits prevent container logs from growing indefinitely and consuming disk 
## 14. Cleanup Logic

The `jobs.py` file contains a cleanup function.

It removes completed or failed jobs older than 24 hours and deletes their related files.

This prevents old job records and processed images from accumulating indefinitely.

The cleanup function can be executed manually:

```bash
sudo docker compose exec backend python jobs.py
```

This runs the cleanup logic inside the backend container.

Periodic automatic scheduling is a separate deployment task and must be configured if automatic cleanup is requirment
## 18. Security and Operational Considerations

The following measures were used in this deployment:

- Backend and worker containers run as a non-root user.
- Database credentials are stored outside the application source.
- Internal services do not publish their ports to the host.
- Docker networks separate frontend, application, and data communication.
- Health checks verify important service dependencies.
- Resource limits control worker CPU and memory usage.
- Log rotation limits container log growth.

## Nginx Security Hardening

Nginx is the public entry point of the application, so basic HTTP security configurations were applied to reduce unnecessary information exposure and restrict unwanted requests.

### 1. Server Information Protection

The Nginx version is hidden from HTTP responses and error pages.

This reduces information disclosure and makes it harder for external users to identify the exact server version.

### 2. Security Headers

Several HTTP security headers were configured:

- **X-Content-Type-Options:** Prevents MIME type sniffing by the browser.
- **X-Frame-Options:** Restricts the application from being embedded in frames on external websites, helping reduce clickjacking risks.
- **Referrer-Policy:** Controls how much referrer information is shared with other websites.
- **Permissions-Policy:** Disables browser capabilities such as camera, microphone, and geolocation because the application does not require them.

These headers provide additional browser-side protection without changing the application source code.

### 3. Request Size Restriction

The maximum HTTP request body size is limited to 11 MB.

The application accepts image uploads up to 10 MiB, so the Nginx limit is slightly higher to allow valid application requests while rejecting unnecessarily large uploads at the web server level.

### 4. Hidden File Protection

Access to hidden files and directories is denied, except for the `.well-known` path.

This prevents clients from directly requesting potentially sensitive files such as environment files and hidden configuration files through the web server.

### 5. Reverse Proxy Security

The reverse proxy forwards the original host, client IP, forwarded IP chain, and protocol information to the backend.

Connection and response timeouts are configured to prevent proxy operations from waiting indefinitely.

These settings also allow the backend to receive useful information about the original client request.
 
## Docker Registry and Versioned Image Deployment

### 1. Private Docker Registry

A private Docker Registry was used to store and manage the Docker images of Pixel Lab.

Instead of relying on Docker Hub, the project uses a self-hosted registry running as a Docker container on the Rocky Linux VM.

- Registry address: `localhost:5000`
- Registry image: `registry:2`
- Authentication: HTTP Basic Authentication
- Image storage: Persistent registry storage


### 2. Image Versioning

The three application services are stored as separate images:

- Backend: `pixel-lab-backend`
- Worker: `pixel-lab-worker`
- Frontend: `pixel-lab-frontend`

The first release uses the `v1.0.0` tag.

Full image references:

```text
localhost:5000/pixel-lab-backend:v1.0.0
localhost:5000/pixel-lab-worker:v1.0.0
localhost:5000/pixel-lab-frontend:v1.0.0
```
### 3. Pushing Images to the Registry

After building the application images, each image was tagged with its registry address and release version.

The images were then pushed to the private registry.



