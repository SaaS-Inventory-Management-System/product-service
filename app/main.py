from fastapi import FastAPI

from app.presentation.error_handlers import register_error_handlers
from app.presentation.routers.health import router as health_router
from app.presentation.routers.articles import router as articles_router
from app.presentation.routers.categories import router as categories_router


app = FastAPI(title="Product Service")

register_error_handlers(app)

app.include_router(health_router)
app.include_router(articles_router)
app.include_router(categories_router)