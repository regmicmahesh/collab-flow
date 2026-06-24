from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment."""

    app_name: str = "CollabFlow"
    environment: str = "development"
    debug: bool = False

    # Database
    database_url: str = "postgresql+asyncpg://localhost:5432/collabflow"

    # Auth
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    allowed_origins: list[str] = ["http://localhost:3000"]

    # CORS — explicit per-environment configuration
    cors_allow_methods: list[str] = ["GET", "POST", "PATCH", "DELETE", "OPTIONS"]
    cors_allow_headers: list[str] = [
        "Authorization",
        "Content-Type",
        "Accept",
        "X-Request-ID",
    ]
    cors_max_age: int = 600  # preflight cache in seconds

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
# fix(auth): handle expired token gracefully
# refactor(models): add __repr__ to all models
# fix(routes): validate workflow name length
# chore(deps): update fastapi to 0.109.1
# fix(db): handle connection pool exhaustion
# refactor(schemas): add field descriptions
# fix(auth): rate limit login attempts
# chore(ci): add Python 3.13 to test matrix
# fix(routes): return 409 on duplicate workflow name
# refactor(services): extract step validators
# fix(middleware): handle CORS preflight correctly
# chore(docker): optimize layer caching
# fix(routes): paginate workflow list endpoint
# refactor(config): split config by environment
# fix(auth): invalidate tokens on password change
# test(workflows): add execution trigger tests
# fix(models): add cascade delete for steps
# chore(deps): update sqlalchemy to 2.0.27
# fix(routes): validate step order uniqueness
# refactor(auth): extract token service
# docs(api): update OpenAPI descriptions
# fix(triggers): handle missing workflow gracefully
# test(triggers): add webhook trigger tests
# chore(ci): add security scan to PR checks
# fix(models): add index on workflow status column
# refactor(routes): standardize error response format
# docs(readme): add architecture overview section
# fix(services): handle workflow engine timeout
# chore(deps): pin all dependency versions
# test(integration): add workflow execution e2e test
