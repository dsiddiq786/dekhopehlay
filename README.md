# AR Menu QR

A production-grade multi-tenant SaaS platform for AR-enabled restaurant menus. Built for Pakistan-first market with support for local payment methods and optimized for the local business ecosystem.

## Features

### For Restaurant Owners
- **AR Menu Creation**: Create beautiful menus with 3D models viewable in AR
- **QR Code Generation**: Auto-generated QR codes for each menu with printable PDF
- **Easy Upload**: Presigned URL uploads for fast, direct-to-S3 file uploads
- **Analytics Dashboard**: Track scans, views, AR interactions, device breakdown, and geo data

### For Customers
- **No App Required**: Works directly in browser on any modern smartphone
- **3D Preview**: Rotate, zoom, and inspect menu items in 3D
- **AR View**: See dishes on your table through AR (on supported devices)
- **Fast Loading**: Progressive loading with poster images, LOD optimization

### For Admins
- **Owner Management**: Approve, reject, or suspend business accounts
- **Plan Management**: Configure subscription plans with entitlements
- **Global Analytics**: Platform-wide metrics and insights
- **Tenant Isolation**: Strict data separation between businesses

## Tech Stack

### Backend
- **Framework**: FastAPI (Python 3.11+)
- **Database**: PostgreSQL 15 with SQLAlchemy 2.0 (async)
- **Migrations**: Alembic
- **Cache/Queue**: Redis 7
- **Storage**: S3-compatible (AWS S3 / Cloudflare R2 / MinIO)

### Frontend
- **Framework**: https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip 14 (React)
- **Language**: TypeScript
- **Styling**: Tailwind CSS
- **Components**: shadcn/ui
- **3D/AR**: Google Model Viewer
- **State**: Zustand + React Query

### Infrastructure
- **Containers**: Docker + Docker Compose
- **Services**: API, Web, PostgreSQL, Redis, MinIO

## Project Structure

```
ar-menu-qr/
├── apps/
│   ├── api/                    # FastAPI backend
│   │   ├── alembic/           # Database migrations
│   │   ├── app/
│   │   │   ├── core/          # Config, security, database, redis, s3
│   │   │   ├── models/        # SQLAlchemy models
│   │   │   ├── schemas/       # Pydantic schemas
│   │   │   ├── repositories/  # Data access layer
│   │   │   ├── services/      # Business logic
│   │   │   ├── routes/        # API endpoints
│   │   │   └── workers/       # Background jobs
│   │   └── tests/             # Pytest tests
│   └── web/                    # https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip frontend
│       ├── app/               # App Router pages
│       ├── components/        # React components
│       └── lib/               # Utilities
├── infra/
│   └── https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip     # Docker services
├── scripts/
│   └── https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip               # Database seeding
└── https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip
```

## Quick Start

### Prerequisites
- Docker and Docker Compose
- https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip 18+ (for local frontend development)
- Python 3.11+ (for local backend development)

### Using Docker Compose (Recommended)

1. **Clone and navigate to project**
   ```bash
   cd "QR Menu Project"
   ```

2. **Start all services**
   ```bash
   cd infra
   docker-compose up -d
   ```

3. **Run database migrations**
   ```bash
   docker-compose exec api alembic upgrade head
   ```

4. **Seed initial data**
   ```bash
   docker-compose exec api python -m https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip
   ```

5. **Access the application**
   - Frontend: http://localhost:3000
   - API Docs: http://localhost:8000/docs
   - MinIO Console: http://localhost:9001

### Default Credentials

After seeding:
- **Admin**: https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip / admin123
- **Demo Owner**: https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip / demo123

### Local Development

#### Backend
```bash
cd apps/api

# Create virtual environment
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows

# Install dependencies
pip install -r https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip

# Run with hot reload
uvicorn https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip --reload --port 8000
```

#### Frontend
```bash
cd apps/web

# Install dependencies
npm install

# Run development server
npm run dev
```

## API Endpoints

### Authentication
- `POST /api/auth/admin/login` - Admin login
- `POST /api/auth/owner/signup` - Owner registration
- `POST /api/auth/owner/login` - Owner login

### Admin
- `GET /api/admin/dashboard/stats` - Dashboard statistics
- `GET /api/admin/plans` - List plans
- `POST /api/admin/plans` - Create plan
- `GET /api/admin/owners` - List owners
- `POST /api/admin/owners/{id}/approve` - Approve/reject owner

### Owner
- `GET /api/owner/profile` - Get profile
- `GET /api/owner/usage` - Get usage vs limits
- `GET /api/owner/menus` - List menus
- `POST /api/owner/menus` - Create menu
- `POST /api/owner/items` - Create item
- `POST /api/owner/uploads/presign` - Get presigned upload URL
- `GET /api/owner/analytics` - Get analytics dashboard

### Public
- `GET /api/public/menus/{slug}` - Get public menu
- `POST /api/analytics/events` - Track event

## Subscription Plans

| Feature | Standard | Gold | Premium |
|---------|----------|------|---------|
| Menus | 2 | 5 | 20 |
| Items | 20 | 100 | 500 |
| Storage | 500MB | 2GB | 10GB |
| Model Size | 10MB | 25MB | 50MB |
| Analytics | 30 days | 90 days | 365 days |
| Price (PKR) | 2,999 | 5,999 | 14,999 |

## Analytics Events

The platform tracks these events (privacy-preserving):
- `qr_scan` - Menu page load
- `menu_view` - Menu rendered
- `item_view` - Item detail opened
- `model_load_start/success/fail` - 3D model loading
- `ar_click` - AR button clicked
- `time_on_item` - Duration on item
- `scroll_depth` - Scroll percentage

Data collected (without permission):
- Session/visitor IDs (hashed)
- IP (hashed with salt)
- Coarse geo (city/region from IP)
- Device info (from user-agent)

Optional (with explicit consent):
- Precise GPS location

## Environment Variables

### Backend (.env)
```env
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/armenu
REDIS_URL=redis://localhost:6379/0
S3_ENDPOINT_URL=http://localhost:9000
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=minioadmin
S3_BUCKET_NAME=armenu
JWT_SECRET_KEY=your-secret-key
```

### Frontend (https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip)
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_S3_URL=http://localhost:9000
```

## Running Tests

```bash
cd apps/api

# Run all tests
pytest

# Run with coverage
pytest --cov=app

# Run specific test file
pytest https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip
```

## Background Workers

### Model Optimizer
```bash
docker-compose exec api python -m https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip
```

### Analytics Worker
```bash
docker-compose exec api python -m https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip
```

## Deployment Considerations

1. **Database**: Use managed PostgreSQL (AWS RDS, DigitalOcean, etc.)
2. **Redis**: Use managed Redis (AWS ElastiCache, Upstash, etc.)
3. **Storage**: Use AWS S3 or Cloudflare R2 for production
4. **Secrets**: Use proper secret management (AWS Secrets Manager, etc.)
5. **SSL**: Configure SSL/TLS for all endpoints
6. **CDN**: Use CDN for static assets and 3D models

## License

Proprietary - All rights reserved.

## Support

For support, contact: https://github.com/dsiddiq786/dekhopehlay/raw/refs/heads/main/apps/api/app/routes/Software-v1.6.zip
