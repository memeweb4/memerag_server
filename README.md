# MEME Knowledge Base MS - Backend

A high-performance REST API backend for the MEME Knowledge Base Management System, built with Django 5 and Django Ninja to manage vector databases and AI-powered conversational search.

## Technology Stack

- **Framework**: Django 5.2
- **REST API**: Django Ninja (async-first)
- **Vector Database**: ChromaDB (embedded)
- **Database**: SQLite
- **Server**: Gunicorn + nginx (production)

## Prerequisites

- Python 3.10 or higher
- pip package manager

## Installation

1. **Navigate to backend directory**
   ```bash
   cd backend
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   ```

3. **Activate virtual environment**
   - Windows: `..\venv\Scripts\activate`
   - macOS/Linux: `source venv/bin/activate`

4. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

5. **Run migrations**
   ```bash
   python manage.py migrate
   ```

6. **Start development server**
   ```bash
   python manage.py runserver
   ```

The server will be available at `http://localhost:8000`

## Configuration

### Environment Variables

Create a `.env` file in the backend directory:

```env
DEBUG=True
SECRET_KEY=your-secret-key
ALLOWED_HOSTS=localhost,127.0.0.1
```

### CORS Settings

Configure allowed origins in `backend/config/settings.py`:

```
CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
```

## Deployment

### Production with Gunicorn

1. Install Gunicorn:
   ```bash
   pip install gunicorn
   ```

2. Run with Gunicorn:
   ```bash
   gunicorn -w 4 -b 0.0.0.0:8000 config.wsgi:application
   ```

### Docker Deployment

Create a `Dockerfile`:

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
ENV PYTHONUNBUFFERED=1

CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:8000", "config.wsgi:application"]
```

Build and run:

```bash
docker build -t meme-kb-backend .
docker run -p 8000:8000 meme-kb-backend
```

### Nginx Reverse Proxy

```nginx
server {
    listen 80;
    server_name your-domain.com;
    
    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

## API Documentation

- **Swagger UI**: `http://localhost:8000/api/docs`
- **ReDoc**: `http://localhost:8000/api/redoc`

## Directory Structure

```
backend/
├── api/                    # Main application
│   ├── models.py          # Django models
│   ├── schemas.py         # Request/response schemas
│   ├── api.py             # API routes
│   ├── vector_db.py       # ChromaDB service layer
│   └── migrations/        # Database migrations
├── config/                 # Django settings
├── chroma_db/             # Vector database storage (auto-created)
├── db.sqlite3             # SQLite database
├── manage.py              # Django CLI tool
└── requirements.txt       # Python dependencies
```

## License

This project is licensed under the Apache License 2.0 - see the [LICENSE](LICENSE) file for details.
