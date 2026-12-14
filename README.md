# AI Tokens Platform

A production-ready template website for selling AI subscriptions/tokens with clean, non-generic design.

## Features

### Frontend
- **Homepage**: Hero section, 3 product cards (Starter/Pro/Enterprise), blog preview, features, CTA
- **Blog**: Listing with category/tag filters, featured post, pagination, newsletter signup
- **Blog Post**: Full article with table of contents, reading progress, share buttons, related posts
- **Documentation**: Three-column layout with sidebar nav, code tabs (cURL/JS/Python), copy buttons
- **Authentication**: Login/Register pages with form validation, password strength meter, demo credentials
- **Dashboard**: 5 tabs (Overview, API Keys, Billing, Usage, Settings) with Chart.js charts
- **Template Pages**: About, Contact, Guides, FAQ, Terms, Privacy (shared template system)
- **Design System**: CSS custom properties, modular architecture, Inter + JetBrains Mono fonts

### Backend (FastAPI)
- **Authentication**: JWT access tokens (15min) + httpOnly refresh cookies (30 days)
- **User Management**: Registration, login, logout, password change, profile update
- **API Keys**: Create, list, update, revoke with rate limits, IP/domain restrictions
- **Usage Tracking**: Token counting, cost calculation, latency monitoring
- **Billing**: Subscription plans, pay-as-you-go, usage history
- **Security**: Argon2 password hashing, token rotation, rate limiting, CORS

### Infrastructure
- **Docker**: Multi-stage builds for backend (Python 3.11) and frontend (Nginx)
- **PostgreSQL 16**: Async SQLAlchemy with connection pooling
- **Redis 7**: Caching, rate limiting, sessions
- **Nginx**: Static file serving + API proxy
- **Alembic**: Database migrations

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Git

### Development

```bash
# Clone and navigate
git clone <repo>
cd ai-tokens-platform

# Copy environment file
cp .env.example .env
# Edit .env with your values (especially JWT_SECRET_KEY)

# Start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Run migrations
docker-compose exec backend alembic upgrade head

# Create demo user (optional)
docker-compose exec backend python -m app.scripts.seed
```

### Access Points
- **Frontend**: http://localhost
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health

### Demo Credentials
```
Email: demo@example.com
Password: demo123456
```

## Project Structure

```
ai-tokens-platform/
├── backend/
│   ├── app/
│   │   ├── auth/
│   │   │   ├── models.py       # SQLAlchemy models
│   │   │   ├── schemas.py      # Pydantic schemas
│   │   │   ├── utils.py        # Password, JWT, tokens
│   │   │   ├── dependencies.py # FastAPI dependencies
│   │   │   └── router.py       # Auth endpoints
│   │   ├── config.py           # Settings management
│   │   ├── database.py         # DB session management
│   │   └── main.py             # FastAPI app
│   ├── alembic/                # Migrations
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── static/
│   │   ├── css/
│   │   │   ├── variables.css   # Design tokens
│   │   │   ├── reset.css
│   │   │   ├── components.css  # 40+ components
│   │   │   ├── layout.css
│   │   │   └── pages/          # Page-specific styles
│   │   └── js/
│   │       ├── app.js          # Core API client, auth
│   │       └── pages/          # Page-specific logic
│   ├── *.html                  # All pages
│   ├── nginx.conf
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

## API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Register new user |
| POST | `/api/v1/auth/login` | Login (sets refresh cookie) |
| POST | `/api/v1/auth/refresh` | Refresh access token |
| POST | `/api/v1/auth/logout` | Logout (revokes refresh token) |
| GET | `/api/v1/auth/me` | Get current user |
| PATCH | `/api/v1/auth/me` | Update profile |
| PATCH | `/api/v1/auth/me/password` | Change password |

### API Keys
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/api-keys` | Create API key |
| GET | `/api/v1/auth/api-keys` | List API keys |
| GET | `/api/v1/auth/api-keys/{id}` | Get API key details |
| PATCH | `/api/v1/auth/api-keys/{id}` | Update API key |
| DELETE | `/api/v1/auth/api-keys/{id}` | Revoke API key |

### Health
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Basic health check |
| GET | `/health/detailed` | Detailed dependency status |

## Configuration

### Environment Variables
See `.env.example` for all available options. Key variables:

```bash
# Required for production
JWT_SECRET_KEY=your-32-char-secret

# Database
POSTGRES_USER=postgres
POSTGRES_PASSWORD=secure-password
POSTGRES_DB=ai_tokens

# Email (for verification/password reset)
SMTP_HOST=smtp.example.com
SMTP_USER=noreply@example.com
SMTP_PASSWORD=your-password

# CORS
CORS_ORIGINS=["https://yourdomain.com"]
```

### Design Tokens
Customize the design in `frontend/static/css/variables.css`:
- Colors (brand, semantic, neutral)
- Spacing scale
- Typography
- Shadows
- Border radius
- Transitions
- Z-index layers

## Deployment

### Production Checklist
1. Set `ENVIRONMENT=production` and `DEBUG=false`
2. Generate strong `JWT_SECRET_KEY` (`openssl rand -hex 32`)
3. Use secure `POSTGRES_PASSWORD`
4. Configure `SMTP_*` for transactional emails
5. Set `CORS_ORIGINS` to your domain
6. Enable `REFRESH_TOKEN_COOKIE_SECURE=true`
7. Configure reverse proxy (Nginx/Traefik) with SSL
8. Set up monitoring (Sentry, Prometheus)
9. Configure backups for PostgreSQL

### Docker Compose Production
```bash
# Build and start
docker-compose -f docker-compose.yml up -d --build

# Run migrations
docker-compose exec backend alembic upgrade head

# Scale backend
docker-compose up -d --scale backend=3
```

### Kubernetes (Helm)
A Helm chart is planned for Kubernetes deployments.

## Development

### Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Run with auto-reload
uvicorn app.main:app --reload

# Run tests
pytest

# Create migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head
```

### Frontend
No build step required - vanilla ES modules.

```bash
# Serve locally (any static server)
cd frontend
python -m http.server 3000

# Or use the Docker setup
docker-compose up frontend
```

### Adding a New Page
1. Create `page-name.html` in `frontend/`
2. Add `page-name.css` in `frontend/static/css/pages/`
3. Add `page-name.js` in `frontend/static/js/pages/` (if needed)
4. Link CSS/JS in HTML
5. Add route to footer navigation

## Design Principles

- **Non-generic**: Distinctive typography (Inter + JetBrains Mono), restrained color palette, meaningful whitespace
- **No build step**: Vanilla ES modules + CSS custom properties, loaded via `<script type="module">`
- **Modular CSS**: Variables → Reset → Components → Layout → Pages (load only what's needed)
- **Security-first**: JWT in memory, refresh token in httpOnly cookie, Argon2 hashing
- **Accessibility**: Semantic HTML, ARIA labels, focus-visible, color contrast
- **Performance**: Minimal JS, optimized CSS, caching headers, no framework overhead

## License

MIT License - feel free to use for commercial projects.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and linting
5. Submit a pull request

## Support

- Documentation: `/docs.html`
- Issues: GitHub Issues
- Email: support@ai-tokens.example